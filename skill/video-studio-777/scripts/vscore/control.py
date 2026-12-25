"""Lo que comparten la aplicación de Windows, el servidor MCP y la línea de órdenes: ver y dirigir un proyecto."""
import array
import json
import os
import subprocess
import time
import wave
from pathlib import Path

from . import HOME, VSError, elements, hw, layers, looks, media, motion, resources, sounds, styles
from . import plan as plans
from .project import Project, now, read_json

ACTIVE = ("en curso", "en pausa")
APP = "VideoStudio777.exe" if hw.WIN else "VideoStudio777"
ACTIONS = ("inicio", "abrir_proyecto", "ir_a", "reproducir", "pausar", "panel")
PANELS = ("medios", "escenas", "texto", "fondos", "efectos", "audio", "voces", "estilo", "archivos", "chat", "propiedades", "proceso")


def projects_dir():
    """Carpeta de proyectos: la de al lado del programa o, si no hay, la de más arriba."""
    if os.environ.get("VS777_PROYECTOS"):
        return Path(os.environ["VS777_PROYECTOS"])
    for d in ([HOME, HOME.parent] if HOME else []) + list(Path(__file__).resolve().parents)[2:8]:
        if (d / "proyectos").is_dir():
            return d / "proyectos"
    raise VSError("No encuentro la carpeta 'proyectos'.")


def projects():
    root = projects_dir()
    return sorted(f.parent.name for f in root.glob("*/proyecto.json"))


def named(name):
    """Proyecto por nombre: nunca se acepta una ruta."""
    if name not in projects():
        raise VSError(f"No existe el proyecto {name!r}. Hay: {', '.join(projects()) or 'ninguno'}")
    return Project(projects_dir() / name)


def job(p):
    f = p.root / "estado.json"
    if not f.exists():
        return None
    st = read_json(f)
    if st.get("estado") in ACTIVE and not hw.alive(st.get("pid")):
        st["estado"] = "interrumpido"
        st["error"] = "El trabajo se cortó. Vuelve a lanzarlo: se reutiliza lo ya hecho."
    return st


def signal(p, what):
    st = job(p)
    if not st or st["estado"] not in ACTIVE:
        raise VSError("No hay ningún trabajo en marcha.")
    if what == "pause":
        (p.root / "pausa").touch()
        return
    if what == "cancel":
        (p.root / "cancelar").touch()
    (p.root / "pausa").unlink(missing_ok=True)


def reject(p, name):
    p.load_plan(name)
    p.data["aprobaciones"].pop(name, None)
    p.data.setdefault("rechazos", {})[name] = {"fecha": now()}
    p.save()


def save_scenes(p, name, scenes):
    """Escenas cambiadas a mano: siempre crea una versión nueva y conserva la anterior."""
    _, d = p.load_plan(name)
    if "motion" in d:
        d["motion"]["escenas"] = scenes
    else:
        d["segmentos"] = scenes
    return p.add_plan(plans.validate(d, p))


def sound_file(sid):
    """Sonido de la biblioteca listo para escuchar, en la carpeta de la aplicación."""
    if not HOME:
        raise VSError("No encuentro la carpeta de Video Studio 777. Crea la aplicación con scripts/build_app.py.")
    return sounds.render(sid, HOME / "motor" / "sonidos")


def info():
    """Lo que la aplicación necesita para dibujar sus formularios: sale del mismo sitio que la validación."""
    return {"catalogo": {k: {"campos": {f: {"regla": list(r), "obligatorio": bool(need)} for f, (r, need) in s.items()}, "efectos": motion.EFFECTS[k]} for k, s in motion.SCENES.items()},
            "capas": {"entradas": list(layers.MOVES), "formas": list(layers.SHAPES), "medida": layers.CUSTOM, "curvas": layers.CURVES}, "paletas": [{"id": k, "nombre": n, "descripcion": d, "tema": t, "fondo": f} for k, (n, d, t, f) in looks.PALETTES.items()], "formatos": [{"id": k, "nombre": n, "ancho": plans.PRESETS[k][0], "alto": plans.PRESETS[k][1], "para": t} for k, (n, t) in motion.FORMATS.items()],
            "fondos": looks.listing(looks.BACKGROUNDS), "efectos": looks.listing(looks.FX), "transiciones": looks.listing(looks.TRANSITIONS),
            "sonidos": [{**s, "archivo": f"sonido-{s['id']}-{sounds.key(s['id'])}.wav"} for s in sounds.SOUNDS], "musicas": sounds.MUSIC, "efectos_audio": sounds.EFFECTS, **{("textos_animados" if k == "textos" else k): v for k, v in elements.info().items()}, "iconos": sorted(motion.ICONS), "recursos": resources.listing(), "perfiles": [styles.get(n) for n in styles.names()], "activo": styles.active()}


def app_path():
    if os.environ.get("VS777_APP"):
        return Path(os.environ["VS777_APP"])
    here = resources.CATALOG.parents[1] / "app" / APP
    return next((f for f in ((HOME / APP) if HOME else here, here) if f.is_file()), None)


