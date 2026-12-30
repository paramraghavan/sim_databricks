"""Runs notebook cells: Python, %sql, %md, %run, %pip, and %fs."""
import ast
import ctypes
import io
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
from collections import namedtuple

from . import engine as E
from . import store

FileInfo = namedtuple("FileInfo", "path name size modificationTime")


class Stopped(BaseException):
    """Raised inside a cell when the person presses Stop."""


class NotebookExit(BaseException):
    pass


# ---------------------------------------------------------------- print() per thread

class _Router(io.TextIOBase):
    def __init__(self, real):
        self.real, self.targets = real, {}

    def write(self, s):
        t = self.targets.get(threading.get_ident())
        return t(s) if t else self.real.write(s)

    def flush(self):
        self.real.flush()

    def __getattr__(self, k):
        return getattr(self.real, k)


def _route():
    if not isinstance(sys.stdout, _Router):
        sys.stdout = _Router(sys.stdout)
        sys.stderr = _Router(sys.stderr)


# ---------------------------------------------------------------- dbutils

class Fs:
    def __init__(self, k):
        self.k = k

    def ls(self, path):
        return [FileInfo(f["path"], f["name"], f["size"], int(f["at"] * 1000)) for f in E.list_files(path)]

    def put(self, path, contents, overwrite=False):
        p = E.real_path(path)
        if os.path.exists(p) and not overwrite:
            raise E.LabError(f"[FILE_ALREADY_EXISTS] {path} already exists. Pass True as the last argument to overwrite it.")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf8") as f:
            f.write(contents)
        print(f"Wrote {len(contents.encode())} bytes.")
        return True

    def head(self, path, max_bytes=65536):
        with open(E.real_path(path), encoding="utf8", errors="replace") as f:
            return f.read(max_bytes)

    def mkdirs(self, path):
        os.makedirs(E.real_path(path), exist_ok=True)
        return True

    def _inside(self, path):
        p = os.path.realpath(E.real_path(path))
        if not p.startswith(str(store.VOLUMES) + os.sep) or len(os.path.relpath(p, store.VOLUMES).split(os.sep)) < 4:
            raise E.LabError(f"[INVALID_PATH] {path}: only files and folders inside a volume can be changed here.")
        return p

    def rm(self, path, recurse=False):
        p = self._inside(path)
        if os.path.isdir(p):
            if os.listdir(p) and not recurse:
                raise E.LabError(f"[DIRECTORY_NOT_EMPTY] {path} is not empty. Pass True to remove everything in it.")
            shutil.rmtree(p)
        elif os.path.exists(p):
            os.remove(p)
        else:
            return False
        return True

    def cp(self, a, b, recurse=False):
        a, b = E.real_path(a), E.real_path(b)
        if os.path.isdir(a):
            if not recurse:
                raise E.LabError("[IS_A_DIRECTORY] Pass True to copy a folder.")
            shutil.copytree(a, b, dirs_exist_ok=True)
        else:
            shutil.copy(a, os.path.join(b, os.path.basename(a)) if os.path.isdir(b) else b)
        return True

    def mv(self, a, b, recurse=False):
        self.cp(a, b, recurse)
        return self.rm(a, True)


class Widgets:
    def __init__(self, k):
        self.k = k

    def _add(self, kind, name, default, choices=None, label=None):
        w = self.k.widgets.setdefault(name, {"value": str(default)})
        w.update(kind=kind, choices=[str(c) for c in choices or []], label=label or name)

    def text(self, name, defaultValue="", label=None):
        self._add("text", name, defaultValue, None, label)

    def dropdown(self, name, defaultValue, choices, label=None):
        self._add("dropdown", name, defaultValue, choices, label)

    combobox = dropdown

    def get(self, name):
        if name in self.k.params:
            return self.k.params[name]
        if name not in self.k.widgets:
            raise E.LabError(f"[INPUT_WIDGET_NOT_DEFINED] No input widget named {name} is defined")
        return self.k.widgets[name]["value"]

    def getAll(self):
        return {**{n: w["value"] for n, w in self.k.widgets.items()}, **self.k.params}

    def remove(self, name):
        self.k.widgets.pop(name, None)

    def removeAll(self):
        self.k.widgets.clear()


class Secret(str):
    """Prints as [REDACTED], like a secret in a Databricks notebook."""
    def __repr__(self):
        return "'[REDACTED]'"


