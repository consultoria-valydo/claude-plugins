#!/usr/bin/env python3
"""Prepara el entorno del Editor de Reels: comprueba FFmpeg e instala faster-whisper.

Uso: python3 preparar.py
Sale con código 0 si todo está listo y 1 si falta algo (con el motivo en español).
"""
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
FUENTE = SKILL / "fonts" / "Montserrat-ExtraBold.ttf"


def ffmpeg_ok():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return False, "FFmpeg no está instalado"
    version = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.splitlines()[0]
    filtros = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    faltan = [f for f in ("subtitles", "loudnorm", "ebur128") if f" {f} " not in filtros]
    if faltan:
        return False, f"{version} sin los filtros {', '.join(faltan)}"
    extra = "" if " zscale " in filtros else " (sin zscale: los vídeos HDR del iPhone no se podrán corregir)"
    return True, version + extra


def instalar_ffmpeg():
    for cmd in (["apt-get", "install", "-y", "-qq", "ffmpeg"], ["sudo", "apt-get", "install", "-y", "-qq", "ffmpeg"]):
        try:
            if subprocess.run(cmd, capture_output=True).returncode == 0:
                return True
        except FileNotFoundError:
            continue
    return False


def instalar_whisper():
    faltan = [paq for paq, mod in (("faster-whisper", "faster_whisper"), ("fonttools", "fontTools"), ("pillow", "PIL"))
              if not importlib.util.find_spec(mod)]
    if not faltan:
        return True, "faster-whisper ya estaba instalado"
    base = [sys.executable, "-m", "pip", "install", "--quiet", *faltan]
    for extra in ([], ["--break-system-packages"], ["--user"], ["--user", "--break-system-packages"]):
        r = subprocess.run(base + extra, capture_output=True, text=True)
        if r.returncode == 0:
            return True, "faster-whisper instalado"
    return False, "no se pudo instalar faster-whisper: " + (r.stderr.strip().splitlines() or ["sin detalle"])[-1]


def main():
    todo_ok = True
    ok, msg = ffmpeg_ok()
    if not ok:
        instalar_ffmpeg()
        ok, msg = ffmpeg_ok()
    print(("OK  " if ok else "FALLA ") + "FFmpeg: " + msg)
    todo_ok &= ok

    ok, msg = instalar_whisper()
    print(("OK  " if ok else "FALLA ") + "Transcripción: " + msg)
    todo_ok &= ok

    ok = FUENTE.exists()
    print(("OK  " if ok else "FALLA ") + f"Fuente por defecto: {FUENTE.name}")
    todo_ok &= ok

    if todo_ok:
        print("LISTO. La primera transcripción descargará el modelo «medium» (unos 1,5 GB, 1-3 minutos).")
    sys.exit(0 if todo_ok else 1)


if __name__ == "__main__":
    main()
