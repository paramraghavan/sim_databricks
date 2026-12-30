"""Declarative pipelines: streaming tables, AUTO CDC, materialized views, and expectations.

You declare tables in SQL or Python. A run works out the order, reads only new rows into
streaming tables, applies changes in sequence order, and rebuilds materialized views.
"""
import contextlib
import io
import re
import shutil
import sys
import time
import types

from . import engine as E
from . import names as N
from . import store


class Dataset:
    def __init__(self, name, kind):
        self.name, self.kind = name, kind            # kind: streaming | view | mv
        self.flows = []                              # functions that return a DataFrame
        self.cdc = None
        self.text = ""
        self.expect = []                             # (name, condition, action)
        self.info = {"name": name, "kind": {"streaming": "Streaming table", "mv": "Materialized view", "view": "View"}[kind],
                     "state": "WAITING", "reads": [], "written": None, "rows": None, "expectations": []}


class Pipeline:
    """One update (run) of a pipeline."""

    def __init__(self, spec, full_refresh=False, on_change=lambda: None):
        self.spec, self.full, self.on_change = spec, full_refresh, on_change
        self.c = E.Context(source=("Pipeline", spec["name"]))
        if not E.has_schema(spec["catalog"], spec["schema"]):
            raise E.LabError(f"[SCHEMA_NOT_FOUND] The schema '{spec['catalog']}.{spec['schema']}' cannot be found. Create it first.")
        self.c.use(spec["catalog"], spec["schema"])
        self.sets, self.stack, self.done, self.order = {}, [], set(), []
        self.dir = store.DATA_DIR / "pipelines" / spec["id"]

    # ---- names
    def full_of(self, name):
        return E.full_name(name, self.c)

    def spark_of(self, name):
        return N.to_spark(self.full_of(name))

    def add(self, name, kind):
        key = self.full_of(name)
        if key in self.sets:
            raise E.LabError(f"[DUPLICATE_DATASET] {name} is declared twice.")
        self.sets[key] = Dataset(name, kind)
        return self.sets[key]

    # ---- run
    def run(self):
        for f in self.spec["files"]:
            if f["language"] == "sql":
                parse_sql(self, f["code"])
            else:
                load_python(self, f["code"])
        if not self.sets:
            raise E.LabError("[NO_TABLES_IN_PIPELINE] The pipeline declares no tables. Paste some code with CREATE OR REFRESH STREAMING TABLE first.")
        for d in self.sets.values():          # a first guess for the picture. The run finds the real order
            words = set(re.findall(r"\w+", d.text)) | {w for f in d.flows if hasattr(f, "__code__") for w in map(str, f.__code__.co_consts)}
            words |= {d.cdc["source"]} if d.cdc else set()
            d.info["reads"] = [o.name for o in self.sets.values() if o is not d and o.name in words]
        self.on_change()
        with self.c:
            self.c.pipeline = self
            if self.full:
                for key, d in self.sets.items():
                    E.raw_sql(self.c.spark, f"DROP TABLE IF EXISTS {N.to_spark(key)}")
                    E.raw_sql(self.c.spark, f"DROP TABLE IF EXISTS {self.backing(key)}")
                shutil.rmtree(self.dir, ignore_errors=True)
            for key in list(self.sets):
                self.make(key)

    def make(self, key):
        """Bring one dataset up to date, after the datasets that it reads."""
        if key in self.done:
            return
        if key in self.stack:
            raise E.LabError(f"[CYCLE_IN_PIPELINE] These tables read each other: {' -> '.join(self.stack + [key])}")
        d = self.sets[key]
        self.stack.append(key)
        t0 = time.time()
        d.info["state"] = "RUNNING"
        self.on_change()
        try:
            if d.kind == "view":
                pass                                    # evaluated by its readers
            elif d.kind == "mv":
                self.build_mv(key, d)
            elif d.cdc:
                self.apply_cdc(key, d)
            else:
                self.append(key, d)
            if d.kind != "view":
                d.info["rows"] = E.raw_sql(self.c.spark, f"SELECT count(*) FROM {N.to_spark(key)}").first()[0]
                store.meta.data["kinds"][key] = "MATERIALIZED_VIEW" if d.kind == "mv" else "STREAMING_TABLE"
                E.note_lineage({self.full_of(r) for r in d.info["reads"] if not r.startswith("/") and getattr(self.sets.get(self.full_of(r)), "kind", "") != "view"}, key, self.c)
                store.meta.save()
            d.info["state"] = "COMPLETED"
        except Exception:
            d.info["state"] = "FAILED"
            raise
        finally:
            d.info["seconds"] = round(time.time() - t0, 1)
            self.stack.pop()
            self.on_change()
        self.done.add(key)
        self.order.append(key)

    # ---- reading: called for every table name inside a declaration
    def read(self, name, streaming):
        key = self.full_of(name)
        reader = self.sets[self.stack[-1]] if self.stack else None
        if reader is not None and name not in reader.info["reads"] and key != self.stack[-1]:
            reader.info["reads"].append(name)
        d = self.sets.get(key)
        if d is None:
            return None
        if d.kind == "view":
            if key in self.stack:
                raise E.LabError(f"[CYCLE_IN_PIPELINE] The view {name} reads itself.")
            self.stack.append(key)
            try:
                df = self.checked(d, d.flows[0]())
            finally:
                self.stack.pop()
            d.info["state"] = "COMPLETED"
            self.done.add(key)
            return df
        self.make(key)
        with _off():
            return self.c.spark.readStream.table(N.to_spark(key)) if streaming else self.c.spark.table(N.to_spark(key))

    def checked(self, d, df):
        """Count the rows that break each expectation, then drop them or stop."""
        if not d.expect:
            return df
        from pyspark.sql import functions as F
        d.info["expectations"] = [{"name": n, "condition": c, "action": a, "failed": 0} for n, c, a in d.expect]
        ok = [F.coalesce(F.expr(c), F.lit(False)) for _, c, _ in d.expect]
        for (n, c, a), good in zip(d.expect, ok):
            if a == "fail":
                message = F.concat(F.lit(f"[EXPECTATION_FAILED] Flow stopped: a row violated {n} ({c}): "), F.to_json(F.struct("*")))
                df = df.where(F.when(good, F.lit(True)).otherwise(F.raise_error(message).cast("boolean")))
        name = "x_" + d.name.replace(".", "_")
        df = df.observe(name, *[F.coalesce(F.sum((~g).cast("long")), F.lit(0)).alias(f"f{i}") for i, g in enumerate(ok)])
        for (_, _, a), good in zip(d.expect, ok):
            if a == "drop":
                df = df.where(good)
        return df

    def note_metrics(self, metrics):
        for d in self.sets.values():
            row = metrics.get("x_" + d.name.replace(".", "_"))
            if row:
                for i, x in enumerate(d.info["expectations"]):
                    x["failed"] += row[f"f{i}"] or 0

    # ---- writing
    def stream_to(self, df, key, flow, table, **options):
        """Append the new rows of a stream to a table, once."""
        if not df.isStreaming:
            raise E.LabError(f"[STREAMING_TABLE_NEEDS_STREAM] {key} is a streaming table, so its query must read a stream. "
                             "Write FROM STREAM read_files(...) or FROM STREAM(table), or make it a materialized view.")
        written = [0]
        with _off():
            w = df.writeStream.option("checkpointLocation", str(self.dir / "checkpoints" / key / flow)).option("mergeSchema", "true").trigger(availableNow=True)
            q = w.toTable(table)
            try:
                q.awaitTermination()
            except Exception as e:
                m = re.search(r"\[EXPECTATION_FAILED\][^\n]*", str(e))
                raise E.LabError(m[0]) if m else e
        for p in q.recentProgress:
            written[0] += p.numInputRows
            self.note_metrics({k: v.asDict() for k, v in (p.observedMetrics or {}).items()})
        return written[0]

    def append(self, key, d):
        if not d.flows:
            raise E.LabError(f"[NO_FLOW_FOR_TABLE] Nothing fills {d.name}. Add AS SELECT ..., or a flow.")
        before = self.count(N.to_spark(key))
        for i, flow in enumerate(d.flows):
            df = self.checked(d, flow())
            self.stream_to(df, key, f"flow{i}", N.to_spark(key))
        d.info["written"] = self.count(N.to_spark(key)) - before

    def count(self, table):
        with _off():
            ok = self.c.spark.catalog.tableExists(table.replace("`", ""))
            return self.c.spark.sql(f"SELECT count(*) FROM {table}").first()[0] if ok else 0

    def build_mv(self, key, d):
        df = self.checked(d, d.flows[0]())
        if df.isStreaming:
            raise E.LabError(f"[MATERIALIZED_VIEW_NEEDS_BATCH] {d.name} is a materialized view, so it can't read STREAM(...). Read the table without STREAM.")
        from pyspark.sql import Observation
        seen = None
        if d.expect:      # count once more: observe() on a batch needs its own listener
            from pyspark.sql import functions as F
            raw = d.flows[0]()
            seen = Observation("check")
            raw.observe(seen, *[F.coalesce(F.sum((~F.coalesce(F.expr(c), F.lit(False))).cast("long")), F.lit(0)).alias(f"f{i}") for i, (_, c, _) in enumerate(d.expect)]).count()
        with _off():
            try:
                df.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(N.to_spark(key))
            except Exception as e:
                m = re.search(r"\[EXPECTATION_FAILED\][^\n]*", str(e))
                raise E.LabError(m[0]) if m else e
        if seen is not None:
            for i, x in enumerate(d.info["expectations"]):
                x["failed"] = seen.get[f"f{i}"]
        d.info["written"] = self.count(N.to_spark(key))

    def backing(self, key):
        cat, sch, t = key.split(".")
        return f"`{cat}__{sch}`.`__lab_events_{t}`"

    def apply_cdc(self, key, d):
        """Keep every event in a hidden table, then work out the target from all of them.

        That is slower than the real thing, but late and repeated events always come out right.
        """
        from pyspark.sql import Window
        from pyspark.sql import functions as F
        o = d.cdc
        src = self.read(o["source"], True)
        with _off():
            if src is None:
                src = self.c.spark.readStream.table(self.spark_of(o["source"]))
        if d.expect:
            src = self.checked(d, src)
        seq = o["seq"]
        delete = F.coalesce(F.expr(o["deletes"]), F.lit(False)) if o["deletes"] else F.lit(False)
        drop = {x.lower() for x in o["except"]}
        cols = [x for x in src.columns if x.lower() not in drop and not x.startswith("__lab_")]
        ev = src.withColumn("__lab_seq", F.expr(seq) if isinstance(seq, str) else seq).withColumn("__lab_delete", delete)
        back = self.backing(key)
        before = self.count(back)
        self.stream_to(ev, key, "cdc", back)
        new = self.count(back) - before
        d.info["written"] = new
        with _off():
            sp = self.c.spark
            if not new and sp.catalog.tableExists(N.to_spark(key).replace("`", "")):
                return
            all_ = sp.table(back)
            if all_.where("__lab_seq IS NULL").limit(1).count():
                raise E.LabError(f"[NULL_SEQUENCE] A row for {d.name} has no value in the SEQUENCE BY column.")
            newest = Window.partitionBy(*o["keys"]).orderBy(F.col("__lab_seq").desc(), F.col("__lab_delete").desc())
            if o["scd"] == 1:
                out = all_.withColumn("__lab_n", F.row_number().over(newest)).where("__lab_n = 1 AND NOT __lab_delete").select(*cols)
            else:
                skip = {x.lower() for x in o["untracked"]} | {k.lower() for k in o["keys"]}
                track = [x for x in cols if x.lower() not in skip]
                w = Window.partitionBy(*o["keys"]).orderBy("__lab_seq")
                state = F.struct(F.col("__lab_delete"), *[F.col(x) for x in track])
                one = all_.withColumn("__lab_n", F.row_number().over(Window.partitionBy(*o["keys"], "__lab_seq").orderBy(F.col("__lab_delete").desc()))).where("__lab_n = 1")
                steps = one.withColumn("__lab_same", F.lag(state).over(w).eqNullSafe(state)).where("NOT __lab_same")
                out = (steps.withColumn("__START_AT", F.col("__lab_seq")).withColumn("__END_AT", F.lead("__lab_seq").over(w))
                       .where("NOT __lab_delete").select(*cols, "__START_AT", "__END_AT"))
            out.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(N.to_spark(key))


