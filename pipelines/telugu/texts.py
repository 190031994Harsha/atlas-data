"""Every Telugu text of the published data with its English, its place in the sources, and a way to put a better text there.

    python -m pipelines.telugu.texts list                 writes pipelines/telugu/texts.json and pipelines/telugu/work/<group>.json
    python -m pipelines.telugu.texts apply FIXES.json     [{id, was, te, why?}]: changes the sources, out/ and keeps them in pipelines/telugu/fixes.json
    python -m pipelines.telugu.texts refresh FIXES.json   the source is right, but out/ was built before it (after a join): puts the present text into out/
    python -m pipelines.telugu.texts check                has a later run of a pipeline brought an old text back?   (cure: apply pipelines/telugu/fixes.json)
    python -m pipelines.telugu.texts words GLOSSARY.md    texts that hold a word of the column "not" of docs/TELUGU.md

A text is a piece as it stands in a source (.py, .psv, .tsv, .json). `{0}`, `{1}` are the values that the program puts in, `holes` says which.
Texts of out/ are found by exact value, or, when a program joins them from pieces, by the piece with the values left open; so nothing has to be
built again. A text of out/ that no source holds has the id `data:out/...` and is changed there only.
Files keep their form: only the letters that differ are written. Without internet; about half a minute.
"""
import ast, difflib, io, json, re, sys, tokenize
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE, PIPES, OUT = ROOT / "pipelines/telugu", ROOT / "pipelines", ROOT / "out"
TE = re.compile("[\u0c00-\u0c7f]")
HOLE = re.compile(r"\{\w*\}")
letters = lambda s: len(TE.findall(s))
plain = lambda s: s.replace("\u00a0", " ")          # out/ holds a fixed space after the sign of the rupee

# ---------- what is read and what is not
# names of villages, words for recognising names, tests, forbidden names: no texts for a writer
SKIP_SRC = re.compile(r"(^|/)(test_[^/]*|no_label\.py|fold\.py|telugu_villages\.json|telugu_names\.py|headquarters\.json|aliases\.psv|seeds\.json|also\.json|states\.py|units\.py|search_index\.py|"
                      r"near\.py|news\.py|places_pool\.py|along\.py|towns\.py|river_points\.json|river_setup\.py|advice_proof\.json)$|^(telugu|names)/|^live/places\.py$|^safety/districts\.py$|^reach/places\.py$|/(work|__pycache__)/")
# in these only names of places and people's shops stand; they are not listed (but a changed name of a project or sight is changed there too)
NAMES_OUT = re.compile(r"^(units|names|search|ask|towns|report/area|play/school|safety/district|travel/along)/")
NAMES_KEY = re.compile(r"\.(farthest|kinds|places)\b.*\[\d+\]$|\.(hq|near|airports)\b|(^|\.)also\b|^\.districts\[\]\.te$")
# which part of out/ a pipeline folder writes: pieces of joined texts are only looked for there
WRITES = {"changes": ("changes/",), "projects": ("projects/", "problems/", "tours/", "stats/extra/projects.json"), "stats": ("stats/",), "reach": ("reach/", "stats/extra/"), "safety": ("safety/",),
          "play": ("play/", "tours/"), "travel": ("travel/",), "roof": ("roof/", "stats/extra/roof.json"), "space": ("space/", "stats/extra/night_lights.json"), "report": ("report/",), "towns": ("towns/",)}
SKIP_WAY = re.compile(r"^live/common\.py#\.to_te|^safety/past\.py#\.HEAT|^live/feeds/sea\.py#\.COAST|^stats/build\.py#\.TE\.|^play/school\.py#\.TE\.")
WHERE = [  # part of the id, where a visitor sees it, group of writers
    ("safety/base.py", "Safety card: emergency numbers and advice", "safety"), ("safety/past.py", "Safety card of a place: past floods, cyclones, droughts", "safety"),
    ("safety/", "Safety: tracks of cyclones, method", "safety"), ("live/feeds/alerts", "Live warnings", "safety"), ("live/feeds/cyclones", "Live cyclone card", "safety"), ("live/feeds/sea", "Live card of sea and waves", "safety"),
    ("live/feeds/quakes", "Live earthquakes", "safety"), ("live/", "Live cards", "rest"), ("projects/problems.py", "Problems: card and rule", "problems"), ("out/problems", "Problems: card and rule", "problems"),
    ("projects/tours.py", "Tours over the projects", "sights-tours"), ("projects/telugu", "Name of a project", "project-names"), ("projects/data/groups", "Name of a group of projects", "project-names"),
    ("projects/data/done_ap", "Name of a completed project", "project-names"), ("projects/derive.py", "Numbers of projects per district; lists of projects", "metrics"),
    ("projects/", "Project card: today, future, dates, what sources disagree on", "projects"), ("out/projects/index", "Name of a project", "project-names"), ("out/projects", "Project card: today, future, dates, what sources disagree on", "projects"),
    ("stats/", "Numbers of a place: label, period, note", "metrics"), ("out/stats", "Numbers of a place: label, period, note", "metrics"),
    ("reach/", "How long to hospital, school, station: label, method, finding", "metrics"), ("roof/", "Solar roof: prices, subsidy, method", "metrics"), ("space/lights", "Numbers of a place: light at night", "metrics"),
    ("play/tours", "Guided tours", "sights-tours"), ("out/tours", "Guided tours", "sights-tours"), ("play/", "Quiz of places and facts", "sights-tours"), ("out/play", "Quiz of places and facts", "sights-tours"),
    ("travel/sights", "Sights: name and sentence", "sights-tours"), ("travel/", "Travel: trips, limits", "sights-tours"), ("out/travel", "Travel: sights, trips, limits", "sights-tours"),
    ("out/roof", "Solar roof: prices, subsidy, method", "metrics"), ("out/reach", "How long to hospital, school, station", "metrics"), ("out/safety", "Safety card", "safety"), ("out/report", "Report a problem: offices", "rest"),
    ("changes/", "What changed: month list and RSS feed", "rest"), ("out/changes", "What changed: month list and RSS feed", "rest"), ("pages/", "Text page of a village, mandal, district or town", "rest"),
    ("open/", "Page of open data and trust", "rest"), ("report/", "Report a problem: offices", "rest"), ("space/", "Change seen by satellites", "rest"), ("out/space", "Change seen by satellites", "rest")]
