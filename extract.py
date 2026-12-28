"""Sorts a transcript into the form. Rules only: it moves the doctor's own words
and never adds, rewrites or guesses clinical content."""
import re

VITALS = {  # key: (label, unit)
    "systolic": ("BP Systolic", "mmHg"), "diastolic": ("BP Diastolic", "mmHg"),
    "pulse": ("Pulse Rate", "bt/min"), "spo2": ("Saturation(Oxygen)", "%"),
    "respiration": ("Respiration", "br/min"), "temperature": ("Temperature", "°F"),
    "weight": ("Weight", "kg"),
}
SECTIONS = {
    "complaints": "Complaints and history", "examination": "Examination",
    "advised": "Advised / investigations", "prescription": "Prescription",
    "follow_up": "Follow-up",
}

_IS = r"\s*(?:is|was|of|at|:|,|-)?\s*"
_NUM = r"(\d{2,3}(?:\.\d+)?)(?![\d.]*\d)"
_PATTERNS = [
    (("systolic", "diastolic"),
     rf"\b(?:blood pressure|b\.?p\.?){_IS}(\d{{2,3}})\s*(?:over|by|/)\s*(\d{{2,3}})\b(?:\s*mm\s*hg)?"),
    (("pulse",), rf"\b(?:pulse(?: rate)?|heart rate){_IS}{_NUM}(?:\s*(?:beats?|bt)?\s*(?:per|/)\s*min(?:ute)?|\s*bpm)?"),
    (("spo2",), rf"\b(?:oxygen saturation|saturation|sp\s?o2|oxygen){_IS}{_NUM}(?:\s*(?:%|per\s?cent))?"),
    (("respiration",), rf"\b(?:respiratory rate|respirations?(?: rate)?){_IS}{_NUM}(?:\s*(?:breaths?)?\s*(?:per|/)\s*min(?:ute)?)?"),
    (("temperature",), rf"\b(?:temperature|temp){_IS}{_NUM}(?!\s*(?:degrees?|°)?\s*(?:c\b|celsius|centigrade))(?:\s*(?:degrees?|°))?(?:\s*(?:fahrenheit|f\b))?"),
    (("weight",), rf"\bweight{_IS}{_NUM}(?:\s*(?:kilograms?|kilos?|kgs?))?(?!\s*(?:pounds|lbs?))"),
]
_HEADINGS = [
    ("complaints", r"notes?|(?:presenting |chief )?complaints?|history"),
    ("examination", r"(?:on )?examination|findings"),
    ("advised", r"advised?|advice|investigations?"),
    ("prescription", r"prescriptions?|medicines?|medications?|rx"),
    ("follow_up", r"follow[\s-]?up"),
]
_FOLLOW = r"(?:review|see|follow[\s-]?up|come back|return)\b.*\b(?:after|in)\b.*\b(?:days?|weeks?|months?)\b"


def sentences(text: str) -> list[str]:
    # Whisper sometimes writes one long sentence: "..., advised, blood count, prescription. ..."
    words = "|".join(w for _, w in _HEADINGS)
    text = re.sub(rf",\s*(?=(?i:{words})\s*[,.:]|(?=[A-Z])(?i:{words})\b)", ".\n", text)
    # ...or drops the punctuation and only capitalises: "for 7 days Follow up Review after..."
    text = re.sub(rf"(?<=[a-z0-9]) (?=[A-Z])(?=(?i:{words})\b)", "\n", text)
    parts = re.split(r"(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def extract(text: str) -> tuple[dict, dict, list[str]]:
    """Returns (vitals, sections, warnings)."""
    vitals, lines, warnings = {k: "" for k in VITALS}, {k: [] for k in SECTIONS}, []
    current = "complaints"
    for sentence in sentences(text):
        rest = sentence
        for keys, pattern in _PATTERNS:
            for m in re.finditer(pattern, sentence, re.I):
                for key, value in zip(keys, m.groups()):
                    if vitals[key] and vitals[key] != value:
                        warnings.append(f"{VITALS[key][0]} was said more than once "
                                        f"({vitals[key]}, then {value}). Check which is correct.")
                    vitals[key] = value
            rest = re.sub(pattern, " ", rest, flags=re.I)
        # Leave a sentence out of the notes only if it was nothing but vitals.
        if rest != sentence and not re.sub(r"\band\b|\bvitals?\b|[\W_]", "", rest, flags=re.I):
            continue
        for name, words in _HEADINGS:
            m = re.match(rf"(?:{words})\b", sentence, re.I)
            if m:
                current = name
                # Drop the spoken heading only when it stands apart from the text.
                h = re.match(rf"(?i:{words})(?:\s*[:,.\-]+\s*|\s*$|\s+(?=[A-Z]))", sentence)
                if h:
                    sentence = sentence[h.end():]
                break
        target = "follow_up" if re.match(_FOLLOW, sentence, re.I) else current
        if sentence.strip():
            lines[target].append(sentence.strip())
    return vitals, {k: "\n".join(v) for k, v in lines.items()}, warnings
