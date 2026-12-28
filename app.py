import hashlib
import json
import logging
from datetime import datetime

import pypdfium2 as pdfium
import streamlit as st

from extract import SECTIONS, VITALS, extract
from medicines import check_medicines, load_medicines
from pdf_template import build_pdf, unsupported
from transcribe import AudioError, load_model, transcribe

st.set_page_config(page_title="AI Medical Assistant", page_icon="🩺", layout="wide")
st.title("AI Medical Assistant")
st.caption("Speak, check, approve, download. Audio is processed on this computer and is not saved.")

get_model = st.cache_resource(load_model, show_spinner=False)
state = st.session_state


def fill_form(text):
    vitals, sections, state.notices = extract(text)
    for k, v in {**vitals, **sections}.items():
        state[k] = v


with st.sidebar:
    st.header("Settings")
    language = st.selectbox("Language", ["en", None],
                            format_func={"en": "English", None: "Detect automatically"}.get)
    st.warning("Test with fictional patients only. There is no login or saved patient record yet.")

st.header("1. Speak")
st.write("Say these headings as you go: **Notes**, **Examination**, **Advised**, "
         "**Prescription**, **Follow up**. Vitals can be said at any time.")
audio = st.audio_input("Record consultation", sample_rate=16000)
heard = hashlib.sha256(audio.getvalue()).hexdigest() if audio else None
again = st.button("Transcribe again", disabled=audio is None)
if heard and (again or state.get("heard") != heard):
    state.heard = heard  # set first, so a failure is not retried in a loop
    try:
        with st.spinner("Writing down what you said. The first time takes longer..."):
            state.transcript, state.unclear = transcribe(
                get_model(), audio.getvalue(), language, load_medicines())
        fill_form(state.transcript)
    except AudioError as exc:
        st.error(str(exc))
    except Exception:
        logging.exception("transcription failed")
        st.error("Transcription failed. If this is the first use, check the internet connection "
                 "(the speech model must download once), then try again.")

st.header("2. Check the transcript")
st.text_area("Exactly what was heard (editable)", key="transcript", height=150)
if state.get("unclear"):
    st.warning("Not heard clearly, please check: " + ", ".join(state.unclear))
if st.button("Refill the form from this transcript", help="Replaces anything typed in the form below"):
    fill_form(state.transcript)

st.header("3. Check and complete the form")
for notice in state.get("notices", []):
    st.warning(notice)
patient = {}
fields = [("name", "Patient name"), ("hospital_no", "Hospital No"), ("visit_no", "Visit No"),
          ("age_sex", "Age/Sex"), ("doctor", "Doctor name"), ("specialty", "Specialty")]
cols = st.columns(3)
for i, (key, label) in enumerate(fields):
    patient[key] = cols[i % 3].text_input(label, key="p_" + key).strip()
state.setdefault("p_date", datetime.now().strftime("%d/%m/%Y %I:%M%p"))
patient["date"] = cols[0].text_input("Date", key="p_date").strip()

cols = st.columns(4)
vitals = {k: cols[i % 4].text_input(f"{label} ({unit})", key=k).strip()
          for i, (k, (label, unit)) in enumerate(VITALS.items())}
sections = {k: st.text_area(label, key=k, height=110) for k, label in SECTIONS.items()}

for warning in check_medicines(sections, load_medicines()):
    st.warning(warning)

missing = [label for k, (label, _) in VITALS.items() if not vitals[k]]
missing += [label for k, label in SECTIONS.items() if not sections[k].strip()]
if missing:
    st.info("Will print as “Not recorded”: " + ", ".join(missing))

st.header("4. Approve and download")
content = json.dumps([patient, vitals, sections], sort_keys=True)
digest = hashlib.sha256(content.encode()).hexdigest()
problems = [f"{label} is required." for key, label in fields
            if key in ("name", "hospital_no", "doctor") and not patient[key]]
if not patient["hospital_no"].isascii():
    problems.append("Hospital No must use plain letters and digits.")
bad = unsupported("".join([*patient.values(), *vitals.values(), *sections.values()]))
if bad:
    problems.append("These characters cannot be printed: " + " ".join(bad))
for p in problems:
    st.info("Before approval: " + p)

if bad or not patient["hospital_no"].isascii():
    st.stop()

# Checkbox keys include the content, so any edit clears the checks and the approval.
checks = [st.checkbox(t, key=f"{n}_{digest}") for n, t in enumerate([
    "Patient identity is correct",
    "Vitals, examination and advice are correct",
    "Each medicine, strength, dose, route, frequency and duration is correct"])]
if st.button("Approve document", type="primary", disabled=bool(problems) or not all(checks)):
    state.approval = (digest, f"Approved by {patient['doctor']} on "
                              f"{datetime.now():%d/%m/%Y %I:%M%p}")
approval = state.get("approval", ("", ""))
line = approval[1] if approval[0] == digest else ""
pdf = build_pdf(patient, vitals, sections, line)
if line:
    st.success(line)
    st.download_button("Download approved PDF", pdf, "outpatient_record.pdf",
                       "application/pdf", type="primary")
else:
    st.info("Draft preview. The download appears after approval; any edit cancels an approval.")
doc = pdfium.PdfDocument(pdf)
for page in doc:
    st.image(page.render(scale=1.6).to_pil())
doc.close()