GROUPS = ["safety", "metrics", "problems", "projects", "project-names", "sights-tours", "rest"]
# health, danger and money inside other parts belong to the first writer too
DANGER = re.compile(r"\b(danger|warning|emergency|call 1\d\d|108|112|subsid\w+|scam|fraud)\b", re.I)


class Text:
    """One literal: `toks` = [(letter or {hole}, start in the file, end in the file)]."""
    __slots__ = ("file", "way", "en", "te", "toks", "holes", "kind", "end", "id", "quote", "piece")

    def __init__(self, file, way, en, toks, kind, holes=(), end=None, quote='"', piece=False):
        self.file, self.way, self.en, self.toks, self.kind, self.holes, self.end, self.quote, self.piece = file, way, en, toks, kind, list(holes), end, quote, piece
        self.te = "".join(t[0] for t in toks)

    def raw(self, text):
        """New letters as they must stand in the file."""
        if self.kind == "json": return json.dumps(text, ensure_ascii=False)[1:-1]
        if self.kind == "xml": return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if self.kind == "field":
            if re.search(r"[|\t\n]", text): raise ValueError("a field cannot hold | , tab or a new line")
            return text
        text = text.replace("\\", "\\\\").replace("\n", "\\n").replace(self.quote[0], "\\" + self.quote[0])
        return text.replace("{", "{{").replace("}", "}}") if self.kind == "fstring" else text

    def edits(self, new, src):
        """The smallest change of the file that turns the old text into the new one."""
        old = [t[0] for t in self.toks]
        if self.holes:
            names = [h for h, _ in self.holes]
            want = [p for p in re.split("(" + "|".join(map(re.escape, names)) + ")", new) if p]
            new = [x for p in want for x in ([p] if p in names else p)]
            at = {t[0]: src[t[1]:t[2]] for t in self.toks if t[0] in names}
        else: new, at = list(new), {}
        a = 0
        while a < min(len(old), len(new)) and old[a] == new[a]: a += 1
        b = 0
        while b < min(len(old), len(new)) - a and old[-1 - b] == new[-1 - b]: b += 1
        mid = "".join(at[x] if x in at else self.raw(x) for x in new[a:len(new) - b])
        if a == len(old) - b:                                    # only new letters
            i = self.toks[a - 1][2] if a else self.toks[0][1]
            return (i, i, mid)
        i, j = self.toks[a][1], self.toks[len(old) - b - 1][2]
        return (i, j, mid)


# ---------- JSON
STR = re.compile(r'"((?:[^"\\]|\\.)*)"|[{}\[\],:]')
ESC = re.compile(r"\\u([0-9a-fA-F]{4})|\\(.)", re.S)
J = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f"}


def letters_of(raw, start, py=False, fstring=False):
    """[(letter, start, end)] of a raw piece of source code."""
    if "\\" not in raw and not fstring: return [(c, start + i, start + i + 1) for i, c in enumerate(raw)]
    out, i = [], 0
    while i < len(raw):
        c = raw[i]
        if c == "\\":
            m = ESC.match(raw, i); n = m.end()
            if m[1]: ch = chr(int(m[1], 16))
            elif py and m[2] == "\n": i = n; continue
            elif m[2] in J: ch = J[m[2]]
            elif py and m[2] == "x": ch, n = chr(int(raw[i + 2:i + 4], 16)), i + 4
            elif m[2] in "\"'\\/": ch = m[2]
            else: out.append(("\\", start + i, start + i + 1)); i += 1; continue
            out.append((ch, start + i, start + n)); i = n
        elif fstring and raw[i:i + 2] in ("{{", "}}"): out.append((c, start + i, start + i + 2)); i += 2
        else: out.append((c, start + i, start + i + 1)); i += 1
    return out


def json_texts(src, file):
    """Every Telugu string value with its way and the English beside it."""
    stack, found = [], []           # a frame: [kind, key, number, texts by key, ways of the Telugu texts]
    value = lambda m: json.loads(m[0]) if "\\" in m[0] else m[1]

    def way():
        w = ""
        for f in stack: w += f".{f[1]}" if f[0] == "{" else f"[{f[2]}]"
        return w

    def close():
        kind, _, _, texts, mine = stack.pop()
        ident = texts.get("id") if kind == "{" else None
        for k, w, m in mine:
            if kind == "{":
                en = texts.get("en") if k == "te" else texts.get(k[:-3] + "_en", texts.get(k[:-3])) if k.endswith("_te") else None
            else: en = texts.get(k - 1) if isinstance(k, int) and not TE.search(texts.get(k - 1, "")) else None
            found.append((w, en, m))

    expect_key = False
    last = None
    for m in STR.finditer(src):
        c = m[0]
        if c[0] == '"':
            f = stack[-1] if stack else None
            if f and f[0] == "{" and expect_key: f[1] = value(m); expect_key = False; continue
            if f is None: continue
            k = f[1] if f[0] == "{" else f[2]
            v = value(m); f[3][k] = v
            if TE.search(v): f[4].append((k, way(), m))
        elif c in "{[": stack.append([c, "", 0, {}, []]); expect_key = c == "{"
        elif c in "}]": close(); expect_key = False
        elif c == ",":
            f = stack[-1]
            if f[0] == "{": expect_key = True
            else: f[2] += 1
    found.sort(key=lambda x: x[2].start())
    return [Text(file, w, en, letters_of(m[1], m.start() + 1), "json") for w, en, m in found]


