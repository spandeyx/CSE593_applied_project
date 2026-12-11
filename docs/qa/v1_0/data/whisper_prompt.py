"""Same spoken questions, Whisper with and without a vocabulary prompt (names of the dialogues and speakers)."""
import json, re, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[4] / "apps/voice_demo_v1_0"))
from avatar_demo.config import DemoConfig
from avatar_demo.transcribe import WhisperTranscriber, read_wav, clean_transcript
cfg = DemoConfig()
t = WhisperTranscriber(cfg.hf_cache, "mps")
PROMPT = ("Plato's dialogues: Apology, Charmides, Crito, Euthyphro, Gorgias, Laches, Lysis, Meno, Protagoras. "
          "Socrates, Chaerephon, Callicles, Nicias, Xenophon.")
pids = t.processor.get_prompt_ids(PROMPT, return_tensors="pt").to("mps")
WORKS = ["Apology", "Charmides", "Crito", "Euthyphro", "Gorgias", "Laches", "Lysis", "Meno", "Protagoras"]
rows = json.load(open("stt.json"))
tmp = Path(tempfile.mkdtemp()); n = ok0 = ok1 = 0
for r in rows:
    if r["voice"] == "kokoro": continue
    subprocess.run(["say", "-v", r["voice"], "-o", str(tmp/"q.aiff"), r["said"]], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(tmp/"q.aiff"), str(tmp/"q.wav")], check=True)
    audio = read_wav((tmp/"q.wav").read_bytes())
    feats = t.processor(audio, sampling_rate=16000, return_tensors="pt").input_features.to("mps", t.dtype)
    ids = t.model.generate(feats, prompt_ids=pids)
    text = clean_transcript(t.processor.batch_decode(ids, skip_special_tokens=True)[0]).replace(PROMPT, "").strip()
    want = [w for w in WORKS if re.search(rf"\b{w}\b", r["said"])]
    got = [w for w in WORKS if re.search(rf"\b{w}\b", text)]
    n += 1; ok0 += r["match"]; ok1 += want == got
    print(("OK  " if want == got else "MISS") + f" {r['voice']:9} {text!r}")
print(f"work name heard exactly: without prompt {ok0}/{n}, with prompt {ok1}/{n}")
