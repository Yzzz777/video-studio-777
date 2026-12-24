"""Locuciones: elige la voz, la sintetiza con caché, comprueba que cabe en cada escena y la mezcla con la música."""
import json
import math
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from . import VSError, hw, media, resources
from . import sounds as audio
from .project import fingerprint, read_json, write_json

STUCK = 300
FROM, AFTER = 0.25, 0.2  # silencio antes y después de la voz dentro de su escena


def check(v, where="voz"):
    if not isinstance(v, dict) or set(v) - {"id", "hablante", "velocidad", "volumen", "efectos_audio"}:
        raise VSError(f"{where}: usa id, hablante, velocidad y volumen")
    c = resources.catalog().get(v.get("id"))
    if not c or c["tipo"] != "voz":
        raise VSError(f"{where}.id: elige una de {', '.join(k for k, x in resources.catalog().items() if x['tipo'] == 'voz')}")
    who = v.get("hablante")
    if who is not None and who not in c.get("hablantes", {}):
        raise VSError(f"{where}.hablante: {c['titulo']} admite {', '.join(c.get('hablantes', {})) or 'solo una voz, sin hablante'}")
    out = {"id": v["id"], **({"hablante": who} if who else {}), **({"efectos_audio": audio.check_voice(v["efectos_audio"])} if v.get("efectos_audio") else {})}
    for k, a, b in (("velocidad", 0.7, 1.4), ("volumen", 0.3, 1.5)):
        x = v.get(k, 1.0)
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not a <= x <= b:
            raise VSError(f"{where}.{k}: entre {a} y {b}")
        out[k] = float(x)
    return out


def order(voz, texts, cache):
    """Qué archivos corresponden a cada texto y la orden para grabar los que falten: ({texto: (wav, json)}, orden, encargo)."""
    c = resources.catalog()[voz["id"]]
    for need in ("motor-voz", voz["id"]):
        if not resources.installed(need):
            raise VSError(f"Falta instalar «{resources.catalog()[need]['titulo']}». Hazlo en Voces o con: resources install {need}")
    who = c.get("hablantes", {}).get(voz.get("hablante")) if "hablantes" in c else None
    if "hablantes" in c and who is None:
        who = 0
    cache.mkdir(parents=True, exist_ok=True)
    out, todo = {}, []
    for t in dict.fromkeys(texts):
        k = "v" + fingerprint(["voz2", c["archivos"][0]["sha256"], who, voz["velocidad"], t])[:23]
        wav, meta = cache / f"{k}.wav", cache / f"{k}.json"
        out[t] = (wav, meta)
        if not (wav.exists() and meta.exists()):
            todo.append({"texto": t, "wav": str(wav), "json": str(meta)})
    home = resources.home()
    py = home / "motor" / "python" / ("python.exe" if hw.WIN else "bin/python3")
    cmd = [str(py) if py.exists() else sys.executable, str(resources.CATALOG.parents[1] / "scripts" / "decir.py")]
    return out, cmd, {"motor": str(home / "motor" / "voz"), "modelo": str(home / "voces" / f"{c['modelo']}.onnx"), "hablante": who, "velocidad": voz["velocidad"], "textos": todo}


def speak_aside(voz, texts, cache, calm=False):
    """Encarga las frases que falten a otro proceso y no espera; con 'calm', sin estorbar. Devuelve {texto: (wav, json)}: cada una está lista cuando aparece su wav."""
    out, cmd, msg = order(voz, texts, cache)
    flag, need = cache / "voz.json", [Path(t["wav"]).name for t in msg["textos"]]
    busy = read_json(flag) if flag.is_file() else {}
    covered = hw.alive(busy.get("pid")) and set(need) <= set(busy.get("faltan", [])) and (calm or not busy.get("calma"))  # ya se está grabando
    if need and not covered:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **({"creationflags": 0x08000040} if calm and hw.WIN else hw.POPEN_FLAGS))
        p.stdin.write(json.dumps(msg).encode())
        p.stdin.close()
        write_json(flag, {"pid": p.pid, "faltan": need, "calma": calm})
    return out


def speak(voz, texts, cache):
    """Devuelve {texto: (wav, datos)}. Solo sintetiza lo que no esté ya hecho."""
    out, cmd, msg = order(voz, texts, cache)
    if msg["textos"]:
        with tempfile.TemporaryFile() as err:
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, **hw.POPEN_FLAGS)
            try:
                p.stdin.write(json.dumps(msg).encode())
                p.stdin.close()
                guard = None
                while True:  # solo falla si pasa mucho rato sin terminar una frase; lo ya grabado se conserva
                    if guard:
                        guard.cancel()
                    guard = threading.Timer(STUCK, p.kill)
                    guard.start()
                    if not p.stdout.readline():
                        break
                code = p.wait()
            finally:
                if guard:
                    guard.cancel()
                p.kill()
                p.stdout.close()
            err.seek(0)
            log = err.read().decode("utf-8", "replace").strip()
        if code:
            raise VSError("La voz ha fallado: " + (log[-400:] or f"lleva {STUCK // 60} minutos sin avanzar. Repite: lo ya grabado se conserva."))
    return {t: (wav, read_json(meta)) for t, (wav, meta) in out.items()}


