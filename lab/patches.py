"""Small changes to PySpark, so that Databricks code runs unchanged.

Names (shop.silver.orders), volume paths, and Auto Loader (format "cloudFiles") work in
spark.sql, spark.table, readers, writers, and DeltaTable.
"""
import csv
import functools
import glob
import json
import os
import threading
from contextlib import contextmanager

_state = threading.local()
_installed = False
DEFAULTS = {}          # a pipeline keeps the Auto Loader schema itself


@contextmanager
def off():
    """Inside this block, PySpark behaves as usual."""
    before = getattr(_state, "off", False)
    _state.off = True
    try:
        yield
    finally:
        _state.off = before


def active():
    return not getattr(_state, "off", False)


def _wrap(cls, name, make):
    original = getattr(cls, name)
    if getattr(original, "_lab", False):
        return
    new = functools.wraps(original)(make(original))
    new._lab = True
    setattr(cls, name, new)


def install():
    global _installed
    if _installed:
        return
    _installed = True
    from pyspark.sql import DataFrameReader, DataFrameWriter, SparkSession
    from pyspark.sql.streaming import DataStreamReader, DataStreamWriter
    from delta.tables import DeltaTable
    from . import engine as E
    from . import names as N

    def sql(original):
        def run(self, sqlQuery, args=None, **kw):
            if not active():
                return original(self, sqlQuery, args=args, **kw)
            c = E.ctx()
            if kw:                                   # {name} placeholders with DataFrames or values
                text, _ = E.rewrite(sqlQuery, c)
                return original(self, text, args=args, **kw)
            if isinstance(args, dict):
                args = {k: E.spark_name(v, c) if isinstance(v, str) and v.count(".") == 2 and v.split(".")[0] in E.meta.data["catalogs"] else v
                        for k, v in args.items()}
                text, _ = E.rewrite(sqlQuery, c)
                return original(self, text, args=args)
            if args is not None:
                return original(self, E.rewrite(sqlQuery, c)[0], args=args)
            return E.run_statement(sqlQuery, c)
        return run
    _wrap(SparkSession, "sql", sql)

    def table(original):
        def run(self, tableName):
            if not active():
                return original(self, tableName)
            c = E.ctx()
            if c.pipeline:
                hit = c.pipeline.read(tableName, streaming=isinstance(self, DataStreamReader))
                if hit is not None:
                    return hit
            name = E.spark_name(tableName, c)
            if name.startswith("`"):
                full = E.full_name(tableName, c)
                E.need(c.user, "SELECT", full)
                E.note_lineage({full}, None, c)
                name = E._masked_view(c, full) or name
            with off():
                return original(self, name)
        return run
    _wrap(SparkSession, "table", table)
    _wrap(DataFrameReader, "table", table)
    _wrap(DataStreamReader, "table", table)

    def write_table(original):
        def run(self, name, *a, **kw):
            if not active():
                return original(self, name, *a, **kw)
            c = E.ctx()
            target = E.spark_name(name, c)
            if target.startswith("`"):
                full = E.full_name(name, c)
                if full.split(".")[0] in ("samples", "system"):
                    raise E.LabError(f"[PERMISSION_DENIED] The catalog {full.split('.')[0]} is read-only.")
                if not E.has_schema(*full.split(".")[:2]):
                    raise E.LabError(f"[SCHEMA_NOT_FOUND] The schema '{full.rsplit('.', 1)[0]}' cannot be found.")
                if c.user != E.OWNER:
                    if E.exists(full):
                        E.need(c.user, "MODIFY", full)
                    else:
                        E.need(c.user, "CREATE TABLE", full.rsplit(".", 1)[0])
                E.note_lineage(sources_of(self._df), full, c)
            with off():
                return original(self, target, *a, **kw)
        return run
    _wrap(DataFrameWriter, "saveAsTable", write_table)
    _wrap(DataFrameWriter, "insertInto", write_table)
    _wrap(DataStreamWriter, "toTable", write_table)

    def for_name(original):
        def run(cls, sparkSession, tableOrViewName):
            c = E.ctx()
            if active():
                full = E.full_name(tableOrViewName, c)
                if c.user != E.OWNER:
                    E.need(c.user, "MODIFY", full)
                tableOrViewName = E.spark_name(tableOrViewName, c)
            return original(sparkSession, tableOrViewName)
        return run
    plain = DeltaTable.forName
    if not getattr(plain, "_lab", False):
        fn = for_name(plain)
        fn._lab = True
        DeltaTable.forName = classmethod(fn)

    # ---- volume paths
    def fix(p):
        if isinstance(p, (list, tuple)):
            return [fix(x) for x in p]
        return E.real_path(p) if isinstance(p, str) and active() else p

    def path_arg(original):
        def run(self, path=None, *a, **kw):
            return original(self, fix(path), *a, **kw) if path is not None else original(self, *a, **kw)
        return run
    for cls in (DataFrameReader, DataStreamReader):
        for m in ("load", "csv", "json", "parquet", "text", "orc"):
            if hasattr(cls, m):
                if cls is DataFrameReader and m in ("parquet", "orc"):
                    _wrap(cls, m, lambda o: lambda self, *p, **kw: o(self, *[fix(x) for x in p], **kw))
                else:
                    _wrap(cls, m, path_arg)
    for m in ("save", "csv", "json", "parquet", "text", "orc"):
        _wrap(DataFrameWriter, m, path_arg)
    _wrap(DataStreamWriter, "start", path_arg)

    def option(original):
        def run(self, key, value):
            if key.lower() in ("checkpointlocation", "path") and isinstance(value, str):
                value = fix(value)
            cloud = getattr(self, "_cloud", None)
            if cloud is not None and key.lower().startswith("cloudfiles."):
                cloud[key[len("cloudFiles."):].lower()] = str(value).lower() if isinstance(value, bool) else str(value)
                return self
            return original(self, key, value)
        return run
    _wrap(DataStreamReader, "option", option)
    _wrap(DataStreamWriter, "option", option)

    def options(original):
        def run(self, **kw):
            for k, v in kw.items():
                self.option(k, v)
            return self
        return run
    _wrap(DataStreamReader, "options", options)
    _wrap(DataStreamWriter, "options", options)

    # ---- Auto Loader
    def fmt(original):
        def run(self, source):
            if source.lower() == "cloudfiles":
                self._cloud = {}
                return self
            return original(self, source)
        return run
    _wrap(DataStreamReader, "format", fmt)

    def schema(original):
        def run(self, s):
            self._given = True
            return original(self, s)
        return run
    _wrap(DataStreamReader, "schema", schema)

    def cloud_load(original):
        def run(self, path=None, **kw):
            cloud = getattr(self, "_cloud", None)
            if cloud is None:
                return original(self, path, **kw)
            self._cloud = None
            return auto_loader(self, original, path, cloud)
        return run
    current = DataStreamReader.load
    current._lab = False
    _wrap(DataStreamReader, "load", cloud_load)

    def foreach_batch(original):
        def run(self, func):
            c = E.ctx()

            def inner(df, batch_id):
                with c:
                    return func(df, batch_id)
            return original(self, inner)
        return run
    _wrap(DataStreamWriter, "foreachBatch", foreach_batch)


