"""The compute behind the UI: one local Spark session with Delta Lake.

run_sql() accepts Databricks SQL. Most statements go to Spark unchanged apart from the
names. The few that exist only on Databricks (catalogs, volumes, COPY INTO, read_files,
GRANT, column masks, DEEP CLONE) are carried out here.
"""
import glob
import os
import re
import shutil
import sys
import threading
import time
from urllib.parse import quote

from . import names as N
from . import store
from .store import DATA_DIR, VOLUMES, meta

OWNER = "you"
PEOPLE = {                       # who you can act as, and the groups they are in
    OWNER: ["admins", "support"],
    "ana (analyst)": ["analysts", "shop_readers"],
    "ben (builder)": ["shop_builders"],
}
ROW_LIMIT = 1000
_spark = None
_start_lock = threading.Lock()
_local = threading.local()


class LabError(Exception):
    """An error with a message meant for the person, in the style of Databricks."""


class Context:
    """What one notebook, query, or task run knows: its session, names, and user."""

    def __init__(self, user=OWNER, source=("Query", "SQL editor"), session=None):
        self.spark = session or spark().newSession()
        self.catalog, self.schema = "workspace", "default"
        self.user, self.source = user, source
        self.pipeline = None
        self.temp = 0
        self.use(self.catalog, self.schema)

    def use(self, catalog, schema):
        self.catalog, self.schema = catalog.lower(), schema.lower()
        raw_sql(self.spark, f"USE `{self.catalog}__{self.schema}`")

    def __enter__(self):
        self._before = getattr(_local, "ctx", None)
        _local.ctx = self
        # each thread has its own active session in Spark, and Delta looks for it
        self.spark._jvm.org.apache.spark.sql.classic.SparkSession.setActiveSession(self.spark._jsparkSession)
        return self

    def __exit__(self, *_):
        _local.ctx = self._before


def ctx():
    c = getattr(_local, "ctx", None)
    if c is None:
        c = _local.ctx = Context()
    return c


# ---------------------------------------------------------------- Spark itself

def spark():
    global _spark
    with _start_lock:
        if _spark is None:
            _spark = _start()
    return _spark


def is_ready():
    return _spark is not None


def _start():
    from pyspark.sql import SparkSession
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    VOLUMES.mkdir(exist_ok=True)
    cores = os.environ.get("LAB_CORES", "4")
    # Python workers must run the same Python as the app, not the first python3 on the PATH
    os.environ["PYSPARK_PYTHON"] = os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"               # the Spark UI has no access code, so only this computer may open it
    s = (SparkSession.builder.master(f"local[{cores}]").appName("sim_bricks")
         .config("spark.jars.packages", "io.delta:delta-spark_2.13:4.0.0")
         .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
         .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
         .config("spark.sql.sources.default", "delta")
         .config("spark.sql.legacy.createHiveTableByDefault", "false")
         .config("spark.sql.warehouse.dir", str(DATA_DIR / "warehouse"))
         .config("spark.hadoop.javax.jdo.option.ConnectionURL",
                 f"jdbc:derby:;databaseName={DATA_DIR / 'metastore'};create=true")
         .config("spark.sql.shuffle.partitions", "4")            # small data, small shuffles
         .config("spark.databricks.delta.snapshotPartitions", "2")
         .config("spark.sql.session.timeZone", os.environ.get("LAB_TIMEZONE", "UTC"))
         .config("spark.driver.memory", os.environ.get("LAB_MEMORY", "2g"))
         .config("spark.driver.host", "127.0.0.1").config("spark.driver.bindAddress", "127.0.0.1")
         .config("spark.ui.port", os.environ.get("LAB_SPARK_UI_PORT", "4050"))
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.driver.extraJavaOptions", f"-Dderby.stream.error.file=\"{DATA_DIR / 'derby.log'}\"")
         .enableHiveSupport().getOrCreate())
    s.sparkContext.setLogLevel("OFF")
    from pyspark.logger import PySparkLogger
    for name in ("SQLQueryContextLogger", "DataFrameQueryContextLogger"):   # they repeat each error as JSON
        PySparkLogger.getLogger(name).disabled = True
    _follow_folder(s)
    from . import patches
    patches.install()
    for db in ("workspace__default", "samples__nyctaxi", "samples__tpch"):
        raw_sql(s, f"CREATE SCHEMA IF NOT EXISTS {db}")
    _make_samples(s)
    return s


def _follow_folder(s):
    """Spark keeps full folder paths. If the project folder was moved or renamed, put the new path in its place."""
    if not (DATA_DIR / "metastore" / "service.properties").exists():
        return
    jdbc, url = s._jvm.java.sql.DriverManager, f"jdbc:derby:;databaseName={DATA_DIR / 'metastore'}"
    db = jdbc.getConnection(url)
    try:
        def rows(sql):
            r, out = db.createStatement().executeQuery(sql), []
            while r.next():
                out.append((r.getLong(1), r.getString(2)))
            return out
        end = "/warehouse/samples__nyctaxi.db"
        old = next((v[:-len(end)] for _, v in rows("SELECT DB_ID, DB_LOCATION_URI FROM APP.DBS") if v.endswith(end)), None)
        if old is None:
            return
        old, new = re.sub("^file:/+", "/", old), str(DATA_DIR)
        if old == new:
            return

        def moved(v):
            return re.sub("^(file:/*(?=/))?" + re.escape(old + "/"), lambda m: (m[1] or "") + new + "/", v)
        db.setAutoCommit(False)
        for table, key, col in (("DBS", "DB_ID", "DB_LOCATION_URI"), ("SDS", "SD_ID", "LOCATION"), ("SERDE_PARAMS", "SERDE_ID", "PARAM_VALUE")):
            only = " AND PARAM_KEY = 'path'" if table == "SERDE_PARAMS" else ""
            for k, v in rows(f"SELECT {key}, {col} FROM APP.{table} WHERE {col} IS NOT NULL{only}"):
                if moved(v) != v:
                    q = db.prepareStatement(f"UPDATE APP.{table} SET {col} = ? WHERE {key} = ?{only}")
                    q.setString(1, moved(v))
                    q.setLong(2, k)
                    q.executeUpdate()
        for f in DATA_DIR.glob("**/sources/*/*"):         # the files that Auto Loader has already read
            if f.is_file() and not f.name.startswith("."):
                text = f.read_text()
                fixed = text.replace(f"file://{quote(old)}/", f"file://{quote(new)}/")
                if fixed != text:
                    f.write_text(fixed)
                    f.with_name(f".{f.name}.crc").unlink(missing_ok=True)
        for table, files in meta.data["copied"].items():  # the files that COPY INTO has already read
            meta.data["copied"][table] = [moved(f) for f in files]
        meta.save()
        db.commit()
        print(f"  The folder has moved. The tables now point to {DATA_DIR}", flush=True)
    finally:
        db.rollback()
        db.close()


def raw_sql(session, text, **kw):
    """SQL that goes to Spark exactly as it is."""
    from . import patches
    with patches.off():
        return session.sql(text, **kw)