def _off():
    from . import patches
    return patches.off()


# ---------------------------------------------------------------- SQL declarations

def _expectations(text):
    out = []
    for p in N.split_top_level(text):
        m = re.match(r"CONSTRAINT\s+(`[^`]+`|\w+)\s+EXPECT\s*(\(.*\))\s*(?:ON\s+VIOLATION\s+(DROP\s+ROW|FAIL\s+UPDATE))?\s*$", p, re.I | re.S)
        if m:
            act = (m[3] or "").upper()
            out.append((m[1].strip("`"), m[2].strip()[1:-1].strip(), "drop" if act.startswith("DROP") else "fail" if act else "warn"))
    return out


def _query(p, text):
    """A SELECT with STREAM(...) in it, as a function that returns a DataFrame."""
    def run():
        c, toks = p.c, N.tokenize(text)
        sig = [i for i, t in enumerate(toks) if t.kind not in ("space", "comment")]
        i = 0
        while i < len(sig):
            t = toks[sig[i]]
            if t.kind == "word" and t.text.upper() == "STREAM":
                a = sig[i + 1]
                if toks[a].text == "(":
                    end = N.close_paren(toks, a)
                    inner = "".join(x.text for x in toks[a + 1:end]).strip()
                elif toks[a].text.lower() == "read_files":
                    end = N.close_paren(toks, sig[i + 2])
                    inner = "".join(x.text for x in toks[a:end + 1])
                else:
                    end, k = a, i + 1
                    while k + 2 < len(sig) and toks[sig[k + 1]].text == ".":
                        k += 2
                        end = sig[k]
                    inner = "".join(x.text for x in toks[a:end + 1])
                c.temp += 1
                view = f"stream_{c.temp}"
                _stream(p, inner, "_metadata" in text).createOrReplaceTempView(view)
                toks[sig[i]] = N.Tok("tick", f"`{view}`")
                for k in range(sig[i] + 1, end + 1):
                    toks[k] = N.Tok("space", "")
                sig = [k for k, x in enumerate(toks) if x.kind not in ("space", "comment")]
            i += 1
        sql = "".join(t.text for t in toks)
        if "_metadata" in text:
            sql = re.sub(r"(?i)\bSELECT(\s+)\*(?=\s*[,\s])", r"SELECT\1* EXCEPT (_metadata)", sql, count=1)
        # tables of this pipeline that are read in full
        toks = N.tokenize(sql)
        names = {}
        known = lambda full: full in p.sets or (not E._is_temp(c, full.split(".")[2]) and E.exists(full))
        for r in N.find_refs(toks, store.meta.data["catalogs"], c.catalog, c.schema, E.has_schema, known):
            if r.is_read:
                df = p.read(r.full if r.full.rsplit(".", 1)[0] != f"{c.catalog}.{c.schema}" else r.full.split(".")[2], False)
                if df is not None and p.sets[r.full].kind == "view":
                    view = "pview_" + r.full.replace(".", "__")
                    df.createOrReplaceTempView(view)
                    names[r.start] = (view, r)
        for start, (view, r) in names.items():
            toks[start].text, toks[start].kind = view, "word"
            for k in range(start + 1, r.end + 1):
                toks[k].text = ""
        text2, _ = E.rewrite("".join(t.text for t in toks), c, record=False)
        return E.raw_sql(c.spark, text2)
    return run


