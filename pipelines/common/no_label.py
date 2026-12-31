"""The no-label filter: applies rules/no_label.yaml to tagged features and to plain names.

    from pipelines.common.no_label import NoLabel
    rules = NoLabel()
    rules.clean(tags)            -> cleaned tags, or None if the feature must vanish completely
    rules.verdict(tags)          -> Verdict(drop, cut, strip)      cut = also clear the area of a polygon
    rules.name_ok("Some name", k="factory")   the kind matters: "Depot" alone is harmless, on a works it is not. Always pass it (k or kind).
    rules.name_ok("Some name")   -> False if a plain name (project, place, stop) must not be shown
    rules.keep(rows, name=...)   -> only the rows whose names may be shown

For whole OpenStreetMap files, and for the areas that also clear what lies inside them, see osm_filter.py.
A feature that this filter removes is never printed, logged or counted by place: callers may print totals per group only.

The filter is stricter than the rule file in four points (decisions of the base builder, docs/status/base.md):
  1. `ignore_when: place` counts only for settlements and quarters. A `locality` can be the installation itself.
  2. `ignore_when: highway` counts only for roads. A bus stop named after an installation is removed.
  3. ignore_when forgives a name, never a tag such as landuse=military.
  4. The usual short forms and the Telugu and Hindi words for the same things count as well.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Iterator, Mapping, TypeVar
import yaml

RULES = Path(__file__).resolve().parents[2] / "rules" / "no_label.yaml"
SETTLEMENTS = {"city", "town", "village", "hamlet", "suburb", "neighbourhood", "quarter", "borough", "municipality",
               "city_block", "state", "district", "subdistrict", "county", "island", "region"}
ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service",
         "road", "track", "pedestrian", "footway", "path", "cycleway", "steps", "motorway_link", "trunk_link", "primary_link",
         "secondary_link", "tertiary_link", "construction", "proposed", "busway"}
NAME_KEYS = re.compile(r"^(?:(?:[a-z]+_)?name(?:_\d+)?|operator|owner|brand|network|description|note|inscription|website|url|"
                       r"contact:website|wikipedia|branch|title|label|en|te|hi)(?::.*)?$")
# Same things, other spellings: general words only, never a real place.
MORE_WORDS = {
    "military": ["cantt", "military", "defence establishment", "defense research", "defence area", "defense area",
                 "air base", "airbase", "aerostat", "firing range", "integrated test range", "army base",
                 # armed police units: the rule file names some of them (CRPF, BSF, commando), so the others count as well
                 "base camp", "battalion", "special force", "special forces", "special party", "armed police", "armed reserve", "police camp", "police lines", "paramilitary", "para military",
                 "బెటాలియన్", "సాయుధ దళం", "बटालियन",
                 "సైనిక స్థావరం", "నౌకాదళం", "నౌకాదళ", "నావికాదళం", "నావికాదళ", "వైమానిక దళం", "వైమానిక దళ", "వైమానికదళ", "ఆర్మీ", "నేవీ",
                 "ఎయిర్ ఫోర్స్", "ఎయిర్‌ఫోర్స్", "నేవల్", "క్షిపణి", "కంటోన్మెంట్", "नौसेना", "वायु सेना", "वायुसेना", "थल सेना", "छावनी"],
    "radar": ["రాడార్", "रडार"],
    "fuel_storage": ["lpg plant", "bottling plant lpg", "oil storage", "petroleum storage", "strategic petroleum", "pol terminal"],
    "nuclear": ["అణు విద్యుత్", "యురేనియం", "परमाणु", "यूरेनियम"],
    "space": ["అంతరిక్ష కేంద్రం", "अंतरिक्ष केंद्र"],
    "agencies": ["cabinet secretariat", "r&aw"],
}
# Names that only look like it. The phrase is taken out before the words are searched.
MORE_REGEX = {"military": [r"(?i)\b(?:CISF|ITBP|NSG|APSP|TSSP)\b"]}
FALSE_FRIENDS = re.compile(r"\bbase camp (?:restaurant|cafe|resort|hotel|dhaba|trek\w*)\b|\b(?:restaurant|cafe|resort|hotel) base camp\b|\bsalvation army\b|సాల్వేషన్ ఆర్మీ|\bex[- ]?military\b|\bmilitary hotel\b|\bmilitary (?:mess )?restaurant\b", re.I)
# Private data that map contributors sometimes write into a name: telephone numbers and mail addresses.
CONTACT = re.compile(r"(?<!\d)\+?\d(?:[\s\-./]?\d){8,}(?!\d)|[\w.+-]+@[\w-]+\.\w+")
# Names of water lines and areas that contradict the official outline of India (rules/india_outline.geojson).
BORDER = re.compile(r"\bazad[- ](?:jammu|kashmir)|\bgilgit[- ]baltistan\b|\b(?:pakistan|indian|india|china|chinese)[- ](?:occupied|administered)|"
                    r"\bzangnan\b|\bsouth tibet\b|\bline of (?:control|actual control)\b|\bdisputed (?:area|territory|border)", re.I)
T = TypeVar("T")


@dataclass
class Verdict:
    drop: bool = False
    cut: bool = False
    strip: set[str] = field(default_factory=set)
    groups: set[str] = field(default_factory=set)
    by_tag: bool = False


def _word(w: str) -> str:
    """Whole word for Latin script (blanks, hyphens and underscores are the same); plain search for Indian scripts."""
    if w.isascii():
        return r"(?<![A-Za-z0-9])" + r"[\s_\-]*".join(re.escape(p) for p in w.split()) + r"(?![A-Za-z0-9])"
    return re.escape(w)


# Rivers that are a border as well often carry the name of the border. Such a name may contradict the outline of the Survey of India.
_LANDS = r"(?:india|bharat|pakistan|bangladesh|nepal|bhutan|china|tibet|myanmar|burma|sri lanka|afghanistan)"
BORDER_NAME = re.compile(r"\bline of (?:actual )?control\b|\bLoC\b|\bLAC\b|\bceasefire line\b|\b(?:international|state|national) (?:border|boundary)\b|\bborder(?:line)?\b|\bboundary\b|\bradcliffe\b|\bmc ?mahon\b|\bdurand\b|"
                         + _LANDS + r"\s*(?:[-–—/]|and|to)\s*" + _LANDS, re.I)


def without_border_names(tags: Mapping[str, str]) -> dict[str, str]:
    """For everything but roads, settlements and buildings ("Boundary Road" is a road): a name that is a border goes, the feature stays."""
    if "highway" in tags or "place" in tags or "building" in tags or "amenity" in tags or "shop" in tags:
        return dict(tags)
    return {k: v for k, v in tags.items() if not (NAME_KEYS.match(k) and BORDER_NAME.search(v))}


# A house is not a public place: its name is mostly the name of the people who live there.
HOME_KINDS = {"house", "residential", "detached", "semidetached_house", "semidetached", "terrace", "bungalow", "hut", "cabin", "villa", "farm", "houseboat", "static_caravan"}
HOME_NAME = re.compile(r"['’`]\s?s? (?:house|home|residence|room|flat)$|\bresidence of\b|\b(?:my|our) (?:own )?(?:sweet )?(?:home|house)$|\b(?:smt|mr|mrs|shri|sri)\b.{2,40}\b(?:residence|illu)$", re.I)
PUBLIC_KEYS = ("amenity", "shop", "office", "tourism", "historic", "leisure", "healthcare", "craft", "place", "railway", "highway", "landuse", "man_made", "boundary", "heritage")


def is_home(tags: Mapping[str, str]) -> bool:
    """A dwelling, or a name that says so ("...'s house"), whatever else the feature claims to be; roads and settlements are never one."""
    names = [v for k, v in tags.items() if NAME_KEYS.match(k)]
    if not names or "highway" in tags or "place" in tags or "boundary" in tags:
        return False
    dwelling = tags.get("building") in HOME_KINDS or tags.get("landuse") == "residential" and "building" in tags
    return dwelling and not any(k in tags for k in PUBLIC_KEYS) or any(HOME_NAME.search(v.strip()) for v in names)


def without_home_names(tags: Mapping[str, str]) -> dict[str, str]:
    """Privacy: a home keeps its outline and loses its name and its address."""
    return {k: v for k, v in tags.items() if not (NAME_KEYS.match(k) or k.startswith("addr:"))} if is_home(tags) else dict(tags)


def without_contacts(tags: Mapping[str, str]) -> dict[str, str]:
    """Drops telephone and mail tags, every name or address part that holds a number or an address, and names that contradict the outline of India."""
    def bad(k: str, v: str) -> bool:
        named = bool(NAME_KEYS.match(k))
        return k.split(":")[0] in {"phone", "contact", "email", "fax", "mobile", "whatsapp"} or ((named or k.startswith("addr:")) and bool(CONTACT.search(v))) or (named and bool(BORDER.search(v)))
    return {k: v for k, v in tags.items() if not bad(k, v)}


class _Group:
    def __init__(self, raw: dict):
        self.id: str = raw["id"]
        self.action: str = raw["action"]
        self.tags: list[dict] = [self._norm(c) for c in raw.get("osm_any", [])]
        self.ignore: list[dict] = [self._norm(c) for c in raw.get("ignore_when", [])]
        self.attributes: list[str] = raw.get("attributes", [])
        words = list(raw.get("name_words", [])) + MORE_WORDS.get(self.id, [])
        self.words = re.compile("|".join(_word(w) for w in sorted(words, key=len, reverse=True)), re.I) if words else None
        self.regex = [re.compile(p) for p in raw.get("name_regex", []) + MORE_REGEX.get(raw["id"], [])]
        self.with_kind = [(re.compile(w["name"]), re.compile(w.get("unless", r"(?!)")), set(w["kinds"]), [self._norm(c) for c in w["osm_any"]]) for w in raw.get("name_with_kind", [])]

    @staticmethod
    def _norm(cond: dict) -> dict:
        return {k: [str(x) for x in (v if isinstance(v, list) else [v])] for k, v in cond.items()}

    @staticmethod
    def _holds(cond: dict, tags: Mapping[str, str]) -> bool:
        for key, wanted in cond.items():
            have = {p.strip().lower() for p in re.split(r"[;/|]", tags.get(key, "")) if p.strip()}
            yes = [w for w in wanted if not w.startswith("!")]
            no = {w[1:] for w in wanted if w.startswith("!")}
            if no and have & no:
                return False              # storage_tank: unknown content counts as fuel
            if yes and not (("*" in yes and have - {"no"}) or have & set(yes)):
                return False
        return True

    def tag_hit(self, tags: Mapping[str, str]) -> bool:
        return any(self._holds(c, tags) for c in self.tags)

    def forgiven(self, tags: Mapping[str, str]) -> bool:
        for c in self.ignore:
            if self._holds(c, tags):
                if "place" in c and tags.get("place") not in SETTLEMENTS:
                    continue
                if "highway" in c and tags.get("highway") not in ROADS:
                    continue
                return True
        return False

    def name_hit(self, text: str) -> bool:
        return bool(self.words and self.words.search(text)) or any(r.search(text) for r in self.regex)

    def kind_hit(self, names: list[str], tags: Mapping[str, str]) -> bool:
        """Words that are forbidden only on certain kinds; ignore_when does not forgive them."""
        return any(({tags.get(k) for k in ("kind", "kind_detail", "k")} & kinds or any(self._holds(c, tags) for c in osm)) and any(w.search(n) and not no.search(n) for n in names)
                   for w, no, kinds, osm in self.with_kind)


class NoLabel:
    def __init__(self, path: str | Path = RULES):
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        self.version = str(raw["version"])
        self.groups = [_Group(g) for g in raw["groups"]]
        self.exceptions = {(e.get("osm_id"), e["name"]) for e in raw.get("exceptions") or [] if e.get("owner_url")}

    def verdict(self, tags: Mapping[str, str], osm_id: str | None = None) -> Verdict:
        v = Verdict()
        names = [FALSE_FRIENDS.sub(" ", val.replace("_", " ")) for k, val in tags.items() if NAME_KEYS.match(k)]
        text = " | ".join(names)
        for g in self.groups:
            by_tag = g.tag_hit(tags)
            if not by_tag and not (text and (g.name_hit(text) and not g.forgiven(tags) or g.kind_hit(names, tags))):
                continue
            v.groups.add(g.id)
            if g.action == "strip":
                v.strip |= {k for k in tags for a in g.attributes if k == a or k.startswith(a + ":")}
                # The level of a laboratory often stands in its name: then the name goes as well.
                v.strip |= {k for k in tags if NAME_KEYS.match(k) and g.name_hit(tags[k])}
            else:
                v.drop = True
                v.cut |= g.action == "cut"
                v.by_tag |= by_tag
        # airfield details and laboratory levels go everywhere, whatever else the feature is
        for g in self.groups:
            if g.action == "strip":
                v.strip |= {k for k in tags for a in g.attributes if a != "description" and (k == a or k.startswith(a + ":"))}
        if v.drop and osm_id and (osm_id, tags.get("name")) in self.exceptions:
            return Verdict(strip={k for k in tags if k != "name" and not k.startswith("name:")}, groups=v.groups)
        return v

    def depends(self, name: str) -> bool:
        """True if the kind of the feature decides whether this name may be shown."""
        return any(w.search(name) for g in self.groups for w, *_ in g.with_kind)

    def clean(self, tags: Mapping[str, str], osm_id: str | None = None) -> dict[str, str] | None:
        v = self.verdict(tags, osm_id)
        return None if v.drop else {k: x for k, x in tags.items() if k not in v.strip}

    def name_ok(self, name: str | None, **tags: str) -> bool:
        """Plain name from any list. Pass tags or the kind as context, e.g. name_ok(n, place="village") or name_ok(n, k="factory")."""
        return not name or not (lambda v: v.drop or "name" in v.strip)(self.verdict({**tags, "name": name}))

    def keep(self, rows: Iterable[T], name: Callable[[T], str | Iterable[str | None] | None] = str, **tags: str) -> Iterator[T]:
        for row in rows:
            n = name(row)
            many = [n] if n is None or isinstance(n, str) else list(n)
            if all(self.name_ok(x, **tags) for x in many):
                yield row
