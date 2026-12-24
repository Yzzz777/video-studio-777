"""Núcleo de Video Studio 777. Solo biblioteca estándar de Python."""
import os
from pathlib import Path

VERSION = "0.5.0"



def _home():
    """Carpeta de la aplicación. Una skill instalada en Claude la tiene apuntada en carpeta.txt."""
    if os.environ.get("VS777_CASA"):  # en Linux la fija el lanzador: los datos van en la carpeta de cada persona
        return Path(os.environ["VS777_CASA"])
    skill = Path(__file__).resolve().parents[2]
    note = skill / "carpeta.txt"
    if note.is_file():
        return Path(note.read_text(encoding="utf-8").strip())
    return next((d for p in list(skill.parents)[:5] for d in (p, p / "Video Studio 777") if (d / "motor" / "ffmpeg").is_dir()), None)


HOME = _home()
if HOME and (HOME / "motor" / "ffmpeg").is_dir():  # la carpeta completa trae su propio FFmpeg
    os.environ["PATH"] = str(HOME / "motor" / "ffmpeg") + os.pathsep + os.environ.get("PATH", "")


class VSError(Exception):
    """Error esperable: se muestra al usuario sin traza."""
