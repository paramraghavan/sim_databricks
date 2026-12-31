"""sim_bricks: a small stand-in for the Databricks workspace, for training."""
import json
import os
import re
import secrets
import socket
import threading
import time
from ipaddress import ip_address

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, send_from_directory

from lab import engine as E
from lab import explain as X
from lab import jobs as J
from lab import names as N
from lab import store
from lab.kernel import Kernel

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024       # small files only
app.json.sort_keys = False
PORT = int(os.environ.get("PORT", "8050"))
HOST = os.environ.get("LAB_HOST", "0.0.0.0")             # 0.0.0.0: also other computers on the network. 127.0.0.1: only this one
LESSONS = X.LESSONS
kernels, sql_sessions = {}, {}
boot = {"error": None}


def access_code():
    """Other computers need this code once. It stays the same after a restart. Delete the file to get a new one."""
    f = store.DATA_DIR / "state" / "access_code.txt"
    if not f.exists() or not f.read_text().strip():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(10)))
        f.chmod(0o600)
    return f.read_text().strip()


CODE = access_code()
NAMES = {"localhost"} | {n for h in [socket.gethostname().lower()] for n in (h, h.split(".")[0], h.split(".")[0] + ".local")}


def is_ip(text):
    try:
        return bool(ip_address(text))
    except ValueError:
        return False


def same(code):
    return secrets.compare_digest((code or "").strip().lower().encode(), CODE.encode())


# This app runs any code it is given. So it answers only its own page, and another computer must know the access code.
@app.before_request
def who_may_connect():
    host = request.host.rsplit(":", 1)[0].lower()
    if host not in NAMES and not is_ip(host):              # a foreign name that points to this computer
        abort(403)
    origin = request.headers.get("Origin")
    if origin and origin != f"http://{request.host}":
        abort(403)
    if not ip_address(request.remote_addr).is_loopback and not same(request.cookies.get("lab_code")):
        if request.method == "GET" and same(request.args.get("code")):
            r = redirect(request.path)
            r.set_cookie("lab_code", CODE, max_age=90 * 24 * 3600, httponly=True, samesite="Lax")
            return r
        if request.path.startswith("/api/") or request.method != "GET":
            return jsonify(error="This computer needs the access code. Load the page again."), 401
        return render_template("code.html", wrong="code" in request.args), 401
    if request.method != "GET" and request.headers.get("X-Lab") != "1":
        abort(403)
    if request.path.startswith("/api/") and request.path != "/api/status" and not E.is_ready():
        return jsonify(error=boot["error"] or "Spark is still starting. Try again in a few seconds."), 503


@app.errorhandler(Exception)
def failed(e):
    code = getattr(e, "code", None)
    if isinstance(code, int):
        return jsonify(error=getattr(e, "description", str(e))), code
    if not isinstance(e, E.LabError):
        app.logger.exception("request failed")
    return jsonify(error=E.clean_error(e)), 400


def body():
    return request.get_json(force=True, silent=True) or {}


def user():
    u = request.headers.get("X-Lab-User", E.OWNER)
    return u if u in E.PEOPLE else E.OWNER


def get(doc, key):
    if key not in doc.data:
        abort(404, "This item no longer exists.")
    return doc.data[key]


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/status")
def status():
    return jsonify(ready=E.is_ready(), error=boot["error"], people=[{"name": p, "groups": g} for p, g in E.PEOPLE.items()])


# ---------------------------------------------------------------- SQL editor

running_sql = {}


@app.post("/api/sql")
def run_query():
    b, who = body(), user()
    tab = b.get("tab") or "main"
    c = sql_sessions.get((tab, who))
    if c is None:
        c = sql_sessions[(tab, who)] = E.Context(who, ("Query", b.get("name") or "SQL editor"))
    c.source = ("Ingest", "Make a new volume") if tab == "ingest" else ("Query", b.get("name") or "SQL editor")
    results, error = [], None
    c.spark.sparkContext.setJobGroup(f"sql-{tab}", "SQL editor", True)
    with c:
        try:
            for r in E.run_sql(b["sql"], c, b.get("params")):
                r.pop("df")
                results.append(r)
        except Exception as e:
            error = E.clean_error(e)
    return jsonify(results=results, error=error, catalog=c.catalog, schema=c.schema)


