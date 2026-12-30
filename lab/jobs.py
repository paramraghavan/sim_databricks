"""Jobs: tasks in order, retries, schedules, file triggers, and Repair run."""
import re
import threading
import time
from datetime import datetime, timedelta

from . import engine as E
from . import store
from .kernel import Kernel
from .pipelines import Pipeline

LOCK = threading.RLock()
_running = {}           # job id -> run


def ordered(tasks):
    """Tasks in an order where each comes after the ones it depends on."""
    names = {t["key"] for t in tasks}
    if len(names) != len(tasks):
        raise E.LabError("Two tasks have the same name.")
    out, done = [], set()
    while len(out) < len(tasks):
        ready = [t for t in tasks if t["key"] not in done and set(t.get("depends_on") or []) & names <= done]
        if not ready:
            raise E.LabError("The tasks depend on each other in a circle.")
        out += ready
        done |= {t["key"] for t in ready}
    return out


def fill(value, run):
    """{{job.start_time.iso_date}} and friends in a parameter."""
    start = datetime.strptime(run["started"], "%Y-%m-%d %H:%M:%S")

    def sub(m):
        x = m[1].strip()
        d = re.match(r"\(\s*job\.start_time\s*([-+])\s*(\d+)\.days?\s*\)\.iso_date$", x)
        if d:
            return (start + (1 if d[1] == "+" else -1) * timedelta(days=int(d[2]))).strftime("%Y-%m-%d")
        return {"job.start_time.iso_date": start.strftime("%Y-%m-%d"), "job.start_time.iso_datetime": start.isoformat(),
                "job.run_id": run["id"], "job.id": run["job_id"], "job.name": run["name"]}.get(x, m[0])
    return re.sub(r"\{\{(.*?)\}\}", sub, value)


def run_task(task, run, params, values):
    """Runs one task. Returns (outputs, error)."""
    kind, target = task["type"], task["target"]
    if kind == "pipeline":
        spec = store.pipelines.data.get(target)
        if not spec:
            raise E.LabError("The pipeline of this task was deleted.")
        info = run_pipeline(spec)
        return [{"type": "pipeline", "tables": info["tables"]}], info.get("error")
    if kind == "sql":
        q = store.queries.data.get(target)
        if not q:
            raise E.LabError("The query of this task was deleted.")
        name, cells, lang = q["name"], [{"source": q["sql"]}], "sql"
    else:
        nb = store.notebooks.data.get(target)
        if not nb:
            raise E.LabError("The notebook of this task was deleted.")
        name, cells, lang = nb["name"], nb["cells"], nb["language"]
    k = Kernel(name, params=params, task=task["key"], task_values=values, kind="Job")
    k.c.source = ("Job", run["name"])
    run["_kernel"] = k
    outputs = []
    for cell in cells:
        if run.get("_cancel"):
            return outputs, "Cancelled"
        outs, ok = k.run_cell(cell["source"], lang)
        outputs.append({"type": "cell", "source": cell["source"], "outputs": outs})
        if k.exit_value is not None:
            break
        if not ok:
            return outputs, outs[-1]["text"]
    return outputs, None


def run_pipeline(spec, full=False):
    """Run a pipeline and keep what happened as its last update."""
    with LOCK:
        if spec.get("running"):
            raise E.LabError(f"The pipeline {spec['name']} is already running.")
        spec["running"] = True
    info = {"id": store.new_id(), "started": store.now(), "state": "RUNNING", "tables": [], "full": full}
    spec.setdefault("updates", []).insert(0, info)
    del spec["updates"][20:]
    t0 = time.time()
    p = None

    def changed():
        if p:
            info["tables"] = [dict(d.info) for d in p.sets.values()]
    try:
        p = Pipeline(spec, full, changed)
        p.run()
        info["state"] = "COMPLETED"
    except Exception as e:
        info["state"], info["error"] = "FAILED", E.clean_error(e)
        if p and p.stack:
            info["error"] = f"{p.stack[0]}: {info['error']}"
    finally:
        changed()
        info["seconds"] = round(time.time() - t0, 1)
        spec["running"] = False
        store.pipelines.save()
    return info


def start(job, trigger="Manual", params=None, repair=None):
    """Start a run in the background. One run of a job at a time."""
    with LOCK:
        if job["id"] in _running:
            raise E.LabError(f"The job {job['name']} is already running. Maximum concurrent runs is 1.")
        tasks = ordered(job["tasks"])
        if not tasks:
            raise E.LabError("The job has no tasks.")
        if repair:
            run = repair
            run.update(state="RUNNING", ended=None, repairs=run.get("repairs", 0) + 1)
            run.pop("email", None)
            bad = {t["key"] for t in run["tasks"] if t["state"] != "SUCCEEDED"}
            for t in tasks:
                if t["key"] in bad or set(t.get("depends_on") or []) & bad:
                    bad.add(t["key"])
            old = {t["key"]: t for t in run["tasks"]}
            run["tasks"] = [old[t["key"]] if t["key"] in old and t["key"] not in bad else {"key": t["key"], "type": t["type"], "state": "PENDING"} for t in tasks]
        else:
            run = {"id": store.new_id(), "job_id": job["id"], "name": job["name"], "trigger": trigger, "state": "RUNNING", "started": store.now(), "ended": None,
                   "tasks": [{"key": t["key"], "type": t["type"], "state": "PENDING"} for t in tasks]}
            run["params"] = {k: fill(str(v), run) for k, v in {**(job.get("params") or {}), **(params or {})}.items()}
            store.jobs.data["runs"].insert(0, run)
            del store.jobs.data["runs"][100:]
        _running[job["id"]] = run
    threading.Thread(target=_work, args=(job, tasks, run), daemon=True).start()
    return run


