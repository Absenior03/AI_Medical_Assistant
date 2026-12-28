"""Drives the real app in Edge, with the fictional WAV acting as the microphone.
Usage: python e2e_browser.py <output folder>"""
import re
import subprocess
import sys
import time
import urllib.request
import wave
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).parents[1]
WAV = Path(__file__).with_name("fictional_consult.wav")
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
PORT = 8599
URL = f"http://127.0.0.1:{PORT}"

with wave.open(str(WAV)) as w:
    seconds = w.getnframes() / w.getframerate()

server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py",
                           "--server.port", str(PORT), "--server.headless", "true"], cwd=ROOT)
try:
    for _ in range(60):
        try:
            urllib.request.urlopen(URL + "/_stcore/health", timeout=1)
            break
        except OSError:
            time.sleep(0.5)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
            f"--use-file-for-fake-audio-capture={WAV}%noloop"])
        page = browser.new_context(permissions=["microphone"], accept_downloads=True,
                                   viewport={"width": 1200, "height": 1000}).new_page()
        page.goto(URL)
        page.get_by_role("button", name="Record", exact=True).click(timeout=30000)
        page.wait_for_timeout(int(seconds * 1000) + 1500)
        page.get_by_role("button", name="Stop recording").click()
        start = time.time()  # transcription starts by itself
        box = page.get_by_label("Exactly what was heard (editable)")
        expect(box).not_to_have_value("", timeout=240000)
        print(f"TRANSCRIBED in {time.time() - start:.0f}s of {seconds:.0f}s audio:\n{box.input_value()}")
        expect(page.get_by_label("BP Systolic (mmHg)")).to_have_count(1, timeout=30000)  # page refresh
        expect(page.get_by_label("BP Systolic (mmHg)")).to_have_value("130")
        expect(page.get_by_label("Prescription", exact=True)).to_have_value(re.compile(r"^Hydrocortisone cream twice daily for 7 days\.?$"))
        for label, value in [("Patient name", "TEST PATIENT"), ("Hospital No", "TEST0001"),
                             ("Doctor name", "DR. EXAMPLE")]:
            field = page.get_by_label(label, exact=True)
            field.fill(value)
            field.press("Enter")
            page.wait_for_timeout(700)
        download = page.get_by_role("button", name="Download approved PDF")
        approve = page.get_by_role("button", name="Approve document")
        expect(approve).to_be_disabled(timeout=15000)
        expect(download).to_have_count(0)

        def approve_all():
            for text in ("Patient identity is correct", "Vitals, examination", "Each medicine"):
                box = page.locator("label", has_text=text)
                expect(box).to_have_count(1, timeout=15000)  # wait out the page refresh
                box.click()
                page.wait_for_timeout(700)
            expect(approve).to_be_enabled(timeout=15000)
            approve.click()
            expect(download).to_be_visible(timeout=15000)

        approve_all()
        print("PASS no download before approval; available after")
        field = page.get_by_label("Weight (kg)")
        field.fill("64")
        field.press("Enter")
        expect(download).to_have_count(0, timeout=15000)
        expect(approve).to_be_disabled(timeout=15000)
        print("PASS an edit cancels the approval")
        approve_all()
        with page.expect_download() as d:
            download.click()
        d.value.save_as(OUT / "approved.pdf")
        print("PASS approved PDF downloaded")
        page.locator("h1").first.scroll_into_view_if_needed()
        page.screenshot(path=str(OUT / "app.png"))
        browser.close()
finally:
    server.terminate()

import pypdfium2 as pdfium
pdfium.PdfDocument(str(OUT / "approved.pdf"))[0].render(scale=1.5).to_pil().save(OUT / "approved.png")