@app.post("/api/sql/cancel")
def cancel_query():
    E.spark().sparkContext.cancelJobGroup(f"sql-{body().get('tab') or 'main'}")
    return jsonify(ok=True)


@app.get("/api/queries")
def list_queries():
    return jsonify(sorted(({**q, "lesson": X.ITEMS.get(("query", q["name"]))} for q in store.queries.data.values()), key=lambda q: q["name"]))


@app.post("/api/queries")
def save_query():
    b = body()
    q = {"id": b.get("id") or store.new_id(), "name": (b.get("name") or "Untitled query").strip(), "sql": b.get("sql", "")}
    store.queries.data[q["id"]] = q
    store.queries.save()
    return jsonify(q)


@app.get("/api/history")
def query_history():
    return jsonify([{**q, **X.origin(q), "error": q.get("error") and q["error"] + X.hint(q["error"])} for q in list(store.history.data)])


# ---------------------------------------------------------------- Catalog and files

@app.get("/api/catalog")
def catalog():
    return jsonify(E.tree())


def three(name):
    if not re.fullmatch(r"[\w ]+\.[\w ]+\.[\w ]+", name):
        abort(400, "That is not a three-part name.")
    return name.lower()


@app.get("/api/table/<name>")
def table(name):
    name, who = three(name), user()
    if not E.exists(name):
        abort(404, f"{name} doesn't exist any more.")
    ref = N.to_spark(name)
    out = {"name": name, "grants": E.grants_on(name), "masks": store.meta.data["masks"].get(name, {}), "row_filter": store.meta.data["row_filters"].get(name)}
    lin = store.meta.data["lineage"]
    out["upstream"] = _lin([x for x in lin if x["target"] == name], "source")
    out["downstream"] = _lin([x for x in lin if x["source"] == name], "target")
    with E.Context(who, ("Catalog", "Catalog Explorer")) as c:
        rows = E.raw_sql(c.spark, f"DESCRIBE TABLE {ref}").collect()
        cols = []
        for r in rows:
            if not r[0] or r[0].startswith("#"):
                break
            cols.append({"name": r[0], "type": r[1], "comment": r[2]})
        out["columns"] = cols
        try:
            d = E.raw_sql(c.spark, f"DESCRIBE DETAIL {ref}").first().asDict()
            out["folder"] = X.table_folder(d["location"])
            out["detail"] = {k: E.cell(d[k]) for k in ("format", "numFiles", "sizeInBytes", "createdAt", "lastModified", "clusteringColumns", "partitionColumns", "properties")}
            h = E.raw_sql(c.spark, f"DESCRIBE HISTORY {ref}")
            out["history"] = E.table_output(h.select("version", "timestamp", "operation", "operationParameters", "operationMetrics"), 100)
        except Exception:
            out["detail"] = {"type": "VIEW"}
        try:
            out["sample"] = E.table_output(E.run_statement(f"SELECT * FROM {name}", c), 100)
        except Exception as e:
            out["sample_error"] = E.clean_error(e)
        out["made"] = None if name.startswith("samples.") else X.made_by(name)
        try:
            out["ddl"] = E.show_create(c.spark, name)
        except Exception:
            out["ddl"] = ""
    out["kind"] = next((t["kind"] for t in E.tables(*name.split(".")[:2]) if t["name"] == name.split(".")[2]), "")
    return jsonify(out)


def _lin(rows, key):
    seen = {}
    for r in rows:
        k = (r[key], r["kind"], r["entity"])
        seen[k] = {"name": r[key], "kind": r["kind"], "entity": r["entity"], "at": r["at"]}
    return sorted(seen.values(), key=lambda x: x["at"], reverse=True)[:50]


@app.get("/api/files")
def files():
    return jsonify(E.list_files(request.args["path"]))


