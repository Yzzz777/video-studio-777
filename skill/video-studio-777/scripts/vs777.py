#!/usr/bin/env python3
"""Video Studio 777 · ! Yzzzzz — línea de comandos. Siempre responde en JSON."""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
if sys.version_info < (3, 11):
    sys.exit("Hace falta Python 3.11 o posterior.")

from vscore import VERSION, VSError, channel, control, draft, hw, library, looks, media, plan as plans, project as proj, propose, quick, render, resources, styles, study, subs  # noqa: E402


def status(p, verify=False):
    out = {"proyecto": p.data["nombre"], "carpeta": str(p.root), "medios": {}, "planes": {}}
    for mid, m in p.data["medios"].items():
        try:
            p.check_original(mid, full=verify)
            ok = "intacto (SHA-256)" if verify else "sin cambios"
        except VSError as e:
            ok = str(e)
        out["medios"][mid] = {k: m[k] for k in ("ruta", "duracion", "ancho", "alto", "fps", "audio")} | {"clase": media.kind_of(m), "original": ok}
    for n in p.plan_names():
        _, d = p.load_plan(n)
        test = p.data["pruebas"].get(n)
        out["planes"][n] = {"preset": d["preset"], "tipo": "motion" if "motion" in d else "montaje", "partes": len(d["motion"]["escenas"] if "motion" in d else d["segmentos"]),
                            "duracion": round(plans.duration(d), 2),
                            "prueba": test["archivo"] if test else None, "aprobado": p.is_approved(n, d)}
    st = p.root / "estado.json"
    out["trabajo"] = proj.read_json(st) if st.exists() else None
    out["salidas"] = sorted(f.name for f in (p.root / "salidas").glob("*.mp4") if ".part" not in f.name)
    return out


