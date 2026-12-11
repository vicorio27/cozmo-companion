#!/usr/bin/env python3
"""One-click installer for Cozmo Companion.

Creates a local virtual environment and installs everything a beginner needs:
Python dependencies (requirements.txt), animation assets, the Vosk voice
model, Ollama + an AI model, and a start launcher — then optionally launches
the app. Safe to re-run: finished steps are skipped.

    python install.py                 # interactive prompts
    python install.py --yes           # no questions (used by install-*.bat/.sh)
    python install.py --dry-run       # print the plan, change nothing
    python install.py --skip-ai       # no Ollama / model download
    python install.py --lang en       # English voice model + messages
"""
from __future__ import annotations

import argparse
import locale
import os
import platform
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
LANG = "es"
ARGS: argparse.Namespace


def say(es: str, en: str) -> None:
    print(es if LANG == "es" else en, flush=True)


def run(cmd, *, check: bool = False, timeout: Optional[float] = None):
    display = " ".join(str(c) for c in cmd)
    say(f"  $ {display}", f"  $ {display}")
    if ARGS.dry_run:
        return subprocess.CompletedProcess(cmd, 0, "", "")
    try:
        return subprocess.run(cmd, cwd=str(ROOT), check=check, timeout=timeout)
    except FileNotFoundError:
        say(f"  ⚠️ Comando no encontrado: {cmd[0]}", f"  ⚠️ Command not found: {cmd[0]}")
        return subprocess.CompletedProcess(cmd, 127, "", "")
    except subprocess.TimeoutExpired:
        say("  ⚠️ Tiempo agotado.", "  ⚠️ Timed out.")
        return subprocess.CompletedProcess(cmd, 124, "", "")


def ask_yes(question_es: str, question_en: str) -> bool:
    if ARGS.yes or ARGS.dry_run or not sys.stdin.isatty():
        return True
    prompt = (question_es if LANG == "es" else question_en) + " [S/n] " if LANG == "es" else (question_en + " [Y/n] ")
    answer = input(prompt).strip().lower()
    return answer in ("", "s", "si", "sí", "y", "yes")


def venv_python() -> Path:
    if platform.system() == "Windows":
        return VENV / "Scripts" / "python.exe"
    return VENV / "bin" / "python"


def port_busy(port: int) -> bool:
    # Check both families: Docker/WSL may own IPv6 ::1:port while IPv4 is
    # free, which still breaks `localhost:port` users (matches run.py).
    for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.6)
                if sock.connect_ex((address, port)) == 0:
                    return True
        except OSError:
            continue
    return False


VOSK_MODELS = {
    "es": ("vosk-model-small-es-0.42", "https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip"),
    "en": ("vosk-model-small-en-us-0.15", "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"),
}


def animations_present() -> bool:
    assets = Path.home() / "pycozmo" / "assets"
    if not assets.is_dir():
        return False
    try:
        return sum(1 for _ in assets.rglob("*.bin")) >= 100
    except OSError:
        return False


def install_animations(venv_py: Path) -> None:
    if ARGS.skip_animations:
        say("⏭️ Animaciones omitidas (--skip-animations).", "⏭️ Animations skipped (--skip-animations).")
        return
    if animations_present():
        say("✔️ Animaciones ya descargadas.", "✔️ Animations already downloaded.")
        return
    if not ask_yes("¿Descargar las 993 animaciones (varios cientos de MB)?", "Download the 993 animations (several hundred MB)?"):
        return
    candidates = [
        VENV / "Scripts" / "pycozmo_resources.py",
        VENV / "bin" / "pycozmo_resources.py",
    ]
    found = next((c for c in candidates if c.exists()), None)
    if found is None:
        on_path = shutil.which("pycozmo_resources.py")
        found = Path(on_path) if on_path else None
    if ARGS.dry_run:
        say(f"  [dry-run] descargar animaciones con {found or 'pycozmo_resources.py'} download", "  [dry-run] download animations")
        return
    if found is None:
        say("⚠️ No encontré pycozmo_resources.py; la app funciona sin animaciones.", "⚠️ pycozmo_resources.py not found; the app works without animations.")
        return
    say("🎬 Descargando animaciones (puede tardar unos minutos)…", "🎬 Downloading animations (can take a few minutes)…")
    result = run([str(venv_py), str(found), "download"])
    if result.returncode != 0:
        say("⚠️ La descarga de animaciones falló; puedes reintentarlo con: pycozmo_resources.py download", "⚠️ Animation download failed; retry with: pycozmo_resources.py download")