@app.get("/api/volume/<name>")
def volume_place(name):
    return jsonify(folder=E.real_path("/Volumes/" + name.replace(".", "/")), made=X.made_by(name))


@app.get("/api/places")
def places():
    """The folders on this computer. `here`: the browser runs on this computer, too, so it can open them."""
    return jsonify(here=ip_address(request.remote_addr).is_loopback, **X.places())


@app.post("/api/reveal")
def reveal():
    if not ip_address(request.remote_addr).is_loopback:
        abort(403, "This works only on the computer where the simulator runs.")
    X.reveal(str(body().get("path") or ""))
    return jsonify(ok=True)


@app.get("/api/files/content")
def file_content():
    p = E.real_path(request.args["path"])
    _in_volume(p)
    if request.args.get("download"):
        return send_file(p, as_attachment=True)
    with open(p, encoding="utf8", errors="replace") as f:
        return jsonify(text=f.read(20000))


def _in_volume(p):
    if not os.path.realpath(p).startswith(os.path.realpath(store.VOLUMES) + os.sep):
        abort(400, "This path isn't inside a volume.")


@app.post("/api/files/upload")
def upload():
    vol = three(request.form["volume"])
    base = E.real_path("/Volumes/" + vol.replace(".", "/"))
    saved = []
    for f in request.files.getlist("files"):
        name = os.path.basename(f.filename.replace("\\", "/"))
        if not name or name.startswith("."):
            continue
        f.save(os.path.join(base, name))
        saved.append(name)
    return jsonify(saved=saved)


@app.post("/api/files/delete")
def delete_file():
    p = E.real_path(body()["path"])
    _in_volume(p)
    if not os.path.isfile(p):
        abort(400, "Only single files can be deleted here.")
    os.remove(p)
    return jsonify(ok=True)


@app.post("/api/ingest/table")
def make_table():
    """Turn a file in a volume into a table, without code."""
    b = body()
    target = three(b["table"])
    path = b["path"].replace("'", "''")
    fmt = b.get("format", "csv")
    if fmt not in ("csv", "json", "parquet"):
        abort(400, "Choose CSV, JSON, or Parquet.")
    extra = f", header => {'true' if b.get('header', True) else 'false'}" if fmt == "csv" else ""
    sql = f"CREATE {'OR REPLACE ' if b.get('replace') else ''}TABLE {target} AS\nSELECT * FROM read_files('{path}', format => '{fmt}'{extra})"
    with E.Context(user(), ("Ingest", "Create table from file")) as c:
        list(E.run_sql(sql, c))
    return jsonify(sql=sql, table=target)


# ---------------------------------------------------------------- Notebooks

def nb_view(nb):
    k = kernels.get(nb["id"])
    return {**nb, "busy": bool(k and k.get("busy")), "current": k and k.get("current"), "attached": bool(k),
            "widgets": {n: {x: w[x] for x in ("value", "kind", "choices", "label")} for n, w in k["kernel"].widgets.items() if "kind" in w} if k else {}}


@app.get("/api/notebooks")
def list_notebooks():
    return jsonify(sorted(({"id": n["id"], "name": n["name"], "language": n["language"], "changed": n.get("changed"), "lesson": X.ITEMS.get(("notebook", n["name"]))} for n in store.notebooks.data.values()), key=lambda n: n["name"]))


def make_notebook(name, language, cells, nid=None):
    names = {n["name"] for n in store.notebooks.data.values() if n["id"] != nid}
    base, k = (name or "Untitled notebook").strip(), 2
    name = base
    while name in names:
        name, k = f"{base} ({k})", k + 1
    nb = {"id": nid or store.new_id(), "name": name, "language": language if language in ("sql", "python") else "python", "changed": store.now(),
          "cells": [{"id": store.new_id(), "source": c["source"], "outputs": [], "state": None} for c in cells] or [{"id": store.new_id(), "source": "", "outputs": [], "state": None}]}
    store.notebooks.data[nb["id"]] = nb
    store.notebooks.save()
    return nb