def xml_texts(src, file):
    return [Text(file, f".{i}", None, letters_of(m[1], m.start(1)), "xml") for i, m in enumerate(re.finditer(r">([^<>]+)<", src)) if TE.search(m[1])]


# ---------- tables
COLUMNS = {"sights.psv": ("|", [(2, 3), (4, 5)]), "telugu_names.tsv": ("\t", [(2, 1)]), "done_ap.tsv": ("\t", [(2, 3)]), "telugu_list.tsv": ("\t", [(0, 1)])}


def table_texts(src, file):
    sep, pairs = COLUMNS[Path(file).name]
    out, at = [], 0
    for line in src.split("\n"):
        f = line.split(sep)
        if not line.startswith("#"):
            for e, t in pairs:
                if len(f) > max(e, t) and TE.search(f[t]):
                    s = at + sum(len(x) + 1 for x in f[:t])
                    out.append(Text(file, f"{re.sub(r'^p:', '', f[0])}.{t}", f[e], letters_of(f[t].replace("\\", "\\"), s) if "\\" not in f[t] else [(c, s + i, s + i + 1) for i, c in enumerate(f[t])], "field"))
        at += len(line) + 1
    return out


# ---------- Python
def literals(src):
    """Every string literal, joined pieces as one: {(line, column): (tokens, holes, end, quote, is f-string, is raw)}; also those inside the holes."""
    starts = [0]
    for l in src.split("\n"): starts.append(starts[-1] + len(l) + 1)
    pos = lambda p: starts[p[0] - 1] + p[1]
    toks = [t for t in tokenize.generate_tokens(io.StringIO(src).readline) if t.type not in (tokenize.NL, tokenize.COMMENT)]
    out = {}

    def one(i):
        """The literal that begins at token i, and the token after it."""
        parts, holes, begin, f_any, raw_any, quote = [], [], toks[i].start, False, False, None
        while i < len(toks) and toks[i].type in (tokenize.STRING, tokenize.FSTRING_START):
            t = toks[i]
            m = re.match(r"([a-zA-Z]*)('''|\"\"\"|'|\")", t.string)
            raw = "r" in m[1].lower(); raw_any |= raw; quote = quote or m[2]
            a = pos(t.start) + m.end()
            if t.type == tokenize.STRING:
                b = pos(t.end) - len(m[2])
                parts += [(c, a + k, a + k + 1) for k, c in enumerate(src[a:b])] if raw else letters_of(src[a:b], a, py=True)
                i += 1; continue
            f_any = True; i += 1; cur = a
            while toks[i].type != tokenize.FSTRING_END:
                if toks[i].type == tokenize.OP and toks[i].string == "{":
                    s = pos(toks[i].start); parts += letters_of(src[cur:s], cur, py=not raw, fstring=True)
                    depth, i = 1, i + 1
                    while depth:
                        if toks[i].type in (tokenize.STRING, tokenize.FSTRING_START): i = one(i); continue
                        if toks[i].type == tokenize.OP: depth += {"{": 1, "}": -1}.get(toks[i].string, 0)
                        i += 1
                    cur = pos(toks[i - 1].end); name = "{%d}" % len(holes)
                    holes.append((name, src[s + 1:cur - 1])); parts.append((name, s, cur))
                else: i += 1
            e = pos(toks[i].start); parts += letters_of(src[cur:e], cur, py=not raw, fstring=True); i += 1
        out[begin] = (parts, holes, pos(toks[i - 1].end), quote, f_any, raw_any)
        return i

    i = 0
    while i < len(toks): i = one(i) if toks[i].type in (tokenize.STRING, tokenize.FSTRING_START) else i + 1
    return out