def ensure_voice_model() -> None:
    if ARGS.skip_voice:
        say("⏭️ Modelo de voz omitido (--skip-voice).", "⏭️ Voice model skipped (--skip-voice).")
        return
    name, url = VOSK_MODELS.get(LANG, VOSK_MODELS["es"])
    models_dir = ROOT / "models"
    dest = models_dir / name
    if dest.is_dir() and ((dest / "am").exists() or (dest / "conf").exists()):
        say(f"✔️ Modelo de voz ya presente: {dest}", f"✔️ Voice model already present: {dest}")
        return
    if not ask_yes("¿Descargar el modelo de voz Vosk (~40 MB)?", "Download the Vosk voice model (~40 MB)?"):
        return
    if ARGS.dry_run:
        say(f"  [dry-run] descargar {url} -> {dest}", f"  [dry-run] download {url} -> {dest}")
        return
    zip_path = models_dir / f"{name}.zip"
    try:
        models_dir.mkdir(parents=True, exist_ok=True)
        say(f"🎙️ Descargando modelo de voz {name}…", f"🎙️ Downloading voice model {name}…")
        urllib.request.urlretrieve(url, zip_path)
        with zipfile.ZipFile(zip_path) as zf:
            base = models_dir.resolve()
            for member in zf.infolist():
                target = (models_dir / member.filename).resolve()
                if base not in target.parents and target != base:
                    raise ValueError(f"Ruta insegura en el ZIP: {member.filename}")
            zf.extractall(models_dir)
        zip_path.unlink(missing_ok=True)
        if dest.is_dir():
            say(f"✔️ Modelo de voz instalado: {dest}", f"✔️ Voice model installed: {dest}")
        else:
            say(f"⚠️ El modelo se extrajo pero no quedó en {dest}; revisa {models_dir}.", f"⚠️ Model extracted but not in {dest}; check {models_dir}.")
    except Exception as e:  # noqa: BLE001
        say(f"⚠️ No pude descargar el modelo de voz ({e}). Puedes hacerlo luego manualmente (ver README).", f"⚠️ Could not download the voice model ({e}). You can do it manually later (see README).")


YOLO_MODEL_URL = "https://github.com/ultralytics/assets/releases/download/v8.4.0/yolov8n.onnx"
YOLO_MODEL_NAME = "yolov8n.onnx"


def ensure_object_model() -> None:
    """Optional YOLOv8 ONNX model (~13 MB) for on-demand object detection.

    Downloaded (not bundled, Ultralytics weights are AGPL-3.0) into models/;
    the app simply hides the 🔎 button when it is absent.
    """
    if ARGS.skip_objects:
        say("⏭️ Modelo YOLO de objetos omitido (--skip-objects).", "⏭️ YOLO object model skipped (--skip-objects).")
        return
    models_dir = ROOT / "models"
    dest = models_dir / YOLO_MODEL_NAME
    if dest.is_file():
        say(f"✔️ Modelo YOLO ya presente: {dest}", f"✔️ YOLO model already present: {dest}")
        return
    if not ask_yes("¿Descargar el modelo YOLOv8 de objetos (~13 MB)?", "Download the YOLOv8 object model (~13 MB)?"):
        return
    if ARGS.dry_run:
        say(f"  [dry-run] descargar {YOLO_MODEL_URL} -> {dest}", f"  [dry-run] download {YOLO_MODEL_URL} -> {dest}")
        return
    try:
        models_dir.mkdir(parents=True, exist_ok=True)
        say(f"🔎 Descargando modelo YOLOv8 ({YOLO_MODEL_NAME})…", f"🔎 Downloading YOLOv8 model ({YOLO_MODEL_NAME})…")
        urllib.request.urlretrieve(YOLO_MODEL_URL, dest)
        say(f"✔️ Modelo YOLO instalado: {dest}", f"✔️ YOLO model installed: {dest}")
    except Exception as e:  # noqa: BLE001
        say(f"⚠️ No pude descargar el modelo YOLO ({e}). Puedes hacerlo luego manualmente (ver README).", f"⚠️ Could not download the YOLO model ({e}). You can do it manually later (see README).")


