"""No-label test for names, from rules/no_label.yaml plus a few generic words for lists of companies and projects.

A name that matches is dropped without a trace: callers never print it.
"""
import re
from pathlib import Path
import yaml

RULES = yaml.safe_load((Path(__file__).resolve().parents[2] / "rules/no_label.yaml").read_text("utf-8"))
_pats = [re.compile(r"\b" + re.escape(w) + r"\b", re.I) for g in RULES["groups"] if g["action"] != "strip" for w in g.get("name_words", [])]
_pats += [re.compile(w) for g in RULES["groups"] if g["action"] != "strip" for w in g.get("name_regex", [])]
_pats.append(re.compile(r"defen[cs]e|military|\bstrategic\b|\bLPG\b|\bLNG\b|storage tank|\btanks? with\b|tankage|substation|\bPOL\b|\bfuel[ -](farm|hydrant|tank)", re.I))


_OIL = re.compile(r"\b(?:terminals?|depots?|storages?|bottling|tank ?farms?)\b", re.I)      # in the oil and gas sector these are stores of fuel


def ok(name: str, sector: str | None = None) -> bool:
    return not any(p.search(name) for p in _pats) and not ((sector or "").startswith("Oil") and _OIL.search(name))