def _stream(p, inner, metadata):
    m = re.match(r"read_files\s*\((.*)\)\s*$", inner, re.I | re.S)
    if not m:
        df = p.read(inner, True)
        if df is None:
            with p.c:
                return p.c.spark.readStream.table(inner)
        return df
    path, opts = E.parse_read_files(m[1])
    reader = p.sets[p.stack[-1]]
    if path not in reader.info["reads"]:
        reader.info["reads"].append(path)
    fmt, schema = opts.pop("format", None) or E._guess_format(path), opts.pop("schema", None)
    opts.pop("schemaHints", None)
    if schema:
        r = p.c.spark.readStream.format(fmt).schema(schema)
    else:
        r = p.c.spark.readStream.format("cloudFiles").option("cloudFiles.format", fmt) \
            .option("cloudFiles.inferColumnTypes", opts.pop("inferColumnTypes", "true")) \
            .option("cloudFiles.schemaLocation", str(p.dir / "schemas" / p.stack[-1]))
    df = r.options(**opts).load(path)
    return df.select("*", "_metadata") if metadata else df


NAME = E.NAME
_DATASET = re.compile(r"CREATE\s+(?:OR\s+REFRESH\s+|OR\s+REPLACE\s+)?(?:PRIVATE\s+)?(?:LIVE\s+)?(STREAMING\s+(?:LIVE\s+)?TABLE|MATERIALIZED\s+VIEW|TEMPORARY\s+(?:STREAMING\s+)?(?:LIVE\s+)?VIEW)\s+(?:IF\s+NOT\s+EXISTS\s+)?" + NAME + r"\s*(.*)$", re.I | re.S)
_CDC = re.compile(r"(?:CREATE\s+FLOW\s+\S+\s+(?:COMMENT\s+'[^']*'\s+)?AS\s+)?(?:AUTO\s+CDC|APPLY\s+CHANGES)\s+INTO\s+" + NAME + r"\s+FROM\s+(?:STREAM\s*\(\s*" + NAME + r"\s*\)|STREAM\s+" + NAME + r"|" + NAME + r")\s*(.*)$", re.I | re.S)
_APPEND = re.compile(r"CREATE\s+FLOW\s+\S+\s+(?:COMMENT\s+'[^']*'\s+)?AS\s+INSERT\s+INTO\s+" + NAME + r"\s+(?:BY\s+NAME\s+)?(.*)$", re.I | re.S)


