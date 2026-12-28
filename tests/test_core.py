"""Fictional data only."""
import functools
import io
import re
import sys
import wave
from pathlib import Path

import pypdfium2 as pdfium
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from extract import SECTIONS, VITALS, extract
from medicines import check_medicines, load_medicines
from pdf_template import build_pdf
from transcribe import AudioError, decode_wav, load_model, transcribe

WAV = Path(__file__).with_name("fictional_consult.wav")
SAMPLE = ("Blood pressure is 130 over 80. Pulse 76. SpO2 98%. Temperature 98.4. Notes. Patient reports itching. "
          "History of hypertension. On examination, dry skin. Advised. CBC and TSH, consult Dr. Example. "
          "Prescription. Testcream twice daily for 7 days. Review after 4 weeks.")


load_model = functools.cache(load_model)  # one copy in memory for all tests


def wav(samples: bytes, rate=16000):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate)
        w.writeframes(samples)
    return b.getvalue()


def pdf_text(data):
    d = pdfium.PdfDocument(data)
    return len(d), "\n".join(p.get_textpage().get_text_bounded() for p in d)


def test_extract():
    v, s, warn = extract(SAMPLE)
    assert (v["systolic"], v["diastolic"], v["pulse"], v["spo2"], v["temperature"]) == ("130", "80", "76", "98", "98.4")
    assert v["weight"] == v["respiration"] == "" and not warn
    assert "History of hypertension." in s["complaints"]
    assert s["examination"] == "On examination, dry skin." or s["examination"] == "dry skin."
    assert s["advised"] == "CBC and TSH, consult Dr. Example."
    assert s["prescription"] == "Testcream twice daily for 7 days."
    assert s["follow_up"] == "Review after 4 weeks."


def test_headings_between_commas():
    v, s, _ = extract("Blood pressure is 130 over 80, pulse 76, weight 63 kg, notes, patient reports itching, no known "
                      "allergies, on examination, dry skin, advised, blood count, prescription. Testcream at night. Follow up. Review after 4 weeks.")
    assert v["weight"] == "63"
    assert s == {"complaints": "patient reports itching, no known allergies.", "examination": "dry skin.",
                 "advised": "blood count.", "prescription": "Testcream at night.", "follow_up": "Review after 4 weeks."}


def test_headings_without_punctuation():
    _, s, _ = extract("Notes Patient reports itching, no known allergies, on examination, dry skin, Advised Blood count "
                      "Prescription Testcream twice daily for 7 days Follow up Review after 4 weeks")
    assert s["prescription"] == "Testcream twice daily for 7 days" and s["follow_up"] == "Review after 4 weeks"
    assert s["advised"] == "Blood count"


def test_no_words_lost_or_invented():
    text = "Notes patient is on example tablet 850 mg BD. Weight 63 kg but losing appetite. Prescription refused."
    v, s, _ = extract(text)
    words = lambda t: sorted(re.findall(r"\w+", t.lower()))
    assert words(" ".join(s.values())) == words(text)
    assert v["weight"] == "63"


def test_unsafe_vitals():
    assert extract("Temperature 37 degrees celsius.")[0]["temperature"] == ""
    assert extract("Temperature 37 C.")[0]["temperature"] == ""
    assert extract("Weight 140 pounds.")[0]["weight"] == ""
    assert extract("BP 140 over 90. BP 130 over 80.")[2]


@pytest.mark.parametrize("data", [b"", b"junk", wav(b""), wav(b"\0\0" * 16000)])
def test_bad_audio(data):
    with pytest.raises(AudioError):
        decode_wav(data)


def test_resample():
    assert len(decode_wav(wav(b"\x00\x20" * 48000, 48000))) == 16000


def test_pdf_draft_approved_and_paging():
    p = dict(name="TEST PATIENT", hospital_no="TEST0001", doctor="DR. EXAMPLE")
    v, s, _ = extract(SAMPLE)
    n, t = pdf_text(build_pdf(p, v, s))
    assert n == 1 and "NOT APPROVED" in t and "Weight: Not recorded" in t and "MAP: 97" in t
    s["complaints"] = "\n".join(f"line number {i} end" for i in range(60))
    n, t = pdf_text(build_pdf(p, v, s, "Approved by DR. EXAMPLE"))
    assert n > 1 and f"{n} of {n}" in t and "NOT APPROVED" not in t
    assert all(f"line number {i} end" in t for i in range(60))


def test_medicine_flags():
    names = ["Glycomet", "Evalon", "Mirago S", "Hydrocortisone"]
    s = {"prescription": "Hydrochortisone cream at night.\nAvalon cream.\nGlyco met 850 mg BD.\nMirago S at 7 pm.\nTestdrug 5 mg."}
    w = " | ".join(check_medicines(s, names))
    assert "**Hydrocortisone**" in w and "**Evalon**" in w and "Testdrug 5 mg" in w
    assert "Glycomet" not in w and "Mirago" not in w
    assert not check_medicines({"complaints": "Patient reports mild itching at night, no known allergies."}, names)


def test_real_medicines_without_list():
    text, _ = transcribe(load_model(), WAV.with_name("fictional_unlisted.wav").read_bytes())
    s = extract(text)[1]["prescription"].lower()
    print(text)
    assert all(n in s for n in ("hydroxyzine 25", "glipizide 5", "hydralazine 25", "paracetamol 500"))


def test_real_transcription():
    text, unclear = transcribe(load_model(), WAV.read_bytes(), "en", load_medicines())
    print(f"\n{text}\nunclear: {unclear}")
    v, s, _ = extract(text)
    print(v, s)
    assert (v["systolic"], v["diastolic"], v["pulse"], v["weight"]) == ("130", "80", "76", "63")
    assert "hydrocortisone cream twice daily for" in s["prescription"].lower()