def _make_samples(s):
    """Small invented tables with the names and columns of the Databricks samples."""
    have = {r.tableName for db in ("samples__nyctaxi", "samples__tpch") for r in raw_sql(s, f"SHOW TABLES IN {db}").collect()}
    if "trips" not in have:
        raw_sql(s, """CREATE TABLE samples__nyctaxi.trips AS
          SELECT pickup AS tpep_pickup_datetime, pickup + make_interval(0,0,0,0,0,cast(4 + dist*3 AS INT)) AS tpep_dropoff_datetime,
                 dist AS trip_distance, if(id % 211 = 0, 0.0, round(3 + dist * 2.6 + (id % 5) * 0.5, 2)) AS fare_amount,
                 element_at(array(10001,10003,10011,10018,10021,10023,10028,10110,10282,11201), 1 + cast(pow(rand(3), 2) * 10 AS INT)) AS pickup_zip,
                 element_at(array(10001,10003,10011,10018,10021,10023,10028,10110,10282,11201), 1 + cast(rand(4) * 10 AS INT)) AS dropoff_zip
          FROM (SELECT id, if(id % 173 = 0, 0.0, round(0.4 + pow(rand(1), 3) * 14, 2)) AS dist,
                       timestamp'2016-01-01 00:00:00' + make_interval(0,0,0,cast(rand(5)*59 AS INT),pmod(cast(round(17 + randn(2) * 5) AS INT), 24),cast(rand(6)*60 AS INT)) AS pickup
                FROM range(0, 6000, 1, 1))""")
    if "customer" not in have:
        raw_sql(s, """CREATE TABLE samples__tpch.customer AS
          SELECT id + 1 AS c_custkey, format_string('Customer#%09d', id + 1) AS c_name, id % 25 AS c_nationkey,
                 cast(rand(7) * 9999 AS DECIMAL(18,2)) AS c_acctbal,
                 element_at(array('BUILDING','AUTOMOBILE','MACHINERY','HOUSEHOLD','FURNITURE'), 1 + cast(id % 5 AS INT)) AS c_mktsegment
          FROM range(0, 300, 1, 1)""")
    if "orders" not in have:
        raw_sql(s, """CREATE TABLE samples__tpch.orders AS
          SELECT id + 1 AS o_orderkey, 1 + cast(rand(8) * 300 AS BIGINT) AS o_custkey,
                 element_at(array('O','F','P'), 1 + cast(id % 3 AS INT)) AS o_orderstatus,
                 cast(900 + rand(9) * 90000 AS DECIMAL(18,2)) AS o_totalprice,
                 date_add(date'1998-01-01', cast(id % 60 AS INT)) AS o_orderdate,
                 element_at(array('1-URGENT','2-HIGH','3-MEDIUM','5-LOW'), 1 + cast(id % 4 AS INT)) AS o_orderpriority
          FROM range(0, 3000, 1, 1)""")


# ---------------------------------------------------------------- Paths and names

def real_path(path):
    """/Volumes/... as a folder on this computer. Other paths stay as they are."""
    p = re.sub(r"^(dbfs:|file:)(?=/)", "", path)
    if p.startswith(str(DATA_DIR)):
        return p
    if re.match(r"/Volumes(/|$)", p):
        parts = [x for x in p.split("/")[2:] if x]
        if ".." in parts:
            raise LabError(f"[INVALID_PATH] '..' is not allowed in {path}")
        if len(parts) >= 3:
            vol = ".".join(parts[:3]).lower()
            if vol not in meta.data["volumes"]:
                raise LabError(f"[UC_VOLUME_NOT_FOUND] Volume '{vol}' does not exist. Create it with CREATE VOLUME {vol}")
            parts[:3] = vol.split(".")
        return str(VOLUMES.joinpath(*parts)) + ("/" if path.endswith("/") else "")
    if re.match(r"(s3a?|abfss|gs)://", p):
        raise LabError(f"[UNSUPPORTED_CLOUD_PATH] {path}: this lab has no cloud storage. Use a volume, such as /Volumes/workspace/bronze/files")
    return path


def back(text):
    """Turn stored names and folders into the names that people typed."""
    text = str(text)
    for root in (str(VOLUMES), str(VOLUMES).replace(" ", "%20")):
        text = re.sub(r"(file:/{0,2}(?=/))?" + re.escape(root), "/Volumes", text)
    return N.make_back(meta.data["catalogs"])(text)


def schemas(catalog=None):
    out = [r[0].split("__", 1) for r in raw_sql(spark(), "SHOW SCHEMAS").collect() if "__" in r[0]]
    return sorted(s for c, s in out if c == catalog) if catalog else sorted((c, s) for c, s in out)


def has_schema(catalog, schema):
    return spark()._jsparkSession.catalog().databaseExists(f"{catalog}__{schema}".lower())


def exists(full):
    c, s, t = full.lower().split(".", 2)
    if c == "system":
        return True
    return has_schema(c, s) and spark()._jsparkSession.catalog().tableExists(f"`{c}__{s}`.`{t}`")


def _is_temp(c, name):
    return c.spark._jsparkSession.sessionState().catalog().isTempView(
        c.spark._jvm.org.apache.spark.sql.catalyst.TableIdentifier(name))


def full_name(name, c=None):
    """A one-, two-, or three-part name as catalog.schema.table."""
    c = c or ctx()
    parts = [t.name for t in N.tokenize(name.strip()) if t.is_name]
    if not 1 <= len(parts) <= 3:
        raise LabError(f"[PARSE_SYNTAX_ERROR] '{name}' is not a table name")
    return ".".join([c.catalog, c.schema][:3 - len(parts)] + parts).lower()


def spark_name(name, c=None):
    """The name for the Python API. Temporary views and paths stay as they are."""
    c = c or ctx()
    if re.match(r"\s*`?(delta|parquet|csv|json)`?\.`", name) or ("." not in name and _is_temp(c, name.strip("`"))):
        return name
    if "__" in name.split(".")[0]:
        return name
    full = full_name(name, c)
    if full.split(".")[0] not in meta.data["catalogs"]:
        raise LabError(f"[NO_SUCH_CATALOG_EXCEPTION] Catalog '{full.split('.')[0]}' was not found.")
    return _system_view(c, full) if full.startswith("system.") else N.to_spark(full)


# ---------------------------------------------------------------- Permissions

def allowed(user, privilege, full):
    """Does the user, or one of their groups, have the privilege on this name or above it?"""
    if user == OWNER:
        return True
    parts = full.split(".")
    if parts[0] in ("samples", "system"):
        return privilege in ("USE CATALOG", "USE SCHEMA", "SELECT")
    over = {".".join(parts[:n]) for n in range(1, len(parts) + 1)}
    who = {user, *PEOPLE.get(user, []), "account users"}
    return any(g["principal"] in who and g["name"] in over and g["privilege"] in (privilege, "ALL PRIVILEGES")
               for g in meta.data["grants"])


def need(user, privilege, full):
    parts = full.split(".")
    for p, name, kind in (("USE CATALOG", parts[0], "Catalog"), ("USE SCHEMA", ".".join(parts[:2]), "Schema"),
                          (privilege, full, "Table" if len(parts) == 3 else "Schema")):
        if len(name.split(".")) <= len(parts) and not allowed(user, p, name):
            raise LabError(f"[INSUFFICIENT_PERMISSIONS] Insufficient privileges: User '{user}' does not have {p} on {kind} '{name}'.")


def in_group(user, group):
    return group in PEOPLE.get(user, []) or group == "account users"


# ---------------------------------------------------------------- Rewriting a statement