def parse_sql(p, code):
    late = []
    for st in N.split_statements(code):
        st = N.strip_comments(st)
        m = _DATASET.match(st)
        if m:
            word = re.sub(r"\s+", " ", m[1].upper())
            d = p.add(m[2], "streaming" if word.startswith("STREAMING") else "mv" if word.startswith("MAT") else "view")
            rest = m[3].strip()
            if rest.startswith("("):
                toks = N.tokenize(rest)
                end = N.close_paren(toks, 0)
                d.expect = _expectations("".join(t.text for t in toks[1:end]))
                rest = "".join(t.text for t in toks[end + 1:]).strip()
            q = re.search(r"(?:^|\s)AS\s+((?:SELECT|WITH|FROM)\b.*)$", rest, re.I | re.S)
            if q:
                d.flows.append(_query(p, q[1]))
                d.text = q[1]
            elif d.kind != "streaming":
                raise E.LabError(f"[PIPELINE_SYNTAX_ERROR] {m[2]} needs AS SELECT ...")
            continue
        m = _CDC.match(st) or _APPEND.match(st)
        if m:
            late.append(m)
            continue
        if re.match(r"(USE|SET)\b", st, re.I):
            raise E.LabError("[PIPELINE_SYNTAX_ERROR] Set the default catalog and schema in the pipeline settings, not in the code.")
        raise E.LabError(f"[PIPELINE_SYNTAX_ERROR] A pipeline can only declare tables, views, and flows. This doesn't: {st[:80]}")
    for m in late:
        d = p.sets.get(p.full_of(m[1]))
        if not d:
            raise E.LabError(f"[TABLE_NOT_DECLARED] Declare the target first: CREATE OR REFRESH STREAMING TABLE {m[1]};")
        if m.re is _APPEND:
            d.flows.append(_query(p, m[2]))
            continue
        rest = m[5]
        get = lambda pat: (re.search(pat, rest, re.I | re.S) or [None, None])[1]
        keys = get(r"KEYS\s*\(([^)]*)\)")
        seq = get(r"SEQUENCE\s+BY\s+(.*?)(?=\s+COLUMNS\b|\s+STORED\b|\s+TRACK\b|\s+APPLY\b|\s+IGNORE\b|$)")
        if not keys or not seq:
            raise E.LabError("[PIPELINE_SYNTAX_ERROR] AUTO CDC needs KEYS (...) and SEQUENCE BY.")
        ex = get(r"COLUMNS\s+\*\s+EXCEPT\s*\(([^)]*)\)") or ""
        un = get(r"TRACK\s+HISTORY\s+ON\s+\*\s+EXCEPT\s*\(([^)]*)\)") or ""
        lst = lambda s: [x.strip().strip("`") for x in s.split(",") if x.strip()]
        d.cdc = {"source": m[2] or m[3] or m[4], "keys": lst(keys), "seq": seq.strip(),
                 "deletes": get(r"APPLY\s+AS\s+DELETE\s+WHEN\s+(.*?)(?=\s+APPLY\b|\s+SEQUENCE\b)"),
                 "except": lst(ex), "untracked": lst(un), "scd": int(get(r"SCD\s+TYPE\s+(\d)") or 1)}


