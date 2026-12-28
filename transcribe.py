"""Speech to text. Audio stays in memory and is never written to disk.

The browser recorder produces WAV, so it is decoded here with the standard
library. PyAV is not used: PyAV releases without the `metadata_errors` option
are what broke every earlier version of this app.
"""
import io
import os
import wave

import numpy as np

RATE = 16000
# Spelling hints only. Never put the spoken headings here: Whisper then skips them. Nudges Whisper towards clinical vocabulary.
HINT = ("Outpatient consultation. Blood pressure is 120 over 80. Pulse 72. SpO2 98%. "
        "HbA1c, TSH, CBC and USG. 500 mg BD.")


class AudioError(ValueError):
    """A problem with the recording that the doctor can act on."""


def decode_wav(data: bytes) -> np.ndarray:
    try:
        with wave.open(io.BytesIO(data)) as w:
            channels, width, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
            raw = w.readframes(w.getnframes())
    except (wave.Error, EOFError) as exc:
        raise AudioError("This is not a readable WAV recording. Please record again.") from exc
    if width != 2:
        raise AudioError("Unsupported audio format (16-bit WAV needed). Please record again.")
    audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    audio = audio[: len(audio) // channels * channels].reshape(-1, channels).mean(axis=1)
    if len(audio) < rate * 0.5:
        raise AudioError("The recording is empty or too short. Please record again.")
    if np.abs(audio).max() < 0.003:
        raise AudioError("The recording is silent. Check the microphone and record again.")
    if rate != RATE:
        n = int(len(audio) * RATE / rate)
        audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio)
    return audio.astype(np.float32)


def load_model(size: str = "large-v3-turbo"):
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    try:  # the copy already on this computer; no internet needed
        path = download_model(size, local_files_only=True)
    except Exception:
        path = download_model(size)
    return WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() // 2)

def transcribe(model, data: bytes, language: str | None = "en", medicines=()):
    """Returns (text, unclear words). Settings favour keeping quiet or mumbled speech."""
    segments, _ = model.transcribe(
        decode_wav(data), language=language, beam_size=5, vad_filter=True,
        vad_parameters=dict(threshold=0.3, speech_pad_ms=600, min_silence_duration_ms=1000),
        no_speech_threshold=None, condition_on_previous_text=False, word_timestamps=True,
        initial_prompt=HINT, hotwords=", ".join(medicines) or None)
    segments = list(segments)
    text = " ".join(s.text.strip() for s in segments).strip()
    if not text:
        raise AudioError("No speech was detected. Please record again.")
    unclear = [w.word.strip(" .,") for s in segments for w in s.words or [] if w.probability < 0.5]
    return text, [w for w in dict.fromkeys(unclear) if w]