#!/usr/bin/env python3
"""Comprueba un vídeo montado antes de entregarlo.

Uso: python3 comprobar.py VIDEO [--montaje montaje.json] [--retranscribir] [--glosario "..."]

Revisa formato (1080x1920, H.264, AAC, 30 fps), volumen (-14 LUFS ±1) y duración; saca una hoja
de fotogramas con las zonas de seguridad marcadas; y con --retranscribir vuelve a transcribir el
vídeo montado para detectar palabras cortadas en los cortes (necesita --montaje con transcripción).
"""
import argparse
import difflib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def sondear(v):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(v)],
                       capture_output=True, text=True)
    return json.loads(r.stdout)


def volumen(v):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(v), "-vn", "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    return (float(i[-1]) if i else None), (float(tp[-1]) if tp else None)


def normal(p):
    return re.sub(r"[^\wáéíóúüñ]", "", p.lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--montaje")
    ap.add_argument("--retranscribir", action="store_true")
    ap.add_argument("--glosario", default="")
    a = ap.parse_args()
    v = Path(a.video)
    d = sondear(v)
    vs = next((s for s in d["streams"] if s["codec_type"] == "video"), {})
    au = next((s for s in d["streams"] if s["codec_type"] == "audio"), {})
    dur = float(d["format"].get("duration", 0))
    num, den = (vs.get("r_frame_rate", "0/1").split("/") + ["1"])[:2]
    fps = float(num) / float(den or 1)
    mb = int(d["format"].get("size", 0)) / 1e6
    fallos = []

    def check(ok, texto):
        print(("OK      " if ok else "REVISAR ") + texto)
        if not ok:
            fallos.append(texto)

    formatos = {(1080, 1920): "9:16", (1080, 1350): "4:5", (1080, 1080): "1:1"}
    check((vs.get("width"), vs.get("height")) in formatos,
          f"Tamaño {vs.get('width')}x{vs.get('height')} ({formatos.get((vs.get('width'), vs.get('height')), 'no válido')}; "
          "debe ser 1080x1920, o 1080x1350 en la versión 4:5)")
    check(vs.get("codec_name") == "h264" and vs.get("pix_fmt") == "yuv420p", f"Vídeo {vs.get('codec_name')} {vs.get('pix_fmt')} (debe ser h264 yuv420p)")
    check(abs(fps - 30) < 0.5, f"{fps:.2f} fotogramas por segundo (debe ser 30)")
    check(au.get("codec_name") == "aac", f"Audio {au.get('codec_name')} (debe ser AAC)")
    check(v.suffix.lower() == ".mp4", f"Formato {v.suffix} (debe ser .mp4)")
    i, tp = volumen(v)
    check(i is not None and -15.0 <= i <= -13.0, f"Volumen {i} LUFS (objetivo -14 ±1)")
    check(tp is not None and tp <= -0.5, f"Pico {tp} dBFS (debe quedar por debajo de -0,5)")
    print(f"INFO    Duración {dur:.1f} s · {mb:.1f} MB")

    tiempos = []
    if a.montaje:
        m = json.loads(Path(a.montaje).read_text(encoding="utf-8"))
        for tx in m.get("textos", []):
            tiempos.append(round(float(tx.get("inicio", 0)) + 0.5, 2))
            if tx.get("fin") is not None:
                tiempos.append(round(max(float(tx["fin"]) - 0.4, 0), 2))
    n = max(0, 8 - len(tiempos))
    tiempos += [round(0.4 + (dur - 0.8) * k / max(n - 1, 1), 2) for k in range(n)]
    tiempos = sorted({t for t in tiempos if 0 <= t < dur})[:12]
    hoja = Path.cwd() / (v.stem + "_revision.png")
    subprocess.run([sys.executable, str(AQUI / "fotogramas.py"), str(v), "--guias", "--tiempos",
                    ",".join(str(t) for t in tiempos), "--salida", str(hoja)], check=False)
    print(f"MIRA    {hoja}: ningún texto ni logo sobre lo rojo, ninguna cara tapada, todo legible. "
          "La línea azul marca el recorte 4:5 del feed: los textos importantes, por debajo de la de arriba.")

    if a.retranscribir:
        if not a.montaje:
            print("REVISAR No puedo comparar el texto sin --montaje")
        else:
            m = json.loads(Path(a.montaje).read_text(encoding="utf-8"))
            base = Path(a.montaje).parent
            tr = m.get("transcripcion")
            with tempfile.TemporaryDirectory() as td:
                r = subprocess.run([sys.executable, str(AQUI / "transcribir.py"), str(v), "--salida", td,
                                    "--glosario", a.glosario or ""], capture_output=True, text=True)
                if r.returncode != 0:
                    print("REVISAR No se pudo retranscribir: " + r.stderr.strip()[-300:])
                else:
                    nuevo = json.loads(next(Path(td).glob("*.palabras.json")).read_text(encoding="utf-8"))["palabras"]
                    dicho = [normal(w["p"]) for w in nuevo if normal(w["p"])]
                    print("TEXTO   " + " ".join(w["p"] for w in nuevo))
                    if tr:
                        sys.path.insert(0, str(AQUI))
                        import montar as M

                        def ruta(x):
                            x = Path(x).expanduser()
                            return (x if x.is_absolute() else (base / x)).resolve()

                        entrada = ruta(m["entrada"])
                        cache = {}

                        def info_de(x):
                            if x not in cache:
                                cache[x] = M.sondear(x)
                            return cache[x]

                        trs = {str(entrada): tr} if isinstance(tr, str) else tr
                        palabras_de = {ruta(k): json.loads(ruta(v).read_text(encoding="utf-8"))["palabras"] for k, v in trs.items()}
                        tramos, _ = M.cuantizar(M.leer_tramos(m, entrada, palabras_de, info_de, ruta))
                        esperado = [normal(w["p"]) for t in tramos for w in palabras_de.get(t["a"], [])
                                    if t["s"] <= (w["i"] + w["f"]) / 2 < t["e"] and normal(w["p"])]
                        sm = difflib.SequenceMatcher(a=esperado, b=dicho, autojunk=False)
                        faltan = [" ".join(esperado[i1:i2]) for op, i1, i2, j1, j2 in sm.get_opcodes() if op in ("delete", "replace")]
                        sobran = [" ".join(dicho[j1:j2]) for op, i1, i2, j1, j2 in sm.get_opcodes() if op in ("insert", "replace")]
                        parecido = sm.ratio()
                        check(parecido >= 0.9 and not faltan,
                              f"Texto montado frente al esperado: {parecido:.0%} igual"
                              + (f"; faltan o cambian: {faltan[:8]}" if faltan else "")
                              + (f"; aparecen: {sobran[:8]}" if sobran else ""))
    print("\nRESULTADO: " + ("todo correcto" if not fallos else f"{len(fallos)} cosas que revisar"))


if __name__ == "__main__":
    main()