def main():
    ap = argparse.ArgumentParser(prog="vs777", description=__doc__)
    ap.add_argument("--version", action="version", version=VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def cmd(name, help, project=True):
        c = sub.add_parser(name, help=help)
        if project:
            c.add_argument("proyecto", help="carpeta del proyecto")
        return c

    cmd("doctor", "hardware, herramientas y codificadores que funcionan", False)
    cmd("info", "escenas, voces y estilos disponibles", False)
    cmd("app", "abrir la aplicación con un proyecto")
    c = cmd("resources", "voces y motores opcionales", False)
    c.add_argument("accion", choices=("list", "install", "remove"))
    c.add_argument("ids", nargs="*")
    cmd("sound", "preparar un sonido de la biblioteca para escucharlo", False).add_argument("id")
    c = cmd("profiles", "perfiles de estilo", False)
    c.add_argument("accion", choices=("list", "show", "use", "save"))
    c.add_argument("dato", nargs="?", help="id del perfil o, para save, un JSON")
    c = cmd("init", "crear un proyecto")
    c.add_argument("--name")
    cmd("import", "registrar vídeos (no los copia ni los modifica) y copiar al proyecto fotos y sonidos").add_argument("archivos", nargs="+")
    c = cmd("analyze", "silencios, volumen y cambios de plano")
    c.add_argument("medio")
    c.add_argument("--noise", type=float, default=-35, help="umbral de silencio en dB")
    c.add_argument("--min-silence", type=float, default=0.5)
    c.add_argument("--scene", type=float, default=12, help="umbral de cambio de plano (0-100)")
    c = cmd("propose", "crear un plan que quita los silencios")
    c.add_argument("medio")
    c.add_argument("--preset", default="1080p30", choices=plans.PRESETS)
    c.add_argument("--margin", type=float, default=0.12)
    c = cmd("cutlist", "proponer cortes, ganchos y textos desde lo que se dice; no crea ningún plan")
    c.add_argument("medio")
    c.add_argument("--target", type=float, default=60, help="segundos que buscas, de 5 a 600")
    c = cmd("cutlist-apply", "crear una versión nueva con las frases elegidas de la propuesta")
    c.add_argument("medio")
    c.add_argument("--mode", default="editorial", choices=propose.MODES)
    c.add_argument("--use", type=int, nargs="+", help="números de frase; si no, las marcadas")
    c.add_argument("--preset", default="vertical1080p30", choices=plans.PRESETS)
    c.add_argument("--palette", default="gotham", choices=looks.PALETTES)
    c = cmd("plan", "validar un JSON y guardarlo como versión nueva")
    c.add_argument("archivo")
    c.add_argument("--profile", help="completa voz, subtítulos, colores y ritmo con un perfil, o 'activo'")
    c = cmd("transcribe", "sacar las palabras de un vídeo grabado, en este equipo")
    c.add_argument("medio")
    c.add_argument("--lang", default="es")
    c = cmd("fit", "alargar las escenas donde no cabe la voz, en una versión nueva")
    c.add_argument("--plan")
    c = cmd("still", "ver fotogramas sueltos sin hacer vídeo")
    c.add_argument("--plan", help="versión, o 'borrador'")
    c.add_argument("--at", type=float, nargs="+", required=True)
    c.add_argument("--no-layers", action="store_true", help="solo las escenas, sin las capas")
    c = cmd("quick", "ver y oír al momento un trozo del borrador, a baja calidad")
    c.add_argument("--plan", required=True, help="versión, o 'borrador'")
    c.add_argument("--start", type=float, default=0)
    c.add_argument("--duration", type=float, default=8, help="de 1 a 60 s")
    c.add_argument("--warm", action="store_true", help="no reproduce nada: va grabando en segundo plano las voces que falten")
    c = cmd("say", "escuchar una voz")
    c.add_argument("texto")
    c.add_argument("--voice", required=True)
    c.add_argument("--speaker")
    c.add_argument("--speed", type=float, default=1.0)
    c = cmd("preview", "prueba de 5-15 s")
    c.add_argument("--plan")
    c.add_argument("--start", type=float, default=0)
    c.add_argument("--duration", type=float, default=10)
    c.add_argument("--force", action="store_true")
    c = cmd("approve", "registrar el sí del usuario")
    c.add_argument("--plan", required=True)
    c.add_argument("--note", default="", help="palabras del usuario")
    c.add_argument("--direct", action="store_true", help=argparse.SUPPRESS)  # solo la aplicación, cuando la persona pulsa Exportar
    cmd("study", "medir el ritmo y el color de un vídeo de referencia").add_argument("medio")
    c = cmd("search-images", "buscar imágenes de licencia libre en Openverse; solo se envía el texto")
    c.add_argument("texto")
    c.add_argument("--page", type=int, default=1)
    cmd("add-image", "bajar una imagen encontrada, con su autor y su licencia").add_argument("id")
    cmd("look-channel", "ver la página pública de un canal y hacer capturas para aprender su estilo").add_argument("url")
    c = cmd("export", "exportar un plan aprobado")
    c.add_argument("--plan", required=True)
    c.add_argument("--encoder", default="auto", choices=("auto", "libx264", "h264_qsv"))
    c.add_argument("--name", help="nombre del archivo final, sin carpeta")
    c.add_argument("--to", help="carpeta que ya exista donde dejar también una copia")
    c.add_argument("--short", type=int, choices=(720, 1080), help="lado corto en píxeles; si no, el del formato")
    c.add_argument("--force", action="store_true")
    batch = cmd("batch", "exportar varios planes aprobados, uno detrás de otro")
    batch.add_argument("--plan", required=True, nargs="+")
    batch.add_argument("--to", help="carpeta que ya exista donde dejar también una copia")
    batch.add_argument("--short", type=int, choices=(720, 1080))
    for c in (c, batch):
        c.add_argument("--fps", type=int, choices=(30, 60), help="fotogramas por segundo; si no, los del formato")
        c.add_argument("--quality", default="final", choices=("ligera", "final", "alta"))
        c.add_argument("--mbps", type=float, help="bitrate fijo, de 1 a 80; sustituye a --quality")
    cmd("status", "estado del proyecto").add_argument("--verify", action="store_true", help="recalcula el SHA-256")
    cmd("view", "todos los datos del proyecto para la aplicación")
    c = cmd("scenes", "guardar escenas editadas como versión nueva")
    c.add_argument("--plan", required=True)
    c.add_argument("archivo", help="JSON con la lista de escenas")
    c = cmd("draft", "borrador compartido con la aplicación")
    c.add_argument("accion", choices=("start", "show", "commit", "discard", "format", "check"))
    c.add_argument("--file", help="para check: JSON con el plan que se quiere comprobar; no guarda nada")
    c.add_argument("--preset", help="para format: formato nuevo del vídeo")
    c = cmd("scopes", "histograma de un fotograma")
    c.add_argument("--plan", required=True, help="versión, o 'borrador'")
    c.add_argument("--at", type=float, required=True)
    cmd("reject", "rechazar un plan").add_argument("--plan", required=True)
    cmd("pause", "pausar el trabajo en curso")
    cmd("resume", "reanudar el trabajo en pausa")
    cmd("cancel", "cancelar el trabajo en curso")
    cmd("clean", "vaciar la caché del proyecto")
    a = ap.parse_args()

    if a.cmd == "doctor":
        return hw.doctor()
    if a.cmd == "info":
        return control.info()
    if a.cmd == "sound":
        hw.hurry()
        return {"wav": str(control.sound_file(a.id))}
    if a.cmd == "resources":
        if a.accion == "list":
            return {"recursos": resources.listing()}
        return {"hecho": [getattr(resources, a.accion)(i) for i in a.ids]}
    if a.cmd == "profiles":
        if a.accion == "list":
            return {"activo": styles.active(), "perfiles": [styles.get(n) for n in styles.names()]}
        if a.accion == "save":
            return {"perfil": styles.save(proj.read_json(a.dato))}
        return {"perfil": styles.get(a.dato)} if a.accion == "show" else {"activo": styles.use(a.dato)}
    if a.cmd == "init":
        p = proj.Project.create(a.proyecto, a.name)
        return {"proyecto": p.data["nombre"], "carpeta": str(p.root)}
    p = proj.Project(a.proyecto)
    if a.cmd == "import":
        out = {}
        for f in a.archivos:
            mid, m = p.import_media(f)
            out[mid] = m
        return out
    if a.cmd == "analyze":
        m = p.media(a.medio)
        with render.heavy_lock():
            r = media.analyze(p.check_original(a.medio), m, a.noise, a.min_silence, a.scene)
        proj.write_json(p.root / "analisis" / f"{a.medio}.json", r)
        return r
    if a.cmd == "propose":
        p.media(a.medio)
        r = proj.read_json(p.root / "analisis" / f"{a.medio}.json")
        d = plans.validate(plans.without_silences(a.medio, r, a.preset, a.margin), p)
        return {"plan": p.add_plan(d), "duracion_original": r["duracion"],
                "duracion_nueva": round(plans.duration(d), 2), "contenido": d}
    if a.cmd == "cutlist":
        return propose.make(p, a.medio, a.target)
    if a.cmd == "cutlist-apply":
        return propose.apply(p, a.medio, a.mode, a.use, a.preset, a.palette)
    if a.cmd == "plan":
        d = proj.read_json(a.archivo)
        if a.profile:
            styles.apply(d, None if a.profile == "activo" else a.profile)
        d = plans.validate(d, p)
        return {"plan": p.add_plan(d), "duracion": round(plans.duration(d), 2), "contenido": d}
    if a.cmd == "app":
        return control.open_app(p)
    if a.cmd == "scopes":
        hw.hurry()
        return draft.scopes(p, a.plan, a.at)
    if a.cmd == "draft":
        if a.accion == "format":
            return draft.settings(p, {"formato": a.preset}, "persona")
        if a.accion == "check":
            return {"plan": plans.validate(proj.read_json(a.file), p)}
        return {"start": draft.start, "show": draft.summary, "commit": draft.commit, "discard": draft.discard}[a.accion](p)
    if a.cmd == "transcribe":
        with render.heavy_lock():
            return subs.transcribe(p, a.medio, a.lang)
    if a.cmd == "search-images":
        return library.search(p, a.texto, a.page)
    if a.cmd == "add-image":
        return library.add(p, a.id)
    if a.cmd == "look-channel":
        return channel.look(p, a.url)
    if a.cmd == "study":
        with render.heavy_lock():
            return study.study(p, a.medio)
    if a.cmd == "fit":
        return draft.fit(p, a.plan)
    if a.cmd == "still":
        hw.hurry()
        return draft.still(p, a.plan, a.at, not a.no_layers)
    if a.cmd == "quick":
        if a.warm:
            return quick.warm(p, a.plan)
        hw.hurry()
        return quick.play(p, a.plan, a.start, a.duration)
    if a.cmd == "say":
        return draft.say(p, a.texto, {"id": a.voice, "velocidad": a.speed, **({"hablante": a.speaker} if a.speaker else {})})
    if a.cmd == "preview":
        return render.preview(p, a.plan, a.start, a.duration, a.force)
    if a.cmd == "approve":
        return {"aprobado": p.approve(a.plan, a.note, a.direct)}
    if a.cmd == "export":
        return render.export(p, a.plan, a.encoder, a.force, a.name, a.to, a.short, a.fps, a.quality, a.mbps)
    if a.cmd == "batch":
        return render.export_all(p, a.plan, to=a.to, short=a.short, fps=a.fps, quality=a.quality, mbps=a.mbps)
    if a.cmd == "status":
        return status(p, a.verify)
    if a.cmd in ("pause", "resume", "cancel"):
        control.signal(p, a.cmd)
        return {a.cmd: True}
    if a.cmd == "view":
        return control.view(p)
    if a.cmd == "scenes":
        return {"plan": control.save_scenes(p, a.plan, proj.read_json(a.archivo))}
    if a.cmd == "reject":
        control.reject(p, a.plan)
        return {"rechazado": a.plan}
    if a.cmd == "clean":
        with render.heavy_lock():
            render.prune_cache(p.root / "cache", 0)
        return {"cache": "vacía"}


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    try:
        print(json.dumps({"ok": True, **main()}, ensure_ascii=False, indent=2))
    except VSError as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False, indent=2))
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)