def python_texts(src, file):
    lits, tree, lines = literals(src), ast.parse(src), src.split("\n")
    at = lambda n: (n.lineno, len(lines[n.lineno - 1].encode()[:n.col_offset].decode()))
    is_str = lambda n: isinstance(n, ast.JoinedStr) or isinstance(n, ast.Constant) and isinstance(n.value, str)
    done, out = set(), []

    def show(n):
        """An expression as a reader would see its text."""
        if is_str(n): return "".join(t[0] for t in lits[at(n)][0]) if at(n) in lits else ""
        if isinstance(n, ast.BinOp): return show(n.left) + show(n.right)
        if isinstance(n, ast.IfExp): return " / ".join(x for x in (show(n.body), show(n.orelse)) if x)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute): return show(n.func.value)
        return "{…}" if isinstance(n, (ast.Name, ast.Subscript, ast.Call)) else ""

    def inner(n): return [x for x in ast.walk(n) if is_str(x)]
    telugu = lambda n: n is not None and any(TE.search(show(x)) for x in inner(n))

    def add(n, way, en, piece=False):
        k = at(n)
        if k in done or k not in lits: return
        parts, holes, end, quote, f, raw = lits[k]
        done.add(k)
        if raw or not TE.search("".join(t[0] for t in parts)): return
        out.append(Text(file, way, (en or "").strip() or None, parts, "fstring" if f else "string", holes, end, quote, piece))

    def walk(n, way, en):
        """`en`: the English that belongs to everything below."""
        if is_str(n):
            add(n, way, en, en is not None)
            if isinstance(n, ast.JoinedStr):
                for v in n.values:
                    if isinstance(v, ast.FormattedValue): walk(v.value, way + ".in", en)
            return
        if isinstance(n, ast.Dict):
            keys = [k.value if isinstance(k, ast.Constant) else None for k in n.keys]
            of = dict(zip(keys, n.values))
            name = of["id"].value if isinstance(of.get("id"), ast.Constant) else None
            for i, (k, v) in enumerate(zip(keys, n.values)):
                w = way if k == "te" else f"{way}.{name or ''}{'.' if name else ''}{k if k is not None else i}"
                e = show(of["en"]) if k == "te" and "en" in of else None
                if is_str(v): add(v, w, e); walk(v, w, e)
                else: walk(v, w, e)
            return
        seq = n.elts if isinstance(n, (ast.Tuple, ast.List)) else n.args if isinstance(n, ast.Call) else None
        if seq is not None:
            if isinstance(n, ast.Call):
                name = getattr(n.func, "attr", getattr(n.func, "id", ""))
                if name in ("compile", "sub", "search", "match", "fullmatch", "endswith", "startswith"):
                    for x in seq:
                        for y in inner(x):
                            if name != "sub": done.add(at(y))
                walk(n.func, way, en)
                kw = {k.arg: k.value for k in n.keywords}
                for k, v in kw.items():
                    e = show(kw[k[:-3]]) if k and k.endswith("_te") and k[:-3] in kw else None
                    walk(v, f"{way}.{k}", e if e else en)
            texts = [is_str(x) or isinstance(x, (ast.BinOp, ast.IfExp)) for x in seq]
            t = [texts[i] and telugu(x) for i, x in enumerate(seq)]
            e_ = [texts[i] and not t[i] and bool(re.search("[A-Za-z]", show(x))) for i, x in enumerate(seq)]
            first = seq[0].value if len(seq) > 2 and isinstance(seq[0], ast.Constant) and isinstance(seq[0].value, str) and not TE.search(seq[0].value) and len(seq[0].value) < 40 else None
            for i, x in enumerate(seq):
                w = f"{way}.{first}.{i}" if first and i else f"{way}.{i}" if len(seq) > 1 else way
                e = None
                if t[i]:
                    a = i
                    while a and t[a - 1]: a -= 1
                    b = i
                    while b + 1 < len(seq) and t[b + 1]: b += 1
                    k = b - a + 1
                    before, after = i - k >= 0 and e_[i - k], i + k < len(seq) and e_[i + k]
                    if after and (file.startswith("pages/") or not before): e = show(seq[i + k])
                    elif before: e = show(seq[i - k])
                    elif i and e_[i - 1]: e = show(seq[i - 1])
                if is_str(x) and e: add(x, w, e)
                walk(x, w, e or en)
            return
        for name, v in ast.iter_fields(n):
            if isinstance(v, ast.AST): walk(v, way, en)
            elif isinstance(v, list): body(v, way, en)

    def target(s):
        if isinstance(s, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            t = s.targets[0] if isinstance(s, ast.Assign) else s.target
            return getattr(t, "id", ""), s.value
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and isinstance(s.value.func, ast.Attribute): return getattr(s.value.func.value, "id", ""), s.value.args[0] if s.value.args else None
        return "", None

    def body(v, way, en):
        for i, s in enumerate(v):
            if not isinstance(s, ast.AST): continue
            w, e = way, en
            if isinstance(s, (ast.FunctionDef, ast.ClassDef)): w = f"{way}.{s.name}"
            elif isinstance(s, ast.Expr) and is_str(s.value): continue                     # a docstring
            else:
                name, val = target(s)
                if name: w = f"{way}.{name}"
                if name in ("te", "te2", "te_text") or name.endswith("_te"):
                    for o in (i + 1, i - 1):
                        if 0 <= o < len(v):
                            n2, v2 = target(v[o])
                            if n2 in ("e", "en") or n2 and n2 == name[:-3]: e = show(v2) if not isinstance(v2, ast.List) else " / ".join(map(show, v2.elts)); break
            walk(s, w, e)

    body(tree.body, "", None)
    return out


# ---------- the sources and out/
def sources():
    out = []
    for p in sorted(PIPES.rglob("*")):
        f = p.relative_to(PIPES).as_posix()
        if p.suffix not in (".py", ".json", ".psv", ".tsv") or SKIP_SRC.search(f): continue
        src = p.read_bytes().decode("utf-8")
        if not TE.search(src): continue
        if p.suffix == ".json": out += [t for t in json_texts(src, f) if not (f == "projects/data/opened_2026-12-23.json" and letters(t.te) > len(t.te))]
        elif p.suffix == ".py": out += python_texts(src, f)
        elif p.name in COLUMNS: out += table_texts(src, f)
        else: print("not read:", f, file=sys.stderr)
    seen, cards = Counter(), {}
    for t in out:
        if t.en is None and t.file == "projects/data/opened_te.json":                 # its English stands on the card of the project
            _, slug, key = t.way.split(".", 2)
            p = OUT / f"projects/item/{slug}.json"
            if slug not in cards: cards[slug] = json.loads(p.read_text("utf-8")) if p.exists() else {}
            c = cards[slug].get(key)
            if isinstance(c, dict) and c.get("te") == t.te: t.en = c.get("en")
        if t.file == "projects/data/te_lines.json": t.en = t.way[1:]                   # {English: Telugu}
        t.id = f"data:{t.file}#{t.way.lstrip('.') or 'text'}"; seen[t.id] += 1
        if seen[t.id] > 1: t.id += f"~{seen[t.id]}"
    return out


def out_files(names=False):
    for p in sorted(OUT.rglob("*")):
        f = p.relative_to(OUT).as_posix()
        if p.suffix not in (".json", ".geojson", ".xml") or not names and NAMES_OUT.search(f): continue
        src = p.read_bytes().decode("utf-8")
        if TE.search(src): yield p, f, src


def plain_way(w): return re.sub(r"\[\d+\]", "[]", w) if not re.search(r"\[\d+\]\[\d+\]$", w) else re.sub(r"\[\d+\](?=.*\[)", "[]", w)


class Atlas:
    """The pieces of the sources, and which piece stands where in a text of out/."""

    def __init__(self):
        self.src = sources()
        self.exact, self.open = defaultdict(list), defaultdict(list)
        for t in self.src:
            self.exact[plain(t.te)].append(t)
            pieces = [x for x in HOLE.split(plain(t.te)) if x]
            if not pieces or letters(t.te) < 4: continue
            t.piece = True
            names = HOLE.findall(t.te)
            self.open[t.file.split("/")[0]].append((sum(map(len, pieces)), max(pieces, key=len), self.pattern(t.te), names, t))
        for v in self.open.values(): v.sort(key=lambda x: -x[0])
        self.memo = {}

    @staticmethod
    def pattern(te):
        """The text with its values left open; the fixed parts are groups."""
        parts = HOLE.split(plain(te))
        return re.compile("(.*?)".join(f"({re.escape(p)})" if p else "()" for p in parts), re.S)

    def places(self, text, en, f):
        """[(piece of the sources, [spans of its fixed parts])] in a text of out/."""
        text = plain(text)
        key = (text, en, f.split("/")[0], f if f.startswith("stats/extra") else "")
        if key in self.memo: return self.memo[key]
        same = [t for t in self.exact.get(text, ()) if not t.holes]
        if same:
            best = [t for t in same if t.en == en] or [t for t in same if t.en is None] or [t for t in same if any(f.startswith(x) for x in WRITES.get(t.file.split("/")[0], ()))] or (same if not en else [])
            res = [(t, [(0, len(text))]) for t in best[:1]]          # one is enough: equal pairs are one entry
            if res: self.memo[key] = res; return res
        res, taken = [], []
        for folder, parts in WRITES.items():
            if not f.startswith(parts): continue
            for _, longest, rx, names, t in self.open.get(folder, ()):
                if longest not in text: continue
                full = rx.fullmatch(text)
                ms = [full] if full else list(rx.finditer(text)) if letters(HOLE.sub("", t.te)) >= 8 else []
                for m in ms:
                    spans = [m.span(2 * i + 1) for i in range(len(names) + 1)]
                    if any(max(m.span(2 * i + 2)[1] - m.span(2 * i + 2)[0], 0) > 400 for i in range(len(names))): continue
                    real = [s for s in spans if s[0] < s[1]]
                    if any(a < d and c < b for a, b in real for c, d in taken): continue
                    held = lambda i: any(a <= i < b for a, b in taken)
                    word = lambda i, k: 0 < i < len(text) and TE.match(text[i - 1]) and TE.match(text[i]) and not held(k)
                    if not full and letters(t.te) < 20 and (word(real[0][0], real[0][0] - 1) or word(real[-1][1], real[-1][1])): continue   # in the middle of a word
                    taken += real; res.append((t, spans))
        self.memo[key] = res
        return res

    def entries(self):
        """The list for the writers: every pair once, and the texts of out/ that no source holds."""
        if hasattr(self, "_entries"): return self._entries
        seen, joined, lone, english = defaultdict(set), {}, {}, defaultdict(set)
        for p, f, src in out_files():
            for t in (xml_texts if p.suffix == ".xml" else json_texts)(src, f):
                if NAMES_KEY.search(t.way) and not f.startswith("tours/") and not re.search(r"\.(text|name|label|finding|method|note)\b[^\[]*$", t.way) or re.search(r"\.near\.te$", t.way): continue
                if letters(t.te) < 2: continue
                hits = self.places(t.te, t.en, f)
                part = re.sub(r"/[^/]*$", "/*", f) if f.startswith(("projects/item/", "changes/", "stats/unit/", "problems/")) else f
                for h, _ in hits:
                    seen[h.en, h.te].add(part)
                    if h.en is None and t.en and h.te == t.te: english[h.te].add(t.en)
                    if h.te != t.te: joined.setdefault(id(h), (t.en, t.te))
                if not hits and p.suffix != ".xml" and not re.search(r"^stats/unit/.*\.name\.te$", f + t.way): lone.setdefault((t.en, t.te), []).append((f, t.way))
        out, index = [], {}
        units = {(n.get("en"), n["te"]) for p in [*(OUT / "units").glob("*.json"), *(OUT / "units/villages").glob("*.json")] for u in json.loads(p.read_text("utf-8")).get("units", ()) for n in [u["name"]] if n.get("te")}
        names = {te for _, te in units}
        is_place = lambda en, te: (en, te) in units or not en and te in names
        for t in self.src:
            shown = seen[t.en, t.te]
            if t.en is None and english[t.te]: t.en = sorted(english[t.te])[0]
            if letters(t.te) < 3 and not t.en or is_place(t.en, t.te) or SKIP_WAY.search(f"{t.file}#{t.way}"): continue
            if t.file.startswith("projects/data/opened") and not shown: continue                # overtaken by a text of own.py or opened.py: nobody sees it
            if t.en is None and re.search(r"\.[A-Za-z][A-Za-z ,&]+$", t.way) and not t.way.endswith(".in"): t.en = t.way.rsplit(".", 1)[1].replace("_", " ")
            k = (t.en, t.te)
            if k in index:
                e = index[k]
                if t.id not in e["ids"]: e["ids"].append(t.id); e["src"] = sorted({*e["src"], "pipelines/" + t.file}); e["out"] = sorted({*e["out"], *shown})
                e["texts"].append(t); continue
            index[k] = e = {"id": t.id, "en": t.en, "te": t.te, "src": ["pipelines/" + t.file], "out": sorted(shown), "ids": [t.id], "texts": [t]}
            if t.holes: e["holes"] = {h: re.sub(r"\s+", " ", c)[:90] for h, c in t.holes}
            if id(t) in joined: e["example"] = joined[id(t)]
            out.append(e)
        for (en, te), places in lone.items():
            f, w = places[0]
            if is_place(en, te) or f == "travel/places.json" or ".picture." in w: continue
            i = f"data:out/{f}#{w.lstrip('.')}"
            out.append({"id": i, "en": en, "te": te, "src": [], "out": sorted({x for x, _ in places})[:12], "ids": [i], "texts": []})
        for e in out:
            key = e["id"][5:]
            e["where"], e["group"] = next(((w, g) for k, w, g in WHERE if key.startswith(k)), ("", "rest"))
            if key.startswith("projects/") and (".name" in key or "/telugu_names.tsv" in key or re.search(r"opened\.py#(NAME|NEW_NAME|ALSO)", key)): e["where"], e["group"] = "Name of a project", "project-names"
            if e["group"] in ("metrics", "problems", "projects") and e["en"] and DANGER.search(e["en"]) and len(e["en"]) > 25 and e["group"] != "projects": e["group"] = "safety"
        self._entries = out
        return out


def cmd_list():
    a = Atlas(); rows = []
    for e in a.entries():
        r = {k: e[k] for k in ("id", "en", "te", "where", "src", "group")}
        if not e["src"]: r["out"] = e["out"]
        for k in ("holes",): r |= {k: e[k]} if k in e else {}
        if "example" in e: r["example"] = {"en": e["example"][0], "te": e["example"][1]}
        rows.append(r)
    (HERE / "texts.json").write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n", "utf-8")
    work = HERE / "work"; work.mkdir(exist_ok=True)
    for old in work.glob("*.json"): old.unlink()
    print(f"{'file':<24}{'texts':>7}{'Telugu letters':>16}")
    for g in GROUPS:
        parts, n = [[]], 0
        for r in (x for x in rows if x["group"] == g):
            k = letters(r["te"])
            if parts[-1] and (len(parts[-1]) >= 800 or n + k > 30000): parts.append([]); n = 0
            parts[-1].append(r); n += k
        for i, p in enumerate(parts, 1):
            name = g if len(parts) == 1 else f"{g}-{i}"
            (work / f"{name}.json").write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in p) + "\n]\n", "utf-8")
            print(f"{name:<24}{len(p):>7}{sum(letters(r['te']) for r in p):>16}")
    print(f"{'all':<24}{len(rows):>7}{sum(letters(r['te']) for r in rows):>16}")
    print("without English:", sum(not r["en"] for r in rows), " only in out/:", sum(not r["src"] for r in rows))