def rewrite(sql, c, record=True):
    """Databricks SQL in, open-source Spark SQL out. Also checks permissions and notes lineage."""
    toks = N.tokenize(sql)
    for t in toks:                                         # files
        if t.kind in ("string", "tick") and re.match(r"(dbfs:)?/Volumes/", t.text[1:]):
            t.text = t.text[0] + real_path(t.text[1:-1]) + t.text[-1]
        elif t.kind == "string" and re.match(r"(s3a?|abfss|gs)://", t.text[1:]):
            real_path(t.text[1:-1])
    toks = _table_functions(toks, c)
    toks = _context_functions(toks, c)
    refs = N.find_refs(toks, meta.data["catalogs"], c.catalog, c.schema,
                       has_schema, lambda full: not _is_temp(c, full.split(".")[2]) and exists(full))
    first = next((t.text.upper() for t in toks if t.is_name), "")
    toks = _schema_names(toks, c, refs)
    _check(first, refs, c)
    if c.user == OWNER and not record:
        pass
    elif record:
        _lineage(first, refs, c)
    done = set()
    for r in refs:
        if r.start in done:
            continue
        done.add(r.start)
        text = N.to_spark(r.full)
        if r.full in meta.data["group_functions"]:
            text = _group_function(c, r.full)
        elif r.full.startswith("system."):
            text = _system_view(c, r.full)
        elif r.is_read and first not in ("DESCRIBE", "DESC", "SHOW", "ALTER", "DROP", "DELETE"):
            masked = _masked_view(c, r.full)
            if masked:
                short = r.full.split(".")[2]
                after = next((t for t in toks[r.end + 1:] if t.kind not in ("space", "comment")), None)
                plain = after is None or not after.is_name or after.text.upper() in _AFTER_TABLE
                text = f"{masked} AS `{short}`" if plain and not (after and after.text.upper() == "AS") else masked
        if toks[r.start].kind == "string":
            text = f"'{text}'"
        toks[r.start].text, toks[r.start].kind = text, "op"
        for i in range(r.start + 1, r.end + 1):
            toks[i].text = ""
    return "".join(t.text for t in toks), refs


_AFTER_TABLE = {"WHERE", "GROUP", "ORDER", "JOIN", "LEFT", "RIGHT", "INNER", "FULL", "CROSS", "ON", "USING", "HAVING", "AS",
                "LIMIT", "UNION", "LATERAL", "PIVOT", "UNPIVOT", "VERSION", "TIMESTAMP", "SELECT", "WHEN", "EXCEPT",
                "INTERSECT", "MINUS", "ANTI", "SEMI", "NATURAL", "WINDOW", "TABLESAMPLE", "CLUSTER", "FOR", "OFFSET"}


def _schema_names(toks, c, refs):
    """CREATE SCHEMA shop.bronze, SHOW TABLES IN bronze, USE SCHEMA silver, ..."""
    sig = [i for i, t in enumerate(toks) if t.kind not in ("space", "comment")]
    words = [toks[i].text.upper() for i in sig]
    at = None
    if words[:1] and words[0] in ("CREATE", "DROP", "ALTER", "DESCRIBE", "DESC", "COMMENT"):
        for k, w in enumerate(words[:4]):
            if w in ("SCHEMA", "DATABASE"):
                at = k + 1
                while at < len(words) and words[at] in ("IF", "NOT", "EXISTS", "EXTENDED"):
                    at += 1
    elif words[:2] in (["SHOW", "TABLES"], ["SHOW", "VIEWS"], ["SHOW", "FUNCTIONS"]) and len(words) > 3 and words[2] in ("IN", "FROM"):
        at = 3
    if at is None or at >= len(sig):
        return toks
    parts, j = [toks[sig[at]].name], at
    while j + 2 < len(sig) and words[j + 1] == ".":
        parts.append(toks[sig[j + 2]].name)
        j += 2
    cat, schema = parts if len(parts) == 2 else (c.catalog, parts[0])
    cat, schema = cat.lower(), schema.lower()
    if cat not in meta.data["catalogs"]:
        raise LabError(f"[NO_SUCH_CATALOG_EXCEPTION] Catalog '{cat}' was not found.")
    if not re.fullmatch(r"\w+", schema):
        raise LabError(f"[INVALID_SCHEMA_NAME] Use letters, digits, and _ in a schema name: {schema}")
    if words[0] in ("CREATE", "DROP", "ALTER"):
        if cat in ("samples", "system"):
            raise LabError(f"[PERMISSION_DENIED] The catalog {cat} is read-only.")
        if not allowed(c.user, "CREATE SCHEMA", cat):
            raise LabError(f"[INSUFFICIENT_PERMISSIONS] Insufficient privileges: User '{c.user}' does not have CREATE SCHEMA on Catalog '{cat}'.")
    toks[sig[at]].text = f"`{cat}__{schema}`"
    for k in range(sig[at] + 1, sig[j] + 1):
        toks[k].text = ""
    return toks


def _check(first, refs, c):
    for r in refs:
        changed = not r.is_read or (first == "DELETE" and r is refs[0])      # DELETE FROM x: x is changed, too
        if r.full.split(".")[0] in ("samples", "system") and changed and first in \
                ("CREATE", "INSERT", "UPDATE", "DELETE", "MERGE", "DROP", "ALTER", "TRUNCATE", "OPTIMIZE", "RESTORE"):
            raise LabError(f"[PERMISSION_DENIED] The catalog {r.full.split('.')[0]} is read-only.")
        if c.user == OWNER:
            continue
        if r.is_read and not (first == "DELETE") or first in ("SELECT", "WITH", "DESCRIBE", "DESC", "SHOW"):
            need(c.user, "SELECT", r.full)
        elif first == "CREATE":
            need(c.user, "CREATE TABLE", ".".join(r.full.split(".")[:2]))
        elif first in ("DROP", "ALTER"):
            raise LabError(f"[INSUFFICIENT_PERMISSIONS] Insufficient privileges: User '{c.user}' is not an owner of Table '{r.full}'.")
        else:
            need(c.user, "MODIFY", r.full)


def _lineage(first, refs, c):
    targets = [r.full for r in refs if not r.is_read and r.before in ("TABLE", "INTO", "VIEW", "EXISTS", "OVERWRITE", "UPDATE")]
    if first not in ("CREATE", "INSERT", "MERGE", "SELECT", "WITH"):
        return
    target = targets[0] if targets and first in ("CREATE", "INSERT", "MERGE") else None
    note_lineage({r.full for r in refs if r.is_read}, target, c)


def note_lineage(sources, target, c):
    rows = meta.data["lineage"]
    for s in sorted(sources):
        if s == target or s.startswith("system."):
            continue
        rows.append({"source": s, "target": target, "kind": c.source[0], "entity": c.source[1], "by": c.user, "at": store.now()})
    del rows[:-2000]
    if sources:
        meta.save()


def _context_functions(toks, c):
    """current_catalog(), current_user(), is_account_group_member('x')."""
    out, i = [], 0
    sig_next = lambda k: next((j for j in range(k + 1, len(toks)) if toks[j].kind not in ("space", "comment")), None)
    while i < len(toks):
        t, j = toks[i], sig_next(i)
        name = t.text.lower() if t.kind == "word" else ""
        if name in ("current_catalog", "current_schema", "current_database", "current_user", "session_user", "is_account_group_member", "is_member") \
                and j is not None and toks[j].text == "(":
            end = N.close_paren(toks, j)
            arg = "".join(x.text for x in toks[j + 1:end]).strip().strip("'\"")
            value = {"current_catalog": f"'{c.catalog}'", "current_schema": f"'{c.schema}'", "current_database": f"'{c.schema}'",
                     "current_user": f"'{c.user}'", "session_user": f"'{c.user}'"}.get(name) or str(in_group(c.user, arg)).lower()
            out.append(N.Tok("op", value))
            i = end + 1
        else:
            out.append(t)
            i += 1
    return out


def _table_functions(toks, c):
    """read_files('/Volumes/...', format => 'csv', ...) becomes a temporary view."""
    out, i = [], 0
    text = "".join(t.text for t in toks)
    while i < len(toks):
        t = toks[i]
        if t.kind == "word" and t.text.lower() == "read_files":
            j = next(k for k in range(i + 1, len(toks)) if toks[k].kind != "space")
            end = N.close_paren(toks, j)
            path, opts = parse_read_files("".join(x.text for x in toks[j + 1:end]))
            df = read_files(c, path, opts)
            if "_metadata" in text:
                df = df.select("*", "_metadata")
            c.temp += 1
            view = f"read_files_{c.temp}"
            df.createOrReplaceTempView(view)
            out.append(N.Tok("tick", f"`{view}`"))
            i = end + 1
        else:
            out.append(t)
            i += 1
    if "_metadata" in text and any("read_files_" in t.text for t in out):
        out = N.tokenize(re.sub(r"(?i)\bSELECT(\s+)\*(?=\s*[,\s])", r"SELECT\1* EXCEPT (_metadata)", "".join(t.text for t in out), count=1))
    return out