# ---------------------------------------------------------------- Python declarations

def load_python(p, code):
    """Runs the file with a stand-in for `from pyspark import pipelines as dp`."""
    dp = types.ModuleType("pyspark.pipelines")

    def dataset(kind):
        def outer(fn=None, *, name=None, **kw):
            def deco(f):
                d = p.add(name or f.__name__, kind if kind != "auto" else "streaming")
                d.auto = kind == "auto"
                d.expect = list(getattr(f, "_lab_expect", []))
                d.flows.append(f)
                f._lab_dataset = d
                return f
            return deco(fn) if callable(fn) else deco
        return outer

    def expectation(action):
        def outer(name, condition):
            def deco(f):
                item = (name, condition, action)
                if hasattr(f, "_lab_dataset"):
                    f._lab_dataset.expect.append(item)
                f._lab_expect = [item, *getattr(f, "_lab_expect", [])]
                return f
            return deco
        return outer

    def many(action):
        def outer(rules):
            def deco(f):
                for n, cond in rules.items():
                    f = expectation(action)(n, cond)(f)
                return f
            return deco
        return outer
    dp.table, dp.materialized_view = dataset("streaming"), dataset("mv")
    dp.temporary_view = dp.view = dataset("view")
    dp.expect, dp.expect_or_drop, dp.expect_or_fail = expectation("warn"), expectation("drop"), expectation("fail")
    dp.expect_all, dp.expect_all_or_drop, dp.expect_all_or_fail = many("warn"), many("drop"), many("fail")

    def create_streaming_table(name, expect_all=None, expect_all_or_drop=None, expect_all_or_fail=None, **kw):
        d = p.add(name, "streaming")
        for rules, act in ((expect_all, "warn"), (expect_all_or_drop, "drop"), (expect_all_or_fail, "fail")):
            d.expect += [(n, c, act) for n, c in (rules or {}).items()]

    def create_auto_cdc_flow(target, source, keys, sequence_by, apply_as_deletes=None, except_column_list=None,
                             stored_as_scd_type=1, track_history_except_column_list=None, **kw):
        names = lambda xs: [x if isinstance(x, str) else x._jc.toString() for x in xs or []]
        text = lambda x: x if x is None or isinstance(x, str) else x._jc.toString()
        if p.full_of(target) not in p.sets:
            raise E.LabError(f"[TABLE_NOT_DECLARED] Declare the target first: dp.create_streaming_table(\"{target}\")")
        p.sets[p.full_of(target)].cdc = {"source": source, "keys": names(keys), "seq": sequence_by, "deletes": text(apply_as_deletes),
                                         "except": names(except_column_list), "untracked": names(track_history_except_column_list), "scd": int(stored_as_scd_type)}

    def append_flow(target, name=None, **kw):
        def deco(f):
            p.sets[p.full_of(target)].flows.append(f)
            return f
        return deco
    dp.create_streaming_table, dp.create_auto_cdc_flow, dp.apply_changes, dp.append_flow = \
        create_streaming_table, create_auto_cdc_flow, create_auto_cdc_flow, append_flow
    import pyspark
    old = {k: sys.modules.get(k) for k in ("pyspark.pipelines", "dlt")}
    sys.modules["pyspark.pipelines"] = sys.modules["dlt"] = pyspark.pipelines = dp
    try:
        from .patches import DEFAULTS
        DEFAULTS["schema_dir"] = lambda: str(p.dir / "schemas" / (p.stack[-1] if p.stack else "x"))
        with p.c, contextlib.redirect_stdout(io.StringIO()):
            exec(compile(code, "<pipeline>", "exec"), {"__name__": "__pipeline__", "spark": p.c.spark, "dbutils": None})
    finally:
        for k, v in old.items():
            sys.modules.pop(k, None) if v is None else sys.modules.__setitem__(k, v)
