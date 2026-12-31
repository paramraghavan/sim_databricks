"""Does every lesson against a running lab, as a learner would, and checks the results.

    LAB_DATA_DIR=/tmp/lab-test PORT=8051 python app.py      # in one terminal, with empty data
    python tests/test_lessons.py http://localhost:8051      # in another
"""
import json
import sys
import threading
import time
import urllib.parse
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8051"
bad = []


def api(path, data=None, user="you"):
    req = urllib.request.Request(f"{BASE}/api/{path}", None if data is None else json.dumps(data).encode(),
                                 {"X-Lab": "1", "X-Lab-User": user, "Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e:
        return json.load(e)


def ok(what, passed, info=""):
    print(("ok    " if passed else "FAIL  ") + what + ("" if passed else f"\n      {str(info)[:700]}"), flush=True)
    if not passed:
        bad.append(what)


def wait(get, busy):
    while busy(r := get()):
        time.sleep(0.3)
    return r


def notebook(nid, may_fail=0):
    api(f"notebooks/{nid}/run", {"fresh": True})
    nb = wait(lambda: api(f"notebooks/{nid}"), lambda r: r["busy"])
    errors = [o["text"] for c in nb["cells"] for o in c["outputs"] if o["type"] == "error"]
    ok(f"notebook {nb['name']}: {len(errors)} errors, expected {may_fail}", len(errors) == may_fail, errors)
    return nb


def query(qid):
    q = next(q for q in api("queries") if q["id"] == qid)
    r = api("sql", {"sql": q["sql"], "tab": qid})
    ok(f"query {q['name']}", not r.get("error"), r.get("error"))
    return r


def pipeline(pid):
    api(f"pipelines/{pid}/run", {})
    p = wait(lambda: api(f"pipelines/{pid}"), lambda r: r.get("running"))
    ok(f"pipeline {p['name']}", p["updates"][0]["state"] == "COMPLETED", p["updates"][0])
    return {t["name"]: t for t in p["updates"][0]["tables"]}


def cell_by_cell(nid, may_fail=0):
    """As a person does it: the next cell also runs after an error."""
    for c in api(f"notebooks/{nid}")["cells"]:
        api(f"notebooks/{nid}/run", {"cells": [c["id"]]})
        nb = wait(lambda: api(f"notebooks/{nid}"), lambda r: r["busy"])
    errors = [o["text"] for c in nb["cells"] for o in c["outputs"] if o["type"] == "error"]
    ok(f"notebook {nb['name']}, cell by cell: {len(errors)} errors, expected {may_fail}", len(errors) == may_fail, errors)
    return nb


def check(lid):
    r = api(f"lessons/{lid}/check", {})
    wrong = [c for c in r["checks"] if not c["ok"]]
    ok(f"lesson {lid}: {len(r['checks'])} checks", not wrong, wrong)


def guarded(part):
    try:
        part()
    except Exception as e:
        ok(f"{part.__name__} ran to the end", False, repr(e))


def place(lid, n=0):
    api(f"lessons/{lid}/file/{n}", {})


def start_here():
    notebook(api("lessons/how-it-works/open", {})["notebooks"][0])
    check("how-it-works")
    who, make, read, grant = (next(q["sql"] for q in api("queries") if q["id"] == i) for i in api("lessons/run-as/open", {})["queries"])
    ask = lambda sql, person="you": api("sql", {"sql": sql, "tab": "run-as"}, user=person)
    ok("Run as changes who asks", [ask(who, p)["results"][0]["rows"][0] for p in ("you", "ana (analyst)")] == [["you", False, True], ["ana (analyst)", True, False]])
    ask(make)
    ok("ana can't read before the grant", "INSUFFICIENT_PERMISSIONS" in (ask(read, "ana (analyst)")["error"] or ""))
    ask(grant)
    ok("ana reads after the grant", len(ask(read, "ana (analyst)")["results"][0]["rows"]) == 3)
    check("run-as")
    notebook(api("lessons/buttons/open", {})["notebooks"][0])
    notebook(api("lessons/first-query/open", {})["notebooks"][0])
    query(api("lessons/delta-versions/open", {})["queries"][0])
    check("delta-versions")
    notebook(api("lessons/medallion/open", {})["notebooks"][0], may_fail=1)       # the last cell breaks a rule on purpose
    check("medallion")
    o = api("lessons/pipeline-python/open", {})
    place("pipeline-python")
    pipeline(o["pipeline"])
    check("pipeline-python")


def project():
    a, b = api("lessons/uc1/open", {})["queries"]
    query(a)
    place("uc1")
    query(b)
    check("uc1")
    q = api("lessons/uc2/open", {})["queries"][0]
    ok("COPY INTO loads 5 rows", query(q)["results"][1]["rows"] == [[5, 5]])
    ok("COPY INTO again loads 0 rows", query(q)["results"][1]["rows"] == [[0, 0]])
    check("uc2")
    for x in ("uc3", "uc4"):
        query(api(f"lessons/{x}/open", {})["queries"][0])
        check(x)
    nid = api("lessons/uc5/open", {})["notebooks"][0]
    notebook(nid)
    place("uc5")
    job = api("jobs", {"name": "daily_load", "notify": "team@example.com", "tasks": [{"key": "load", "type": "notebook", "target": nid, "depends_on": []}]})
    run = wait(lambda r=api(f"jobs/{job['id']}/run", {}): api(f"runs/{r['id']}"), lambda r: r["state"] == "RUNNING")
    ok("job daily_load", run["state"] == "SUCCEEDED", run)
    check("uc5")
    # a failure, and Repair run
    good, broken = api("queries", {"name": "t_ok", "sql": "SELECT 1"}), api("queries", {"name": "t_bad", "sql": "SELECT assert_true(false, 'stop here')"})
    job = api("jobs", {"name": "repair_me", "notify": "team@example.com", "tasks": [
        {"key": "a", "type": "sql", "target": good["id"], "depends_on": []}, {"key": "b", "type": "sql", "target": broken["id"], "depends_on": ["a"], "retries": 1},
        {"key": "c", "type": "sql", "target": good["id"], "depends_on": ["b"]}]})
    rid = api(f"jobs/{job['id']}/run", {})["id"]
    run = wait(lambda: api(f"runs/{rid}"), lambda r: r["state"] == "RUNNING")
    ok("a failed task stops the ones after it", [t["state"] for t in run["tasks"]] == ["SUCCEEDED", "FAILED", "UPSTREAM_FAILED"] and run["tasks"][1]["attempt"] == 2 and "stop here" in run["email"]["body"], run)
    api("queries", {**broken, "sql": "SELECT :day AS day, 2"})
    api("jobs", {**job, "params": {}})
    api(f"runs/{rid}/repair", {})
    run = wait(lambda: api(f"runs/{rid}"), lambda r: r["state"] == "RUNNING")
    ok("Repair run without the parameter still fails", run["state"] == "FAILED")
    api("queries", {**broken, "sql": "SELECT 2"})
    api(f"runs/{rid}/repair", {})
    run = wait(lambda: api(f"runs/{rid}"), lambda r: r["state"] == "RUNNING")
    ok("Repair run", run["state"] == "SUCCEEDED" and run["repairs"] == 2, run)
    o = api("lessons/uc6/open", {})
    for day, new in enumerate((5, 2, 3)):
        place("uc6", day)
        t = pipeline(o["pipeline"])
        ok(f"day {day + 1}: {new} new rows", t["pipe_orders_raw"]["written"] == new, t)
        if day == 0:
            ok("day 1: one row dropped", t["pipe_orders_checked"]["expectations"][0]["failed"] == 1, t)
    check("uc6")
    t = pipeline(o["pipeline"])
    ok("no new file, nothing new", t["pipe_orders_raw"]["written"] == 0 and t["pipe_orders"]["written"] == 0, t)
    check("uc6")
    share()
    notebook(nid)                               # the daily load still works with the mask
    notebook(api("lessons/starter/open", {})["notebooks"][0])
    check("starter")


def share():
    r = query(api("lessons/uc9/open", {})["queries"][0])
    ok("the owner is in support, so names are visible", r["results"][-1]["rows"][0][1] == "Ana", r["results"][-1])
    ana = lambda sql: api("sql", {"sql": sql, "tab": "ana"}, user="ana (analyst)")
    gold, silver = "workspace.shop_demo.daily_sales", "workspace.shop_demo.orders_silver"
    ok("ana reads Gold", not ana(f"SELECT * FROM {gold}")["error"])
    ok("ana can't read Silver", "INSUFFICIENT_PERMISSIONS" in (ana(f"SELECT * FROM {silver}")["error"] or ""))
    ok("ana can't write Gold", "INSUFFICIENT_PERMISSIONS" in (ana(f"DELETE FROM {gold}")["error"] or ""))
    api("sql", {"sql": f"GRANT SELECT ON TABLE {silver} TO `analysts`"})
    r = ana(f"SELECT customer FROM {silver}")
    ok("ana sees *** after the grant", r["results"] and {x[0] for x in r["results"][0]["rows"]} == {"***"}, r)
    check("uc9")


def search():
    """The search finds a lesson also when the question has other words than the lesson."""
    for q, want in (("undo a wrong update", "delta-versions"), ("schedule a notebook every night", "uc5"), ("hide customer names from some people", "uc9"), ("my join is slow", "ps-skew"),
                    ("upload a csv", "uc1"), ("passwords in code", "helpers"), ("too many small files", "care"), ("chart for my manager", "uc4"), ("prepare for a job interview", "refresher"),
                    ("full load", "uc7"), ("scd2 merge", "uc8")):
        found = [r["id"] for r in api("search?q=" + urllib.parse.quote(q))]
        ok(f"search: {q}", want in found[:3], found)
    ok("search without words", api("search?q=%3F%3F") == [])
    ok("notes for every page of the menu", set(api("notes")) >= {"workspace", "nb", "catalog", "compute", "sql", "dashboards", "history", "ingest", "pipelines", "jobs"})


def full_load_in_pyspark():
    """The PySpark example under "Try it yourself" in the lesson about the lookup table."""
    n = api("lessons/uc7/open", {})["notebooks"][0]
    text = next(q["text"] for q in api("lessons/uc7/teach")["try"] if "PySpark" in q["title"])
    api("notebooks/" + n, {"cells": api("notebooks/" + n)["cells"] + [{"source": text.split("```python\n")[1].split("```")[0]}]})
    notebook(n)
    check("uc7")


def explain():
    """Each page says where a thing is, who made it, and why a statement ran."""
    place("uc1")
    v = api("volume/workspace.shop_demo.landing")
    ok("volume: folder and who made it", v["folder"].endswith("/volumes/workspace/shop_demo/landing") and v["made"]["why"] and v["made"]["at"], v)
    api("sql", {"sql": "CREATE SCHEMA IF NOT EXISTS workspace.where_lab; CREATE TABLE IF NOT EXISTS workspace.where_lab.t AS SELECT 1 AS a", "name": "my_query"})
    t = api("table/workspace.where_lab.t")
    ok("table: folder and who made it", t["folder"].endswith("/warehouse/workspace__where_lab.db/t") and "my_query" in t["made"]["from"], [t.get("folder"), t.get("made")])
    e = api("dashboards/query", {"sql": "SELECT * FROM shop.gold.fact_orders", "name": "Broken"})
    ok("a missing table names its lesson", "error" not in e or "is made in" in e["error"], e)          # no error: that lesson was quicker
    H = api("history")
    ok("history: every line has its reason", all(q["from"] and q["why"] for q in H), [q for q in H if not q.get("why")])
    ok("history: a chart", any(q["kind"] == "Dashboard" and q["source"] == "Broken" for q in H))
    ok("show folder: only inside the data folder", "Only the folders" in api("reveal", {"path": "/etc"})["error"])
    P, N = api("places"), api("notes")
    names = [line.split()[1] for x in N.values() for line in x.split("\n") if line.startswith("@folder")]
    ok("notes: each page has its folder", len(names) == len(N) and all(n in P for n in names), names)


def everyday():
    for x in ("uc7", "uc8", "everyday", "look-around", "incremental"):
        n = api(f"lessons/{x}/open", {})["notebooks"][0]
        if x == "look-around":
            time.sleep(1)
        notebook(n)
        if x != "look-around":
            check(x)
    full_load_in_pyspark()
    ex, sol = api("lessons/exercises/open", {})["notebooks"]
    api("notebooks/" + ex)
    first = api("notebooks/" + ex)["cells"][1]["id"]
    api(f"notebooks/{ex}/run", {"cells": [first]})
    wait(lambda: api("notebooks/" + ex), lambda r: r["busy"])
    nb = api("notebooks/" + sol)      # exercise 7 twice, then the mistake, then the solution to 8
    api("notebooks/" + sol, {"cells": nb["cells"][:15] + [{"source": nb["cells"][14]["source"]}, {"source": "UPDATE workspace.practice.orders SET status = 'cancelled'"}] + nb["cells"][15:]})
    notebook(sol)
    check("exercises")


def texts():
    """Every lesson has its text, and every step says what to do, what happens, and why."""
    all_ids = [x["id"] for x in api("lessons")]
    for x in api("lessons"):
        t = api(f"lessons/{x['id']}/teach") or {}
        whole = t.get("idea") and t.get("code") and t.get("try") and t.get("questions") and t.get("steps") and all(s.get("do") and s.get("happens") and s.get("why") for s in t["steps"])
        ok(f"text of {x['id']}", whole and x.get("needs", {}).get("lesson") in [None, *all_ids], t)


def more():
    for q in ("DELETE FROM samples.nyctaxi.trips", "UPDATE samples.nyctaxi.trips SET fare_amount = 0", "DROP TABLE samples.nyctaxi.trips", "INSERT INTO samples.tpch.orders SELECT * FROM samples.tpch.orders"):
        ok(f"read-only: {q[:30]}", "read-only" in (api("sql", {"sql": q})["error"] or ""))
    for x in ("places", "care"):
        query(api(f"lessons/{x}/open", {})["queries"][0])
        check(x)
    api("secrets", {"scope": "training", "key": "api_token", "value": "abc-123"})
    for x, fails in (("ps-lazy", 0), ("udf", 0), ("streaming", 1), ("helpers", 0), ("debug", 4), ("testing", 0)):
        nb = cell_by_cell(api(f"lessons/{x}/open", {})["notebooks"][0], fails)
        if x == "streaming":
            check(x)
        if x == "testing":                      # the test finds the broken rule
            api(f"notebooks/{nb['id']}/run", {"cells": [nb["cells"][1]["id"]]})
            r = wait(lambda: api(f"notebooks/{nb['id']}"), lambda r: r["busy"])
            ok("the test finds the broken rule", any(o["type"] == "error" for o in r["cells"][1]["outputs"]))
    for x in ("compute", "table-kinds", "star"):
        query(api(f"lessons/{x}/open", {})["queries"][0])
    for x, fails in (("lakehouse", 1), ("acid", 1), ("ingest", 0), ("ps-sql", 0), ("ps-skew", 0), ("production", 1), ("refresher", 0)):
        nb = cell_by_cell(api(f"lessons/{x}/open", {})["notebooks"][0], fails)
    for x in ("table-kinds", "star", "lakehouse", "acid", "ingest", "production", "refresher"):
        check(x)
    build, chk = api("lessons/small-app/open", {})["notebooks"]
    notebook(build)
    job = api("jobs", {"name": "Monthly report", "params": {"month": "2026-04"}, "tasks": [
        {"key": "build", "type": "notebook", "target": build, "depends_on": []}, {"key": "check", "type": "notebook", "target": chk, "depends_on": ["build"]}]})
    rid = api(f"jobs/{job['id']}/run", {})["id"]
    run = wait(lambda: api(f"runs/{rid}"), lambda r: r["state"] == "RUNNING")
    ok("job Monthly report", run["state"] == "SUCCEEDED", run)
    check("small-app")


def pyspark():
    for x in ("ps-clean", "ps-files", "ps-joins", "ps-delta", "ps-scd", "ps-plan"):
        notebook(api(f"lessons/{x}/open", {})["notebooks"][0])


if __name__ == "__main__":
    t0 = time.time()
    parts = {f.__name__: f for f in (texts, search, explain, start_here, project, everyday, pyspark, more)}
    todo = [parts[a] for a in sys.argv[2:]] or list(parts.values())
    threads = [threading.Thread(target=guarded, args=(f,)) for f in todo]
    [t.start() for t in threads]
    [t.join() for t in threads]
    print(f"\n{'All passed' if not bad else str(len(bad)) + ' failed: ' + '; '.join(bad)}, {time.time() - t0:.0f} s")
    sys.exit(bool(bad))
