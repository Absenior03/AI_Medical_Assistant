# AI Medical Assistant

**To use:** double-click `START.bat`. The app opens in the browser at http://127.0.0.1:8501.
On a new computer, Python 3.13 must be installed; the first start installs the rest, and the
first transcription downloads the speech model (about 1.6 GB).

Record (it transcribes by itself when you stop) → check the form → tick the three checks → Approve → Download.

## The old transcription error
`open() got an unexpected keyword argument 'metadata_errors'`: faster-whisper 1.2.1 passes that
option to PyAV, and PyAV 19 no longer accepts it. The v5 repair script installed the newest PyAV,
which kept the fault. Here PyAV is pinned to 16.1.0 and recordings are decoded without it.

## Behaviour
- Speech runs on this computer. Audio is held in memory only; nothing is saved. Closing the page loses the form.
- The form is filled by fixed rules that move the spoken words. Nothing is invented; blanks print as "Not recorded".
- MAP is calculated from the blood pressure: (systolic + 2 x diastolic) / 3.
- Any edit after approval cancels the approval.
- `medicines.txt` is your medicine list. Listed names are recognised better; near-misses and unlisted names are flagged, never changed.
- Words the app did not hear clearly are listed under the transcript. Always check medicines and doses.
- Hospital text is in `hospital.json`; logos are in `assets/` (cropped from a screenshot; replace with originals).

## Not built
Login, patient database, WhatsApp sending, cloud deployment. Use fictional patients until these exist.

## Tests
    %USERPROFILE%\.ai_medical_assistant\Scripts\python.exe -m pip install pytest playwright
    %USERPROFILE%\.ai_medical_assistant\Scripts\python.exe -m pytest tests
    %USERPROFILE%\.ai_medical_assistant\Scripts\python.exe tests\e2e_browser.py test_output
