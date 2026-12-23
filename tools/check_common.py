"""Shared parts of the independent checks (check_*.py). Written by the checker, imports nothing from the builders' pipelines.

A finding has a level:  stop = law, privacy or a false fact; must not go public   soon = fix before the public start   small = polish
Findings never carry the thing that was found (a place, a name, an address, a key), only the file, the kind and a count.
"""
from __future__ import annotations
import csv, json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEVELS = ("stop", "soon", "small")


class Report:
    def __init__(self, check: str):
        self.check, self.rows, self.facts = check, Counter(), {}

    def add(self, level: str, file: object, what: str, n: int = 1) -> None:
        assert level in LEVELS
        self.rows[(level, str(file), what)] += n

    def note(self, key: str, value: object) -> None:
        """A measured number for the report, not a finding."""
        self.facts[key] = value

    def finish(self, out: str | None = None, fail_on: str = "stop", show: int = 60) -> int:
        order = sorted(self.rows.items(), key=lambda r: (LEVELS.index(r[0][0]), r[0][1], r[0][2]))
        print(f"== {self.check}")
        for k, v in self.facts.items():
            print(f"   {k}: {v}")
        # The same finding in many files of one folder is one line on the screen; the JSON report keeps every file.
        many, lines = {}, {}
        for (level, file, what), n in order:
            many.setdefault((level, str(Path(file).parent), what), []).append((file, n))
        for (level, folder, what), files in many.items():
            for file, n in files if len(files) < 4 else [(f"{folder}/ ({len(files)} files, first {Path(files[0][0]).name})", sum(n for _, n in files))]:
                lines[(level, file, what)] = n
        order_shown = sorted(lines.items(), key=lambda r: (LEVELS.index(r[0][0]), r[0][1], r[0][2]))
        for (level, file, what), n in order_shown[:show]:
            print(f"{level.upper():5} {file}: {what}" + (f"  ({n}x)" if n > 1 else ""))
        if len(order_shown) > show:
            print(f"      ... and {len(order_shown) - show} more lines (all of them are in the JSON report)")
        total = Counter()
        for (level, _, _), n in order:
            total[level] += n
        print(f"   {self.check}: " + ", ".join(f"{total[x]} {x}" for x in LEVELS))
        if out:
            p = Path(out); p.mkdir(parents=True, exist_ok=True)
            (p / f"{self.check}.json").write_text(json.dumps({"check": self.check, "facts": self.facts, "totals": dict(total), "findings": [
                {"level": a, "file": b, "what": c, "count": n} for (a, b, c), n in order]}, ensure_ascii=False, indent=1), "utf-8")
        bad = LEVELS[: LEVELS.index(fail_on) + 1] if fail_on in LEVELS else ()
        return 1 if any(total[x] for x in bad) else 0


def read_json(path: Path):
    return json.loads(path.read_text("utf-8")) if path.is_file() else None


