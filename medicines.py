"""Checks medicine names against the doctor's own list (medicines.txt).
It only points out doubtful names. It never changes the text."""
import re
from difflib import SequenceMatcher
from pathlib import Path

LIST = Path(__file__).with_name("medicines.txt")
CLOSE = 0.75  # similarity at which a word is probably a misheard listed name


def load_medicines(path: Path = LIST) -> list[str]:
    if not path.exists():
        return []
    # Notepad may save as UTF-8 or as the older Windows encoding.
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    names = [ln.strip() for ln in text.splitlines()]
    return list(dict.fromkeys(n for n in names if n and not n.startswith("#")))


def _key(text: str) -> str:
    return re.sub(r"[\W_]", "", text.lower())


def check_line(line: str, names: list[str]) -> tuple[bool, list[tuple[str, str]]]:
    """Returns (has a listed name, [(what was written, similar listed name)])."""
    words = re.findall(r"[^\W_]+(?:[-'][^\W_]+)*", line)
    keys = {_key(n): n for n in names if _key(n)}
    longest = max((len(n.split()) for n in names), default=0) + 1
    spans = [(i, i + n) for n in range(longest, 0, -1) for i in range(len(words) - n + 1)]
    used, found, close = set(), False, []
    for a, b in spans:  # exact names first, so they are never also flagged
        if _key("".join(words[a:b])) in keys and not used & set(range(a, b)):
            used |= set(range(a, b))
            found = True
    scored = []
    for a, b in spans:
        said = _key("".join(words[a:b]))
        if len(said) < 4 or used & set(range(a, b)):
            continue
        for key, name in keys.items():
            score = SequenceMatcher(None, said, key).ratio()
            if score >= CLOSE:
                scored.append((score, a, b, name))
    for _, a, b, name in sorted(scored, key=lambda s: -s[0]):
        if not used & set(range(a, b)):
            used |= set(range(a, b))
            close.append((" ".join(words[a:b]), name))
    return found, close


def check_medicines(sections: dict, names: list[str]) -> list[str]:
    """Warnings for the doctor, worked out from the form as it stands now."""
    out = []
    for section, text in sections.items():
        for line in filter(None, map(str.strip, text.splitlines())):
            found, close = check_line(line, names)
            out += [f"“{said}” is not on your medicine list. Did you mean **{name}**?"
                    for said, name in close]
            if section == "prescription" and not found and not close:
                out.append(f"No name from your medicine list in: “{line}” Check it carefully.")
    return list(dict.fromkeys(out))