def find_ollama() -> Optional[str]:
    found = shutil.which("ollama")
    if found:
        return found
    candidates = []
    if platform.system() == "Windows" and os.environ.get("LOCALAPPDATA"):
        candidates.append(Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ollama" / "ollama.exe")
    if platform.system() == "Darwin":
        candidates += [
            Path("/Applications/Ollama.app/Contents/Resources/ollama"),
            Path("/opt/homebrew/bin/ollama"),
            Path("/usr/local/bin/ollama"),
        ]
    for cand in candidates:
        if cand.exists():
            return str(cand)
    return None


def install_ollama() -> Optional[str]:
    system = platform.system()
    say("🧠 Instalando Ollama (servidor de IA local)…", "🧠 Installing Ollama (local AI server)…")
    if system == "Windows":
        if shutil.which("winget"):
            run(["winget", "install", "--id", "Ollama.Ollama", "-e", "--source", "winget",
                 "--accept-package-agreements", "--accept-source-agreements"])
        else:
            say("Descarga Ollama desde https://ollama.com/download e instálalo.", "Download Ollama from https://ollama.com/download and install it.")
    elif system == "Darwin":
        if shutil.which("brew"):
            run(["brew", "install", "--cask", "ollama"])
        else:
            _run_official_installer()
    else:
        _run_official_installer()
    return find_ollama()


def _run_official_installer() -> None:
    script = None
    try:
        with tempfile.NamedTemporaryFile("wb", suffix=".sh", delete=False) as fh:
            with urllib.request.urlopen("https://ollama.com/install.sh", timeout=60) as resp:
                shutil.copyfileobj(resp, fh)
            script = fh.name
        run(["sh", script])
    except Exception as e:  # noqa: BLE001
        say(f"⚠️ No pude ejecutar el instalador de Ollama ({e}). Instálalo desde https://ollama.com", f"⚠️ Could not run the Ollama installer ({e}). Install it from https://ollama.com")
    finally:
        if script:
            Path(script).unlink(missing_ok=True)


def ensure_ollama_server(exe: str) -> bool:
    def ready() -> bool:
        try:
            return subprocess.run([exe, "list"], capture_output=True, timeout=15).returncode == 0
        except Exception:  # noqa: BLE001
            return False

    if ready():
        return True
    say("Iniciando el servidor de Ollama…", "Starting the Ollama server…")
    try:
        if platform.system() == "Windows":
            subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        elif platform.system() == "Darwin" and Path("/Applications/Ollama.app").exists():
            subprocess.Popen(["open", "-a", "Ollama"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
    except Exception as e:  # noqa: BLE001
        say(f"⚠️ No pude iniciar Ollama ({e}).", f"⚠️ Could not start Ollama ({e}).")
    for _ in range(15):
        if ready():
            return True
        if ARGS.dry_run:
            return True
        import time as _t

        _t.sleep(2)
    return ready()


def setup_ai() -> None:
    if ARGS.skip_ai:
        say("⏭️ IA omitida (--skip-ai). La app funciona sin responder por voz/chat de IA.", "⏭️ AI skipped (--skip-ai). The app works without AI replies.")
        return
    if not ask_yes("¿Instalar Ollama y descargar el modelo de IA (unos 2 GB)?", "Install Ollama and download the AI model (about 2 GB)?"):
        return
    exe = find_ollama()
    if exe is None:
        if ARGS.dry_run:
            say("  [dry-run] instalar Ollama", "  [dry-run] install Ollama")
            return
        exe = install_ollama()
    else:
        say(f"✔️ Ollama ya está instalado: {exe}", f"✔️ Ollama already installed: {exe}")
    if exe is None:
        say("⚠️ Ollama no disponible todavía; instálalo desde https://ollama.com y vuelve a ejecutar este instalador.", "⚠️ Ollama not available yet; install it from https://ollama.com and re-run this installer.")
        return
    if ARGS.dry_run:
        say(f"  [dry-run] {exe} pull {ARGS.model}", f"  [dry-run] {exe} pull {ARGS.model}")
        return
    if not ensure_ollama_server(exe):
        say("⚠️ Ollama no responde todavía. Ábrelo una vez y vuelve a ejecutar el instalador.", "⚠️ Ollama is not responding yet. Open it once and re-run the installer.")
        return
    if not ARGS.skip_model:
        say(f"⬇️ Descargando modelo {ARGS.model} (puede tardar)…", f"⬇️ Downloading model {ARGS.model} (may take a while)…")
        result = run([exe, "pull", ARGS.model])
        if result.returncode == 0:
            say(f"✔️ Modelo {ARGS.model} listo.", f"✔️ Model {ARGS.model} ready.")
        else:
            say(f"⚠️ No pude descargar {ARGS.model}; luego: ollama pull {ARGS.model}", f"⚠️ Could not download {ARGS.model}; later: ollama pull {ARGS.model}")


def write_launcher() -> None:
    system = platform.system()
    if system == "Windows":
        target = ROOT / "start-cozmo.bat"
        content = (
            "@echo off\r\n"
            'cd /d "%~dp0"\r\n'
            '".venv\\Scripts\\python.exe" run.py %*\r\n'
            "if errorlevel 1 pause\r\n"
        )
        target.write_text(content, encoding="utf-8")
    elif system == "Darwin":
        target = ROOT / "start-cozmo.command"
        target.write_text(
            '#!/bin/sh\ncd "$(dirname "$0")"\nexec .venv/bin/python run.py "$@"\n', encoding="utf-8"
        )
        target.chmod(0o755)
    else:
        target = ROOT / "start-cozmo.sh"
        target.write_text(
            '#!/bin/sh\ncd "$(dirname "$0")"\nexec .venv/bin/python run.py "$@"\n', encoding="utf-8"
        )
        target.chmod(0o755)
    say(f"🚀 Lanzador creado: {target.name}", f"🚀 Launcher created: {target.name}")


def print_plan() -> None:
    vp = venv_python()
    say("Plan de instalación (dry-run, no se cambia nada):", "Installation plan (dry-run, nothing changes):")
    print(f"  1. venv: {vp}")
    print("  2. pip install -r requirements.txt")
    print("  3. pycozmo_resources.py download (animations)")
    name, url = VOSK_MODELS.get(LANG, VOSK_MODELS["es"])
    print(f"  4. Vosk model {name}: {url}")
    print(f"  5. YOLOv8 modelo de objetos: {YOLO_MODEL_URL} (si no se omite)" if LANG == "es" else f"  5. YOLOv8 object model: {YOLO_MODEL_URL} (unless skipped)")
    print(f"  6. Ollama + modelo {ARGS.model} (si no se omite)" if LANG == "es" else f"  6. Ollama + model {ARGS.model} (unless skipped)")
    print("  7. lanzador start-cozmo.* y arranque" if LANG == "es" else "  7. start-cozmo.* launcher and launch")


def main(argv=None) -> int:
    global LANG, ARGS
    # Windows consoles default to cp1252, which cannot print emojis.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="Cozmo Companion one-click installer")
    parser.add_argument("--yes", action="store_true", help="No questions, install everything")
    parser.add_argument("--dry-run", action="store_true", help="Print the plan and exit")
    parser.add_argument("--lang", choices=["es", "en"], default=None)
    parser.add_argument("--model", default="phi3", help="Ollama model to pull (default: phi3)")
    parser.add_argument("--port", type=int, default=None, help="Panel port for first launch")
    parser.add_argument("--skip-animations", action="store_true")
    parser.add_argument("--skip-voice", action="store_true")
    parser.add_argument("--skip-objects", action="store_true", help="Skip downloading the YOLO object-detection model")
    parser.add_argument("--skip-ai", action="store_true", help="Skip Ollama installation")
    parser.add_argument("--skip-model", action="store_true", help="Skip downloading the AI model")
    parser.add_argument("--no-launch", action="store_true", help="Do not start the app at the end")
    ARGS = parser.parse_args(argv)

    detected = (locale.getlocale()[0] or "").lower()
    LANG = ARGS.lang or ("en" if detected.startswith("en") else "es")

    if sys.version_info < (3, 10):
        say(
            f"❌ Necesitas Python 3.10 o superior (tienes {sys.version.split()[0]}). Instálalo desde https://www.python.org/downloads/",
            f"❌ You need Python 3.10 or newer (you have {sys.version.split()[0]}). Install it from https://www.python.org/downloads/",
        )
        return 2

    say("🤖 Instalador de Cozmo Companion — todo en uno", "🤖 Cozmo Companion installer — all in one")
    if ARGS.dry_run:
        print_plan()
        return 0

    venv_py = venv_python()
    if not venv_py.exists():
        say("🐍 Creando el entorno virtual (.venv)…", "🐍 Creating the virtual environment (.venv)…")
        result = run([sys.executable, "-m", "venv", str(VENV)])
        if result.returncode != 0 or not venv_py.exists():
            say(
                "❌ No pude crear .venv. En Ubuntu/Debian instala antes: sudo apt install python3-venv python3-pip",
                "❌ Could not create .venv. On Ubuntu/Debian install first: sudo apt install python3-venv python3-pip",
            )
            return 1
    else:
        say("✔️ Entorno virtual ya existe.", "✔️ Virtual environment already exists.")

    say("📦 Instalando dependencias (requirements.txt)…", "📦 Installing dependencies (requirements.txt)…")
    # Plain opencv-python (esp. 5.x) and the contrib build in requirements
    # both ship cv2 and clash; remove the plain ones so contrib 4.x is sole.
    run([str(venv_py), "-m", "pip", "uninstall", "-y", "opencv-python", "opencv-python-headless"], check=False)
    run([str(venv_py), "-m", "pip", "install", "--upgrade", "pip"])
    result = run([str(venv_py), "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")], check=False)
    if result.returncode != 0:
        say("❌ Falló pip. Revisa tu conexión y vuelve a ejecutar este instalador.", "❌ pip failed. Check your connection and re-run this installer.")
        return 1
    say("✔️ Dependencias listas.", "✔️ Dependencies ready.")

    install_animations(venv_py)
    ensure_voice_model()
    ensure_object_model()
    setup_ai()
    write_launcher()

    port = ARGS.port
    if port is None and port_busy(8000):
        port = 8011
        say("⚠️ El puerto 8000 está ocupado: usaré el 8011 para esta vez.", "⚠️ Port 8000 is busy: using 8011 this time.")

    scheme = "http"
    url = f"{scheme}://127.0.0.1:{port or 8000}/"
    say(f"✅ Instalación completa. Panel: {url}", f"✅ Installation complete. Panel: {url}")
    say("Siguiente: une el PC a la WiFi de Cozmo y pulsa Conectar en la web.", "Next: join the PC to Cozmo's WiFi and press Connect in the web panel.")

    if not ARGS.no_launch and ask_yes("¿Arrancar Cozmo Companion ahora?", "Start Cozmo Companion now?"):
        cmd = [str(venv_py), str(ROOT / "run.py")]
        if port:
            cmd += ["--port", str(port)]
        return run(cmd).returncode or 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