def write(p, src, edits):
    """Puts the edits into a file; answers those that overlap."""
    last, bad = len(src) + 1, []
    for (i, j, new), who in sorted(edits, key=lambda x: (-x[0][0], -x[0][1])):
        if j > last: bad.append(who); continue
        src = src[:i] + new + src[j:]; last = i
    p.write_bytes(src.encode("utf-8"))
    return bad


def new_value(text, hits, wanted):
    """The text of out/ with the better pieces; None if a piece cannot be put in."""
    cuts, fixed = [], "\u00a0" in text
    for t, spans in hits:
        if id(t) not in wanted: continue
        te = wanted[id(t)]
        if fixed: te = te.replace("₹ ", "₹\u00a0")
        old, new = HOLE.findall(t.te), HOLE.findall(te)
        if old == new: cuts += [(a, b, p) for (a, b), p in zip(spans, HOLE.split(te))]
        elif len(set(old)) == len(old):                          # the values stand in another order
            vals = {h: text[spans[i][1]:spans[i + 1][0]] for i, h in enumerate(old)}
            if (HOLE.match(t.te) or t.te.endswith("}")) and not (spans[0][0] == 0 and spans[-1][1] == len(text)): return None
            cuts.append((spans[0][0], spans[-1][1], HOLE.sub(lambda m: vals[m[0]], te)))
        else: return None
    for a, b, p in sorted(cuts, reverse=True): text = text[:a] + p + text[b:]
    return text


