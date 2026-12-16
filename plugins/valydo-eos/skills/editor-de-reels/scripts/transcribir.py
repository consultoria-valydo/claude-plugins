#!/usr/bin/env python3
"""Transcribe un vídeo en español con tiempos por palabra (faster-whisper).

Uso:
  python3 transcribir.py VIDEO [--modelo medium] [--glosario "Valydo, Máster Ventas"]
                         [--desde 0] [--hasta 30] [--salida CARPETA]

Genera, junto al nombre del vídeo (o en --salida):
  <nombre>.palabras.json  palabras con inicio/fin en segundos del vídeo original
  <nombre>.transcripcion.txt  texto por frases con tiempos, palabras dudosas marcadas
                              con (?) y lista de silencios largos.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

AYUDA_RED = (
    "NO_SE_PUDO_DESCARGAR_EL_MODELO. La red de Claude no deja bajar el modelo de transcripción.\n"
    "Pide al cliente que, en Claude, vaya a Ajustes > Capacidades > «Sitios web permitidos» > Gestionar\n"
    "y añada estos dos sitios: huggingface.co y *.hf.co (si no acepta el asterisco: cas-server.xethub.hf.co\n"
    "y us.aws.cdn.hf.co). En planes Team o Enterprise lo hace el administrador. Después vuelve a intentarlo."
)


def tiempo(s):
    m, s = divmod(max(s, 0), 60)
    return f"{int(m):02d}:{s:05.2f}"


def extraer_audio(video, desde, hasta, destino):
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if desde:
        cmd += ["-ss", str(desde)]
    cmd += ["-i", str(video)]
    if hasta:
        cmd += ["-t", str(hasta - (desde or 0))]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(destino)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("No se pudo leer el audio del vídeo: " + r.stderr.strip()[-300:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--modelo", default="medium", help="medium (por defecto, el más fiable en español) o small (más rápido)")
    ap.add_argument("--glosario", default="", help="nombres propios separados por comas para que los escriba bien")
    ap.add_argument("--desde", type=float, default=0.0)
    ap.add_argument("--hasta", type=float, default=None)
    ap.add_argument("--salida", default=None)
    ap.add_argument("--umbral-silencio", type=float, default=0.5)
    a = ap.parse_args()

    video = Path(a.video)
    if not video.exists():
        sys.exit(f"No encuentro el vídeo: {video}")
    salida = Path(a.salida) if a.salida else video.parent
    salida.mkdir(parents=True, exist_ok=True)
    base = salida / video.stem

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("Falta faster-whisper. Ejecuta antes: python3 scripts/preparar.py")

    try:
        modelo = WhisperModel(a.modelo, device="cpu", compute_type="int8")
    except Exception as e:  # la descarga falla con distintos tipos de error según la red
        texto = f"{type(e).__name__}: {e}"
        print(AYUDA_RED if any(k in texto.lower() for k in ("hf.co", "hugging", "connect", "resolve", "proxy", "403", "timed out", "snapshot", "localentrynotfound")) else texto, file=sys.stderr)
        sys.exit(2)

    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "audio.wav"
        extraer_audio(video, a.desde, a.hasta, wav)
        prompt = None
        if a.glosario.strip():
            prompt = "Vocabulario: " + a.glosario.strip() + "."
        segmentos, info = modelo.transcribe(
            str(wav), language="es", word_timestamps=True, beam_size=5,
            initial_prompt=prompt, condition_on_previous_text=False, vad_filter=False,
        )
        segs = []
        palabras = []
        for s in segmentos:
            ws = []
            for w in s.words or []:
                p = {"p": w.word.strip(), "i": round(w.start + a.desde, 3), "f": round(w.end + a.desde, 3),
                     "prob": round(w.probability, 3)}
                if p["p"]:
                    palabras.append(p)
                    ws.append(p)
            segs.append({"i": round(s.start + a.desde, 3), "f": round(s.end + a.desde, 3), "texto": s.text.strip(), "palabras": ws})

    duracion = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                                    capture_output=True, text=True).stdout.strip() or 0)
    silencios = []
    previo = a.desde
    for p in palabras:
        if p["i"] - previo >= a.umbral_silencio:
            silencios.append((previo, p["i"]))
        previo = p["f"]
    fin = a.hasta or duracion
    if fin and fin - previo >= a.umbral_silencio:
        silencios.append((previo, fin))

    datos = {"video": str(video), "modelo": a.modelo, "glosario": a.glosario, "duracion": duracion,
             "palabras": palabras, "segmentos": segs, "silencios": [[round(x, 3), round(y, 3)] for x, y in silencios]}
    (base.parent / (base.name + ".palabras.json")).write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")

    lineas = [f"Transcripción de {video.name} (modelo {a.modelo}). Palabras dudosas marcadas con (?).", ""]
    for s in segs:
        texto = " ".join(w["p"] + ("(?)" if w["prob"] < 0.5 else "") for w in s["palabras"]) or s["texto"]
        lineas.append(f"[{tiempo(s['i'])} - {tiempo(s['f'])}] {texto}")
    lineas += ["", f"Silencios de {a.umbral_silencio} s o más:"]
    lineas += [f"  {tiempo(x)} - {tiempo(y)} ({y - x:.1f} s)" for x, y in silencios] or ["  ninguno"]
    dudosas = [w for w in palabras if w["prob"] < 0.5]
    lineas += ["", f"Palabras dudosas: {len(dudosas)}"]
    lineas += [f"  {tiempo(w['i'])} «{w['p']}» ({w['prob']:.2f})" for w in dudosas]
    txt = base.parent / (base.name + ".transcripcion.txt")
    txt.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))
    print(f"\nGuardado: {txt.name} y {base.name}.palabras.json")


if __name__ == "__main__":
    main()
