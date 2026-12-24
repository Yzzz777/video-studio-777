#!/usr/bin/env python3
"""Convierte textos en voz con Piper. Es un proceso aparte: al acabar libera toda su memoria.

Recibe por la entrada un JSON {modelo, hablante, velocidad, textos: [{texto, wav, json}]} y escribe cada WAV y
los tiempos estimados de cada palabra.
"""
import json
import os
import re
import sys
import wave
from pathlib import Path

sys.dont_write_bytecode = True
job = json.loads(sys.stdin.buffer.read())
sys.path.insert(0, job["motor"])

import numpy as np  # noqa: E402
from piper import PiperVoice, SynthesisConfig  # noqa: E402

voice = PiperVoice.load(job["modelo"])
cfg = SynthesisConfig(speaker_id=job["hablante"], length_scale=1 / job["velocidad"], noise_scale=0.6, noise_w_scale=0.7)
RATE = voice.config.sample_rate


def words(text):
    """[mostrado|dicho] enseña una cosa y pronuncia otra."""
    out = []
    for m in re.finditer(r"\[([^|\]]+)\|([^\]]+)\](\S*)|(\S+)", text):
        out.append((m[1] + m[3], m[2] + m[3]) if m[1] else (m[4], m[4]))
    return out


def weight(said):
    n = sum(len(p) for p in voice.phonemize(re.sub(r"[^\w']", " ", said)) if p)
    return max(1.2, n) + (2.5 if said[-1] in ",;:" else 0)


for t in job["textos"]:
    if Path(t["wav"]).exists():  # otro proceso la ha grabado mientras tanto
        continue
    ws, sentences, cur = words(t["texto"]), [], []
    for w in ws:
        cur.append(w)
        if re.search(r"[.!?…]$", w[1]):
            sentences.append(cur)
            cur = []
    if cur:
        sentences.append(cur)
    audio, times, at = [], [], 0.0
    for s in sentences:
        pcm = np.concatenate([np.frombuffer(c.audio_int16_bytes, np.int16) for c in voice.synthesize(" ".join(x[1] for x in s), cfg)])
        loud = np.flatnonzero(np.abs(pcm.astype(np.int32)) > 350)
        if len(loud):
            pcm = pcm[max(0, loud[0] - RATE // 50):loud[-1] + RATE // 12]
        dur, ks = len(pcm) / RATE, [weight(x[1]) for x in s]
        x, scale = at, dur / sum(ks)
        for (shown, _), k in zip(s, ks):
            times.append([round(x, 3), round(x + k * scale, 3), shown])
            x += k * scale
        pause = np.zeros(int(RATE * 0.16), np.int16)
        audio += [pcm, pause]
        at += dur + len(pause) / RATE
    pcm = np.concatenate(audio[:-1])
    peak = max(1, int(np.abs(pcm.astype(np.int32)).max()))
    pcm = (pcm.astype(np.float32) * min(4.0, 26000 / peak)).astype(np.int16)
    tmp = Path(f"{t['wav']}.{os.getpid()}.part")
    with wave.open(str(tmp), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(pcm.tobytes())
    Path(t["json"]).write_text(json.dumps({"dur": round(len(pcm) / RATE, 3), "palabras": times}, ensure_ascii=False), encoding="utf-8")
    try:
        tmp.replace(t["wav"])
    except PermissionError:  # ya la ha puesto otro y se está leyendo
        tmp.unlink(missing_ok=True)
    print("ok", flush=True)