def _unquote(s):
    s = s.strip()
    return re.sub(r"\\(.)", r"\1", s[1:-1]) if s[:1] in "'\"" and s else s


def parse_read_files(text):
    parts = N.split_top_level(text)
    opts = {}
    for p in parts[1:]:
        k, v = p.split("=>", 1)
        opts[k.strip()] = _unquote(v)
    return _unquote(parts[0]), opts


def read_files(c, path, opts):
    opts = dict(opts)
    fmt = opts.pop("format", None) or _guess_format(path)
    schema = opts.pop("schema", None)
    opts.pop("schemaHints", None)
    reader = c.spark.read.format(fmt)
    if schema:
        reader = reader.schema(schema)
    elif fmt == "csv":
        reader = reader.option("inferSchema", opts.pop("inferColumnTypes", "true"))
    return reader.options(**opts).load(path)


def _guess_format(path):
    for f in glob.glob(real_path(path).rstrip("/") + "/**", recursive=True):
        ext = os.path.splitext(f)[1].lower()
        if ext in (".csv", ".json", ".parquet"):
            return ext[1:]
    raise LabError(f"[CF_EMPTY_DIR_FOR_SCHEMA_INFERENCE] Cannot find files to infer a schema from: {back(path)}. Upload a file first, or give the format.")

def what_spark_receives(sql):
    """For the lesson How it works: the translated statement, as text to look at."""
    with Context(OWNER, ("Lesson", "How it works")) as c:
        out = rewrite(sql, c, record=False)[0].replace("`", "")
    return out.replace("__", "_\u2060_")               # an invisible mark, so that the page doesn't change the name back


# ---------------------------------------------------------------- Masks and row filters

def _group_function(c, full):
    """A function that asks for a group is rebuilt for the current user in each session."""
    name = "fn_" + full.replace(".", "__")
    body = meta.data["group_functions"][full]
    text = "".join(t.text for t in _context_functions(N.tokenize(body), c))
    raw_sql(c.spark, f"CREATE OR REPLACE TEMPORARY FUNCTION {name}{text}")
    return name


def _function_call(c, full, args):
    fn = _group_function(c, full) if full in meta.data["group_functions"] else N.to_spark(full)
    return f"{fn}({', '.join(args)})"


def _masked_view(c, full):
    masks = meta.data["masks"].get(full, {})
    flt = meta.data["row_filters"].get(full)
    if not masks and not flt:
        return None
    cols = [f[0] for f in raw_sql(c.spark, f"SELECT * FROM {N.to_spark(full)} LIMIT 0").dtypes]
    select = ", ".join(f"{_function_call(c, masks[x.lower()], [f'`{x}`'])} AS `{x}`" if x.lower() in masks else f"`{x}`" for x in cols)
    where = f" WHERE {_function_call(c, flt['function'], [f'`{x}`' for x in flt['columns']])}" if flt else ""
    view = "masked_" + full.replace(".", "__")
    raw_sql(c.spark, f"CREATE OR REPLACE TEMPORARY VIEW {view} AS SELECT {select} FROM {N.to_spark(full)}{where}")
    return view


# ---------------------------------------------------------------- System tables

def _rows_df(c, rows, ddl):
    from . import patches
    with patches.off():
        return c.spark.createDataFrame(rows, ddl)


def _system_view(c, full):
    from datetime import datetime
    ts = lambda s: datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S") if s else None
    name = full[len("system."):]
    if name in ("information_schema.columns", "information_schema.tables"):
        cols, tabs = [], []
        for cat, sch in schemas():
            for t in tables(cat, sch):
                tabs.append((cat, sch, t["name"], t["kind"], OWNER))
                if name.endswith("columns"):
                    for k, f in enumerate(raw_sql(c.spark, f"SELECT * FROM {N.to_spark(f'{cat}.{sch}.' + t['name'])} LIMIT 0").schema.fields):
                        cols.append((cat, sch, t["name"], f.name, k, f.dataType.simpleString().upper()))
        df = _rows_df(c, cols, "table_catalog STRING, table_schema STRING, table_name STRING, column_name STRING, ordinal_position INT, data_type STRING") \
            if name.endswith("columns") else \
            _rows_df(c, tabs, "table_catalog STRING, table_schema STRING, table_name STRING, table_type STRING, table_owner STRING")
    elif name == "access.table_lineage":
        df = _rows_df(c, [(r["kind"].upper(), r["entity"], r["by"], r["source"], r["target"], ts(r["at"]), ts(r["at"]).date()) for r in meta.data["lineage"]],
                      "entity_type STRING, entity_id STRING, created_by STRING, source_table_full_name STRING, target_table_full_name STRING, event_time TIMESTAMP, event_date DATE")
    elif name == "query.history":
        df = _rows_df(c, [(h["id"], h["user"], ts(h["at"]), h["sql"], int(h["ms"]), h["status"], h.get("rows")) for h in store.history.data],
                      "statement_id STRING, executed_by STRING, start_time TIMESTAMP, statement_text STRING, total_duration_ms BIGINT, execution_status STRING, produced_rows BIGINT")
    elif name == "lakeflow.jobs":
        df = _rows_df(c, [("local", j["id"], j["name"], ts(j["changed"])) for j in store.jobs.data["jobs"].values()],
                      "workspace_id STRING, job_id STRING, name STRING, change_time TIMESTAMP")
    elif name == "lakeflow.job_run_timeline":
        code = {"SUCCEEDED": "SUCCESS", "FAILED": "RUN_EXECUTION_ERROR"}
        df = _rows_df(c, [("local", r["job_id"], r["id"], None if r["state"] == "RUNNING" else r["state"], code.get(r["state"]), ts(r["started"]), ts(r.get("ended"))) for r in store.jobs.data["runs"]],
                      "workspace_id STRING, job_id STRING, run_id STRING, result_state STRING, termination_code STRING, period_start_time TIMESTAMP, period_end_time TIMESTAMP")
    else:
        raise LabError(f"[TABLE_OR_VIEW_NOT_FOUND] {full} is not simulated in this lab. Available: system.information_schema.tables and .columns, "
                       "system.access.table_lineage, system.query.history, system.lakeflow.jobs and .job_run_timeline")
    view = "sys_" + name.replace(".", "__")
    df.createOrReplaceTempView(view)
    return view


# ---------------------------------------------------------------- Statements that exist only on Databricks

NAME = r"((?:`[^`]+`|\w+)(?:\s*\.\s*(?:`[^`]+`|\w+)){0,3})"
HANDLERS = []


def handles(pattern):
    def add(fn):
        HANDLERS.append((re.compile(pattern, re.I | re.S), fn))
        return fn
    return add


def _msg(c, text):
    return _rows_df(c, [(text,)], "result STRING")


def _catalog(name):
    name = name.strip().strip("`").lower()
    if name not in meta.data["catalogs"]:
        raise LabError(f"[NO_SUCH_CATALOG_EXCEPTION] Catalog '{name}' was not found.")
    return name