def sources(root: Path = ROOT) -> dict[str, dict]:
    with (root / "sources.csv").open(encoding="utf-8", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def matrix(data: dict) -> dict[str, dict[str, float | None]]:
    """{metric: {unit: value}}. The contract does not say whether rows are units or metrics, so the lengths decide."""
    m, u, v = data["metrics"], data["units"], data["values"]
    if len(v) == len(u) and all(len(r) == len(m) for r in v):
        return {k: {x: v[j][i] for j, x in enumerate(u)} for i, k in enumerate(m)}
    if len(v) == len(m) and all(len(r) == len(u) for r in v):
        return {k: dict(zip(u, v[i])) for i, k in enumerate(m)}
    raise ValueError("matrix does not fit its own lists")


# ---- names that no map of India may show -------------------------------------------------------------------------
# The words come from rules/no_label.yaml. The additions are the checker's own: other spellings and Telugu/Hindi words
# for the same kinds of things. General words only, never a real place.
MORE = {
    "military": ["cantt", "airforce", "air base", "air-force", "defense research", "firing range", "naval base", "naval dockyard",
                 "నౌకాదళ", "నావికాదళ", "వైమానిక దళ", "సైనిక స్థావర", "కంటోన్మెంట్", "క్షిపణి", "नौसेना", "वायु सेना", "वायुसेना", "छावनी"],
    "radar": ["రాడార్", "रडार"], "nuclear": ["అణు విద్యుత్", "యురేనియం", "परमाणु", "यूरेनियम"], "space": ["అంతరిక్ష కేంద్ర", "अंतरिक्ष केंद्र"],
    "fuel_storage": ["petroleum storage", "strategic petroleum", "oil storage", "lpg plant"],
}
FRIENDS = re.compile(r"\bsalvation army\b|\bex[- ]?(?:army|military|navy)\b|\bmilitary (?:hotel|mess|restaurant)\b", re.I)
WORDY = ("military", "radar", "fuel_storage", "explosives", "nuclear", "space", "agencies")


class Labels:
    def __init__(self, root: Path = ROOT):
        import yaml
        self.rules = yaml.safe_load((root / "rules/no_label.yaml").read_text("utf-8"))
        self.groups = []
        for g in self.rules["groups"]:
            words = list(g.get("name_words", [])) + MORE.get(g["id"], [])
            rx = [r"(?<![a-z0-9])" + r"[\s_-]*".join(map(re.escape, w.split())) + r"(?![a-z0-9])" if w.isascii() else re.escape(w) for w in words]
            self.groups.append((g["id"], re.compile("|".join(rx), re.I) if rx else None, [re.compile(x) for x in g.get("name_regex", [])]))
        self.with_kind = [(g["id"], re.compile(w["name"]), re.compile(w.get("unless", r"(?!)")), set(w["kinds"])) for g in self.rules["groups"] for w in g.get("name_with_kind", [])]
        self.owner_ok = {e["name"] for e in self.rules.get("exceptions") or [] if e.get("owner_url")}

    def depends(self, text: str) -> bool:
        """True if the kind of the feature decides: a depot of buses is harmless, a depot on a works is not."""
        return any(w.search(text) and not no.search(text) for _, w, no, _ in self.with_kind)

    def hit(self, text: str, tags: dict | None = None) -> str | None:
        """Group id if a name is of a kind that may not be shown; with the attributes of the feature also names that only its kind forbids.
        Tells nothing about other context (see `forgiven`)."""
        if not text or text in self.owner_ok:
            return None
        text = FRIENDS.sub(" ", text)
        for gid, words, regex in self.groups:
            if (words and words.search(text)) or any(r.search(text) for r in regex):
                return gid
        kind = {str((tags or {}).get(k, "")).lower() for k in ("kind", "kind_detail", "k", "amenity", "shop", "class", "subclass")}
        return next((gid for gid, w, no, kinds in self.with_kind if kind & kinds and w.search(text) and not no.search(text)), None)


SETTLEMENT = {"city", "town", "village", "hamlet", "suburb", "neighbourhood", "quarter", "borough", "municipality", "state", "district"}


def forgiven(group: str, layer: str, tags: dict) -> bool:
    """The rule file lets settlements, roads and railway stations keep their name. Nothing forgives a store of fuel: an ordinary pump is never hit."""
    kind = {str(tags.get(k, "")).lower() for k in ("kind", "kind_detail", "k", "class", "subclass", "place", "amenity", "railway")}
    if group == "military":
        if layer in {"roads", "transit"} or kind & {"station", "train_station", "rail", "halt"}:
            return not kind & {"bus_stop"}
        return (layer in {"places", "district", "mandal", "village", "town"} or bool(kind & SETTLEMENT)) and tags.get("kind_detail") != "locality"
    return False


# Attribute values that say outright what may not be on the map, in any usual schema.
BAD_KIND = {"military", "naval_base", "air_base", "airfield", "barracks", "bunker", "danger_area", "radar", "spaceport", "launchpad",
            "storage_tank", "gasometer", "nuclear", "uranium", "border_fence", "border_control"}
KIND_KEYS = {"kind", "kind_detail", "class", "subclass", "type", "landuse", "military", "building", "man_made", "aeroway", "aerodrome:type",
             "generator:source", "plant:source", "resource", "barrier", "tower:type", "content"}
BAD_KEYS = {"military", "surface:strength", "runway:strength", "pcn", "load_class", "biosafety", "bsl", "radar"}
BORDER_KEYS = {"admin_level", "boundary", "border_type", "disputed", "maritime", "disputed_by", "claimed_by"}
# Names that contradict the official outline.
BORDER_NAMES = re.compile(r"\bazad (?:jammu|kashmir)|\bgilgit[- ]baltistan\b|\bpakistan[- ](?:occupied|administered)|\bindian[- ](?:occupied|administered)|"
                          r"\bzangnan\b|\bsouth tibet\b|\bline of (?:control|actual control)\b|\bdisputed (?:area|territory|border)", re.I)


# Homes and practices with the name of a person: a map of public places does not need them.
HOME = re.compile(r"(?i)['’]s? (?:house|home|residence|room|flat)$|\bresidence of\b|\b(?:my|our) (?:own )?(?:sweet )?(?:home|house)$|\b(?:smt|mr|mrs|shri|sri)\b.{2,40}\b(?:residence|illu)$")
DOCTOR = re.compile(r"(?i)^dr\b\.?\s*\w")

# ---- personal data ------------------------------------------------------------------------------------------------
EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9][\w.+-]{0,62}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![\w-])")
EMAIL_OK = re.compile(r"(?i)^(?:no-?reply@.*|builder@bharatatlas\.invalid|git@github\.com|.*@(?:[\w.-]+\.)?(?:example\.(?:com|org|net|in)|invalid|bharatatlas\.in)|"
                      r"(?:\d+\+)?github-actions(?:\[bot\])?@users\.noreply\.github\.com|noreply@github\.com|.*@\d+(?:\.\d+)*[\w.-]*)$")