def starts(scenes):
    t, out = 0.0, []
    for e in scenes:
        out.append(t)
        t += e["dur"]
    return out


def narration(m, cache, strict=True):
    """Locución de un plan motion: clips con su momento, palabras con su tiempo y escenas que se quedan cortas."""
    es = m["escenas"]
    said = [(i, t, e["locucion"]) for i, (t, e) in enumerate(zip(starts(es), es)) if e.get("locucion")]
    if not said:
        return {"clips": [], "palabras": [], "cortas": {}}
    if not m.get("voz"):
        raise VSError("Hay locuciones pero no has elegido voz (motion.voz).")
    done = speak(m["voz"], [x[2] for x in said], cache)
    clips, words, short = [], [], {}
    for i, t, text in said:
        wav, d = done[text]
        need = math.ceil((FROM + d["dur"] + AFTER) * 2) / 2
        if need > es[i]["dur"]:
            short[i] = need
        clips.append((audio.treat(wav, m["voz"].get("efectos_audio"), cache), t + FROM))
        words += [[round(t + FROM + a, 3), round(t + FROM + b, 3), w] for a, b, w in d["palabras"]]
    if short and strict:
        raise VSError("La voz no cabe en " + ", ".join(f"la escena {i + 1} (necesita {n:g} s)" for i, n in short.items())
                      + ". Acorta el texto o usa: fit")
    return {"clips": clips, "palabras": words, "cortas": short}


def mix_args(music, clips, volume, out, sounds=(), tune=1.0):
    args, graph = mix(music, clips, volume, sounds, tune)
    return [*args, "-filter_complex", graph, "-map", "[o]", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(out)]


def mix(music, clips, volume, sounds=(), tune=1.0, length=0.0):
    """Entradas y filtro que deja el sonido en [o]. La música baja sola mientras habla la voz o suena una capa, y un limitador
    evita picos. Sin música hace falta 'length'."""
    args, flt = ["-i", str(music)] if music else ["-f", "lavfi", "-t", f"{length:.4f}", "-i", "anullsrc=r=48000:cl=stereo"], []
    end = "alimiter=limit=0.7:attack=4:release=70:level=0"
    if not clips and not sounds:
        return args, f"[0:a]volume={1.585 * tune:.3f},{end}[o]"
    for n, (wav, t, *skip) in enumerate(clips, 1):  # skip: segundos que ya han pasado si se empieza a mitad de la frase
        args += [*(["-ss", f"{skip[0]:.4f}"] if skip else []), "-i", str(wav)]
        flt.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={round(t * 1000)}:all=1[c{n}]")
    if clips:
        names = "".join(f"[c{n}]" for n in range(1, len(clips) + 1))
        flt.append(f"{names}amix=inputs={len(clips)}:normalize=0:dropout_transition=0,highpass=f=80,"
                   f"acompressor=threshold=-20dB:ratio=3:attack=6:release=90:makeup=2,volume={volume:.2f},apad,asplit[v][k]")
    for n, s in enumerate(sounds, len(clips) + 1):  # las capas suenan como son: solo volumen y un borde suave para que no haya chasquidos
        entry, chain = audio.piece(s)
        if s.get("tempo"):  # vídeo acelerado o a cámara lenta: justo después de leer el trozo
            v, steps = s["tempo"], []
            while v < 0.5:
                v, steps = v / 0.5, [*steps, "atempo=0.5"]
            i = chain.index(",", chain.index("atrim=end=")) + 1
            chain = chain[:i] + ",".join([*steps, f"atempo={v:.6f}"]) + "," + chain[i:]
        args += entry
        flt.append(f"[{n}:a:0]{chain},adelay={round(s['ini'] * 1000)}:all=1[s{n}]")
    if sounds:
        names = "".join(f"[s{n}]" for n in range(len(clips) + 1, len(clips) + len(sounds) + 1))
        flt.append(f"{names}amix=inputs={len(sounds)}:normalize=0:dropout_transition=0,apad,asplit[v2][k2]")
    both = clips and sounds
    if both:
        flt.append("[k][k2]amix=inputs=2:normalize=0[k3]")
    flt.append(f"[0:a]volume={(0.8 if clips else 1.585) * tune:.3f}[m];[m]{'[k3]' if both else '[k]' if clips else '[k2]'}sidechaincompress=threshold=0.03:ratio=7:attack=18:release=380[d]")
    flt.append(f"[d]{'[v]' if clips else ''}{'[v2]' if sounds else ''}amix=inputs={3 if both else 2}:duration=first:normalize=0,{end}[o]")
    return args, ";".join(flt)