@handles(r"CREATE\s+CATALOG\s+(IF\s+NOT\s+EXISTS\s+)?(`[^`]+`|\w+)(?:\s+COMMENT\s+.*)?$")
def _create_catalog(c, m, sql):
    name = m[2].strip("`").lower()
    if not re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)*", name):
        raise LabError("[INVALID_CATALOG_NAME] In this lab, a catalog name has small letters, digits, and single _ only.")
    if c.user != OWNER:
        raise LabError(f"[INSUFFICIENT_PERMISSIONS] Insufficient privileges: User '{c.user}' does not have CREATE CATALOG on Metastore.")
    if name in meta.data["catalogs"]:
        if m[1]:
            return _msg(c, "OK")
        raise LabError(f"[CATALOG_ALREADY_EXISTS] Catalog '{name}' already exists.")
    meta.data["catalogs"][name] = {}
    meta.save()
    raw_sql(c.spark, f"CREATE SCHEMA IF NOT EXISTS {name}__default")
    return _msg(c, "OK")


@handles(r"DROP\s+CATALOG\s+(IF\s+EXISTS\s+)?(`[^`]+`|\w+)(\s+CASCADE)?$")
def _drop_catalog(c, m, sql):
    name = m[2].strip("`").lower()
    if name not in meta.data["catalogs"] and m[1]:
        return _msg(c, "OK")
    _catalog(name)
    if c.user != OWNER or name in ("workspace", "samples", "system"):
        raise LabError(f"[PERMISSION_DENIED] The catalog {name} can't be dropped.")
    inside = [s for s in schemas(name) if s != "default" or tables(name, s)]
    if inside and not m[3]:
        raise LabError(f"[CATALOG_NOT_EMPTY] Catalog '{name}' is not empty: {', '.join(inside)}. Add CASCADE to drop everything in it.")
    for s in schemas(name):
        raw_sql(c.spark, f"DROP SCHEMA `{name}__{s}` CASCADE")
        forget(f"{name}.{s}")
    del meta.data["catalogs"][name]
    forget(name)
    if c.catalog == name:
        c.use("workspace", "default")
    return _msg(c, "OK")


@handles(r"SHOW\s+CATALOGS$")
def _show_catalogs(c, m, sql):
    return _rows_df(c, [(x,) for x in sorted(meta.data["catalogs"])], "catalog STRING")


@handles(r"SHOW\s+(?:SCHEMAS|DATABASES)(?:\s+(?:IN|FROM)\s+(`[^`]+`|\w+))?$")
def _show_schemas(c, m, sql):
    return _rows_df(c, [(x,) for x in schemas(_catalog(m[1]) if m[1] else c.catalog)], "databaseName STRING")


@handles(r"USE\s+CATALOG\s+(`[^`]+`|\w+)$")
def _use_catalog(c, m, sql):
    c.use(_catalog(m[1]), "default")
    return _msg(c, "OK")


@handles(r"USE\s+(?:SCHEMA\s+|DATABASE\s+)?" + NAME + "$")
def _use(c, m, sql):
    parts = [p.strip().strip("`").lower() for p in m[1].split(".")]
    cat, schema = parts if len(parts) == 2 else (c.catalog, parts[0])
    if not has_schema(_catalog(cat), schema):
        raise LabError(f"[SCHEMA_NOT_FOUND] The schema `{cat}`.`{schema}` cannot be found.")
    c.use(cat, schema)
    return _msg(c, "OK")


def _volume_name(c, name):
    full = full_name(name, c)
    cat, sch, _ = full.split(".")
    if not has_schema(_catalog(cat), sch):
        raise LabError(f"[SCHEMA_NOT_FOUND] The schema `{cat}`.`{sch}` cannot be found.")
    return full


@handles(r"CREATE\s+(EXTERNAL\s+)?VOLUME\s+(IF\s+NOT\s+EXISTS\s+)?" + NAME + r"(\s+LOCATION\s+('[^']*'))?(?:\s+COMMENT\s+'.*')?$")
def _create_volume(c, m, sql):
    full = _volume_name(c, m[3])
    if m[1]:
        raise LabError("[EXTERNAL_VOLUME_UNSUPPORTED] This lab has no cloud storage to connect. Use CREATE VOLUME, "
                       "which makes the same kind of folder on this computer.")
    if not allowed(c.user, "CREATE VOLUME", ".".join(full.split(".")[:2])):
        raise LabError(f"[INSUFFICIENT_PERMISSIONS] Insufficient privileges: User '{c.user}' does not have CREATE VOLUME on Schema '{'.'.join(full.split('.')[:2])}'.")
    if full in meta.data["volumes"]:
        if m[2]:
            return _msg(c, "OK")
        raise LabError(f"[VOLUME_ALREADY_EXISTS] Volume '{full}' already exists.")
    VOLUMES.joinpath(*full.split(".")).mkdir(parents=True, exist_ok=True)
    meta.data["volumes"][full] = {"kind": "MANAGED", "made": {"kind": c.source[0], "source": c.source[1], "at": store.now()}}
    meta.save()
    return _msg(c, "OK")


@handles(r"DROP\s+VOLUME\s+(IF\s+EXISTS\s+)?" + NAME + "$")
def _drop_volume(c, m, sql):
    full = full_name(m[2], c)
    if full not in meta.data["volumes"]:
        if m[1]:
            return _msg(c, "OK")
        raise LabError(f"[UC_VOLUME_NOT_FOUND] Volume '{full}' does not exist.")
    if c.user != OWNER:
        raise LabError(f"[INSUFFICIENT_PERMISSIONS] Insufficient privileges: User '{c.user}' is not an owner of Volume '{full}'.")
    shutil.rmtree(VOLUMES.joinpath(*full.split(".")), ignore_errors=True)
    del meta.data["volumes"][full]
    meta.save()
    return _msg(c, "OK")


@handles(r"SHOW\s+VOLUMES(?:\s+(?:IN|FROM)\s+" + NAME + ")?$")
def _show_volumes(c, m, sql):
    where = full_name(m[1] + ".x", c).rsplit(".", 1)[0] if m[1] else f"{c.catalog}.{c.schema}"
    rows = [(v.split(".")[1], v.split(".")[2]) for v in sorted(meta.data["volumes"]) if v.startswith(where + ".")]
    return _rows_df(c, rows, "database STRING, volume_name STRING")


def list_files(path):
    base = real_path(path)
    if not os.path.exists(base):
        raise LabError(f"[PATH_NOT_FOUND] Path does not exist: {path}")
    if os.path.isfile(base):
        return [{"path": back(base), "name": os.path.basename(base), "size": os.path.getsize(base), "dir": False, "at": os.path.getmtime(base)}]
    out = []
    for n in sorted(os.listdir(base)):
        p = os.path.join(base, n)
        if not n.startswith("."):
            d = os.path.isdir(p)
            out.append({"path": back(p) + ("/" if d else ""), "name": n + ("/" if d else ""), "size": 0 if d else os.path.getsize(p), "dir": d, "at": os.path.getmtime(p)})
    return out


@handles(r"LIST\s+('[^']*'|\"[^\"]*\")(?:\s+LIMIT\s+\d+)?$")
def _list(c, m, sql):
    return _rows_df(c, [(f["path"], f["name"], f["size"]) for f in list_files(m[1][1:-1])], "path STRING, name STRING, size BIGINT")


