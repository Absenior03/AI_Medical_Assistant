"""Outpatient record PDF. Positions were measured from the hospital screenshot,
whose page is 720 px wide, so one unit here is one screenshot pixel."""
import io
import json
from pathlib import Path

from reportlab.graphics.barcode import code128
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from extract import VITALS

HERE = Path(__file__).parent
W, H = A4
K = W / 720
BLANK = "Not recorded"
LEFT, RIGHT, BOTTOM = 34, 686, 910  # notes frame
LINE = 16


def _fonts():
    """Windows Times/Arial match the original; otherwise use the PDF built-ins."""
    names = {"T": ("times.ttf", "Times-Roman"), "TB": ("timesbd.ttf", "Times-Bold"),
             "A": ("arial.ttf", "Helvetica"), "AB": ("arialbd.ttf", "Helvetica-Bold")}
    out = {}
    for key, (file, builtin) in names.items():
        path = Path("C:/Windows/Fonts") / file
        if path.exists():
            pdfmetrics.registerFont(TTFont("Rec" + key, str(path)))
            out[key] = "Rec" + key
        else:
            out[key] = builtin
    return out


F = _fonts()


def unsupported(text: str) -> list[str]:
    """Characters the font cannot print, so they are reported instead of lost."""
    face = pdfmetrics.getFont(F["T"]).face
    glyphs = getattr(face, "charToGlyph", None)
    return sorted({c for c in text if not c.isspace()
                   and (ord(c) not in glyphs if glyphs else ord(c) > 255)})


def map_pressure(v: dict) -> str:
    try:
        return str(round((float(v["systolic"]) + 2 * float(v["diastolic"])) / 3))
    except ValueError:
        return ""


