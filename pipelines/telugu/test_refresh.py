"""After a join out/ says what the sources say, and a second run changes nothing (a prefix must not be put in front again)."""
import re
from pipelines.telugu import texts


def test_no_doubled_words_in_out():
    double = re.compile(r"([\u0c00-\u0c7f][^\"]{14,80}?) \1 ")
    bad = [f for _, f, src in texts.out_files() if f.startswith(("projects/", "stats/", "problems/")) and f.endswith(".json") and double.search(src)]
    assert bad == []