class Secrets:
    def __init__(self, k):
        self.k = k

    def get(self, scope, key):
        v = store.meta.data["secrets"].get(f"{scope}/{key}")
        if v is None:
            raise E.LabError(f"[SECRET_NOT_FOUND] Secret does not exist with scope: {scope} and key: {key}. Add a practice value on the Compute page.")
        self.k.hide.add(v)
        return Secret(v)

    def listScopes(self):
        return sorted({s.split("/")[0] for s in store.meta.data["secrets"]})


class TaskValues:
    def __init__(self, k):
        self.k = k

    def set(self, key, value):
        self.k.task_values.setdefault(self.k.task, {})[key] = value

    def get(self, taskKey, key, default=None, debugValue=None):
        if self.k.task is None:
            return debugValue
        found = self.k.task_values.get(taskKey, {})
        if key not in found and default is None:
            raise E.LabError(f"[TASK_VALUE_NOT_FOUND] No value named {key} from the task {taskKey}")
        return found.get(key, default)


class NotebookTools:
    def __init__(self, k):
        self.k = k

    def exit(self, value=""):
        raise NotebookExit(str(value))

    def run(self, path, timeout_seconds=0, arguments=None):
        nb = find_notebook(path)
        k = Kernel(nb["name"], self.k.c.user, params={a: str(b) for a, b in (arguments or {}).items()})
        for cell in nb["cells"]:
            outs, ok = k.run_cell(cell["source"], nb["language"])
            if k.exit_value is not None:
                return k.exit_value
            if not ok:
                raise E.LabError(f"Notebook {nb['name']} failed: {outs[-1]['text']}")
        return ""


class DbUtils:
    def __init__(self, k):
        self.fs, self.widgets, self.secrets, self.notebook = Fs(k), Widgets(k), Secrets(k), NotebookTools(k)
        self.jobs = type("Jobs", (), {})()
        self.jobs.taskValues = TaskValues(k)


def find_notebook(path):
    name = path.strip().strip("\"'").split("/")[-1]
    for nb in store.notebooks.data.values():
        if nb["name"] == name:
            return nb
    raise E.LabError(f"[NOTEBOOK_NOT_FOUND] There is no notebook named {name} in the workspace.")


# ---------------------------------------------------------------- the kernel