def cmd_apply(path, record=True):
    fixes = json.loads(Path(path).read_text("utf-8"))
    a = Atlas(); entries = a.entries()
    by_id = {i: e for e in entries for i in e["ids"]}
    by_pair = {(e["en"], e["te"]): e for e in entries}
    refused, wanted, lone, done, look, same = [], {}, {}, [], [], 0
    for f in fixes:
        e = by_id.get(f["id"])
        if e is None or "was" in f and e["te"] not in (f["was"], f["te"]): e = by_pair.get((f.get("en"), f.get("was")), e) if "en" in f else e
        if e is None: refused.append((f["id"], "no such text")); continue
        te = f.get("te") or ""
        if te == e["te"]: same += 1; continue
        if "was" in f and f["was"] != e["te"]: refused.append((f["id"], f"changed since: {e['te']}")); continue
        if not TE.search(te): refused.append((f["id"], "no Telugu in the new text")); continue
        if sorted(HOLE.findall(te)) != sorted(HOLE.findall(e["te"])): refused.append((f["id"], f"the places for values differ: {HOLE.findall(e['te'])} before, {HOLE.findall(te)} now")); continue
        if re.search(r"[\x00-\x1f]", te) and not re.search(r"[\x00-\x1f]", e["te"]): refused.append((f["id"], "a sign of control in the new text")); continue
        nums = lambda s: Counter(re.findall(r"\d+(?:[.,]\d+)*", HOLE.sub("", s)))
        if nums(te) != nums(e["te"]): look.append((f["id"], f"numbers differ: {dict(nums(e['te']) - nums(te))} -> {dict(nums(te) - nums(e['te']))}"))
        e["new"], e["why"] = te, f.get("why", "")
        for t in e["texts"]: wanted[id(t)] = te
        if not e["texts"]: lone[(e["en"], e["te"])] = te
        done.append(e)
    # the sources
    files = defaultdict(list)
    for e in done:
        for t in e["texts"]: files[t.file].append((t, e))
    for f, list_ in files.items():
        p = PIPES / f; src = p.read_bytes().decode("utf-8"); edits = []
        for t, e in list_:
            try: edits.append((t.edits(e["new"], src), e["id"]))
            except ValueError as x: refused.append((e["id"], str(x)))
        for who in write(p, src, edits): refused.append((who, "stands inside another text that was changed too: run again"))
        if f.endswith(".py"): ast.parse(p.read_text("utf-8"))
    # the proof of the safety advice repeats the sentences of safety/base.py
    exact = {(e["en"], e["te"]): e["new"] for e in done if not HOLE.search(e["te"])}
    named = {(e["en"], e["te"]): e["new"] for e in done if not HOLE.search(e["te"]) and not any(t.file.startswith("changes/") for t in e["texts"])}   # the pieces of changes/ are found as pieces
    proof = PIPES / "safety/advice_proof.json"
    if proof.exists():
        src = proof.read_bytes().decode("utf-8")
        ed = [(t.edits(exact[t.en, t.te], src), "") for t in json_texts(src, "safety/advice_proof.json") if (t.en, t.te) in exact]
        if ed: write(proof, src, ed)
    # out/
    count, open_, moved = Counter(), [], {}
    needles = {max(HOLE.split(e["te"]), key=len) for e in done}
    needles = {json.dumps(n, ensure_ascii=False)[1:-1] for n in needles}
    finder = re.compile("|".join(map(re.escape, sorted(needles, key=len, reverse=True)))) if needles else None
    for p, f, src in out_files(names=True) if finder else ():
        if NAMES_OUT.search(f) and not f.startswith("search/"): continue
        if "\\u0c" not in src and not finder.search(src): continue
        edits = []
        for t in (xml_texts if p.suffix == ".xml" else json_texts)(src, f):
            if f.startswith("search/"): new = exact.get((t.en, t.te)); hits = ()
            else:
                new = lone.get((t.en, t.te)); hits = a.places(t.te, t.en, f) if new is None else ()
                if new is None and any(id(h) in wanted for h, _ in hits):
                    new = new_value(t.te, hits, wanted)
                    if new is None: open_.append((f, t.way, t.te)); continue
            if p.suffix == ".xml": new = in_feed(new or t.te, named) or new
            if new is not None and new != t.te: edits.append((t.edits(new, src), t.way)); count[f.split("/")[0]] += 1; moved |= {t.te: new} if f.startswith("search/") else {}
        if edits: write(p, src, edits)
    if moved: search_again(moved)
    if record and done: keep(done)
    print(json.dumps({"changed": len(done), "already so": same, "refused": refused, "places in out": dict(count), "to be built again": open_[:50], "please look": look}, ensure_ascii=False, indent=1))
    return refused