def open_app(p=None, wait=False):
    exe = app_path()
    if not exe:
        raise VSError(f"No encuentro {APP}. Crea la aplicación con scripts/build_app.py.")
    child = subprocess.Popen([str(exe), *([p.root.name] if p else [])], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if wait:
        hw.settle(child)
    return {"abierta": True, "proyecto": p.root.name if p else None}


def drive(action, project=None, second=None, panel=None):
    """Mueve la aplicación desde fuera: deja una línea en motor/control.jsonl, que ella va leyendo."""
    if action not in ACTIONS:
        raise VSError(f"accion: usa {', '.join(ACTIONS)}")
    if panel is not None and panel not in PANELS:
        raise VSError(f"panel: usa {', '.join(PANELS)}")
    if second is not None and (isinstance(second, bool) or not isinstance(second, (int, float)) or not 0 <= second <= 3600):
        raise VSError("segundo: número entre 0 y 3600")
    for need, value, name in (("abrir_proyecto", project, "proyecto"), ("ir_a", second, "segundo"), ("panel", panel, "panel")):
        if action == need and value is None:
            raise VSError(f"Para {action} hace falta {name}.")
    p = named(project) if project is not None else None
    if not HOME:
        raise VSError("No encuentro la carpeta de Video Studio 777. Crea la aplicación con scripts/build_app.py.")
    opened = not hw.running(APP)
    if opened:
        open_app(p, wait=True)  # la aplicación solo atiende lo que se escribe después de arrancar
    f = HOME / "motor" / "control.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists() and f.stat().st_size > 100_000:
        f.unlink()
    row = {"n": time.time_ns(), "accion": action, "proyecto": project, "segundo": second, "panel": panel}
    with open(f, "a", encoding="utf-8") as h:
        h.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"hecho": action, "abierta_ahora": opened}


def tracks(d):
    if "motion" in d:
        return motion.tracks(d)
    t, segs = 0.0, []
    for s in d["segmentos"]:
        n = s["fin"] - s["inicio"]
        segs.append({"ini": round(t, 3), "fin": round(t + n, 3), "nombre": s["motivo"] or s["medio"], "tipo": s["medio"]})
        t += n
    done = [k for k, v in (("volumen igualado", d["audio"]["normalizar"]), ("ruido reducido", d["audio"]["reducir_ruido"])) if v]
    return {"escenas": segs, "textos": [], "efectos": [], "golpes": [round(s["ini"], 3) for s in segs[1:]],
            "musica": [{"ini": 0, "fin": round(t, 3), "nombre": ", ".join(done) or "sonido original"}]}


def medium(p, mid):
    m = p.data["medios"][mid]
    return {"id": mid, "clase": media.kind_of(m), "archivo": Path(m["ruta"]).name, "duracion": m["duracion"], "tamano": f"{m['ancho']}x{m['alto']}" if m["ancho"] else "",
            **{k: m[k] for k in ("cita", "licencia", "origen", "hay_que_citar") if k in m}}


def view(p):
    """Todo lo que la aplicación enseña de un proyecto."""
    out = {"nombre": p.data["nombre"], "carpeta": str(p.root), "medios": [], "planes": [], "archivos": []}
    for mid, m in p.data["medios"].items():
        out["medios"].append({**medium(p, mid), "ancho": m["ancho"], "alto": m["alto"], "mini": p.mini(mid),
                              "existe": p.place(m).is_file(), "analizado": (p.root / "analisis" / f"{mid}.json").exists()})
    for n in p.plan_names():
        _, d = p.load_plan(n)
        test = p.data["pruebas"].get(n)
        w, h, fps = plans.PRESETS[d["preset"]]
        out["planes"].append({"nombre": n, "preset": d["preset"], "ancho": w, "alto": h, "fps": fps, "duracion": round(plans.duration(d), 2),
                              "tipo": "motion" if "motion" in d else "montaje", "aprobado": p.is_approved(n, d),
                              "rechazado": n in p.data.get("rechazos", {}), "prueba": test and test["archivo"], "prueba_desde": test["desde"] if test else 0,
                              "pistas": tracks(d), "escenas": d["motion"]["escenas"] if "motion" in d else d["segmentos"]})
    for folder in ("salidas", "pruebas"):
        for f in sorted((p.root / folder).glob("*.mp4"), key=lambda f: f.stat().st_mtime, reverse=True):
            if ".part" not in f.name:
                out["archivos"].append({"ruta": f"{folder}/{f.name}", "tipo": folder, "mb": round(f.stat().st_size / 1e6, 1)})
    return out


def peaks(wav, n=700):
    """Forma de onda del audio real."""
    with wave.open(str(wav)) as w:
        data = array.array("h", w.readframes(w.getnframes()))
    step = max(1, len(data) // n)
    return [round(max(map(abs, data[i:i + step:9]), default=0) / 32768, 3) for i in range(0, len(data) - step + 1, step)][:n]