@app.post("/api/notebooks")
def new_notebook():
    b = body()
    if b.get("ipynb"):
        doc = json.loads(b["ipynb"])
        cells = []
        for c in doc.get("cells", []):
            src = "".join(c["source"]) if isinstance(c["source"], list) else c["source"]
            cells.append({"source": ("%md\n" + src) if c["cell_type"] == "markdown" else src})
        return jsonify(make_notebook(b.get("name"), "python", cells))
    if b.get("source") is not None:          # Databricks source file: .py or .sql with COMMAND lines
        lang = b.get("language", "python")
        mark = "--" if lang == "sql" else "#"
        text = re.sub(rf"^{mark} Databricks notebook source\n", "", b["source"])
        cells = []
        for part in re.split(rf"\n{mark} COMMAND -+\n", "\n" + text):
            part = re.sub(rf"(?m)^{mark} MAGIC ?", "", part).strip("\n")
            if part.strip():
                cells.append({"source": part})
        return jsonify(make_notebook(b.get("name"), lang, cells))
    return jsonify(make_notebook(b.get("name"), b.get("language", "python"), b.get("cells") or []))


@app.get("/api/notebooks/<nid>")
def get_notebook(nid):
    return jsonify(nb_view(get(store.notebooks, nid)))


@app.post("/api/notebooks/<nid>")
def save_notebook(nid):
    nb, b = get(store.notebooks, nid), body()
    old = {c["id"]: c for c in nb["cells"]}
    with store.LOCK:
        if "cells" in b:
            cells = []
            for c in b["cells"]:
                cid = str(c.get("id") or "")
                keep = old.get(cid) or {"id": cid if re.fullmatch(r"[a-z0-9]{6,24}", cid) else store.new_id(), "outputs": [], "state": None}
                keep["source"] = c["source"]
                cells.append(keep)
            nb["cells"] = cells
        nb["name"] = (b.get("name") or nb["name"]).strip()
        nb["language"] = b.get("language") or nb["language"]
        nb["changed"] = store.now()
        store.notebooks.save()
    return jsonify(nb_view(nb))


