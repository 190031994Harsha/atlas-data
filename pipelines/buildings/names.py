"""Which names of buildings may be shown: the shared no-label rules plus a few words that only matter for buildings."""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipelines.common.no_label import HOME_NAME, NoLabel  # noqa: E402

MORE = re.compile(r"\bAPSP\b|sainik|special police|\bNCC\b|parade|\brifles?\b|reserve police|\bcamp\b|battalion|\bfiring\b|greyhound|\bguard\b", re.I)


class Names:
    def __init__(self): self.rules, self.seen = NoLabel(), {}

    def ok(self, n: str) -> bool:
        if n not in self.seen: self.seen[n] = not MORE.search(n) and not HOME_NAME.search(n) and self.rules.name_ok(n)
        return self.seen[n]
