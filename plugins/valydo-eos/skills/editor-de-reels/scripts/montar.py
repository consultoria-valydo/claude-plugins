#!/usr/bin/env python3
"""Monta un vídeo vertical 1080x1920 a partir de un montaje en JSON.

Uso: python3 montar.py montaje.json [--solo-tramos]

El formato completo está en references/estilo.md. Resumen:
  entrada (bruto principal), salida, transcripcion (el .palabras.json del bruto principal, o un
  diccionario {archivo: transcripción} si hay varios clips), tramos ("auto", o una lista en el orden
  en que se verán: [inicio, fin], [inicio, fin, "otro_clip.mov"] o {"archivo", "inicio", "fin"} o
  {"archivo", "auto": true}), auto {silencio_min, margen, quitar, quitar_palabras}, encuadre
  {modo: recorte|fondo_desenfocado, centro_x, centro_y}, zoom {modo: alterno|ninguno, factor, tramos},
  subtitulos {...}, textos [...], inserciones [...], gris [...], fundido_final, musica, logo, fuente,
  volumen_lufs, aviso_legal, tambien_4x5.

Con --solo-tramos calcula y muestra los tramos sin montar nada.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
FUENTE_DEFECTO = SKILL / "fonts" / "Montserrat-ExtraBold.ttf"
W, H, FPS = 1080, 1920, 30
LADO = 65            # 6 % de 1080: margen lateral seguro
ARRIBA_MIN = 290     # por debajo del 14 % superior (269 px) y del recorte 4:5 del feed (285 px)
ABAJO_MAX = 1248     # por encima del 35 % inferior
POS_SUB = {"abajo": 1130, "centro": 960, "arriba": 540}
POS_TXT = {"arriba": 365, "centro": 960, "abajo": 1130}
PUNT_FIN = ".,;:…"
IMAGENES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".heic"}
AVISOS = []


def aviso(msg):
    AVISOS.append(msg)
    print("AVISO: " + msg)


# ---------- utilidades ----------

def run(cmd, que):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"Falló {que}:\n" + r.stderr.strip()[-1500:])
    return r


def sondear(ruta):
    r = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(ruta)], f"la lectura de {Path(ruta).name}")
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    if not v:
        sys.exit(f"{ruta} no tiene imagen de vídeo")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    w, h = v.get("width") or 0, v.get("height") or 0
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = abs(int(sd["rotation"])) % 180
    if v.get("tags", {}).get("rotate"):
        rot = abs(int(v["tags"]["rotate"])) % 180
    if rot == 90:
        w, h = h, w
    return {"dur": float(d["format"].get("duration", 0) or 0), "w": w, "h": h,
            "trc": v.get("color_transfer", ""), "audio": a is not None}


def color_ass(hexcolor, alfa=0):
    h = hexcolor.lstrip("#")
    if len(h) != 6:
        sys.exit(f"Color no válido: {hexcolor}")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alfa:02X}{b}{g}{r}".upper()


def t_ass(s):
    s = max(s, 0)
    h, r = divmod(s, 3600)
    m, r = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{r:05.2f}"


def normal(p):
    p = unicodedata.normalize("NFC", p.lower())
    return p.strip(" " + PUNT_FIN + "«»\"'“”¿?¡!()")


def escapar(t):
    return t.replace("\\", "/").replace("{", "(").replace("}", ")")


class Fuente:
    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.familia = self._familia()
        self.linea, self.cap, self._pil = 1.56, 0.70, None
        try:
            from PIL import ImageFont
            f = ImageFont.truetype(str(self.ruta), 1000)
            asc, desc = f.getmetrics()
            self.linea = (asc + desc) / 1000.0
            bb = f.getbbox("H")
            self.cap = (bb[3] - bb[1]) / 1000.0         # alto de mayúscula por unidad de em
            self._pil = ImageFont
        except Exception:
            pass
        try:
            # libass escala la fuente con usWinAscent + usWinDescent (no con las métricas de línea)
            from fontTools.ttLib import TTFont
            tt = TTFont(str(self.ruta), lazy=True)
            os2, upm = tt["OS/2"], tt["head"].unitsPerEm
            if os2.usWinAscent + os2.usWinDescent:
                self.linea = (os2.usWinAscent + os2.usWinDescent) / upm
            if not self._pil and getattr(os2, "sCapHeight", 0):
                self.cap = os2.sCapHeight / upm
        except Exception:
            pass

    def _familia(self):
        try:
            r = subprocess.run(["fc-scan", "--format", "%{family[0]}", str(self.ruta)], capture_output=True, text=True)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
        except FileNotFoundError:
            pass
        try:
            from fontTools.ttLib import TTFont
            n = TTFont(str(self.ruta))["name"]
            return (n.getDebugName(16) or n.getDebugName(1)).strip()
        except Exception:
            return self.ruta.stem

    def tam_ass(self, alto_mayus):
        """Tamaño de fuente ASS para que las mayúsculas midan alto_mayus px."""
        return round(alto_mayus * self.linea / self.cap)

    def ancho(self, texto, tam_ass):
        em = tam_ass / self.linea
        if self._pil:
            return self._pil.truetype(str(self.ruta), max(int(em), 1)).getlength(texto)
        return 0.68 * em * len(texto)


# ---------- tramos ----------

def restar(intervalos, quitar):
    res = []
    for s, e in intervalos:
        trozos = [(s, e)]
        for qs, qe in quitar:
            nuevos = []
            for a, b in trozos:
                if qe <= a or qs >= b:
                    nuevos.append((a, b))
                else:
                    if qs > a:
                        nuevos.append((a, qs))
                    if qe < b:
                        nuevos.append((qe, b))
            trozos = nuevos
        res += trozos
    return [(a, b) for a, b in res if b - a >= 0.15]


def tramos_auto(cfg, palabras, dur):
    sil = cfg.get("silencio_min", 0.35)
    margen = cfg.get("margen", 0.08)
    ini, fin = cfg.get("inicio", 0.0) or 0.0, cfg.get("fin") or dur
    ws = [w for w in palabras if w["f"] > ini and w["i"] < fin]
    if not ws:
        return [(ini, fin)]
    spans = []
    cur = [ws[0]["i"], ws[0]["f"]]
    for w in ws[1:]:
        if w["i"] - cur[1] < sil:
            cur[1] = w["f"]
        else:
            spans.append(cur)
            cur = [w["i"], w["f"]]
    spans.append(cur)
    spans = [(max(ini, a - margen), min(fin, b + margen)) for a, b in spans]
    fusion = []
    for a, b in spans:
        if fusion and a <= fusion[-1][1]:
            fusion[-1] = (fusion[-1][0], max(b, fusion[-1][1]))
        else:
            fusion.append((a, b))
    quitar = [tuple(q) for q in cfg.get("quitar", [])]
    muletillas = {normal(x) for x in cfg.get("quitar_palabras", [])}
    for w in ws:
        if normal(w["p"]) in muletillas:
            quitar.append((w["i"] - 0.02, w["f"] + 0.02))
    return restar(fusion, quitar)


def leer_tramos(m, entrada, palabras_de, info_de, ruta):
    """Devuelve una lista de (archivo, inicio, fin, encuadre) en el orden de montaje."""
    crudos = m.get("tramos", "auto")
    res = []
    if crudos == "auto":
        crudos = [{"archivo": str(entrada), "auto": True}]
    for t in crudos:
        enc = None
        if isinstance(t, dict):
            arch = ruta(t.get("archivo")) or entrada
            enc = t.get("encuadre")
            if t.get("auto"):
                if arch not in palabras_de:
                    sys.exit(f"Para quitar silencios de {arch.name} hace falta su transcripción")
                cfg = dict(m.get("auto", {}))
                cfg.update({k: v for k, v in t.items() if k in ("silencio_min", "margen", "quitar", "quitar_palabras", "inicio", "fin")})
                for s, e in tramos_auto(cfg, palabras_de[arch], info_de(arch)["dur"]):
                    res.append((arch, s, e, enc))
                continue
            s, e = t.get("inicio", 0), t.get("fin")
        else:
            arch = ruta(t[2]) if len(t) > 2 else entrada
            s, e = t[0], t[1]
        dur = info_de(arch)["dur"]
        res.append((arch, max(0.0, float(s)), min(dur, float(e if e is not None else dur)), enc))
    return [r for r in res if r[2] - r[1] >= 0.1]


def cuantizar(tramos):
    """Ajusta cada tramo a un número entero de fotogramas para que audio, imagen y subtítulos cuadren.
    Acepta (inicio, fin) o (archivo, inicio, fin[, encuadre])."""
    res, off = [], 0.0
    for t in tramos:
        if len(t) == 2:
            a, s, e, enc = None, t[0], t[1], None
        else:
            a, s, e = t[0], t[1], t[2]
            enc = t[3] if len(t) > 3 else None
        n = max(1, round((e - s) * FPS))
        d = n / FPS
        res.append({"a": a, "s": s, "e": s + d, "d": d, "off": off, "enc": enc})
        off += d
    return res, off


# ---------- subtítulos ----------

def palabras_montadas(palabras_de, tramos, sub):
    corr = {normal(k): v for k, v in sub.get("correcciones", {}).items() if " " not in k.strip()}
    out = []
    for k, t in enumerate(tramos):
        for w in palabras_de.get(t["a"], []):
            mid = (w["i"] + w["f"]) / 2
            if t["s"] <= mid < t["e"]:
                txt = w["p"]
                n = normal(txt)
                if n in corr:
                    nucleo = txt.strip(PUNT_FIN + "¿?¡!«»\"' ")
                    txt = txt.replace(nucleo, corr[n]) if nucleo else corr[n]
                out.append({"k": k, "raw": w["p"], "txt": txt,
                            "i": t["off"] + max(w["i"], t["s"]) - t["s"],
                            "f": t["off"] + min(w["f"], t["e"]) - t["s"]})
    # correcciones de varias palabras («más ter ventas» -> «Máster Ventas»): se juntan en una
    for clave, valor in sub.get("correcciones", {}).items():
        toks = [normal(x) for x in clave.split()]
        if len(toks) < 2:
            continue
        i = 0
        while i <= len(out) - len(toks):
            trozo = out[i:i + len(toks)]
            if [normal(x["txt"]) for x in trozo] == toks and len({x["k"] for x in trozo}) == 1:
                fin = trozo[-1]["raw"].rstrip()
                cola = fin[len(fin.rstrip(PUNT_FIN + "?!")):]
                out[i:i + len(toks)] = [{"k": trozo[0]["k"], "raw": trozo[-1]["raw"], "txt": valor + cola,
                                         "i": trozo[0]["i"], "f": trozo[-1]["f"]}]
            i += 1
    return out


def limpiar(txt, mayus):
    txt = txt.strip().strip("«»\"“”").rstrip(PUNT_FIN).lstrip(PUNT_FIN)
    return txt.upper() if mayus else txt


def agrupar(ws, sub, fuente, tam):
    maxw = sub.get("max_palabras", 3)
    ancho_max = W - 2 * LADO - 40
    chunks, cur = [], []
    for w in ws:
        if cur:
            texto = " ".join(limpiar(x["txt"], sub.get("mayusculas", True)) for x in cur + [w])
            corta = (w["k"] != cur[-1]["k"] or len(cur) >= maxw or w["i"] - cur[-1]["f"] > 0.35
                     or cur[-1]["raw"].rstrip().endswith(tuple(PUNT_FIN + "?!"))
                     or fuente.ancho(texto, tam) > ancho_max)
            if corta:
                chunks.append(cur)
                cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    res = []
    for i, c in enumerate(chunks):
        ini, fin = c[0]["i"], c[-1]["f"]
        sig = chunks[i + 1][0]["i"] if i + 1 < len(chunks) else None
        if sig is not None and sig - fin < 0.3:
            fin = sig
        if fin - ini < 0.25:
            fin = min(ini + 0.25, sig) if sig is not None else ini + 0.25
        res.append((ini, fin, c))
    return res


def evento_sub(c, sub, fuente, tam, destacar, color_dest):
    mayus = sub.get("mayusculas", True)
    partes = []
    for w in c:
        t = escapar(limpiar(w["txt"], mayus))
        if not t:
            continue
        if normal(w["txt"]) in destacar:
            t = "{\\c" + color_dest + "}" + t + "{\\r}"
        partes.append(t)
    texto = " ".join(partes)
    plano = re.sub(r"\{[^}]*\}", "", texto)
    escala = ""
    ancho = fuente.ancho(plano, tam)
    if ancho > W - 2 * LADO - 20:
        f = int(100 * (W - 2 * LADO - 20) / ancho)
        escala = f"\\fscx{f}\\fscy{f}"
    return texto, escala


def bloque_texto(texto, fuente, tam):
    """Parte un texto en líneas que quepan en la zona segura."""
    lineas = []
    for parrafo in texto.replace("\\N", "\n").split("\n"):
        cur = ""
        for pal in parrafo.split():
            prueba = (cur + " " + pal).strip()
            if cur and fuente.ancho(prueba, tam) > W - 2 * LADO - 60:
                lineas.append(cur)
                cur = pal
            else:
                cur = prueba
        if cur:
            lineas.append(cur)
    return lineas


def encajar(y, alto, que):
    """Mueve un texto (centro y, alto en px) para que quede dentro de la zona segura."""
    if y - alto / 2 < ARRIBA_MIN:
        nuevo = int(ARRIBA_MIN + alto / 2 + 1)
        print(f"Muevo {que} de y={y} a y={nuevo} para que no se salga por arriba.")
        return nuevo
    if y + alto / 2 > ABAJO_MAX:
        nuevo = int(ABAJO_MAX - alto / 2 - 1)
        print(f"Muevo {que} de y={y} a y={nuevo} para que no se salga por abajo.")
        return nuevo
    return y


def generar_ass(m, tramos, palabras_de, fuente, ruta_ass):
    sub = m.get("subtitulos", {"activar": True})
    estilos, eventos = [], []
    alto = sub.get("alto_mayusculas", 64)
    tam = fuente.tam_ass(alto)
    contorno = sub.get("grosor_contorno", max(3, round(alto / 10)))
    if sub.get("fondo"):
        estilos.append(f"Style: Sub,{fuente.familia},{tam},{color_ass(sub.get('color', '#FFFFFF'))},&H00FFFFFF,"
                       f"{color_ass(sub.get('color_fondo', '#000000'), 0x50)},{color_ass(sub.get('color_fondo', '#000000'), 0x50)},"
                       f"0,0,0,0,100,100,0,0,3,{round(alto * 0.22)},0,5,{LADO},{LADO},0,1")
    else:
        estilos.append(f"Style: Sub,{fuente.familia},{tam},{color_ass(sub.get('color', '#FFFFFF'))},&H00FFFFFF,"
                       f"{color_ass(sub.get('contorno', '#000000'))},&H96000000,0,0,0,0,100,100,0,0,1,{contorno},"
                       f"{sub.get('sombra', 2)},5,{LADO},{LADO},0,1")
    hay_voz = any(palabras_de.values())
    if sub.get("activar", True) and hay_voz:
        pos = sub.get("posicion", "abajo")
        y = POS_SUB.get(pos, pos) if isinstance(pos, str) else int(pos)
        if not isinstance(y, int):
            sys.exit(f"Posición de subtítulos no válida: {pos}")
        y = encajar(y, tam + 2 * contorno, "los subtítulos")
        destacar = {normal(x) for x in sub.get("destacar", [])}
        color_dest = color_ass(sub.get("color_destacado", "#FFD400"))
        ws = palabras_montadas(palabras_de, tramos, sub)
        for ini, fin, c in agrupar(ws, sub, fuente, tam):
            texto, escala = evento_sub(c, sub, fuente, tam, destacar, color_dest)
            if texto.strip():
                eventos.append(f"Dialogue: 1,{t_ass(ini)},{t_ass(fin)},Sub,,0,0,0,,{{\\pos(540,{y}){escala}}}{texto}")
    elif sub.get("activar", True) and m.get("transcripcion"):
        aviso("La transcripción no tiene palabras (¿vídeo sin voz?): no pongo subtítulos")

    total = tramos[-1]["off"] + tramos[-1]["d"]
    for n, tx in enumerate(m.get("textos", [])):
        alto_t = tx.get("alto_mayusculas", 40)
        tam_t = fuente.tam_ass(alto_t)
        nombre = f"T{n}"
        caja = tx.get("estilo", "caja") == "caja"
        if caja:
            fondo = color_ass(tx.get("fondo", "#FFD400"))
            estilos.append(f"Style: {nombre},{fuente.familia},{tam_t},{color_ass(tx.get('color', '#000000'))},&H00FFFFFF,"
                           f"{fondo},{fondo},0,0,0,0,100,100,0,0,3,{round(alto_t * 0.42)},0,5,{LADO},{LADO},0,1")
        else:
            estilos.append(f"Style: {nombre},{fuente.familia},{tam_t},{color_ass(tx.get('color', '#FFFFFF'))},&H00FFFFFF,"
                           f"&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,{max(3, round(alto_t / 10))},2,5,{LADO},{LADO},0,1")
        lineas = bloque_texto(tx["texto"].upper() if tx.get("mayusculas", True) else tx["texto"], fuente, tam_t)
        pos = tx.get("posicion", "arriba")
        y = POS_TXT.get(pos, pos) if isinstance(pos, str) else int(pos)
        alto_total = len(lineas) * tam_t * 1.05 + (alto_t * 0.84 if caja else 0)
        y = encajar(y, alto_total, f"el texto «{tx['texto'][:30]}»")
        fin = tx.get("fin")
        if fin is None:
            fin = total
        cuerpo = "\\N".join(escapar(l) for l in lineas)
        eventos.append(f"Dialogue: 2,{t_ass(tx.get('inicio', 0))},{t_ass(fin)},{nombre},,0,0,0,,{{\\pos(540,{y})}}{cuerpo}")

    cab = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 2",
           "ScaledBorderAndShadow: yes", "YCbCr Matrix: TV.709", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
           "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
           "MarginR, MarginV, Encoding"]
    cuerpo = ["", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    Path(ruta_ass).write_text("\n".join(cab + estilos + cuerpo + eventos) + "\n", encoding="utf-8")
    return len(eventos)


# ---------- render ----------

def cadena_hdr(info, nombre):
    trc = info["trc"]
    if trc not in ("arib-std-b67", "smpte2084"):
        return ""
    print(f"{nombre} está grabado en HDR: lo convierto a color normal para que no salga lavado.")
    return (f"zscale=tin={trc}:min=bt2020nc:pin=bt2020:t=linear:npl=100,format=gbrpf32le,"
            "zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,")


def cadena_encuadre(enc, entrada, salida):
    """Filtros para pasar un clip de cualquier tamaño a 1080x1920."""
    cx, cy = enc.get("centro_x", 0.5), enc.get("centro_y", 0.4)
    if enc.get("modo") == "fondo_desenfocado":
        return (f"{entrada}split[ea][eb];"
                f"[ea]scale={W // 4}:{H // 4}:force_original_aspect_ratio=increase,crop={W // 4}:{H // 4},"
                f"boxblur=10:2,scale={W}:{H},eq=brightness=-0.08[fondo];"
                f"[eb]scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos[frente];"
                f"[fondo][frente]overlay=(W-w)/2:(H-h)/2{salida}")
    return (f"{entrada}scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H}:(iw-{W})*{cx}:(ih-{H})*{cy}{salida}")


def render_tramos(m, info_de, tramos, tmp):
    enc_def = m.get("encuadre", {})
    zoom = m.get("zoom", {"modo": "alterno", "factor": 1.1})
    por_tramo = {int(k): float(v) for k, v in zoom.get("tramos", {}).items()}
    lista = []
    for k, t in enumerate(tramos):
        info = info_de(t["a"])
        enc = dict(enc_def)
        enc.update(t.get("enc") or {})
        if info["w"] > info["h"] and "modo" not in enc:
            enc["modo"] = "recorte"
        z = por_tramo.get(k, zoom.get("factor", 1.1) if zoom.get("modo", "alterno") == "alterno" and k % 2 == 1 else 1.0)
        cx, cy = enc.get("centro_x", 0.5), enc.get("centro_y", 0.4)
        fc = f"[0:v]{cadena_hdr(info, Path(t['a']).name)}null[v0];" + cadena_encuadre(enc, "[v0]", "[v1]") + ";[v1]"
        if z > 1.001:
            fc += (f"scale=trunc({W}*{z}/2)*2:trunc({H}*{z}/2)*2:flags=lanczos,"
                   f"crop={W}:{H}:(iw-{W})*{cx}:(ih-{H})*{cy},")
        fc += f"fps={FPS},setsar=1,format=yuv420p[vout]"
        fade = min(0.01, t["d"] / 4)
        af = f"aresample=48000,afade=t=in:d={fade},afade=t=out:st={t['d'] - fade:.4f}:d={fade}"
        seg = tmp / f"tramo_{k:03d}.mkv"
        cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{t['s']:.4f}", "-t", f"{t['d']:.4f}", "-i", str(t["a"])]
        if info["audio"]:
            amap = "0:a:0"
        else:
            cmd += ["-f", "lavfi", "-t", f"{t['d']:.4f}", "-i", "anullsrc=r=48000:cl=stereo"]
            amap = "1:a:0"
        cmd += ["-filter_complex", fc, "-map", "[vout]", "-map", amap, "-af", af,
                "-frames:v", str(round(t["d"] * FPS)), "-t", f"{t['d']:.4f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-c:a", "pcm_s16le", "-ac", "2", str(seg)]
        run(cmd, f"el corte del tramo {k + 1}")
        lista.append(seg)
    txt = tmp / "lista.txt"
    txt.write_text("".join(f"file '{p}'\n" for p in lista), encoding="utf-8")
    return txt


def medir_volumen(ruta, objetivo):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(ruta), "-vn", "-af",
                        f"loudnorm=I={objetivo}:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    j = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    return json.loads(j.group(0)) if j else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("montaje")
    ap.add_argument("--solo-tramos", action="store_true")
    a = ap.parse_args()
    ruta_m = Path(a.montaje)
    m = json.loads(ruta_m.read_text(encoding="utf-8"))
    base = ruta_m.parent

    def ruta(p):
        if p is None:
            return None
        p = Path(p).expanduser()
        return (p if p.is_absolute() else (base / p)).resolve()

    global ABAJO_MAX
    if m.get("aviso_legal"):
        ABAJO_MAX = 1152   # con aviso legal, Meta tapa el 40 % inferior
    entrada = ruta(m["entrada"])
    salida = ruta(m["salida"])
    if not entrada.exists():
        sys.exit(f"No encuentro el bruto: {entrada}")

    cache = {}

    def info_de(arch):
        arch = Path(arch)
        if arch not in cache:
            if not arch.exists():
                sys.exit(f"No encuentro el clip: {arch}")
            cache[arch] = sondear(arch)
        return cache[arch]

    palabras_de = {}
    tr = m.get("transcripcion")
    if isinstance(tr, str):
        tr = {str(entrada): tr}
    for arch, jp in (tr or {}).items():
        palabras_de[ruta(arch)] = json.loads(ruta(jp).read_text(encoding="utf-8"))["palabras"]

    crudos = leer_tramos(m, entrada, palabras_de, info_de, ruta)
    if not crudos:
        sys.exit("No queda ningún tramo que montar")
    tramos, total = cuantizar(crudos)
    print(f"Montaje: {len(tramos)} tramos, {total:.1f} s.")
    for k, t in enumerate(tramos):
        print(f"  tramo {k + 1} ({Path(t['a']).name}): {t['s']:.2f}-{t['e']:.2f} -> {t['off']:.2f}-{t['off'] + t['d']:.2f} del montaje")
    if a.solo_tramos:
        return
    for arch in {t["a"] for t in tramos}:
        inf = info_de(arch)
        if inf["w"] and inf["h"] and min(inf["w"], inf["h"]) < 1080:
            aviso(f"{Path(arch).name} es de {inf['w']}x{inf['h']}: se amplía y se verá algo más blando")
        modos = {(t.get("enc") or {}).get("modo", m.get("encuadre", {}).get("modo")) for t in tramos if t["a"] == arch}
        if inf["w"] > inf["h"] and modos != {"fondo_desenfocado"}:
            aviso(f"{Path(arch).name} es horizontal: se recorta al centro (usa encuadre.modo «fondo_desenfocado» para verlo entero)")

    fuente_ruta = ruta(m.get("fuente", {}).get("archivo")) or FUENTE_DEFECTO
    if not Path(fuente_ruta).exists():
        aviso(f"No encuentro la fuente {fuente_ruta}; uso Montserrat ExtraBold")
        fuente_ruta = FUENTE_DEFECTO
    fuente = Fuente(fuente_ruta)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        fdir = tmp / "fuentes"
        fdir.mkdir()
        shutil.copy(fuente_ruta, fdir / Path(fuente_ruta).name)
        lista = render_tramos(m, info_de, tramos, tmp)
        ass = tmp / "textos.ass"
        n_ev = generar_ass(m, tramos, palabras_de, fuente, ass)

        entradas = ["-f", "concat", "-safe", "0", "-i", str(lista)]
        fc = []
        idx = 1
        v_actual = "[0:v]"

        # inserciones: B-roll, capturas o imágenes encima del vídeo, sin tocar el audio
        for n, ins in enumerate(m.get("inserciones", [])):
            arch = ruta(ins["archivo"])
            if not arch.exists():
                aviso(f"No encuentro la inserción {arch}; la salto")
                continue
            ini, fin = float(ins["inicio"]), float(ins["fin"])
            dur = fin - ini
            if arch.suffix.lower() in IMAGENES:
                entradas += ["-loop", "1", "-t", f"{dur:.3f}", "-i", str(arch)]
            else:
                entradas += ["-ss", str(ins.get("desde", 0)), "-t", f"{dur:.3f}", "-i", str(arch)]
            if ins.get("modo", "completa") == "ventana":
                ancho = int(ins.get("ancho", 900))
                fc.append(f"[{idx}:v]scale={ancho}:{ABAJO_MAX - ARRIBA_MIN - 40}:force_original_aspect_ratio=decrease,"
                          f"pad=iw+16:ih+16:8:8:white,fps={FPS},setpts=PTS-STARTPTS+{ini}/TB[in{n}]")
                y = ins.get("y")
                ypos = f"{int(y)}-h/2" if y is not None else f"{(ARRIBA_MIN + ABAJO_MAX) // 2}-h/2"
                fc.append(f"{v_actual}[in{n}]overlay=(W-w)/2:{ypos}:eof_action=pass:enable='between(t,{ini},{fin})'[vi{n}]")
            else:
                fc.append(f"[{idx}:v]" + cadena_encuadre(ins.get("encuadre", {}), "", f",fps={FPS},setpts=PTS-STARTPTS+{ini}/TB[in{n}]"))
                fc.append(f"{v_actual}[in{n}]overlay=0:0:eof_action=pass:enable='between(t,{ini},{fin})'[vi{n}]")
            v_actual = f"[vi{n}]"
            idx += 1

        logo = m.get("logo")
        if logo and ruta(logo.get("archivo")) and ruta(logo["archivo"]).exists():
            entradas += ["-loop", "1", "-t", f"{total:.3f}", "-i", str(ruta(logo["archivo"]))]
            ancho = int(logo.get("ancho", 150))
            sitio = logo.get("posicion", "arriba-derecha")
            x = LADO + 10 if "izquierda" in sitio else (W - LADO - 10 - ancho if "derecha" in sitio else (W - ancho) // 2)
            y = ARRIBA_MIN + 10 if "arriba" in sitio else ABAJO_MAX - 10 - ancho
            lini, lfin = logo.get("inicio", 0), logo.get("fin") or total
            fc.append(f"[{idx}:v]scale={ancho}:-1,format=rgba[lg]")
            fc.append(f"{v_actual}[lg]overlay={x}:{y}:eof_action=pass:enable='between(t,{lini},{lfin})'[vl]")
            v_actual = "[vl]"
            idx += 1

        vfil = []
        grises = m.get("gris", [])
        if grises:
            cond = "+".join(f"between(t,{g['inicio']},{g['fin']})" for g in grises)
            vfil.append(f"hue=s=0:enable='{cond}'")
        vfil.append(f"subtitles=filename='{ass}':fontsdir='{fdir}'")
        f_fin = float(m.get("fundido_final", 0) or 0)
        if f_fin > 0:
            vfil.append(f"fade=t=out:st={total - f_fin:.3f}:d={f_fin}")
        fc.append(f"{v_actual}{','.join(vfil)},format=yuv420p[vout]")

        a_actual = "[0:a]"
        mus = m.get("musica")
        if mus and ruta(mus.get("archivo")) and ruta(mus["archivo"]).exists():
            entradas += ["-stream_loop", "-1", "-i", str(ruta(mus["archivo"]))]
            vol = float(mus.get("volumen", 0.12))
            fc.append(f"[{idx}:a]aresample=48000,atrim=0:{total:.3f},volume={vol},afade=t=out:st={max(total - 1.5, 0):.3f}:d=1.5[mu]")
            fc.append(f"{a_actual}[mu]amix=inputs=2:duration=first:normalize=0[am]")
            a_actual = "[am]"
            idx += 1
            aviso("Lleva música: comprueba que tiene licencia comercial antes de usarla en anuncios")
        if f_fin > 0:
            fc.append(f"{a_actual}afade=t=out:st={total - f_fin:.3f}:d={f_fin}[aout]")
        else:
            fc.append(f"{a_actual}anull[aout]")

        previo = tmp / "previo.mkv"
        run(["ffmpeg", "-v", "error", "-y", *entradas, "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
             "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-profile:v", "high",
             "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "pcm_s16le", str(previo)], "el montaje final")

        objetivo = float(m.get("volumen_lufs", -14))
        med = medir_volumen(previo, objetivo)
        if med and med.get("input_i") not in (None, "-inf") and float(med["input_i"]) > -70:
            af = (f"loudnorm=I={objetivo}:TP=-1:LRA=11:measured_I={med['input_i']}:measured_TP={med['input_tp']}:"
                  f"measured_LRA={med['input_lra']}:measured_thresh={med['input_thresh']}:offset={med['target_offset']}:linear=true")
        else:
            af = "anull"
            aviso("El vídeo no tiene sonido que medir; se deja el volumen como está")
        salida.parent.mkdir(parents=True, exist_ok=True)
        run(["ffmpeg", "-v", "error", "-y", "-i", str(previo), "-map", "0:v", "-map", "0:a", "-c:v", "copy",
             "-af", af, "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(salida)],
            "el ajuste de volumen")
        shutil.copy(ass, base / (salida.stem + ".ass"))
        if m.get("tambien_4x5"):
            s45 = salida.with_name(salida.stem + "_4x5" + salida.suffix)
            run(["ffmpeg", "-v", "error", "-y", "-i", str(salida), "-vf", "crop=1080:1350:0:285",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                 "-c:a", "copy", "-movflags", "+faststart", str(s45)], "la versión 4:5")
            print(f"Versión 4:5 para el feed: {s45}")

    print(f"LISTO: {salida} ({total:.1f} s, {n_ev} textos en pantalla).")
    if AVISOS:
        print("Revisa: " + " | ".join(AVISOS))


if __name__ == "__main__":
    main()
