"""Where a thing is on this computer, and who made it. The pages show this, so that nobody has to guess."""
import json
import os
import re
import subprocess
import sys
from urllib.parse import unquote

from . import names as N
from . import store
from .engine import LabError
from .store import DATA_DIR

LESSONS = json.loads((store.ROOT / "content" / "lessons.json").read_text("utf8"))
MADE = re.compile(r"CREATE\s+(?:OR\s+(?:REPLACE|REFRESH)\s+)?(?:(?:STREAMING|MATERIALIZED|EXTERNAL)\s+)?(TABLE|VIEW|VOLUME)\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.`]+)", re.I)


def as_list(v):
    return v if isinstance(v, list) else [v] if v else []


def short(x):
    return {"id": x["id"], "n": x.get("n"), "title": x["title"]}


def _index():
    """Which lesson brings which notebook, query, and pipeline, and which one makes which table and volume first."""
    items, made = {}, {}
    for x in LESSONS:
        code = []
        for kind in ("notebook", "query", "pipeline"):
            for i in as_list(x.get(kind)):
                items.setdefault((kind, i["name"]), short(x))
                place = f"{i['catalog']}.{i['schema']}." if kind == "pipeline" else ""
                code += [(place, t) for t in [i.get("sql"), i.get("setup"), *(c["source"] for c in i.get("cells", [])), *(f["code"] for f in i.get("files", []))] if t]
        found = [f["to"] for f in x.get("files", [])]
        for place, text in code:
            for m in MADE.finditer(N.strip_comments(text)):
                name = m[2].replace("`", "")
                found.append(name if "." in name else place + name)
            found += re.findall(r"saveAsTable\(\s*[\"']([\w.]+)[\"']", text)
        for name in found:
            if name.count(".") == 2 and not name.endswith("."):
                made.setdefault(name.lower(), short(x))
    return items, made


ITEMS, MAKES = _index()


def lesson_name(x):
    return f"lesson {x['n']} ({x['title']})" if x.get("n") else f"the lesson \u201c{x['title']}\u201d"


def hint(text):
    """For an error about a missing table or volume: the lesson that makes it."""
    cat = re.search(r"NO_SUCH_CATALOG_EXCEPTION\] Catalog '(\w+)'", text)
    lesson = cat and "\n\nWhere" not in text and next((x for t, x in MAKES.items() if t.startswith(cat[1].lower() + ".")), None)
    if lesson:
        return f"\n\nWhere it comes from: the catalog {cat[1]} is made in {lesson_name(lesson)}. Do that lesson first."
    if "NOT_FOUND]" not in text or "\n\nWhere it comes from:" in text:
        return ""
    for name in re.findall(r"\w+\.\w+\.\w+", text.replace("`", "")):
        if name.lower() in MAKES:
            return f"\n\nWhere it comes from: {name} is made in {lesson_name(MAKES[name.lower()])}. Do that lesson first, or use a table that you have."
    return ""


# ---------------------------------------------------------------- who ran it

DOCS = {"queries": "sql", "notebooks": "nb", "pipelines": "pipeline", "dashboards": "dash"}


def _find(doc, name):
    items = store.jobs.data["jobs"] if doc == "jobs" else getattr(store, doc).data
    return next((k for k, v in items.items() if v["name"] == name), None)


def _guess(name):
    """Entries from before the kind was kept."""
    fixed = {"practice file": "Practice file", "check": "Lesson", "SQL editor": "Query", "Create table from file": "Ingest", "New dashboard": "Dashboard", "Catalog Explorer": "Catalog"}
    if name in fixed:
        return fixed[name]
    for doc, kind in (("queries", "Query"), ("notebooks", "Notebook"), ("dashboards", "Dashboard"), ("pipelines", "Pipeline"), ("jobs", "Job")):
        if _find(doc, name):
            return kind
    for what in ("query", "notebook", "pipeline"):         # a lesson's own, deleted since then
        if (what, name) in ITEMS:
            return what.capitalize()
    return "Lesson" if any(x["title"] == name for x in LESSONS) else "Other"


