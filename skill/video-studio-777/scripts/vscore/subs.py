"""Subtítulos: agrupa palabras, los escribe en SRT, VTT o ASS y transcribe vídeos grabados con Whisper."""
import json
import re

from . import VSError, hw, media, resources
from .project import read_json, write_json

STYLES = ("karaoke", "caja", "limpio")
PLACES = {"abajo": 0.835, "centro": 0.6, "arriba": 0.1}


def check(s, where="subtitulos"):
    if not isinstance(s, dict) or set(s) - {"estilo", "palabras", "tam", "posicion"}:
        raise VSError(f"{where}: usa estilo, palabras, tam y posicion")
    out = {"estilo": s.get("estilo", "karaoke"), "palabras": s.get("palabras", 3), "tam": s.get("tam", 66), "posicion": s.get("posicion", "abajo")}
    if out["estilo"] not in STYLES:
        raise VSError(f"{where}.estilo: usa {', '.join(STYLES)}")
    if out["posicion"] not in PLACES:
        raise VSError(f"{where}.posicion: usa {', '.join(PLACES)}")
    for k, a, b in (("palabras", 1, 8), ("tam", 36, 120)):
        if isinstance(out[k], bool) or not isinstance(out[k], (int, float)) or not a <= out[k] <= b:
            raise VSError(f"{where}.{k}: entre {a} y {b}")
        out[k] = int(out[k])
    return out


def groups(words, n):
    """Grupos cortos que respetan la puntuación y las pausas."""
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if (nxt is None or len(cur) >= n or re.search(r"[.!?…,;:]$", w[2]) or nxt[0] - w[1] > 0.45
                or sum(len(x[2]) + 1 for x in cur) + len(nxt[2]) > 26):
            hold = min(w[1] + 0.25, nxt[0]) if nxt else w[1] + 0.35
            out.append({"a": cur[0][0], "b": round(max(hold, w[1]), 3), "p": cur})
            cur = []
    return out


def stamp(t, sep=","):
    ms = max(0, round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}{sep}{ms % 1000:03d}"


def write_files(words, base, n=7):
    """SRT y VTT para subirlos aparte: frases más largas que las que se ven en pantalla."""
    gs = groups(words, n)
    text = lambda g: " ".join(w[2] for w in g["p"])  # noqa: E731
    srt, vtt = base.with_suffix(".srt"), base.with_suffix(".vtt")
    srt.write_text("\n".join(f"{i}\n{stamp(g['a'])} --> {stamp(g['b'])}\n{text(g)}\n" for i, g in enumerate(gs, 1)), encoding="utf-8")
    vtt.write_text("WEBVTT\n\n" + "\n".join(f"{stamp(g['a'], '.')} --> {stamp(g['b'], '.')}\n{text(g)}\n" for g in gs), encoding="utf-8")
    return [srt.name, vtt.name]


def ass(words, style, size, start, length):
    """Subtítulos para un fragmento de vídeo grabado, con los tiempos relativos a su inicio."""
    w, h = size
    k, y = min(w, h) / 1080, round(h * PLACES[style["posicion"]])
    box = style["estilo"] == "caja"
    head = ("[Script Info]\nScriptType: v4.00+\n" f"PlayResX: {w}\nPlayResY: {h}\nWrapStyle: 0\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
            f"Style: S,{'Segoe UI Black' if hw.WIN else 'Noto Sans Black'},{round(style['tam'] * k * 1.15)},&H00FFFFFF,{'&H28120806' if box else '&H00100A08'},&H80000000,0,{3 if box else 1},"
            f"{round((14 if box else 7) * k)},{0 if box else round(2 * k)},5,{round(60 * k)},{round(60 * k)},0\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Text\n")
    t2 = lambda t: f"{int(t // 3600)}:{int(t // 60) % 60:02d}:{t % 60:05.2f}"  # noqa: E731
    clean = lambda s: re.sub(r"[{}\\\n]", "", s)  # noqa: E731
    rows = []
    for g in groups([x for x in words if x[1] > start and x[0] < start + length], style["palabras"]):
        for i, x in enumerate(g["p"]):
            a = max(0.0, x[0] - start)
            b = min(length, (g["p"][i + 1][0] if i + 1 < len(g["p"]) else g["b"]) - start)
            if b - a < 0.02:
                continue
            on = style["estilo"] != "limpio"
            line = " ".join((r"{\c&H003CC9FF&}" + clean(z[2]) + r"{\c&H00FFFFFF&}") if on and j == i else clean(z[2]) for j, z in enumerate(g["p"]))
            rows.append(f"Dialogue: 0,{t2(a)},{t2(b)},S,{{\\pos({w // 2},{y})}}{line}")
    return head + "\n".join(rows) + "\n"


