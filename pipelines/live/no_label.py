"""Words that must not appear (rules/no_label.yaml), for headlines and names in the live feeds."""
from __future__ import annotations
import re
import yaml
from .common import ROOT

_tests: list | None = None
# Usual short forms and the Telugu words for the same things.
MORE = r"\b(?:cantt|military|air ?base|warships?|submarines?|fighter jets?|navy'?s|cr?pf|cisf|satellite launch|pslv|gslv|isro|launch vehicle)\b|నౌకాదళ|నావికాదళ|వైమానిక దళ|వైమానికదళ|ఆర్మీ|నేవీ|నేవల్|క్షిపణి|సైనిక|అణు|యురేనియం|ఇస్రో|రాడార్"


def name_ok(text: str) -> bool:
    global _tests
    if _tests is None:
        _tests = [re.compile(MORE, re.I)]
        for g in yaml.safe_load((ROOT / "rules/no_label.yaml").read_text("utf-8"))["groups"]:
            if g.get("name_words"):
                _tests.append(re.compile(r"\b(?:" + "|".join(re.escape(w).replace(r"\ ", r"[\s\-]*") for w in g["name_words"]) + r")\b", re.I))
            _tests += [re.compile(r) for r in g.get("name_regex", [])]
    return not any(t.search(text) for t in _tests)