@handles(r"COPY\s+INTO\s+" + NAME + r"\s*(?:\([^)]*\)\s*)?FROM\s+(.*)$")
def _copy_into(c, m, sql):
    target = full_name(m[1], c)
    if not exists(target):
        raise LabError(f"[TABLE_OR_VIEW_NOT_FOUND] The table `{target.replace('.', '`.`')}` cannot be found. Create it first: COPY INTO doesn't make the table.")
    if c.user != OWNER:
        need(c.user, "MODIFY", target)
    toks = N.tokenize(m[2])
    select, where = "*", None
    first = next(i for i, t in enumerate(toks) if t.kind != "space")
    if toks[first].text == "(":
        end = N.close_paren(toks, first)
        inner = "".join(t.text for t in toks[first + 1:end])
        q = re.match(r"\s*SELECT\s+(.*?)\s+FROM\s+('[^']*')\s*(?:\w+\s*)?(?:WHERE\s+(.*))?$", inner, re.I | re.S)
        if not q:
            raise LabError("[COPY_INTO_SYNTAX_ERROR] Write FROM (SELECT columns FROM '/Volumes/...')")
        select, path, where = q[1], q[2], q[3]
        rest = "".join(t.text for t in toks[end + 1:])
    else:
        path, rest = toks[first].text, "".join(t.text for t in toks[first + 1:])
    path = _unquote(path)
    fmt = re.search(r"FILEFORMAT\s*=\s*(\w+)", rest, re.I)
    if not fmt:
        raise LabError("[COPY_INTO_SYNTAX_ERROR] FILEFORMAT is missing, such as FILEFORMAT = CSV")

    def options(word):
        k = re.search(word + r"\s*\(", rest, re.I)
        if not k:
            return {}
        ts = N.tokenize(rest[k.end() - 1:])
        return {_unquote(a): _unquote(b) for a, b in (p.split("=", 1) for p in N.split_top_level("".join(t.text for t in ts[1:N.close_paren(ts, 0)])))}
    fopts, copts = options("FORMAT_OPTIONS"), options("COPY_OPTIONS")
    pattern = re.search(r"PATTERN\s*=\s*('[^']*')", rest, re.I)
    base = real_path(path)
    found = [base] if os.path.isfile(base) else sorted(
        f for f in glob.glob(base.rstrip("/") + "/**", recursive=True)
        if os.path.isfile(f) and not os.path.basename(f).startswith((".", "_")))
    if not found and not os.path.isdir(base):
        found = sorted(f for f in glob.glob(base) if os.path.isfile(f))
        if not found:
            raise LabError(f"[PATH_NOT_FOUND] Path does not exist: {path}")
    if pattern:
        keep = set(glob.glob(os.path.join(base, _unquote(pattern[1])), recursive=True))
        found = [f for f in found if f in keep]
    tid = table_id(c, target)
    done = meta.data["copied"].setdefault(tid, [])
    force = copts.get("force", "").lower() == "true"
    new = [f for f in found if force or f not in done]
    if not new:
        return _rows_df(c, [(0, 0)], "num_affected_rows BIGINT, num_inserted_rows BIGINT")
    fopts.setdefault("inferSchema", "false")
    from . import patches
    with patches.off():
        df = c.spark.read.format(fmt[1].lower()).options(**fopts).load(new)
        if where:
            df = df.where(where)
        df = df.selectExpr(*N.split_top_level(select))
        have = {f.name.lower(): f.dataType for f in c.spark.table(N.to_spark(target)).schema.fields}
        evolve = copts.get("mergeSchema", "false").lower() == "true"
        extra = [x for x in df.columns if x.lower() not in have]
        if extra and not evolve:
            raise LabError(f"[COPY_INTO_SCHEMA_MISMATCH] The table {target} has no column {', '.join(extra)}. "
                           "Add it to the table, or use COPY_OPTIONS ('mergeSchema' = 'true').")
        from pyspark.sql import functions as F
        df = df.select(*[F.col(f"`{x}`").cast(have[x.lower()]).alias(x) if x.lower() in have else F.col(f"`{x}`") for x in df.columns])
        n = df.count()
        df.write.format("delta").mode("append").option("mergeSchema", str(evolve).lower()).saveAsTable(N.to_spark(target))
    done.extend(f for f in new if f not in done)
    meta.save()
    return _rows_df(c, [(n, n)], "num_affected_rows BIGINT, num_inserted_rows BIGINT")


def table_id(c, full):
    return raw_sql(c.spark, f"DESCRIBE DETAIL {N.to_spark(full)}").first()["id"]


KINDS = {"CATALOG": 1, "SCHEMA": 2, "DATABASE": 2, "TABLE": 3, "VIEW": 3, "VOLUME": 3, "FUNCTION": 3}


def _securable(c, kind, name):
    kind = (kind or "TABLE").upper()
    parts = [p.strip().strip("`").lower() for p in name.split(".")]
    want = KINDS[kind]
    parts = [c.catalog, c.schema][:max(0, want - len(parts))] + parts
    full = ".".join(parts)
    ok = parts[0] in meta.data["catalogs"] and (want < 2 or has_schema(*parts[:2])) and \
        (want < 3 or (full in meta.data["volumes"] if kind == "VOLUME" else kind == "FUNCTION" or exists(full)))
    if not ok:
        raise LabError(f"[{'TABLE_OR_VIEW' if want == 3 else kind}_NOT_FOUND] {kind.title()} '{full}' does not exist.")
    return ("SCHEMA" if kind == "DATABASE" else kind), full


GROUPS = sorted({g for gs in PEOPLE.values() for g in gs} | {"account users"})


@handles(r"(GRANT|REVOKE)\s+(.+?)\s+ON\s+(?:(CATALOG|SCHEMA|DATABASE|TABLE|VIEW|VOLUME|FUNCTION)\s+)?" + NAME + r"\s+(?:TO|FROM)\s+(`[^`]+`|\w+)$")
def _grant(c, m, sql):
    if c.user != OWNER:
        raise LabError(f"[INSUFFICIENT_PERMISSIONS] Insufficient privileges: User '{c.user}' does not have MANAGE on '{m[4]}'.")
    kind, full = _securable(c, m[3], m[4])
    who = m[5].strip("`")
    if who not in GROUPS and who not in PEOPLE:
        raise LabError(f"[PRINCIPAL_NOT_FOUND] Could not find principal with name {who}. This lab has the groups {', '.join(GROUPS)}.")
    for p in m[2].split(","):
        p = re.sub(r"\s+", " ", p.strip().upper())
        row = {"principal": who, "privilege": p, "kind": kind, "name": full}
        if m[1].upper() == "GRANT" and row not in meta.data["grants"]:
            meta.data["grants"].append(row)
        elif m[1].upper() == "REVOKE" and row in meta.data["grants"]:
            meta.data["grants"].remove(row)
    meta.save()
    return _msg(c, "OK")


def grants_on(full):
    parts = full.split(".")
    over = {".".join(parts[:n]) for n in range(1, len(parts) + 1)}
    return [g for g in meta.data["grants"] if g["name"] in over]


@handles(r"SHOW\s+GRANTS\s+(?:(`[^`]+`)\s+)?ON\s+(?:(CATALOG|SCHEMA|DATABASE|TABLE|VIEW|VOLUME)\s+)?" + NAME + "$")
def _show_grants(c, m, sql):
    kind, full = _securable(c, m[2], m[3])
    rows = [(g["principal"], g["privilege"], g["kind"], g["name"]) for g in grants_on(full) if not m[1] or g["principal"] == m[1].strip("`")]
    return _rows_df(c, rows, "Principal STRING, ActionType STRING, ObjectType STRING, ObjectKey STRING")


@handles(r"ALTER\s+TABLE\s+" + NAME + r"\s+ALTER\s+COLUMN\s+(`[^`]+`|\w+)\s+(?:SET\s+MASK\s+" + NAME + r"|(DROP\s+MASK))$")
def _mask(c, m, sql):
    table = full_name(m[1], c)
    _owner_only(c, table)
    masks = meta.data["masks"].setdefault(table, {})
    if m[4]:
        masks.pop(m[2].strip("`").lower(), None)
    else:
        masks[m[2].strip("`").lower()] = _known_function(c, m[3])
    meta.save()
    return _msg(c, "OK")