def in_feed(text, exact):
    """A feed names projects inside a longer text; the longest name first."""
    names = in_feed.names.setdefault(id(exact), {te: new for (_, te), new in exact.items() if letters(te) >= 8})
    if not names: return None
    rx = in_feed.rx.setdefault(id(exact), re.compile("|".join(map(re.escape, sorted(names, key=len, reverse=True)))))
    new = rx.sub(lambda m: names[m[0]], text)
    return new if new != text else None


in_feed.names, in_feed.rx = {}, {}


def search_again(moved):
    """A changed name in the search files: its sound key in the test cases, and its row in the file of a new first sound."""
    from pipelines.base.fold import fold
    folder, dump = OUT / "search", lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    p = folder / "fold_test.json"; cases = json.loads(p.read_text("utf-8")); new = set(moved.values())
    if any(c[0] in new for c in cases["cases"]): p.write_text(dump({"cases": [[n, fold(n)] if n in new else [n, k] for n, k in cases["cases"]]}), "utf-8")
    rows = {}
    for q in (folder / "id").glob("*.json"):
        s = q.read_text("utf-8")
        for r in json.loads(s)["rows"]:
            if len(r) > 2 and r[2] in new: rows[r[0]] = r
    for r in rows.values():
        for w in fold(r[2]).split()[:1]:
            q = folder / f"{w[:2]}.json"
            if len(w) < 2: continue
            have = json.loads(q.read_text("utf-8"))["rows"] if q.exists() else []
            if not any(x[0] == r[0] for x in have): q.write_text(dump({"rows": sorted(have + [r], key=lambda x: (x[5], x[1]))}), "utf-8")


def keep(done):
    """fixes.json: what stood there first and what stands there now."""
    p = HERE / "fixes.json"; old = json.loads(p.read_text("utf-8")) if p.exists() else []
    for e in done:
        mine = next((x for x in old if x["id"] in e["ids"] and e["te"] in (x["te"], x["was"])), None)
        if mine is None: old.append({"id": e["id"], "en": e["en"], "was": e["te"], "te": e["new"], **({"why": e["why"]} if e["why"] else {})})
        elif mine["was"] == e["new"]: old.remove(mine)
        else: mine["te"] = e["new"]; mine |= {"why": e["why"]} if e["why"] else {}
    p.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in old) + "\n]\n" if old else "[]\n", "utf-8")