def _work(job, tasks, run):
    values = run.setdefault("values", {})
    t0 = time.time()
    states = {t["key"]: t for t in run["tasks"]}
    try:
        for t in tasks:
            s = states[t["key"]]
            if s["state"] == "SUCCEEDED":
                continue
            if run.get("_cancel"):
                s["state"] = "CANCELLED"
                continue
            if any(states[d]["state"] != "SUCCEEDED" for d in t.get("depends_on") or [] if d in states):
                s["state"] = "UPSTREAM_FAILED"
                continue
            tries = int(t.get("retries") or 0) + 1
            for n in range(1, tries + 1):
                s.update(state="RUNNING", attempt=n, started=store.now(), error=None)
                t1 = time.time()
                try:
                    s["outputs"], s["error"] = run_task(t, run, run["params"], values)
                except Exception as e:
                    s["error"] = E.clean_error(e)
                s["seconds"] = round(time.time() - t1, 1)
                s["state"] = "CANCELLED" if run.get("_cancel") else "FAILED" if s["error"] else "SUCCEEDED"
                if s["state"] != "FAILED":
                    break
    finally:
        run["state"] = "CANCELLED" if run.pop("_cancel", None) else \
            "SUCCEEDED" if all(s["state"] == "SUCCEEDED" for s in run["tasks"]) else "FAILED"
        run.pop("_kernel", None)
        run["ended"] = store.now()
        run["seconds"] = round(time.time() - t0, 1)
        if run["state"] == "FAILED" and job.get("notify"):
            first = next((s for s in run["tasks"] if s.get("error")), {})
            run["email"] = {"to": job["notify"], "subject": f"[Failed] Job {job['name']}",
                            "body": f"Task {first.get('key')} failed.\n\n{first.get('error', '')}"}
        with LOCK:
            _running.pop(job["id"], None)
        store.jobs.save()


def cancel(job_id):
    run = _running.get(job_id)
    if run:
        run["_cancel"] = True
        if run.get("_kernel"):
            run["_kernel"].stop()


# ---------------------------------------------------------------- schedules

def next_run(job, after=None):
    """When a schedule is due next, or None."""
    t = job.get("trigger") or {}
    after = after or datetime.now()
    if t.get("paused") or t.get("type") not in ("daily", "hourly", "minutes"):
        return None
    if t["type"] == "minutes":
        n = max(1, int(t.get("every") or 5))
        day = after.replace(hour=0, minute=0, second=0, microsecond=0)
        k = int((after - day).total_seconds() // (n * 60)) + 1
        return day + timedelta(minutes=n * k)
    if t["type"] == "hourly":
        d = after.replace(minute=int(t.get("minute") or 0), second=0, microsecond=0)
        return d if d > after else d + timedelta(hours=1)
    h, m = (t.get("at") or "06:00").split(":")
    d = after.replace(hour=int(h), minute=int(m), second=0, microsecond=0)
    return d if d > after else d + timedelta(days=1)


def _files(path):
    import glob
    import os
    try:
        base = E.real_path(path)
    except E.LabError:
        return None
    return {f for f in glob.glob(base.rstrip("/") + "/**", recursive=True) if os.path.isfile(f)}


def scheduler():
    """Every 5 seconds: start jobs that are due, or whose folder has a new file."""
    due, seen = {}, {}
    while True:
        time.sleep(5)
        if not E.is_ready():
            continue
        for job in list(store.jobs.data["jobs"].values()):
            try:
                t = job.get("trigger") or {}
                key = str(t)
                if t.get("type") == "file" and not t.get("paused"):
                    now = _files(t.get("path", ""))
                    if now is None:
                        continue
                    before = seen.get(job["id"])
                    if before and before[0] == key and now - before[1]:
                        start(job, "File arrival")
                    seen[job["id"]] = (key, now)
                    continue
                at = due.get(job["id"])
                if at is None or at[0] != key:
                    due[job["id"]] = (key, next_run(job))
                elif at[1] and datetime.now() >= at[1]:
                    due[job["id"]] = (key, next_run(job))
                    start(job, "Schedule")
            except E.LabError:
                pass          # still running: this start is skipped, as on Databricks