@handles(r"ALTER\s+TABLE\s+" + NAME + r"\s+(?:SET\s+ROW\s+FILTER\s+" + NAME + r"\s+ON\s*\(([^)]*)\)|(DROP\s+ROW\s+FILTER))$")
def _row_filter(c, m, sql):
    table = full_name(m[1], c)
    _owner_only(c, table)
    if m[4]:
        meta.data["row_filters"].pop(table, None)
    else:
        meta.data["row_filters"][table] = {"function": _known_function(c, m[2]), "columns": [x.strip().strip("`") for x in m[3].split(",") if x.strip()]}
    meta.save()
    return _msg(c, "OK")


def _owner_only(c, table):
    if not exists(table):
        raise LabError(f"[TABLE_OR_VIEW_NOT_FOUND] The table '{table}' cannot be found.")
    if c.user != OWNER:
        raise LabError(f"[INSUFFICIENT_PERMISSIONS] Insufficient privileges: User '{c.user}' is not an owner of Table '{table}'.")


def _known_function(c, name):
    full = full_name(name, c)
    cat, sch, fn = full.split(".")
    if full not in meta.data["group_functions"] and not (has_schema(cat, sch) and c.spark._jsparkSession.catalog().functionExists(f"`{cat}__{sch}`.`{fn}`")):
        raise LabError(f"[ROUTINE_NOT_FOUND] The function '{full}' cannot be found.")
    return full


@handles(r"CREATE\s+(OR\s+REPLACE\s+)?FUNCTION\s+(IF\s+NOT\s+EXISTS\s+)?" + NAME + r"\s*(\(.*)$")
def _create_function(c, m, sql):
    full = full_name(m[3], c)
    _catalog(full.split(".")[0])
    if not has_schema(*full.split(".")[:2]):
        raise LabError(f"[SCHEMA_NOT_FOUND] The schema '{full.rsplit('.', 1)[0]}' cannot be found.")
    if c.user != OWNER:
        need(c.user, "CREATE FUNCTION", ".".join(full.split(".")[:2]))
    body = m[4]
    if not re.search(r"is_account_group_member|is_member|current_user|session_user", body, re.I):
        text, _ = rewrite(sql, c)
        name = N.to_spark(full)
        head = f"CREATE {m[1] or ''}FUNCTION {m[2] or ''}{name}"
        return raw_sql(c.spark, head + rewrite("SELECT 1 " + body, c)[0][len("SELECT 1 "):])
    if full in meta.data["group_functions"] and not m[1]:
        if m[2]:
            return _msg(c, "OK")
        raise LabError(f"[ROUTINE_ALREADY_EXISTS] The function '{full}' already exists. Use CREATE OR REPLACE FUNCTION.")
    meta.data["group_functions"][full] = body
    _group_function(c, full)                  # fails now if the body has a mistake
    meta.save()
    return _msg(c, "OK")


@handles(r"DROP\s+FUNCTION\s+(IF\s+EXISTS\s+)?" + NAME + "$")
def _drop_function(c, m, sql):
    full = full_name(m[2], c)
    if any(full in x.values() for x in meta.data["masks"].values()) or any(f["function"] == full for f in meta.data["row_filters"].values()):
        raise LabError(f"[ROUTINE_IN_USE] '{full}' is used by a column mask or row filter. Remove that first.")
    if meta.data["group_functions"].pop(full, None):
        meta.save()
        return _msg(c, "OK")
    return raw_sql(c.spark, f"DROP FUNCTION {m[1] or ''}{N.to_spark(full)}")


@handles(r"CREATE\s+(OR\s+REPLACE\s+)?TABLE\s+(IF\s+NOT\s+EXISTS\s+)?" + NAME + r"\s+DEEP\s+CLONE\s+(.*)$")
def _deep_clone(c, m, sql):
    return run_statement(f"CREATE {m[1] or ''}TABLE {m[2] or ''}{m[3]} AS SELECT * FROM {m[4]}", c)


@handles(r"REORG\s+TABLE\s+" + NAME + r"\s+.*APPLY\s*\(\s*PURGE\s*\)$")
def _reorg(c, m, sql):
    _owner_only(c, full_name(m[1], c))
    return _msg(c, "Nothing to purge: in this lab, DELETE rewrites the files at once (no deletion vectors). VACUUM removes the old files later.")


def show_create(session, full):
    """Open-source Delta has no SHOW CREATE TABLE, so build the statement from the table's details."""
    ref = N.to_spark(full)
    if _kind(session, full) == "VIEW":
        return back(raw_sql(session, f"SHOW CREATE TABLE {ref}").first()[0])
    d = raw_sql(session, f"DESCRIBE DETAIL {ref}").first()
    cols = []
    for r in raw_sql(session, f"DESCRIBE TABLE {ref}").collect():
        if not r[0] or r[0].startswith("#"):
            break
        cols.append(f"  {r[0]} {r[1].upper()}" + (f" COMMENT '{r[2]}'" if r[2] else ""))
    text = f"CREATE TABLE {full} (\n" + ",\n".join(cols) + ")\nUSING delta"
    if d["partitionColumns"]:
        text += f"\nPARTITIONED BY ({', '.join(d['partitionColumns'])})"
    if d["clusteringColumns"]:
        text += f"\nCLUSTER BY ({', '.join(d['clusteringColumns'])})"
    if d["properties"]:
        text += "\nTBLPROPERTIES (\n" + ",\n".join(f"  '{k}' = '{v}'" for k, v in sorted(d["properties"].items())) + ")"
    return text


def _kind(session, full):
    cat, sch, t = full.split(".")
    return "VIEW" if any(r.viewName == t for r in raw_sql(session, f"SHOW VIEWS IN `{cat}__{sch}`").collect()) else "TABLE"


@handles(r"SHOW\s+CREATE\s+TABLE\s+" + NAME + "$")
def _show_create(c, m, sql):
    full = full_name(m[1], c)
    if not exists(full):
        raise LabError(f"[TABLE_OR_VIEW_NOT_FOUND] The table '{full}' cannot be found.")
    need(c.user, "SELECT", full)
    return _rows_df(c, [(show_create(c.spark, full),)], "createtab_stmt STRING")


@handles(r"UNDROP\s+TABLE\s+.*$")
def _undrop(c, m, sql):
    raise LabError("[UNDROP_UNSUPPORTED] This lab deletes the files of a managed table at once. On Databricks, UNDROP works for 7 days.")


@handles(r"CREATE\s+(OR\s+REFRESH\s+|OR\s+REPLACE\s+)?(PRIVATE\s+|TEMPORARY\s+)?(STREAMING\s+TABLE|MATERIALIZED\s+VIEW|FLOW|LIVE).*$")
def _pipeline_only(c, m, sql):
    raise LabError("[PIPELINE_ONLY] Streaming tables, materialized views, and flows run inside a pipeline in this lab. "
                   "Open Pipelines, create one, and paste this code there.")


HINTS = [
    (r"\bQUALIFY\b", "QUALIFY works on Databricks, but not in the open-source Spark of this lab. Put row_number() in a subquery and filter on rn = 1."),
    (r"PRIMARY\s+KEY|FOREIGN\s+KEY", "Databricks accepts key constraints as information only. The open-source Spark of this lab doesn't parse them, so leave the constraint out."),
    (r"\bBEGIN\s+ATOMIC\b", "Transactions over several tables exist on Databricks, but not in open-source Delta Lake. Run the statements one by one."),
    (r"CREATE\s+TEMP(ORARY)?\s+TABLE", "Temporary tables exist on Databricks SQL warehouses. Here, use CREATE OR REPLACE TEMP VIEW."),
    (r"^\s*UPDATE\b.*\bFROM\b", "UPDATE ... FROM another table isn't supported. Use MERGE INTO."),
    (r"\bSELECT\s+TOP\s+\d+", "Write LIMIT at the end instead of TOP."),
    (r"\bDATEADD\s*\(\s*'", "Write dateadd(DAY, 1, d), without quotes around DAY."),
]