def sources_of(df):
    """The tables that a DataFrame reads."""
    import re
    from . import engine as E
    try:
        plan = df._jdf.queryExecution().analyzed().toString()
    except Exception:
        return set()
    return {f"{c}.{s}.{t}" for c, s, t in re.findall(r"SubqueryAlias spark_catalog\.([a-z0-9]+(?:_[a-z0-9]+)*)__(\w+)\.(\w+)", plan)
            if c in E.meta.data["catalogs"]}


def auto_loader(reader, load, path, cloud):
    """Auto Loader with open-source parts: a file stream, plus a remembered schema.

    As on Databricks, the stream stops once when a new column appears, and works on the next run.
    """
    from pyspark.sql import functions as F
    from . import engine as E
    kind = cloud.get("format")
    if not kind:
        raise E.LabError("[CF_MISSING_FORMAT] Set the file type with .option(\"cloudFiles.format\", \"csv\")")
    session = reader._spark
    folder = E.real_path(path)
    if getattr(reader, "_given", False):
        return load(reader.format(kind), folder)
    where = cloud.get("schemalocation")
    if not where and E.ctx().pipeline:
        where = DEFAULTS["schema_dir"]()
    if not where:
        raise E.LabError("[CF_MISSING_SCHEMA_LOCATION] Set .option(\"cloudFiles.schemaLocation\", ...) or give a schema with .schema(...)")
    files = sorted(f for f in glob.glob(folder.rstrip("/") + "/**", recursive=True)
                   if os.path.isfile(f) and not os.path.basename(f).startswith((".", "_")))
    memory = os.path.join(E.real_path(where), "_schemas", "schema.json")
    known = json.load(open(memory)) if os.path.exists(memory) else None
    if not files and not known:
        raise E.LabError(f"[CF_EMPTY_DIR_FOR_SCHEMA_INFERENCE] Cannot infer schema when the input path {E.back(path)} is empty. Put a file there first.")
    infer = cloud.get("infercolumntypes", "false") == "true"
    found = dict(known or {})
    fresh = []
    if kind == "csv":
        for f in files:
            with open(f, newline="", encoding="utf8") as fh:
                head = [h.strip().lstrip("\ufeff") for h in next(csv.reader(fh), [])]
            for col in head:
                if col not in found:
                    found[col] = "string"
                    fresh.append(col)
            if head != list(found)[:len(head)]:
                raise E.LabError(f"[CSV_COLUMN_ORDER] {os.path.basename(f)} has its columns in another order than {', '.join(found)}. "
                                 "Databricks matches CSV columns by name. This lab reads them by position, so use the same order, with new columns at the end.")
        if infer and files:
            with off():
                types = dict(session.read.option("header", "true").option("inferSchema", "true").csv(files).dtypes)
            if not known:
                found = {k: types.get(k, "string") for k in found}
    elif files:
        with off():
            types = dict(session.read.option("primitivesAsString", str(not infer).lower()).format(kind).load(files).dtypes)
        for col, t in types.items():
            if col not in found:
                found[col] = t
                fresh.append(col)
    if fresh:
        os.makedirs(os.path.dirname(memory), exist_ok=True)
        with open(memory, "w") as fh:
            json.dump(found, fh)
        if known and cloud.get("schemaevolutionmode", "addNewColumns").lower() != "rescue":
            raise E.LabError(f"[UNKNOWN_FIELD_EXCEPTION.NEW_FIELDS_IN_FILE] Encountered unknown fields during parsing: {', '.join(fresh)}, "
                             "which can be fixed by an automatic retry. Auto Loader stops once so that you notice. Run it again to load the new column.")
    ddl = ", ".join(f"`{k}` {v}" for k, v in found.items())
    return load(reader.format(kind).schema(ddl), folder).withColumn("_rescued_data", F.lit(None).cast("string"))