def origin(entry):
    """Where a statement came from, in words, with a link to the place."""
    name, kind = entry["source"], entry.get("kind") or _guess(entry["source"])
    lesson = next((short(x) for x in LESSONS if x["title"] == name), None)
    link = lambda doc, page: (lambda k: f"{page}/{k}" if k else None)(_find(doc, name))
    of = lambda what: (lambda x: f" It belongs to {lesson_name(x)}." if x else "")(ITEMS.get((what, name)))
    if kind == "Query":
        if name == "SQL editor":
            return {"from": "SQL editor", "href": "sql", "why": "Somebody clicked Run in the SQL editor, in a query without a name."}
        return {"from": f"Query {name}", "href": link("queries", "sql"), "why": f"Somebody clicked Run in the SQL editor, in the query {name}.{of('query')}"}
    if kind == "Notebook":
        return {"from": f"Notebook {name}", "href": link("notebooks", "nb"), "why": f"A SQL cell of the notebook {name} ran.{of('notebook')}"}
    if kind == "Job":
        return {"from": f"Job {name}", "href": link("jobs", "job"), "why": "A job ran one of its tasks, by hand or at its set time."}
    if kind == "Pipeline":
        return {"from": f"Pipeline {name}", "href": link("pipelines", "pipeline"), "why": f"The pipeline ran.{of('pipeline')}"}
    if kind == "Dashboard":
        return {"from": f"Dashboard {name}", "href": link("dashboards", "dash"), "why": "A chart asked for its numbers. This happens by itself, each time somebody opens the dashboard, edits a chart, or clicks Refresh."}
    if kind == "Practice file":
        return {"from": "Lesson button", "href": f"learn/{lesson['id']}" if lesson else "learn",
                "why": f"Somebody clicked \u201cPut it there for me\u201d in {lesson_name(lesson) if lesson else 'a lesson'}. The button makes the schema and the volume if they aren't there yet, and then saves the practice file in the volume."}
    if kind == "Ingest":
        return {"from": "Ingest data", "href": "ingest", "why": "Somebody clicked Create, or Create table, on the page Ingest data. The button writes this SQL for you."}
    if kind == "Lesson":
        return {"from": "Lesson", "href": f"learn/{lesson['id']}" if lesson else "learn", "why": f"A button of {lesson_name(lesson) if lesson else 'a lesson'} made what the lesson needs."}
    return {"from": name, "href": None, "why": "It ran under this name. The item was renamed or deleted since then."}


def made_by(name):
    """Who made this table or volume, and when: from the catalog, or else from the history. None if nobody knows."""
    name, lesson = name.lower(), MAKES.get(name.lower())
    m = store.meta.data["volumes"].get(name, {}).get("made")
    if not m:
        for q in store.history.data:                       # the newest is first
            if q["status"] != "FINISHED" or name not in q["sql"].replace("`", "").lower():
                continue
            sql = N.strip_comments(q["sql"]).replace("`", "")
            if re.match(r"DROP\s+\w+\s+(IF\s+EXISTS\s+)?" + re.escape(name) + r"\b", sql.strip(), re.I):
                break
            if any(x[1].lower() == name for x in MADE.findall(sql)):
                m = q                                      # the oldest one after the last DROP
    return {**(origin(m) if m else {}), "at": m and m["at"], "lesson": lesson} if m or lesson else None


# ---------------------------------------------------------------- where it is

def places():
    """The folders on this computer, for the notes and for the page Compute."""
    s = DATA_DIR / "state"
    return {k: str(v) for k, v in {
        "app": store.ROOT, "data": DATA_DIR, "volumes": store.VOLUMES, "tables": DATA_DIR / "warehouse", "state": s, "notebooks": s / "notebooks.json",
        "queries": s / "queries.json", "dashboards": s / "dashboards.json", "jobs": s / "jobs.json", "history": s / "query_history.json",
        "catalog": s / "catalog.json", "pipelines": s / "pipelines.json", "checkpoints": DATA_DIR / "pipelines"}.items()}


def table_folder(location):
    return unquote(re.sub(r"^file:/+", "/", location)) if location else None


def reveal(path):
    """Show a file or a folder in the Finder, or in the file manager of this computer. Only inside the data folder."""
    p = os.path.realpath(path)
    if p != str(DATA_DIR) and not p.startswith(str(DATA_DIR) + os.sep):
        raise LabError("Only the folders of the simulator can be opened from here.")
    if not os.path.exists(p):
        raise LabError("This isn't there yet. It is made the first time that you need it.")
    folder = os.path.isdir(p)
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", *(["-a", "Finder"] if folder else ["-R"]), p], check=True, capture_output=True, timeout=10)
        elif os.name == "nt":
            os.startfile(p if folder else os.path.dirname(p))
        else:
            subprocess.Popen(["xdg-open", p if folder else os.path.dirname(p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        raise LabError("The file manager didn't open. Copy the path, and open it yourself.") from None