class _Page(canvas.Canvas):
    """Holds pages back so each can be stamped 'n of total'."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.saved = []

    def showPage(self):
        self.saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        for i, state in enumerate(self.saved, 1):
            self.__dict__.update(state)
            self.setFont(F["T"], 8)
            self.drawRightString(RIGHT * K, H - 940 * K, f"{i} of {len(self.saved)}")
            super().showPage()
        super().save()


def build_pdf(patient: dict, vitals: dict, sections: dict, approved: str = "") -> bytes:
    """`approved` is the approval line; without it every page is marked DRAFT."""
    cfg = json.loads((HERE / "hospital.json").read_text(encoding="utf-8"))
    buf = io.BytesIO()
    c = _Page(buf, pagesize=A4)
    c.setTitle("Outpatient Record")

    def text(x, y, s, font="T", size=10, fit=None):
        natural = pdfmetrics.stringWidth(s, F[font], size)
        scale = min(1, fit * K / natural) if fit and natural else 1
        t = c.beginText(x * K, H - y * K)
        t.setFont(F[font], size)
        t.setHorizScale(scale * 100)
        t.textOut(s)
        c.drawText(t)

    def image(name, x0, y0, x1, y1):
        path = HERE / "assets" / name
        if path.exists():
            c.drawImage(ImageReader(str(path)), x0 * K, H - y1 * K, (x1 - x0) * K, (y1 - y0) * K,
                        preserveAspectRatio=True, mask="auto")

    def box(y0, y1):
        c.rect(LEFT * K, H - y1 * K, (RIGHT - LEFT) * K, (y1 - y0) * K)

    val = lambda k: patient.get(k) or BLANK

    def header():
        c.setLineWidth(0.6)
        if not approved:
            c.saveState()
            c.setFillGray(0.9)
            c.setFont(F["AB"], 60)
            c.translate(W / 2, H / 2 - 40)
            c.rotate(45)
            c.drawCentredString(0, 0, "DRAFT")
            c.setFont(F["AB"], 20)
            c.drawCentredString(0, -30, "NOT APPROVED BY DOCTOR")
            c.restoreState()
        image("logo_left.png", 32, 4, 158, 37)
        image("logo_right.png", 660, 5, 692, 48)
        text(35, 66, cfg["hospital_name"], "AB", 10, 161)
        text(35, 82, cfg["address"], "A", 8.5, 432)
        text(35, 97, cfg["phone"], "A", 8.5, 145)
        if patient.get("hospital_no"):
            code = code128.Code128(patient["hospital_no"], barHeight=32 * K, barWidth=1, quiet=0)
            code = code128.Code128(patient["hospital_no"], barHeight=32 * K,
                                   barWidth=137 * K / code.width, quiet=0)
            code.drawOn(c, 542 * K, H - 88 * K)
            c.setFont(F["A"], 7.5)
            c.drawCentredString(610 * K, H - 98 * K, "URN : " + patient["hospital_no"])
        c.line(35 * K, H - 108 * K, 690 * K, H - 108 * K)

    def frame(y0, y1):
        for x in (LEFT, RIGHT):
            c.line(x * K, H - y0 * K, x * K, H - y1 * K)

    def footer():
        c.line(LEFT * K, H - 947 * K, 682 * K, H - 947 * K)
        for i, (bold, plain) in enumerate(cfg["footer"]):
            y = 957 + i * 11.5
            text(33, y, bold, "AB", 8)
            text(33 + pdfmetrics.stringWidth(bold, F["AB"], 8) / K, y, plain, "A", 8)

    # Page 1
    header()
    c.setFont(F["TB"], 13.5)
    c.drawCentredString(360 * K, H - 130 * K, "OUTPATIENT RECORD")
    box(136, 196)
    rows = [("Hospital No:", "hospital_no", "Visit No:", "visit_no"),
            ("Name:", "name", "Age/Sex:", "age_sex"),
            ("Doctor Name:", "doctor", "Specialty:", "specialty"), ("Date:", "date", "", "")]
    for i, (l1, k1, l2, k2) in enumerate(rows):
        y = 147.5 + i * 14.6
        text(36, y, l1)
        text(120, y, val(k1), fit=275)
        if l2:
            text(400, y, l2)
            text(459, y, val(k2), fit=224)
    box(202, 271)
    v = dict(vitals, map=map_pressure(vitals))
    labels = dict(VITALS, map=("Mean Arterial Pressure-MAP", "mmHg"))
    grid = [("systolic", 36, 0), ("diastolic", 250, 0), ("pulse", 465, 0),
            ("spo2", 36, 1), ("respiration", 250, 1), ("temperature", 465, 1),
            ("weight", 36, 2), ("map", 250, 2)]
    for key, x, row in grid:
        label, unit = labels[key]
        text(x, 215 + row * 17, f"{label}: " + (f"{v[key]} {unit}" if v[key] else BLANK), fit=210)

    # Notes, laid out in the original's order
    body = [("NOTES", "T")]

    def add(content, heading=None):
        if heading:
            body.append((heading, "TB"))
        for ln in (content.strip() or BLANK).splitlines():
            if ln.strip():
                body.extend([(ln.strip(), "T"), ("", "T")])

    add(sections["complaints"])
    add(sections["examination"], "examination")
    add(sections["advised"], "advised")
    rule = "-" * 42
    body.append((rule, "T"))
    add(sections["prescription"], "prescription")
    body.append((rule, "T"))
    add(sections["follow_up"], "follow-up")

    top, y = 288, 298
    flat = [(part, font) for s, font in body
            for part in (simpleSplit(s, F[font], 10, (RIGHT - LEFT - 26) * K) or [""])]
    flat += [("", "T"), ("", "T"), ("Signature: ______________________________", "T"),
             (val("doctor"), "T"), (approved or "DRAFT - not approved by doctor", "T")]
    for i, (s, font) in enumerate(flat):
        keep = 5 if i == len(flat) - 5 else 2 if font == "TB" else 1  # no split signature/orphan heading
        if y + (keep - 1) * LINE > BOTTOM - 6:
            frame(top, BOTTOM)
            footer()
            c.showPage()
            header()
            box(116, 150)
            for x, xv, yy, lab, key in [(36, 107, 128, "Hospital No:", "hospital_no"),
                                        (36, 107, 144, "Name:", "name"),
                                        (374, 459, 128, "Visit No:", "visit_no"),
                                        (374, 459, 144, "Doctor Name:", "doctor")]:
                text(x, yy, lab)
                text(xv, yy, val(key), fit=224)
            top, y = 150, 170
        text(47, y, s, font)
        y += LINE
    frame(top, BOTTOM)
    footer()
    c.showPage()
    c.save()
    return buf.getvalue()