def transcribe(p, mid, lang="es"):
    """Palabras con sus tiempos, sacadas del audio original. Todo en este equipo."""
    if not resources.installed("subtitulos"):
        raise VSError("Falta instalar los subtítulos automáticos. Hazlo en Voces o con: resources install subtitulos")
    if not re.fullmatch(r"[a-z]{2}|auto", lang):
        raise VSError("Idioma no válido: usa es, en, fr… o auto")
    if not p.media(mid)["audio"]:
        raise VSError("Ese archivo no tiene sonido.")
    src, cache, folder = p.check_original(mid), p.root / "cache", resources.home() / "motor" / "whisper"
    exe = next(folder.rglob("whisper-cli.exe" if hw.WIN else "whisper-cli"), None)
    if not exe:
        raise VSError("No encuentro whisper-cli. Reinstala los subtítulos automáticos.")
    cache.mkdir(exist_ok=True)
    wav, base = cache / f"{mid}.16k.wav", cache / f"{mid}.palabras"
    media.run([hw.tool("ffmpeg"), "-v", "error", "-nostdin", "-y", *media.SAFE_INPUT, "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)], timeout=1800)
    media.run([str(exe), "-m", str(folder / "ggml-base-q5_1.bin"), "-f", str(wav), "-l", lang, "-t", "4", "-ml", "1", "-sow", "-oj", "-of", str(base), "-np"], timeout=7200)
    raw = json.loads(base.with_suffix(".palabras.json").read_text(encoding="utf-8", errors="replace"))["transcription"]
    words = []
    for s in raw:
        text = s["text"].strip()
        if not text or re.fullmatch(r"[\[(♪].*", text):
            continue
        a, b = s["offsets"]["from"] / 1000, s["offsets"]["to"] / 1000
        if words and not re.search(r"\w", text):  # puntuación suelta: se une a la palabra anterior
            words[-1][2] += text
        else:
            words.append([a, max(b, a + 0.05), text])
    write_json(p.root / "analisis" / f"{mid}.palabras.json", {"idioma": lang, "palabras": words})
    files = write_files(words, p.root / "analisis" / mid) if words else []
    wav.unlink(missing_ok=True)
    base.with_suffix(".palabras.json").unlink(missing_ok=True)
    return {"medio": mid, "palabras": len(words), "archivos": files, "texto": " ".join(w[2] for w in words)[:1500]}


def heard(m, project):
    """Lo que se dice en las capas de vídeo y audio ya transcritas, con los segundos del vídeo montado."""
    out = []
    for c in m.get("capas", []):
        if c["tipo"] not in ("audio", "video") or not c.get("medio") or c.get("alreves") or not c.get("volumen", 1):
            continue
        f = project.root / "analisis" / f"{c['medio']}.palabras.json"
        if f.is_file():
            v = c.get("velocidad", 1)
            for a, b, w in read_json(f)["palabras"]:
                t = c["ini"] + (a - c.get("desde", 0)) / v
                if c["ini"] - 0.02 <= t < c["fin"]:
                    out.append([round(max(t, c["ini"]), 3), round(min(c["ini"] + (b - c.get("desde", 0)) / v, c["fin"]), 3), w])
    return sorted(out)


def words_of(p, mid):
    f = p.root / "analisis" / f"{mid}.palabras.json"
    if not f.exists():
        raise VSError(f"Para subtitular {mid} hay que transcribirlo antes: transcribe {mid}")
    return read_json(f)["palabras"]