def cmd_check():
    p = HERE / "fixes.json"; fixes = json.loads(p.read_text("utf-8")) if p.exists() else []
    a = Atlas(); entries = a.entries(); by_id = {i: e for e in entries for i in e["ids"]}; pairs = {(e["en"], e["te"]) for e in entries}
    back = [f for f in fixes if (f["en"], f["was"]) in pairs or by_id.get(f["id"], {}).get("te") == f["was"]]
    gone = [f for f in fixes if f not in back and (f["en"], f["te"]) not in pairs and by_id.get(f["id"], {}).get("te") != f["te"]]
    # pieces of joined texts in out/ that still carry the old words
    old = [(f, Atlas.pattern(f["was"]), max(HOLE.split(f["was"]), key=len)) for f in fixes if letters(HOLE.sub("", f["was"])) >= 8 and f["was"] not in f["te"]]
    for q, name, src in out_files() if old else ():
        for f, rx, longest in old:
            if f in back or longest not in src: continue
            if any((t.en, t.te) == (f["en"], f["was"]) or HOLE.search(f["was"]) and rx.fullmatch(t.te) and not Atlas.pattern(f["te"]).fullmatch(t.te) for t in (xml_texts if q.suffix == ".xml" else json_texts)(src, name)): back.append(f)
    for f in back: print("old text is back:", f["id"], "|", f["was"][:80])
    for f in gone: print("text is no longer there (changed or removed in its source):", f["id"], "|", f["te"][:80])
    print(len(fixes), "corrections,", len(back), "came back,", len(gone), "no longer found." + (" Cure: python -m pipelines.telugu.texts apply pipelines/telugu/fixes.json" if back else ""))
    return bool(back)


def cmd_words(glossary, part=""):
    """The column "not" of the list of words, and passives."""
    bad = []
    for line in Path(glossary).read_text("utf-8").split("\n"):
        c = [x.strip() for x in line.split("|")]
        if len(c) >= 6 and TE.search(c[3]): bad += [(w.strip(), c[2]) for w in c[3].split(",") if w.strip()]
    n = 0
    for e in Atlas().entries():
        if part and part not in (e["group"], e["id"]) and part not in e["id"]: continue
        hits = [f"{w} -> {good}" for w, good in bad if re.search(rf"(?<![\u0c00-\u0c7f]){re.escape(w[:-1])}(?![\u0c00-\u0c7f\u200c])" if w.endswith(".") else re.escape(w), e["te"])]
        if re.search("బడ(?:ు|ి|ా|్డ|ే)", e["te"]) and not re.search("పెట్టుబడ|బడి", e["te"]): hits.append("passive")
        if hits: n += 1; print(e["id"], "|", e["te"][:90], "|", "; ".join(hits))
    print(n, "texts")


def main(argv):
    cmd = argv[0] if argv else ""
    if cmd == "list": cmd_list()
    elif cmd == "apply" and len(argv) > 1: return bool(cmd_apply(argv[1]))
    elif cmd == "refresh" and len(argv) > 1: cmd_refresh(argv[1])
    elif cmd == "check": return cmd_check()
    elif cmd == "words" and len(argv) > 1: cmd_words(*argv[1:3])
    else: print(__doc__); return 2
    return 0


def cmd_refresh(path):
    """The source has the better text already, but out/ was built before it (after a join): old texts of FIXES that still stand in out/ are replaced
    by what the source says now. Whole values, with values in {holes} kept; long pieces also inside a longer value. Nothing else is touched."""
    a = Atlas(); entries = a.entries(); by_id = {i: e for e in entries for i in e["ids"] if e["texts"]}
    whole, inside, open_ = {}, {}, []
    for f in json.loads(Path(path).read_text("utf-8")):
        e = by_id.get(f["id"])
        if e is None or f["was"] == e["te"] or sorted(HOLE.findall(f["was"])) != sorted(HOLE.findall(e["te"])): continue
        folders = WRITES.get(f["id"].split(":", 1)[1].split("/")[0], ())
        if HOLE.search(f["was"]):
            names = HOLE.findall(f["was"])
            if len(set(names)) == len(names) and letters(HOLE.sub("", f["was"])) > 12:
                like = lambda text: re.compile("(.+?)".join(map(re.escape, HOLE.split(plain(text)))), re.S)
                open_.append((like(f["was"]), names, e["te"], folders, like(e["te"])))
        else:
            whole[f.get("en"), plain(f["was"])] = e["te"]
            if len(f["was"]) >= 25: inside[plain(f["was"])] = (e["te"], folders)
    count, moved = Counter(), {}
    for p, f, src in out_files(names=True):
        if NAMES_OUT.search(f) and not f.startswith("search/") or p.suffix == ".xml": continue
        edits = []
        for t in json_texts(src, f):
            now = plain(t.te); new = whole.get((t.en, now))
            if f.startswith("search/"):
                if new: edits.append((t.edits(new, src), t.way)); count[f] += 1; moved[t.te] = new
                continue
            if new is None:
                for pattern, names, te, folders, present in open_:
                    if f.startswith(folders) and not present.fullmatch(now) and (m := pattern.fullmatch(now)): new = HOLE.sub(lambda h: dict(zip(names, m.groups()))[h[0]], te); break
            if new is None:
                new = now
                for old, (te, folders) in inside.items():
                    if old in new and plain(te) not in new and f.startswith(folders): new = new.replace(old, te)
            if new != now: edits.append((t.edits(new, src), t.way)); count[f] += 1
        if edits: write(p, src, edits)
    if moved: search_again(moved)
    print(sum(count.values()), "old texts replaced in", len(count), "files of out/:", dict(Counter(f.split("/")[0] for f in count.elements())))



if __name__ == "__main__": sys.exit(int(main(sys.argv[1:])))
