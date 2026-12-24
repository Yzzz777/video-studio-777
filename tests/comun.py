import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("VS777_SKILL") or ROOT / ".claude" / "skills" / "video-studio-777") / "scripts"
CLI = SCRIPTS / "vs777.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))


def vs(*args):
    r = subprocess.run([sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        raise AssertionError(f"Salida no JSON ({r.returncode}): {r.stdout}\n{r.stderr}")


def ff(*args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stderr[-1500:]
    return r.stderr