OFFICE = re.compile(r"(?i)@(?:[\w-]+\.)*(?:gov|mil|int|europa\.eu|gov\.in|nic\.in|res\.in|gdacs\.org)$")     # public desks of authorities, for example inside a feed
# Ten digits starting with 6 to 9, but no OpenStreetMap id (n9876543210), no decimals, no part of a longer code.
# Five and five digits with a blank between count only if they stand alone: tables are full of such pairs.
MOBILE = re.compile(r"(?<![\w.:/=-])(?<!\d )(?:\+?91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}(?![\w.]|-\d| {1,3}\d|\)?\.(?:jpe?g|png|svg|webp)|\)\.)")
KEYS = {
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{40,}"), "Anthropic key": re.compile(r"\bsk-ant-[\w-]{20,}"),
    "AWS key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"), "Google key": re.compile(r"\bAIza[\w-]{35}\b"), "ArcGIS key": re.compile(r"\bAAP[KT][\w.-]{40,}"),
    "private key block": re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"), "chat token": re.compile(r"\bxox[abprs]-[\w-]{10,}"),
    "signed token": re.compile(r"\beyJ[\w-]{15,}\.eyJ[\w-]{15,}\.[\w-]{20,}"),
    "key in plain text": re.compile(r"(?i)\b(?:api[_-]?key|client[_-]?secret|password|passwd|access[_-]?token)\b[\"']?\s*[:=]\s*[\"'][\w./+=-]{16,}[\"']"),
}
PRIVATE_PATH = re.compile(r"(?i)\b[a-z]:[\\/]+users[\\/]+(?!public\b|<|\.\.\.|name\b|you\b)[\w.-]+|/Users/(?!<|name\b|you\b)[\w.-]+/|/home/(?!user\b|runner\b|web_user\b|<)[a-z][\w.-]*/|/mnt/[a-z]/Users/")
SESSION = re.compile(r"claude\.ai/(?:code/)?(?:session_|chat/|share/)[\w-]{8,}")


def personal(text: str, words: re.Pattern | None = None) -> Counter:
    """Counts per kind. The finds themselves never leave this function."""
    c = Counter()
    mails = [m.group() for m in EMAIL.finditer(text) if not EMAIL_OK.match(m.group())]
    c["address of an authority"] = sum(bool(OFFICE.search(m)) and not re.match(r"[A-Za-z]+\.[A-Za-z]+@", m) for m in mails)      # first.last@ is a person
    c["e-mail address"] = len(mails) - c["address of an authority"]
    c["mobile number"] = sum(not re.search(r"(?i)(?:id|key|slot|no|code|hash|version)[\"']?\s*[:=]\s*[\"']?$", text[max(0, m.start() - 14):m.start()]) and "9876543210" not in re.sub(r"\D", "", m.group()) for m in MOBILE.finditer(text))      # 98765 43210 is everybody's example number
    for kind, rx in KEYS.items():
        c[kind] = sum(1 for _ in rx.finditer(text))
    c["private path"] = sum(1 for _ in PRIVATE_PATH.finditer(text))
    c["session link"] = sum(1 for _ in SESSION.finditer(text))
    if words:
        c["name or account of the owner"] = sum(1 for _ in words.finditer(text))
    return +c


if __name__ == "__main__":
    sys.exit("This file holds shared parts. Run check_run.py.")