class Kernel:
    """One notebook session: its variables, its Spark session, and its widgets."""

    def __init__(self, name, user=E.OWNER, params=None, task=None, task_values=None, kind="Notebook"):
        self.c = E.Context(user, (kind, name))
        self.name, self.params = name, dict(params or {})
        self.widgets, self.hide = {}, set()
        self.task, self.task_values = task, task_values if task_values is not None else {}
        self.exit_value = None
        self.thread = None
        self.emit = None
        self.ns = {"__name__": "__main__", "spark": self.c.spark, "sc": self.c.spark.sparkContext, "dbutils": DbUtils(self),
                   "display": self.display, "displayHTML": lambda h: self.emit({"type": "html", "html": str(h)}), "sql": self.c.spark.sql,
                   "open": lambda file, *a, **kw: open(E.real_path(file) if isinstance(file, str) else file, *a, **kw)}

    def display(self, df=None, *a, **kw):
        import pandas as pd
        if isinstance(df, pd.DataFrame):
            df = self.c.spark.createDataFrame(df)
        if hasattr(df, "isStreaming") and df.isStreaming:
            raise E.LabError("[STREAMING_DISPLAY] This lab can't display a running stream. Write it to a table with .trigger(availableNow=True), and display the table.")
        if hasattr(df, "schema") and hasattr(df, "collect"):
            self.emit({**E.table_output(df)})
        elif isinstance(df, (list, tuple)) and df:
            self.emit({**E.table_output(self.c.spark.createDataFrame(list(df)))})
        elif df is not None:
            print(df)

    def _clean(self, text):
        text = E.back(text)
        for s in self.hide:
            text = text.replace(s, "[REDACTED]") if s else text
        return text

    def run_cell(self, source, language="python", on_output=None):
        """Returns (outputs, ok)."""
        _route()
        outs = []

        def emit(o):
            if o["type"] == "text" and outs and outs[-1]["type"] == "text":
                outs[-1]["text"] = (outs[-1]["text"] + o["text"])[-200_000:]
            else:
                outs.append(o)
            if on_output:
                on_output(outs)

        def write(s):
            emit({"type": "text", "text": self._clean(s)})
            return len(s)
        me = threading.get_ident()
        before = self.emit, sys.stdout.targets.get(me), sys.stderr.targets.get(me), self.thread
        self.emit, self.thread = emit, me
        sys.stdout.targets[me] = sys.stderr.targets[me] = write
        ok = True
        group = f"lab-{id(self)}"
        try:
            with self.c:
                self.c.spark.sparkContext.setJobGroup(group, self.name, True)
                self._run(source, language)
        except NotebookExit as e:
            self.exit_value = str(e)
            emit({"type": "text", "text": f"Notebook exited: {e}\n"})
        except Stopped:
            ok = False
            emit({"type": "error", "text": "Cancelled"})
        except BaseException as e:
            ok = False
            emit({"type": "error", "text": self._clean(E.clean_error(e)), "trace": self._clean(self._trace(e))})
        finally:
            self.emit, out, err, self.thread = before
            for router, t in ((sys.stdout, out), (sys.stderr, err)):
                router.targets.pop(me, None)
                if t:
                    router.targets[me] = t
        return outs, ok

    def _trace(self, e):
        lines = []
        for f in traceback.extract_tb(e.__traceback__):
            if f.filename.startswith("<cell"):
                src = self._source.splitlines()
                lines.append(f"  line {f.lineno}, in {f.name if f.name != '<module>' else 'the cell'}: {src[f.lineno - 1].strip() if f.lineno and f.lineno <= len(src) else ''}")
        return "\n".join(lines)

    def _run(self, source, language):
        self._source = source
        m = re.match(r"\s*%(\w+)[ \t]*(.*?)(?:\n(.*))?$", source, re.S)
        magic = m[1].lower() if m else language
        body = "\n".join(x for x in (m[2], m[3]) if x) if m else source
        if magic == "md" or not body.strip():
            return
        if magic == "sql":
            return self._sql(body)
        if magic == "python":
            return self._python(body if not m else "\n" * (1 if not m[2].strip() else 0) + body)
        if magic == "run":
            nb = find_notebook(body.splitlines()[0])
            for cell in nb["cells"]:
                self._run(cell["source"], nb["language"])
            return
        if magic == "pip":
            if not body.strip().startswith("install"):
                raise E.LabError("Only %pip install is supported here.")
            p = subprocess.run([sys.executable, "-m", "pip", *body.split(), "--disable-pip-version-check"], capture_output=True, text=True, timeout=600)
            print(p.stdout[-3000:])
            if p.returncode:
                raise E.LabError(p.stderr[-1500:])
            return
        if magic == "fs":
            a = body.split()
            fn = getattr(self.ns["dbutils"].fs, a[0], None)
            if a[0].startswith("_") or not callable(fn):
                raise E.LabError(f"Unknown %fs command: {a[0]}")
            r = fn(*a[1:])
            return self.display(r) if isinstance(r, list) else print(r)
        raise E.LabError(f"[UNKNOWN_MAGIC] %{magic} isn't supported in this lab. Use %sql, %python, %md, %run, %pip, or %fs.")

    def _sql(self, body):
        params = {**{n: w["value"] for n, w in self.widgets.items()}, **self.params}
        for r in E.run_sql(body, self.c, params):
            self.ns["_sqldf"] = r.pop("df")
            if r["columns"] and not (r["columns"][0]["name"] == "result" and r["rows"] == [["OK"]]):
                self.emit(r)
            else:
                first = " ".join(re.sub(r"^\s*(--[^\n]*\n\s*)+", "", r["sql"]).split("(")[0].split())[:70]
                print(f"OK: {first} ({r['ms'] / 1000:.1f} s)")

    def _python(self, body):
        tree = ast.parse(body, "<cell>", "exec")
        last = tree.body.pop() if tree.body and isinstance(tree.body[-1], ast.Expr) else None
        exec(compile(tree, "<cell>", "exec"), self.ns)
        if last is not None:
            v = eval(compile(ast.Expression(last.value), "<cell>", "eval"), self.ns)
            if v is not None and not (v is True and "dbutils.fs.put" in ast.unparse(last)):
                import pandas as pd
                if isinstance(v, (pd.DataFrame,)):
                    self.display(v)
                else:
                    print(repr(v))

    def stop(self):
        self.c.spark.sparkContext.cancelJobGroup(f"lab-{id(self)}")
        for q in self.c.spark.streams.active:
            q.stop()
        if self.thread:
            ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(self.thread), ctypes.py_object(Stopped))
