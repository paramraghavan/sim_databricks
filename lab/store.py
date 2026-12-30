"""Paths and small JSON state files. Everything the lab writes lives in DATA_DIR."""
import json
import os
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("LAB_DATA_DIR") or ROOT / "data").resolve()
VOLUMES = DATA_DIR / "volumes"
LOCK = threading.RLock()


class Doc:
    """One JSON file that is kept in memory and saved after each change."""

    def __init__(self, name, default):
        self.path = DATA_DIR / "state" / f"{name}.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = json.loads(self.path.read_text("utf8")) if self.path.exists() else default

    def save(self):
        with LOCK:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=1, default=str), "utf8")
            tmp.replace(self.path)


meta = Doc("catalog", {
    "catalogs": {"workspace": {}, "samples": {}, "system": {}},
    "volumes": {},           # "cat.schema.vol" -> {"kind", "comment"}
    "grants": [],            # {"principal", "privilege", "kind", "name"}
    "copied": {},            # table id -> files that COPY INTO has loaded
    "lineage": [],           # {"source", "target", "entity", "by", "at"}
    "masks": {},             # "cat.schema.table" -> {"column": "cat.schema.function"}
    "row_filters": {},       # "cat.schema.table" -> {"function", "columns"}
    "group_functions": {},   # functions that ask which group you are in
    "kinds": {},             # "cat.schema.table" -> STREAMING_TABLE | MATERIALIZED_VIEW
    "secrets": {},
})
notebooks = Doc("notebooks", {})
queries = Doc("queries", {})
pipelines = Doc("pipelines", {})
jobs = Doc("jobs", {"jobs": {}, "runs": []})
dashboards = Doc("dashboards", {})
history = Doc("query_history", [])
progress = Doc("progress", {})


def new_id():
    return uuid.uuid4().hex[:10]


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")
