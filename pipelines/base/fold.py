"""One sound key for all spellings. Same rules as app/src/modules/base/fold.ts of the app; both are tested with out/search/fold_test.json."""
import re, unicodedata

CONS = dict(zip("కఖగఘఙచఛజఝఞటఠడఢణతథదధనపఫబభమయరఱలళవశషసహ", "kkggnccjjnttddnttddnppbbmirrllvsssh"))
VOWEL = {"అ": "a", "ఆ": "a", "ఇ": "i", "ఈ": "i", "ఉ": "u", "ఊ": "u", "ఋ": "ru", "ఎ": "e", "ఏ": "e", "ఐ": "ai", "ఒ": "o", "ఓ": "o", "ఔ": "au"}
SIGN = {"\u0c3e": "a", "\u0c3f": "i", "\u0c40": "i", "\u0c41": "u", "\u0c42": "u", "\u0c43": "ru", "\u0c46": "e", "\u0c47": "e", "\u0c48": "ai", "\u0c4a": "o", "\u0c4b": "o", "\u0c4c": "au"}
STOP = "\u0c4d"
RULES = [(re.compile(a), b) for a, b in [
    (r"chh?", "c"), (r"x", "ks"), (r"([kgtdbpsj])h", r"\1"), (r"([aeiou])h(?=[^aeiou ]|$)", r"\1"), (r"w", "v"), (r"z", "j"), (r"q", "k"), (r"f", "p"),
    (r"ee|ea", "i"), (r"oo|ou", "u"), (r"y", "i"), (r"ck", "k"), (r"(.)\1+", r"\1")]]


def from_telugu(s: str) -> str:
    out = ""
    for i, c in enumerate(s):
        n = s[i + 1] if i + 1 < len(s) else ""
        if c in CONS: out += CONS[c] + ("" if n in SIGN or n == STOP else "a")
        elif c in VOWEL: out += VOWEL[c]
        elif c in SIGN: out += SIGN[c]
        elif c == "ం": out += "m" if not n or n in " ,.()-" or n in "పఫబభమ" else "n"
        elif c in STOP + "\u200c\u200dః": continue
        else: out += c
    return out


def fold(text: str) -> str:
    s = unicodedata.normalize("NFD", from_telugu(unicodedata.normalize("NFC", text)))
    s = re.sub(r"[^a-z0-9]+", " ", re.sub(r"[\u0300-\u036f]", "", s).lower()).strip()
    for a, b in RULES: s = a.sub(b, s)
    return s
