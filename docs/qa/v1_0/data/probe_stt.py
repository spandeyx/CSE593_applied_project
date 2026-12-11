"""Speech-in check for the names routing depends on: macOS `say` speaks each question, Whisper transcribes it,
and the transcript is compared with the work names the router matches (case-sensitive word match).
Also a voice round trip: Kokoro speaks a sentence with the names, Whisper transcribes it back."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from client import new_session, request  # noqa: E402

WORKS = ["Apology", "Charmides", "Crito", "Euthyphro", "Gorgias", "Laches", "Lysis", "Meno", "Protagoras"]
QUESTIONS = [
    "In the Euthyphro, what is piety?",
    "In the Charmides, what is temperance?",
    "What does Callicles say in the Gorgias?",
    "In the Laches, how is courage defined?",
    "In the Lysis, what is friendship?",
    "What does Protagoras say about virtue?",
    "In the Meno, what is the torpedo fish?",
    "What did Chaerephon ask the oracle in the Apology?",
    "Why does Socrates refuse to escape in the Crito?",
    "What does Xenophon say about Socrates?",
]
VOICES = sys.argv[2:] or ["Samantha", "Daniel"]
rows = []
tmp = Path(tempfile.mkdtemp())
for voice in VOICES:
    for q in QUESTIONS:
        aiff, wav = tmp / "q.aiff", tmp / "q.wav"
        subprocess.run(["say", "-v", voice, "-o", str(aiff), q], check=True)
        subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(aiff), str(wav)], check=True)
        s, b, _ = request("POST", "/api/transcribe", raw=wav.read_bytes(), headers={"Content-Type": "audio/wav"})
        text = json.loads(b).get("text", "") if s == 200 else f"HTTP {s}"
        want = [w for w in WORKS if re.search(rf"\b{w}\b", q)]
        got = [w for w in WORKS if re.search(rf"\b{w}\b", text)]
        row = {"voice": voice, "said": q, "heard": text, "work_said": want, "work_heard": got, "match": want == got}
        rows.append(row)
        print(("OK   " if row["match"] else "MISS ") + f"{voice}: {q!r} -> {text!r}", flush=True)

sid = new_session("conversation")
for sentence in ["Euthyphro, Charmides and Chaerephon all spoke with Socrates.",
                 "Callicles argued with Socrates in the Gorgias; Laches and Nicias discussed courage."]:
    s, audio, _ = request("POST", f"/api/sessions/{sid}/speech", {"text": sentence})
    (tmp / "k.wav").write_bytes(audio)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(tmp / "k.wav"), str(tmp / "k16.wav")], check=True)
    s2, b, _ = request("POST", "/api/transcribe", raw=(tmp / "k16.wav").read_bytes(), headers={"Content-Type": "audio/wav"})
    heard = json.loads(b).get("text") if s2 == 200 else f"HTTP {s2} {b[:100]!r}"
    rows.append({"voice": "kokoro", "said": sentence, "heard": heard})
    print(f"KOKORO {sentence!r} -> {heard!r}", flush=True)
json.dump(rows, open(sys.argv[1], "w"), indent=1)
