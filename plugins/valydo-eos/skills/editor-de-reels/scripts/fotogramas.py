#!/usr/bin/env python3
"""Hoja de fotogramas de un vídeo para mirarla de un vistazo.

Uso: python3 fotogramas.py VIDEO [--n 8] [--tiempos 1,5.5,12] [--guias] [--salida hoja.png]

--guias sombrea en rojo las zonas donde Meta pone su interfaz (14 % arriba, 35 % abajo, 6 % a
los lados) y marca en azul el recorte 4:5 del feed. Pensado para el vídeo ya montado (1080x1920).
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
FUENTE = SKILL / "fonts" / "Montserrat-ExtraBold.ttf"


def duracion(v):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--tiempos", default="")
    ap.add_argument("--guias", action="store_true")
    ap.add_argument("--salida", default=None)
    a = ap.parse_args()
    v = Path(a.video)
    d = duracion(v)
    if a.tiempos:
        ts = [float(x) for x in a.tiempos.split(",") if x.strip()]
    else:
        n = max(1, a.n)
        ts = [round(0.3 + (d - 0.6) * i / max(n - 1, 1), 2) for i in range(n)] if d > 1 else [0]
    salida = Path(a.salida) if a.salida else Path.cwd() / (v.stem + ("_revision" if a.guias else "_fotogramas") + ".png")
    guias = ""
    if a.guias:
        guias = ("scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                 "drawbox=x=0:y=0:w=1080:h=269:color=red@0.30:t=fill,"
                 "drawbox=x=0:y=1248:w=1080:h=672:color=red@0.30:t=fill,"
                 "drawbox=x=0:y=269:w=65:h=979:color=red@0.30:t=fill,"
                 "drawbox=x=1015:y=269:w=65:h=979:color=red@0.30:t=fill,"
                 "drawbox=x=0:y=284:w=1080:h=4:color=blue@0.9:t=fill,"
                 "drawbox=x=0:y=1633:w=1080:h=4:color=blue@0.9:t=fill,")
    with tempfile.TemporaryDirectory() as td:
        for i, t in enumerate(ts):
            etiqueta = f"{t:.1f} s".replace(".", ",")
            vf = (guias + "scale=360:640:force_original_aspect_ratio=decrease,pad=360:640:(ow-iw)/2:(oh-ih)/2,"
                  f"drawtext=fontfile='{FUENTE}':text='{etiqueta}':x=10:y=10:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=6")
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(v), "-frames:v", "1", "-vf", vf,
                                f"{td}/f_{i:03d}.png"], capture_output=True, text=True)
            if r.returncode != 0:
                sys.exit("No se pudo sacar el fotograma: " + r.stderr[-400:])
        cols = min(4, len(ts))
        filas = -(-len(ts) // cols)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{td}/f_%03d.png", "-vf",
                            f"tile={cols}x{filas}:padding=6:color=white", "-frames:v", "1", str(salida)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit("No se pudo montar la hoja: " + r.stderr[-400:])
    print(f"Hoja guardada: {salida} ({len(ts)} fotogramas: {', '.join(str(t) for t in ts)} s)")


if __name__ == "__main__":
    main()