def forget(prefix):
    """After a DROP: remove what the lab knows about this name and everything under it."""
    inside = lambda n: n == prefix or n.startswith(prefix + ".")
    d = meta.data
    for v in [v for v in d["volumes"] if inside(v)]:
        shutil.rmtree(VOLUMES.joinpath(*v.split(".")), ignore_errors=True)
        del d["volumes"][v]
    for key in ("masks", "row_filters", "group_functions", "kinds"):
        for n in [n for n in d[key] if inside(n)]:
            del d[key][n]
    d["grants"] = [g for g in d["grants"] if not inside(g["name"])]
    d["lineage"] = [x for x in d["lineage"] if not (x["target"] and inside(x["target"]))]
    meta.save()


def _after_drop(c, sql):
    m = re.match(r"DROP\s+(TABLE|VIEW|MATERIALIZED\s+VIEW|SCHEMA|DATABASE)\s+(IF\s+EXISTS\s+)?" + NAME + r"(\s+CASCADE)?", sql, re.I)
    if m:
        if m[1].upper() in ("SCHEMA", "DATABASE"):
            parts = [p.strip().strip("`").lower() for p in m[3].split(".")]
            forget(".".join(parts if len(parts) == 2 else [c.catalog, parts[0]]))
        elif not ("." not in m[3] and m[1].upper() == "VIEW" and not has_schema(c.catalog, c.schema)):
            forget(full_name(m[3], c))


def run_statement(sql, c, args=None):
    """Run one statement and return a DataFrame."""
    bare = N.strip_comments(sql).rstrip(";").strip()
    for pattern, fn in HANDLERS:
        m = pattern.match(bare)
        if m:
            if args and fn is _copy_into:
                raise LabError("[UNSUPPORTED_PARAMETER] Parameters in COPY INTO aren't supported in this lab.")
            return fn(c, m, bare)
    m = re.match(r"DROP\s+(?:SCHEMA|DATABASE)\s+(?:IF\s+EXISTS\s+)?" + NAME + r"\s*(CASCADE)?", bare, re.I)
    if m and not m[2]:
        parts = [p.strip().strip("`").lower() for p in m[1].split(".")]
        where = ".".join(parts if len(parts) == 2 else [c.catalog, parts[0]])
        if any(v.startswith(where + ".") for v in meta.data["volumes"]):
            raise LabError(f"[SCHEMA_NOT_EMPTY] Cannot drop schema '{where}': it has a volume. Add CASCADE to drop everything in it.")
    text, _ = rewrite(bare, c)
    try:
        df = raw_sql(c.spark, text, **({"args": args} if args else {}))
    except Exception as e:
        for pattern, hint in HINTS:
            if re.search(pattern, bare, re.I | re.S):
                raise LabError(f"{clean_error(e)}\n\nHint: {hint}") from None
        raise
    _after_drop(c, bare)
    return df


def markers(sql):
    """The :name parameters in a statement."""
    toks = N.tokenize(sql)
    return {b.text for a, b in zip(toks, toks[1:]) if a.kind == "op" and a.text == ":" and b.kind == "word"} - {"STRING", "INT"}


def run_sql(sql, c, params=None):
    """Run a script. Yields one result dict for each statement."""
    for st in N.split_statements(sql):
        t0 = time.time()
        entry = {"id": store.new_id(), "sql": st, "user": c.user, "kind": c.source[0], "source": c.source[1], "at": store.now(), "status": "FAILED", "ms": 0}
        try:
            use = {k: params[k] for k in markers(st) if k in (params or {})}
            df = run_statement(st, c, use or None)
            out = table_output(df)
            entry.update(status="FINISHED", rows=out["count"])
        except Exception as e:
            entry["error"] = clean_error(e)
            raise
        finally:
            entry["ms"] = int((time.time() - t0) * 1000)
            store.history.data.insert(0, entry)
            del store.history.data[300:]
            store.history.save()
        out.update(sql=st, ms=entry["ms"], df=df)
        yield out


def table_output(df, limit=ROW_LIMIT):
    rows = df.limit(limit + 1).collect() if df.columns else []
    more = len(rows) > limit
    return {"type": "table", "columns": [{"name": f.name, "type": f.dataType.simpleString()} for f in df.schema.fields],
            "rows": [[cell(v) for v in r] for r in rows[:limit]], "count": len(rows[:limit]), "more": more}


def cell(v):
    import datetime
    import decimal
    if v is None or isinstance(v, (bool, int)):
        return v
    if isinstance(v, float):
        return v if v == v and abs(v) != float("inf") else str(v)
    if isinstance(v, datetime.datetime):
        return str(v)[:23]
    if isinstance(v, (decimal.Decimal, datetime.date)):
        return str(v)
    if isinstance(v, (bytes, bytearray)):
        return bytes(v).hex()
    if hasattr(v, "asDict"):
        return back(str({k: cell(x) for k, x in v.asDict().items()}))
    if isinstance(v, (list, tuple)):
        return back("[" + ", ".join(str(cell(x)) for x in v) + "]")
    if isinstance(v, dict):
        return back("{" + ", ".join(f"{k} -> {cell(x)}" for k, x in v.items()) + "}")
    return back(v)


def clean_error(e):
    """The useful part of an error, without the Java stack. For a missing table, also the lesson that makes it."""
    from .explain import hint
    text = _plain_error(e)
    return text + hint(text)


def _plain_error(e):
    if isinstance(e, LabError):
        return str(e)
    text = str(e)
    try:
        if hasattr(e, "getMessage") and e.getMessage():
            text = e.getMessage()
    except Exception:
        pass
    causes = re.findall(r"Caused by: [\w.$]+(?:Exception|Error): (\[[A-Z_.]+\][^\n]*)", text)
    if causes and not text.startswith("["):
        text = causes[-1]
    text = re.split(r"\n\s*at (?:org|java|scala)\.|\nJVM stacktrace|\nDriver stacktrace", text)[0]
    m = re.match(r"An error occurred while calling \S+\n?:? ?[\w.$]+: (.*)", text, re.S)
    text = back(re.sub(r"\x1b\[[0-9;]*m", "", m[1] if m else text).strip())          # without color codes
    text = re.sub(r"\[REQUIRES_SINGLE_PART_NAMESPACE\][^\n]* but got `(\w+)`\.`\w+`[^\n]*",
                  r"[NO_SUCH_CATALOG_EXCEPTION] Catalog '\1' was not found. Check the name, or make it with CREATE CATALOG \1", text)
    if "." not in type(e).__name__ and type(e).__module__ == "builtins":
        return f"{type(e).__name__}: {text}"
    return text


# ---------------------------------------------------------------- Catalog Explorer

def tables(catalog, schema):
    out = []
    db = f"{catalog}__{schema}"
    views = {r.viewName for r in raw_sql(spark(), f"SHOW VIEWS IN `{db}`").collect() if not r.isTemporary}
    for r in raw_sql(spark(), f"SHOW TABLES IN `{db}`").collect():
        if not r.isTemporary and not r.tableName.startswith("__lab_"):
            kind = meta.data["kinds"].get(f"{catalog}.{schema}.{r.tableName}") or ("VIEW" if r.tableName in views else "MANAGED")
            out.append({"name": r.tableName, "kind": kind})
    return out


def tree():
    out = []
    for cat in sorted(meta.data["catalogs"], key=lambda x: (x in ("samples", "system"), x)):
        if cat == "system":
            continue
        out.append({"name": cat, "schemas": [
            {"name": s, "tables": tables(cat, s),
             "volumes": [v.split(".")[2] for v in sorted(meta.data["volumes"]) if v.startswith(f"{cat}.{s}.")]} for s in schemas(cat)]})
    return out
