"""Three-part names on top of open-source Spark.

Open-source Spark with Delta has one catalog with schemas. Databricks has
catalog.schema.table. The lab stores shop.silver.orders as the table `orders` in the
Spark schema `shop__silver`, and translates names on the way in and on the way out.
"""
import re

TOKEN = re.compile(r"""
    (?P<comment>--[^\n]*|/\*.*?\*/)
  | (?P<string>'(?:[^'\\]|\\.|'')*'|"(?:[^"\\]|\\.)*")
  | (?P<tick>`(?:[^`]|``)*`)
  | (?P<word>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<number>\d+(?:\.\d+)?)
  | (?P<space>\s+)
  | (?P<op>=>|::|<=>|<>|>=|<=|!=|\|\||.)
""", re.X | re.S)

# A two-part name directly after one of these is a table, never alias.column
TABLE_WORDS = {"FROM", "JOIN", "INTO", "TABLE", "UPDATE", "VIEW", "USING", "OVERWRITE", "HISTORY", "DETAIL",
               "DESCRIBE", "DESC", "CLONE", "FUNCTION", "EXISTS", "EXTENDED", "OPTIMIZE", "VACUUM", "STREAM", "TABLES_IN"}
FILE_FORMATS = {"delta", "parquet", "csv", "json", "text", "orc"}
READ_WORDS = {"FROM", "JOIN", "USING", "CLONE", "STREAM"}


class Tok:
    __slots__ = ("kind", "text")

    def __init__(self, kind, text):
        self.kind, self.text = kind, text

    @property
    def name(self):
        return self.text[1:-1].replace("``", "`") if self.kind == "tick" else self.text

    @property
    def is_name(self):
        return self.kind in ("word", "tick")


def tokenize(sql):
    return [Tok(m.lastgroup, m.group()) for m in TOKEN.finditer(sql)]


def split_statements(sql):
    """Split on ; but not inside strings or comments. Drops empty statements."""
    out, cur = [], []
    for t in tokenize(sql):
        if t.kind == "op" and t.text == ";":
            out.append(cur)
            cur = []
        else:
            cur.append(t)
    out.append(cur)
    return ["".join(t.text for t in s).strip() for s in out
            if any(t.kind not in ("space", "comment") for t in s)]


def strip_comments(sql):
    return "".join(" " if t.kind == "comment" else t.text for t in tokenize(sql)).strip()


def split_top_level(text, sep=","):
    parts, cur, depth = [], "", 0
    for t in tokenize(text):
        if t.kind == "op" and t.text in "([<":
            depth += 1
        elif t.kind == "op" and t.text in ")]>":
            depth -= 1
        if t.kind == "op" and t.text == sep and depth <= 0:
            parts.append(cur)
            cur = ""
        else:
            cur += t.text
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def close_paren(toks, i):
    """Index of the ) that closes the ( at position i."""
    depth = 0
    for j in range(i, len(toks)):
        if toks[j].kind == "op" and toks[j].text == "(":
            depth += 1
        elif toks[j].kind == "op" and toks[j].text == ")":
            depth -= 1
            if depth == 0:
                return j
    raise ValueError("A ( is never closed")


class Ref:
    """One table-like name in a statement, with the word in front of it."""

    def __init__(self, full, before, start, end):
        self.full, self.before, self.start, self.end = full, before, start, end

    @property
    def is_read(self):
        return self.before in READ_WORDS


def find_refs(toks, catalogs, catalog, schema, has_schema, exists):
    """Find the tables in a token list. Returns Ref objects with full three-part names."""
    refs, ctes = [], set()
    sig = [i for i, t in enumerate(toks) if t.kind not in ("space", "comment")]
    pos = {i: k for k, i in enumerate(sig)}
    for k, i in enumerate(sig[:-2]):      # WITH x AS ( ... ), y AS ( ... )
        if toks[i].is_name and toks[sig[k + 1]].text.upper() == "AS" and toks[sig[k + 2]].text == "(":
            ctes.add(toks[i].name.lower())
    i = 0
    before = ""
    while i < len(toks):
        t = toks[i]
        if t.kind in ("space", "comment"):
            i += 1
            continue
        if t.kind == "string" and pos[i] > 1 and toks[sig[pos[i] - 1]].text == "(" \
                and toks[sig[pos[i] - 2]].text.lower() == "table_changes" and re.fullmatch(r"'\w+(\.\w+){0,2}'", t.text):
            names = t.text[1:-1].split(".")        # table_changes('shop.silver.orders', 2): the name is a text here
            refs.append(Ref(".".join([catalog, schema][:3 - len(names)] + names).lower(), "FROM", i, i))
            i += 1
            continue
        if not t.is_name:
            before = "" if t.text not in "(" else before if before in ("STREAM",) else ""
            i += 1
            continue
        parts, j = [t], i
        while j + 2 < len(toks) and toks[j + 1].text == "." and toks[j + 2].is_name:
            parts.append(toks[j + 2])
            j += 2
        nxt = toks[sig[pos[j] + 1]].text if pos[j] + 1 < len(sig) else ""
        names = [p.name for p in parts]
        full = None
        if len(parts) >= 3 and names[0].lower() in catalogs:
            full = ".".join(names[:3])
            end = i + 4
        elif len(parts) == 2 and before in TABLE_WORDS and names[0].lower() not in FILE_FORMATS \
                and has_schema(catalog, names[0]):
            full = ".".join([catalog, *names])
            end = i + 2
        elif len(parts) == 1 and before in TABLE_WORDS and nxt != "(" and names[0].lower() not in ctes \
                and exists(f"{catalog}.{schema}.{names[0]}"):
            full = f"{catalog}.{schema}.{names[0]}"
            end = i
        if full:
            refs.append(Ref(full.lower(), before, i, end))
        before = t.text.upper() if len(parts) == 1 and t.kind == "word" else ""
        i = j + 1
    return refs


def to_spark(full):
    cat, schema, name = full.split(".", 2)
    return f"`{cat}__{schema}`.`{name}`"



def make_back(catalogs):
    """Returns a function that turns stored names back into the names people typed."""
    cats = "|".join(sorted(map(re.escape, catalogs), key=len, reverse=True))
    inner = re.compile(rf"(?<!/)(`?)(?:spark_catalog\1\.\1)?\b({cats})__(\w+?)\1(?=[^\w]|$)")
    return lambda s: inner.sub(lambda m: f"{m[1]}{m[2]}{m[1]}.{m[1]}{m[3]}{m[1]}", s)