@app.get("/api/notebooks/<nid>/export")
def export_notebook(nid):
    nb = get(store.notebooks, nid)
    cells = []
    for c in nb["cells"]:
        src = c["source"]
        if src.startswith("%md"):
            cells.append({"cell_type": "markdown", "metadata": {}, "source": src[3:].lstrip("\n")})
        else:
            if nb["language"] == "sql" and not src.startswith("%"):
                src = "%sql\n" + src
            cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src})
    doc = {"cells": cells, "metadata": {"language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 4}
    return app.response_class(json.dumps(doc, indent=1), mimetype="application/x-ipynb+json",
                              headers={"Content-Disposition": f'attachment; filename="{re.sub(r"[^A-Za-z0-9_-]+", "_", nb["name"])}.ipynb"'})


@app.post("/api/notebooks/<nid>/run")
def run_notebook(nid):
    nb, b, who = get(store.notebooks, nid), body(), user()
    slot = kernels.get(nid)
    if slot and slot["busy"]:
        abort(409, "This notebook is already running.")
    if b.get("fresh") or not slot or slot["kernel"].c.user != who:
        slot = kernels[nid] = {"kernel": Kernel(nb["name"], who), "busy": False, "current": None, "stop": False}
    ids = b.get("cells") or [c["id"] for c in nb["cells"]]
    todo = [c for c in nb["cells"] if c["id"] in ids]
    slot.update(busy=True, stop=False)
    k = slot["kernel"]
    for n, v in (b.get("widgets") or {}).items():
        if n in k.widgets:
            k.widgets[n]["value"] = str(v)
    k.exit_value = None
    for c in todo:
        if not c["source"].startswith("%md"):
            c.update(state="queued", outputs=[])

    def work():
        try:
            for c in todo:
                if c["source"].startswith("%md"):
                    continue
                if slot["stop"]:
                    c["state"] = None
                    continue
                slot["current"] = c["id"]
                c["state"], t0 = "running", time.time()
                outs, ok = k.run_cell(c["source"], nb["language"], lambda o, c=c: c.update(outputs=list(o)))
                c.update(outputs=outs, state="done" if ok else "error", seconds=round(time.time() - t0, 1), at=store.now(), by=who)
                if not ok or k.exit_value is not None:
                    slot["stop"] = True
        finally:
            for c in todo:
                if c.get("state") == "queued":
                    c["state"] = None
            slot.update(busy=False, current=None)
            store.notebooks.save()
    threading.Thread(target=work, daemon=True).start()
    return jsonify(ok=True)


@app.post("/api/notebooks/<nid>/stop")
def stop_notebook(nid):
    slot = kernels.get(nid)
    if slot and slot["busy"]:
        slot["stop"] = True
        slot["kernel"].stop()
    return jsonify(ok=True)


@app.post("/api/notebooks/<nid>/reset")
def reset_notebook(nid):
    if nid in kernels and kernels[nid]["busy"]:
        abort(409, "Stop the notebook first.")
    kernels.pop(nid, None)
    for c in get(store.notebooks, nid)["cells"]:
        c.update(outputs=[], state=None)
    store.notebooks.save()
    return jsonify(ok=True)


# ---------------------------------------------------------------- Pipelines

@app.get("/api/pipelines")
def list_pipelines():
    return jsonify(list(store.pipelines.data.values()))


@app.post("/api/pipelines")
def save_pipeline():
    b = body()
    p = store.pipelines.data.get(b.get("id")) or {"id": store.new_id(), "updates": []}
    p.update(name=(b.get("name") or "New pipeline").strip(), catalog=(b.get("catalog") or "workspace").lower(), schema=(b.get("schema") or "default").lower(),
             files=[{"name": f["name"], "language": "sql" if f["language"] == "sql" else "python", "code": f["code"]} for f in b.get("files", [])])
    store.pipelines.data[p["id"]] = p
    store.pipelines.save()
    return jsonify(p)


@app.get("/api/pipelines/<pid>")
def get_pipeline(pid):
    return jsonify(get(store.pipelines, pid))


@app.post("/api/pipelines/<pid>/run")
def run_pipeline(pid):
    p = get(store.pipelines, pid)
    if p.get("running"):
        abort(409, "This pipeline is already running.")
    threading.Thread(target=J.run_pipeline, args=(p, bool(body().get("full"))), daemon=True).start()
    return jsonify(ok=True)


# ---------------------------------------------------------------- Jobs

def public(run):
    return {k: v for k, v in run.items() if not k.startswith("_")}


@app.get("/api/jobs")
def list_jobs():
    out = []
    for j in store.jobs.data["jobs"].values():
        n = J.next_run(j)
        runs = [r for r in store.jobs.data["runs"] if r["job_id"] == j["id"]]
        out.append({**j, "next": n and n.strftime("%Y-%m-%d %H:%M"), "runs": [{k: r.get(k) for k in ("id", "state", "started", "seconds", "trigger")} for r in runs[:20]]})
    return jsonify(out)


@app.post("/api/jobs")
def save_job():
    b = body()
    J.ordered(b.get("tasks") or [])
    t = b.get("trigger") or {}
    if t.get("type") == "daily" and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t.get("at", "")):
        abort(400, "Write the time as HH:MM, such as 06:00.")
    if t.get("type") == "file":
        E.real_path(t.get("path", "").strip() or "/Volumes/x/x/x")
    j = store.jobs.data["jobs"].get(b.get("id")) or {"id": store.new_id()}
    j.update(name=(b.get("name") or "New job").strip(), tasks=b.get("tasks") or [], params=b.get("params") or {}, trigger=t, notify=(b.get("notify") or "").strip(), changed=store.now())
    store.jobs.data["jobs"][j["id"]] = j
    store.jobs.save()
    return jsonify(j)


@app.post("/api/jobs/<jid>/run")
def run_job(jid):
    if jid not in store.jobs.data["jobs"]:
        abort(404, "This job no longer exists.")
    return jsonify(public(J.start(store.jobs.data["jobs"][jid], "Manual", body().get("params"))))


@app.post("/api/jobs/<jid>/cancel")
def cancel_job(jid):
    J.cancel(jid)
    return jsonify(ok=True)


@app.get("/api/runs/<rid>")
def get_run(rid):
    r = next((r for r in store.jobs.data["runs"] if r["id"] == rid), None)
    return jsonify(public(r)) if r else abort(404, "This run no longer exists.")


@app.post("/api/runs/<rid>/repair")
def repair_run(rid):
    r = next((r for r in store.jobs.data["runs"] if r["id"] == rid), None) or abort(404)
    job = store.jobs.data["jobs"].get(r["job_id"]) or abort(404, "The job of this run was deleted.")
    if r["state"] in ("RUNNING", "SUCCEEDED"):
        abort(400, "Only a failed or cancelled run can be repaired.")
    return jsonify(public(J.start(job, repair=r)))


# ---------------------------------------------------------------- Dashboards

@app.get("/api/dashboards")
def list_dashboards():
    return jsonify(list(store.dashboards.data.values()))


@app.post("/api/dashboards")
def save_dashboard():
    b = body()
    d = store.dashboards.data.get(b.get("id")) or {"id": store.new_id()}
    d.update(name=(b.get("name") or "New dashboard").strip(), widgets=b.get("widgets") or [], published=bool(b.get("published")), changed=store.now())
    store.dashboards.data[d["id"]] = d
    store.dashboards.save()
    return jsonify(d)


@app.post("/api/dashboards/query")
def dashboard_query():
    b = body()
    first = N.strip_comments(b["sql"]).split(None, 1)
    if not first or first[0].upper() not in ("SELECT", "WITH"):
        abort(400, "A dashboard dataset must be a SELECT.")
    if len(N.split_statements(b["sql"])) != 1:
        abort(400, "A dashboard dataset is one statement.")
    with E.Context(user(), ("Dashboard", b.get("name") or "Dashboard")) as c:
        r = list(E.run_sql(b["sql"], c))[-1]
    r.pop("df")
    return jsonify(r)


@app.post("/api/delete/<kind>/<key>")
def delete_item(kind, key):
    doc = {"notebooks": store.notebooks, "queries": store.queries, "pipelines": store.pipelines, "dashboards": store.dashboards, "jobs": store.jobs}.get(kind) or abort(404)
    items = doc.data["jobs"] if kind == "jobs" else doc.data
    if kind == "jobs":
        J.cancel(key)
    if kind == "pipelines" and items.get(key, {}).get("running"):
        abort(409, "This pipeline is running.")
    items.pop(key, None)
    kernels.pop(key, None)
    doc.save()
    return jsonify(ok=True)


# ---------------------------------------------------------------- Compute

@app.get("/api/compute")
def compute():
    s = E.spark()
    sc = s.sparkContext
    return jsonify(spark=s.version, delta="4.0.0", master=sc.master, ui=sc.uiWebUrl, memory=sc.getConf().get("spark.driver.memory"), data=str(store.DATA_DIR),
                   timezone=s.conf.get("spark.sql.session.timeZone"), notebooks=[{"id": k, "name": v["kernel"].name, "user": v["kernel"].c.user, "busy": v["busy"]} for k, v in kernels.items()],
                   secrets=sorted(store.meta.data["secrets"]))


@app.post("/api/secrets")
def save_secret():
    b = body()
    if not re.fullmatch(r"[\w-]+", b.get("scope", "")) or not re.fullmatch(r"[\w-]+", b.get("key", "")):
        abort(400, "Use letters, digits, - and _ for the scope and the key.")
    store.meta.data["secrets"][f"{b['scope']}/{b['key']}"] = b.get("value", "")
    store.meta.save()
    return jsonify(ok=True)


# ---------------------------------------------------------------- Lessons

def lesson(lid):
    return next((x for x in LESSONS if x["id"] == lid), None) or abort(404)


def teach(lid):
    """The text of a lesson: content/teach/<id>.md, split at its === lines and ## titles."""
    f = store.ROOT / "content" / "teach" / f"{lid}.md"
    if not f.exists():
        return None
    out = {"known": "", "idea": "", "steps": [], "more": [], "code": [], "try": [], "questions": []}
    for part in re.split(r"(?m)^=== ", f.read_text("utf8"))[1:]:
        name, body = part.split("\n", 1)
        name = name.strip()
        if name in ("known", "idea"):
            out[name] = body.strip()
            continue
        for item in re.split(r"(?m)^## ", body)[1:]:
            title, text = item.split("\n", 1)
            if name == "steps":                 # Do:, Happens:, Where:, and Why: begin the parts
                bits = re.split(r"(?m)^(Do|Happens|Where|Why):\s*", text)
                out["steps"].append({"title": title.strip(), **{k.lower(): v.strip() for k, v in zip(bits[1::2], bits[2::2])}})
            else:
                out[name].append({"title": title.strip(), "text": text.strip()})
    return out


@app.get("/api/lessons/<lid>/teach")
def lesson_text(lid):
    lesson(lid)
    return jsonify(teach(lid))


@app.get("/api/notes")
def notes():
    """What the panel on the right says about each page: content/notes.md, one === part for each page."""
    parts = re.split(r"(?m)^=== ", (store.ROOT / "content" / "notes.md").read_text("utf8"))[1:]
    return jsonify({p.split("\n", 1)[0].strip(): p.split("\n", 1)[1].strip() for p in parts})


@app.get("/api/search")
def search_lessons():
    from lab import search
    return jsonify(search.find(request.args.get("q", "")))


@app.get("/api/lessons")
def lessons():
    return jsonify([{**{k: v for k, v in x.items() if k not in ("notebook", "query", "pipeline")},
                     "checks": [c["label"] for c in x.get("checks", [])], "has": [k for k in ("notebook", "query", "pipeline") if k in x],
                     "files": [{"name": f["name"], "to": f["to"]} for f in x.get("files", [])], "done": store.progress.data.get(x["id"])} for x in LESSONS])


@app.get("/api/lessons/<lid>/missing")
def lesson_missing(lid):
    """What an earlier lesson should have made, and isn't there. None while Spark starts."""
    if not E.is_ready():
        return jsonify(missing=None)
    def there(x):
        if not x.startswith("/Volumes/"):
            return E.exists(x)
        try:
            return os.path.exists(E.real_path(x))
        except E.LabError:                      # the volume isn't there
            return False
    return jsonify(missing=[x for x in lesson(lid).get("needs", {}).get("have", []) if not there(x)])


@app.post("/api/lessons/<lid>/open")
def open_lesson(lid):
    """Copy the lesson's notebooks, queries, and pipeline into the workspace, once."""
    x, out = lesson(lid), {"notebooks": [], "queries": [], "pipeline": None}
    as_list = lambda v: v if isinstance(v, list) else [v] if v else []
    for n in as_list(x.get("notebook")):
        have = next((m for m in store.notebooks.data.values() if m["name"] == n["name"]), None)
        out["notebooks"].append((have or make_notebook(n["name"], n["language"], n["cells"]))["id"])
    for q in as_list(x.get("query")):
        have = next((m for m in store.queries.data.values() if m["name"] == q["name"]), None)
        if not have:
            have = {"id": store.new_id(), **q}
            store.queries.data[have["id"]] = have
            store.queries.save()
        out["queries"].append(have["id"])
    p = x.get("pipeline")
    if p:
        with E.Context(E.OWNER, ("Lesson", x["title"])) as c:
            list(E.run_sql(p["setup"], c))
        have = next((m for m in store.pipelines.data.values() if m["name"] == p["name"]), None)
        if not have:
            have = {"id": store.new_id(), "updates": [], **{k: v for k, v in p.items() if k != "setup"}}
            store.pipelines.data[have["id"]] = have
            store.pipelines.save()
        out["pipeline"] = have["id"]
    return jsonify(out)


@app.get("/api/lessons/<lid>/file/<int:n>")
def lesson_file(lid, n):
    f = lesson(lid)["files"][n]
    return app.response_class(f["text"], mimetype="text/plain", headers={"Content-Disposition": f'attachment; filename="{os.path.basename(f["name"])}"'})


@app.post("/api/lessons/<lid>/file/<int:n>")
def place_file(lid, n):
    f = lesson(lid)["files"][n]
    cat, sch, _ = f["to"].split(".")
    with E.Context(E.OWNER, ("Practice file", lesson(lid)["title"])) as c:
        list(E.run_sql(f"CREATE CATALOG IF NOT EXISTS {cat}; CREATE SCHEMA IF NOT EXISTS {cat}.{sch}; CREATE VOLUME IF NOT EXISTS {f['to']}", c))
    p = E.real_path(f"/Volumes/{f['to'].replace('.', '/')}/{f['name']}")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf8") as fh:
        fh.write(f["text"])
    return jsonify(path=E.back(p))


@app.post("/api/lessons/<lid>/check")
def check_lesson(lid):
    x, out = lesson(lid), []
    with E.Context(E.OWNER, ("Lesson", "check")) as c:
        for k in x.get("checks", []):
            try:
                got = E.table_output(E.run_statement(k["sql"], c))["rows"]
                out.append({"label": k["label"], "ok": got == k["want"], "got": got[:5], "want": k["want"]})
            except Exception as e:
                out.append({"label": k["label"], "ok": False, "error": E.clean_error(e).split("\n")[0]})
    if all(o["ok"] for o in out):
        store.progress.data[lid] = store.now()
        store.progress.save()
    return jsonify(checks=out, done=store.progress.data.get(lid))


@app.post("/api/lessons/<lid>/done")
def mark_done(lid):
    lesson(lid)
    if store.progress.data.pop(lid, None) is None:
        store.progress.data[lid] = store.now()
    store.progress.save()
    return jsonify(done=store.progress.data.get(lid))


def clean_up():
    """Nothing is running after a restart."""
    for p in store.pipelines.data.values():
        p["running"] = False
    for r in store.jobs.data["runs"]:
        if r["state"] == "RUNNING":
            r["state"] = "FAILED"
            for t in r["tasks"]:
                if t["state"] in ("RUNNING", "PENDING"):
                    t.update(state="FAILED", error="The lab was stopped during this run.")
    for n in store.notebooks.data.values():
        for c in n["cells"]:
            if c.get("state") in ("running", "queued"):
                c["state"] = None


@app.get("/tutorial")
def tutorial():
    return redirect("/sim-bricks-tutorial.html")


@app.get("/sim-bricks-tutorial.html")
def tutorial_page():
    return send_from_directory(store.ROOT, "sim-bricks-tutorial.html")


@app.get("/sim-bricks-tutorial/<path:name>")
def tutorial_file(name):                                   # pictures and videos
    return send_from_directory(store.ROOT / "sim-bricks-tutorial", name)


def addresses():
    out = f"  On this computer:       http://localhost:{PORT}\n"
    if HOST in ("127.0.0.1", "localhost"):
        return out
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))               # sends nothing. It only asks which address would be used
            ip = s.getsockname()[0]
    except OSError:
        ip = socket.gethostname()
    return out + f"  From another computer:  http://{ip}:{PORT}/?code={CODE}\n  Give this link only to people you trust: they can run code on this computer.\n"


def start_spark():
    try:
        E.spark()
        print(f"\n  Ready.\n{addresses()}", flush=True)
    except Exception as e:
        boot["error"] = f"Spark didn't start: {E.clean_error(e)}\nCheck that Java 17 or 21 is installed, and look at the terminal."
        print(boot["error"], flush=True)


if __name__ == "__main__":
    clean_up()
    threading.Thread(target=start_spark, daemon=True).start()
    threading.Thread(target=J.scheduler, daemon=True).start()
    print(f"\n  sim_bricks\n{addresses()}  Spark needs about 15 seconds to start. Press Ctrl+C to stop.\n", flush=True)
    app.run(host=HOST, port=PORT, threaded=True)
