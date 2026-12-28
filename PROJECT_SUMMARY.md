# AI Medical Assistant: project summary

*28 December 2026*

A doctor speaks in the browser. The app writes down the words, sorts them into a consultation form, and
produces a PDF in the hospital's outpatient record layout once the doctor approves it. Speech recognition
runs on the doctor's own computer.

## Status

| Stage | Status |
|---|---|
| 1. Recording and transcription | Working with a computer-generated voice. **Open issue:** words were missed with the user's own voice |
| 2. Editable form | Working. Uses fixed rules, not AI |
| 3. Hospital PDF | Working. Layout rebuilt from a screenshot; original blank template still needed |
| 4. Login and patient database | Not built |
| 5. WhatsApp Business sending | Not built |
| 6. Cloud deployment and security review | Not built |

**Use made-up patients only until stages 4 and 6 are done.**

## How to use it

1. Double-click `START.bat` and keep its window open. The app opens at http://127.0.0.1:8501.
2. Record, saying the headings "Notes", "Examination", "Advised", "Prescription" and "Follow up". Stop, and it transcribes by itself.
3. Correct the form and type the patient and doctor details.
4. Tick the three checks, approve and download the PDF.

A new computer needs Python 3.13 and internet once, to install and to download the speech model (about 1.6 GB).

## The original error

`open() got an unexpected keyword argument 'metadata_errors'`

The speech software (faster-whisper 1.2.1) uses an option that PyAV 19 no longer accepts. The v5 repair script
installed the newest PyAV, so the error kept returning. PyAV is now fixed at version 16.1.0, and recordings
are read without using it.

## Safety rules built in

- Nothing is invented. Missing items print as "Not recorded". The one calculated value is MAP, from the blood pressure.
- There is no approved PDF without the doctor's approval, and any edit cancels an approval.
- Doubtful medicine names and unclear words are flagged, never changed.
- Audio is not saved to disk, and closing the page loses the form.
- The app is reachable only from the computer it runs on.

## What was tested

- Browser microphone to approved PDF, in Edge, with a made-up consultation.
- Eight spoken medicine names, all written correctly, four of them not on the medicine list.
- A quiet recording with added background noise.
- Empty, silent and damaged recordings; long notes over several pages.

40 seconds of speech took about a minute on this PC (Intel i5-8300H, 8 GB memory).

**Not tested:** real voices and accents in a controlled test, Indian or mixed languages, setup on another computer.

## Known limits

- No speech system is 100% accurate. Every medicine and dose must be checked.
- If a heading is not spoken, text can land in the wrong section.
- The PDF may not print Indian scripts.
- The logos are slightly blurry because they were cropped from a screenshot.
- The graphics card is not used. Its driver is too old, and the app would need a code change as well.

## Files

| File | Purpose |
|---|---|
| `START.bat` | Installs on first use, then starts the app |
| `app.py` | The screen |
| `transcribe.py` | Speech to text |
| `extract.py` | Sorts the words into the form |
| `medicines.py`, `medicines.txt` | Medicine checks and your editable medicine list |
| `pdf_template.py`, `hospital.json`, `assets/` | PDF layout, hospital text and logos |
| `tests/`, `test_output/` | Tests with made-up recordings, and a sample PDF |

## Next steps

1. Fix the missed words. Needed: an example of what was said, what was written, and the languages spoken.
2. Get the original blank hospital template (PDF or DOCX) and permission to use the branding.
3. Build login and encrypted patient records.
4. Add WhatsApp sending through the official Meta API, with patient consent.
5. Choose hosting and complete a privacy, legal and security review before using real patient data.
