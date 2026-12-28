import sys, traceback, inspect, av, faster_whisper
from faster_whisper import audio
print("av", av.__version__, "fw", faster_whisper.__version__, sys.executable)
print([l.strip() for l in inspect.getsource(audio.decode_audio).splitlines() if "av.open" in l or "metadata_errors" in l])
try:
    a = audio.decode_audio(sys.argv[1]); print("decode OK", a.shape)
except Exception:
    traceback.print_exc(limit=-2)
