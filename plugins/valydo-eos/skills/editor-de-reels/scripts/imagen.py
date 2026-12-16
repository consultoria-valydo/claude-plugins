#!/usr/bin/env python3
"""Crea imágenes estáticas para anuncios y publicaciones (4:5, 9:16 o 1:1).

Uso: python3 imagen.py diseno.json

El JSON es un diseño o {"disenos": [ ... ]} para sacar varios de una vez.
Plantillas (formatos que Valydo ya ha usado en sus lanzamientos, más algunos clásicos):
  titular, foto, objecion, evento, cuenta_atras, hoy, persona, tabla, precio, requisitos,
  post, muro, capturas, periodico, hoja_de_ruta, pilares, si_eres, lista, comparativa,
  testimonio, nota.
Las palabras entre *asteriscos* van resaltadas. Campos de cada plantilla y ejemplos en
references/creatividades.md. Si el texto no cabe, la plantilla reduce todo a la vez y,
si aun así no cabe, avisa con «AVISO».
"""
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

SKILL = Path(__file__).resolve().parent.parent
FD = SKILL / "fonts"
FUENTES = {"serif": FD / "Fraunces-SemiBold.ttf", "serif_r": FD / "Fraunces-Regular.ttf",
           "r": FD / "Poppins-Regular.ttf", "m": FD / "Poppins-Medium.ttf",
           "sb": FD / "Poppins-SemiBold.ttf", "b": FD / "Poppins-Bold.ttf"}
FORMATOS = {"4:5": (1080, 1350), "9:16": (1080, 1920), "1:1": (1080, 1080)}
# zona donde va el contenido; en 9:16, la zona segura de Reels y Stories
ZONAS = {"4:5": (80, 80, 1000, 1270), "1:1": (80, 70, 1000, 1010), "9:16": (80, 290, 1000, 1248)}

# Estilo base: estructura de los creativos de Valydo (fondo oscuro, titular con serifa,
# botón grande) con un acento propio. El cliente lo cambia con "colores" y sus fuentes.
PALETAS = {
    "oscuro": {"fondo": "#1B1B1B", "texto": "#F4F3EC", "suave": "#A8A39A", "tarjeta": "#262523",
               "borde": "#3A3834", "acento": "#FFC542", "acento_letra": None, "texto_acento": "#1B1B1B"},
    "claro": {"fondo": "#ECE8E0", "texto": "#1B1B1B", "suave": "#6B665E", "tarjeta": "#FFFFFF",
              "borde": "#D8D2C6", "acento": "#FFC542", "acento_letra": "#A8660B", "texto_acento": "#1B1B1B"},
    "papel": {"fondo": "#EBC4AD", "texto": "#2A1A12", "suave": "#5A4638", "tarjeta": "#F3D9CA",
              "borde": "#2A1A12", "acento": "#2A1A12", "acento_letra": "#2A1A12", "texto_acento": "#F4F3EC"},
}
_CACHE = {}


# ---------------------------------------------------------------- utilidades
def rgb(c, a=None):
    if isinstance(c, tuple):
        return c if a is None else c[:3] + (a,)
    c = c.lstrip("#")
    t = tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    return t + (255 if a is None else a,)


def fuente(ruta, tam):
    clave = (str(ruta), int(tam))
    if clave not in _CACHE:
        _CACHE[clave] = ImageFont.truetype(str(ruta), max(8, int(tam)))
    return _CACHE[clave]


def trozos(texto):
    """'Hola *mundo*.' -> [('Hola', False, False), ('mundo', True, False), ('.', False, True)]
    El tercer valor indica que la palabra va pegada a la anterior (sin espacio)."""
    res, prev_esp = [], True
    for parte in re.split(r"(\*[^*]+\*)", texto):
        if not parte:
            continue
        acento = parte.startswith("*") and parte.endswith("*") and len(parte) > 1
        cuerpo = parte[1:-1] if acento else parte
        pegado = not prev_esp and not cuerpo[:1].isspace()
        for i, pal in enumerate(cuerpo.split()):
            res.append((pal, acento, pegado and i == 0))
        if cuerpo:
            prev_esp = cuerpo[-1:].isspace()
    return res


FLECHAS = ("→", "->", "↓")


def largo_pal(pal, f, tam):
    return tam * 0.9 if pal in FLECHAS else f.getlength(pal)


def envolver(texto, fn, fa, ancho, tam):
    lineas = []
    esp = fn.getlength(" ")
    for par in str(texto).split("\n"):
        cur, w = [], 0
        for pal, ac, peg in trozos(par):
            wp = largo_pal(pal, fa if ac else fn, tam)
            sep = 0 if (peg or not cur) else esp
            if cur and not peg and w + sep + wp > ancho:
                lineas.append(cur)
                cur, w, sep = [], 0, 0
            w += sep + wp
            cur.append((pal, ac, peg if cur else False))
        lineas.append(cur)
    return lineas


def cubrir(im, w, h, cy=0.4):
    w, h = int(w), int(h)
    r = max(w / im.width, h / im.height)
    im = im.resize((max(1, round(im.width * r)), max(1, round(im.height * r))), Image.LANCZOS)
    x = (im.width - w) // 2
    y = int((im.height - h) * cy)
    return im.crop((x, y, x + w, y + h))


def redondear(im, r):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=int(r), fill=255)
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.paste(im, (0, 0), m)
    return out


def circulo(im, d):
    im = cubrir(im, d, d, 0.3)
    m = Image.new("L", (int(d), int(d)), 0)
    ImageDraw.Draw(m).ellipse((0, 0, int(d) - 1, int(d) - 1), fill=255)
    out = Image.new("RGBA", m.size, (0, 0, 0, 0))
    out.paste(im, (0, 0), m)
    return out


def tiene_transparencia(im):
    return im.mode == "RGBA" and im.getchannel("A").getextrema()[0] < 250


def fundir_bordes(im):
    """Para fotos sin recortar: difumina lados y parte de abajo para que se integren."""
    w, h = im.size
    lados = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(lados)
    borde = max(1, int(w * 0.16))
    for i in range(borde):
        a = int(255 * i / borde)
        d.line((i, 0, i, h), fill=a)
        d.line((w - 1 - i, 0, w - 1 - i, h), fill=a)
    arriba = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(arriba)
    alto = max(1, int(h * 0.12))
    for j in range(alto):
        d.line((0, j, w, j), fill=int(255 * j / alto))
    m = ImageChops.darker(lados, arriba).filter(ImageFilter.GaussianBlur(6))
    im = im.copy()
    im.putalpha(ImageChops.darker(m, im.getchannel("A")))
    return im


# ---------------------------------------------------------------- lienzo
class Lienzo:
    """Dibuja o solo mide (dry=True). dy desplaza todo lo que no es fijo."""

    def __init__(self, img, pal, fu, dz, base, zona, dry):
        self.img, self.pal, self.fu, self.dz, self.base, self.dry = img, pal, fu, dz, Path(base), dry
        self.d = ImageDraw.Draw(img, "RGBA")
        self.W, self.H = img.size
        self.x0, self.y0, self.x1, self.y1 = zona
        self.ancho = self.x1 - self.x0
        self.dy = 0
        self.prev = None

    @property
    def acc_letra(self):
        return self.pal.get("acento_letra") or self.pal["acento"]

    def f(self, k, tam):
        return fuente(self.fu[k], tam)

    def _y(self, y, fijo):
        return y if fijo else y + self.dy

    def text(self, x, y, s, font, col, fijo=False):
        if not self.dry:
            self.d.text((x, self._y(y, fijo)), s, font=font, fill=rgb(col))

    def rrect(self, box, r, fill=None, outline=None, width=1, fijo=False):
        if self.dry:
            return
        x0, y0, x1, y1 = box
        dy = 0 if fijo else self.dy
        fill = rgb(fill) if fill else None
        outline = rgb(outline) if outline else None
        if (fill and fill[3] < 255) or (outline and outline[3] < 255):
            # colores semitransparentes: se mezclan en una capa aparte
            m = int(max(2, width)) + 2
            capa = Image.new("RGBA", (int(x1 - x0) + 2 * m, int(y1 - y0) + 2 * m), (0, 0, 0, 0))
            ImageDraw.Draw(capa).rounded_rectangle((m, m, m + x1 - x0, m + y1 - y0), radius=max(0, int(r)), fill=fill,
                                                   outline=outline, width=max(1, int(round(width))))
            self.img.alpha_composite(capa, (int(x0) - m, int(y0 + dy) - m))
            self.d = ImageDraw.Draw(self.img, "RGBA")
            return
        self.d.rounded_rectangle((x0, y0 + dy, x1, y1 + dy), radius=max(0, int(r)),
                                 fill=fill, outline=outline, width=max(1, int(round(width))))

    def line(self, pts, col, width, fijo=False):
        if self.dry:
            return
        dy = 0 if fijo else self.dy
        p = [(pts[i], pts[i + 1] + dy) for i in range(0, len(pts), 2)]
        self.d.line(p, fill=rgb(col), width=max(1, int(round(width))), joint="curve")

    def ellipse(self, box, fill=None, outline=None, width=1, fijo=False):
        if self.dry:
            return
        x0, y0, x1, y1 = box
        dy = 0 if fijo else self.dy
        self.d.ellipse((x0, y0 + dy, x1, y1 + dy), fill=rgb(fill) if fill else None,
                       outline=rgb(outline) if outline else None, width=max(1, int(round(width))))

    def paste(self, im, x, y, fijo=False):
        if not self.dry:
            self.img.alpha_composite(im, (int(x), int(self._y(y, fijo))))
            self.d = ImageDraw.Draw(self.img, "RGBA")

    def sombra(self, box, r, blur=24, alfa=70, fijo=False):
        if self.dry:
            return
        x0, y0, x1, y1 = box
        dy = 0 if fijo else self.dy
        m = int(blur * 2)
        capa = Image.new("RGBA", (int(x1 - x0) + 2 * m, int(y1 - y0) + 2 * m), (0, 0, 0, 0))
        ImageDraw.Draw(capa).rounded_rectangle((m, m, m + x1 - x0, m + y1 - y0), radius=int(r), fill=(0, 0, 0, alfa))
        capa = capa.filter(ImageFilter.GaussianBlur(blur))
        self.img.alpha_composite(capa, (int(x0 - m), int(y0 + dy - m + blur * 0.4)))
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def imagen(self, clave):
        spec = clave if isinstance(clave, dict) else {"imagen": clave}
        k = json.dumps(spec, sort_keys=True)
        if k in _CACHE:
            return _CACHE[k]
        if spec.get("video"):
            ruta = Path(spec["video"])
            ruta = ruta if ruta.is_absolute() else self.base / ruta
            tmp = Path(tempfile.mkdtemp()) / "fotograma.png"
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(spec.get("t", 1)), "-i", str(ruta),
                                "-frames:v", "1", str(tmp)], capture_output=True, text=True)
            if r.returncode != 0:
                sys.exit("No pude sacar el fotograma: " + r.stderr[-300:])
            im = Image.open(tmp)
        else:
            ruta = Path(spec["imagen"])
            ruta = ruta if ruta.is_absolute() else self.base / ruta
            if not ruta.exists():
                sys.exit(f"No encuentro la imagen {ruta}")
            im = Image.open(ruta)
        im = ImageOps.exif_transpose(im).convert("RGBA")
        _CACHE[k] = im
        return im


# ---------------------------------------------------------------- piezas
def flecha(c, x, y, largo, grosor, col, abajo=False, fijo=False):
    p = largo * 0.36
    if abajo:
        c.line((x, y, x, y + largo), col, grosor, fijo)
        c.line((x - p, y + largo - p, x, y + largo, x + p, y + largo - p), col, grosor, fijo)
    else:
        c.line((x, y, x + largo, y), col, grosor, fijo)
        c.line((x + largo - p, y - p, x + largo, y, x + largo - p, y + p), col, grosor, fijo)


def parrafo(c, texto, k, tam, x, y, ancho, col=None, acc=None, centrado=False, derecha=False, lh=1.18,
            estilo="color", k_acc=None, fijo=False, max_lineas=None):
    if not texto:
        return y
    fn, fa = c.f(k, tam), c.f(k_acc or k, tam)
    col = col or c.pal["texto"]
    acc = acc or c.acc_letra
    esp = fn.getlength(" ")
    lineas = envolver(texto, fn, fa, ancho, tam)
    if max_lineas:
        lineas = lineas[:max_lineas]
    bx = fa.getbbox("x")
    for l in lineas:
        largos = [largo_pal(p, fa if a else fn, tam) for p, a, _ in l]
        seps = [0 if (i == 0 or l[i][2]) else esp for i in range(len(l))]
        total = sum(largos) + sum(seps)
        cx = x + (ancho - total) / 2 if centrado else (x + ancho - total if derecha else x)
        for i, ((pal, ac, _), w) in enumerate(zip(l, largos)):
            cx += seps[i]
            f = fa if ac else fn
            sig = l[i + 1] if i + 1 < len(l) else None
            hueco = (0 if sig[2] else esp) if sig and sig[1] else 0
            if pal in FLECHAS:
                flecha(c, cx, y + tam * 0.62, w * 0.85, max(2, tam * 0.09), acc if ac else col, abajo=(pal == "↓"), fijo=fijo)
            elif ac and estilo == "marcador":
                pad = tam * 0.14
                c.rrect((cx - pad, y + bx[1] - tam * 0.2, cx + w + hueco + pad, y + bx[3] + tam * 0.22), tam * 0.1,
                        fill=c.pal["acento"], fijo=fijo)
                c.text(cx, y, pal, f, c.pal["texto_acento"], fijo)
            elif ac and estilo == "subrayado":
                arriba = y + bx[1] + (bx[3] - bx[1]) * 0.5
                ant_ac = i > 0 and l[i - 1][1] and not (l[i][2])
                c.rrect((cx - (0 if ant_ac else 4), arriba, cx + w + hueco + (0 if hueco else 4), y + bx[3] + tam * 0.17), 0,
                        fill=rgb(c.pal["acento"], 110), fijo=fijo)
                c.text(cx, y, pal, f, col, fijo)
            else:
                c.text(cx, y, pal, f, acc if ac else col, fijo)
            cx += w
        y += tam * lh
    return y


def espaciado(c, texto, x, y, f, col, track, fijo=False, medir=False):
    total = sum(f.getlength(ch) for ch in texto) + track * max(0, len(texto) - 1)
    if not medir:
        cx = x
        for ch in texto:
            c.text(cx, y, ch, f, col, fijo)
            cx += f.getlength(ch) + track
    return total


def etiqueta_ajustada(c, texto, x, y, tam, ancho, col, track=0.16, k="sb"):
    """Texto en mayúsculas con espaciado que se encoge hasta caber en el ancho."""
    texto = texto.upper()
    while tam > 12:
        f = c.f(k, tam)
        if espaciado(c, texto, 0, 0, f, None, tam * track, medir=True) <= ancho:
            break
        tam -= 1
    espaciado(c, texto, x, y, f, col, tam * track)
    return tam


def y_centrado(f, texto, y, h):
    t, b = f.getbbox(texto or "H")[1], f.getbbox(texto or "H")[3]
    return y + (h - (b - t)) / 2 - t


def pastilla(c, texto, s, x, y, centrado_en=None, tam=30, relleno=None, borde="auto", color=None, fijo=False):
    if not texto:
        return y
    texto = texto.upper()
    f = c.f("sb", tam * s)
    tr = tam * s * 0.14
    w = espaciado(c, texto, 0, 0, f, None, tr, medir=True)
    h, pad = tam * s * 2.15, tam * s * 1.0
    W = w + 2 * pad
    if centrado_en is not None:
        x = centrado_en - W / 2
    if borde == "auto":
        borde = None if relleno else c.pal["acento"]
    c.rrect((x, y, x + W, y + h), h / 2, fill=relleno, outline=borde, width=max(2, 3 * s), fijo=fijo)
    espaciado(c, texto, x + pad, y_centrado(f, texto, y, h), f, color or (c.pal["texto_acento"] if relleno else c.acc_letra), tr, fijo)
    return y + h


def boton(c, texto, s, x, y, centrado_en=None, tam=40, estilo="pastilla", ancho=None, fondo=None, color=None,
          mayusculas=True, fijo=False):
    """estilo: pastilla (redondo), barra (ancho completo, flecha a la derecha) o caja (esquinas suaves)."""
    if not texto:
        return y
    texto = texto.replace("→", "").replace("->", "").strip()
    fondo, color = fondo or c.pal["acento"], color or c.pal["texto_acento"]
    if mayusculas and estilo != "barra":
        texto = texto.upper()
    f = c.f("b", tam * s)
    largo_f = tam * s * 0.95
    if estilo == "barra":
        h = tam * s * 2.75
        W = ancho or c.ancho
        c.rrect((x, y, x + W, y + h), 22 * s, fill=fondo, fijo=fijo)
        c.text(x + tam * s * 0.85, y_centrado(f, texto, y, h), texto, f, color, fijo)
        flecha(c, x + W - tam * s * 0.85 - largo_f, y + h / 2, largo_f, max(2, 4 * s), color, fijo=fijo)
        return y + h
    h = tam * s * 2.45
    pad = tam * s * 1.35
    W = f.getlength(texto) + tam * s * 0.6 + largo_f + 2 * pad
    if centrado_en is not None:
        x = centrado_en - W / 2
    c.rrect((x, y, x + W, y + h), h / 2 if estilo == "pastilla" else 10 * s, fill=fondo, fijo=fijo)
    c.text(x + pad, y_centrado(f, texto, y, h), texto, f, color, fijo)
    flecha(c, x + pad + f.getlength(texto) + tam * s * 0.6, y + h / 2, largo_f, max(2, 4 * s), color, fijo=fijo)
    return y + h


def alto_boton(s, tam=40, estilo="pastilla"):
    return tam * s * (2.75 if estilo == "barra" else 2.45)


def check(c, x, y, lado, fondo, simbolo, bien=True, redondo=True, fijo=False):
    if redondo:
        c.ellipse((x, y, x + lado, y + lado), fill=fondo, fijo=fijo)
    else:
        c.rrect((x, y, x + lado, y + lado), lado * 0.2, fill=fondo, fijo=fijo)
    g = max(3, lado * 0.11)
    if bien:
        c.line((x + lado * 0.28, y + lado * 0.52, x + lado * 0.44, y + lado * 0.68, x + lado * 0.74, y + lado * 0.34), simbolo, g, fijo)
    else:
        c.line((x + lado * 0.32, y + lado * 0.32, x + lado * 0.68, y + lado * 0.68), simbolo, g, fijo)
        c.line((x + lado * 0.68, y + lado * 0.32, x + lado * 0.32, y + lado * 0.68), simbolo, g, fijo)


def cabecera(c, s, y, centrado=False):
    """Marca (texto) o logo arriba y, si hay, un texto pequeño a la derecha."""
    dz, h = c.dz, 0
    if dz.get("logo"):
        lg = c.imagen(dz["logo"])
        lw = int(dz.get("ancho_logo", 170) * s)
        lg = lg.resize((lw, max(1, int(lg.height * lw / lg.width))), Image.LANCZOS)
        c.paste(lg, (c.W - lw) / 2 if centrado else c.x0, y, fijo=True)
        h = lg.height
    elif dz.get("marca"):
        f = c.f("b", 46 * s)
        c.text(((c.W - f.getlength(dz["marca"])) / 2) if centrado else c.x0, y, dz["marca"], f, c.pal["texto"], fijo=True)
        h = 46 * s * 1.3
    if dz.get("cabecera_derecha") and not centrado:
        f = c.f("m", 30 * s)
        c.text(c.x1 - f.getlength(dz["cabecera_derecha"]), y + 6 * s, dz["cabecera_derecha"], f, c.pal["suave"], fijo=True)
        h = max(h, 40 * s)
    return y + h + (56 * s if h else 0)


def etiqueta(c, s, y, centrado=False, x=None):
    if not c.dz.get("etiqueta"):
        return y
    inv = c.dz.get("invertido")
    return pastilla(c, c.dz["etiqueta"], s, c.x0 if x is None else x, y, centrado_en=(c.W / 2 if centrado else None),
                    relleno=c.pal["acento"] if inv else None) + 34 * s


def persona(c, alto, derecha=True, centro_x=None, fijo=True, abajo=None):
    """Foto de una persona pegada abajo. Si es PNG sin fondo, queda recortada."""
    spec = c.dz.get("persona")
    if not spec or c.dry:
        return
    specs = spec if isinstance(spec, list) else [spec]
    abajo = c.H if abajo is None else abajo
    n = len(specs)
    for i, sp in enumerate(specs):
        im = c.imagen(sp)
        r = alto / im.height
        im = im.resize((max(1, int(im.width * r)), int(alto)), Image.LANCZOS)
        if not tiene_transparencia(im):
            im = fundir_bordes(im)
        if centro_x is not None:
            desplaz = (i - (n - 1) / 2) * im.width * 0.62
            x = centro_x - im.width / 2 + desplaz
        elif derecha:
            x = c.W - im.width + im.width * 0.06 - i * im.width * 0.55
        else:
            x = -im.width * 0.06 + i * im.width * 0.55
        c.paste(im, x, abajo - im.height, fijo=fijo)


def medir(c, fn):
    seco, c.dry = c.dry, True
    try:
        return fn()
    finally:
        c.dry = seco


# ---------------------------------------------------------------- plantillas
def t_titular(c, s):
    dz, cen = c.dz, c.dz.get("centrado", False)
    ya = cabecera(c, s, c.y0, cen)
    y = etiqueta(c, s, ya, cen)
    y = parrafo(c, dz.get("titular", ""), "serif", 104 * s, c.x0, y, c.ancho, centrado=cen, lh=1.08,
                estilo=dz.get("estilo_acento", "color")) + 26 * s
    y = parrafo(c, dz.get("texto"), "m", 40 * s, c.x0, y, c.ancho, col=c.pal["suave"], centrado=cen, lh=1.38,
                k_acc="sb", estilo=dz.get("estilo_acento_texto", "color")) + 34 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, c.x0, y, centrado_en=(c.W / 2 if cen else None))
    return y, ya, c.y1, dz.get("alinear", "centro")


def t_foto(c, s):
    dz, cen = c.dz, c.dz.get("centrado", True)
    arriba = dz.get("posicion_texto") == "arriba"
    ya = cabecera(c, s, c.y0, cen)
    y = etiqueta(c, s, ya, cen)
    y = parrafo(c, dz.get("titular", ""), "serif", 92 * s, c.x0, y, c.ancho, centrado=cen, lh=1.08) + 22 * s
    y = parrafo(c, dz.get("texto"), "m", 38 * s, c.x0, y, c.ancho, col="#E9E5DC", centrado=cen, lh=1.35, k_acc="sb") + 30 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, c.x0, y, centrado_en=(c.W / 2 if cen else None))
    return y, ya, c.y1, "arriba" if arriba else "abajo"


def t_objecion(c, s):
    dz = c.dz
    ya = cabecera(c, s, c.y0, True)
    cita = dz.get("cita", "")
    if cita and not cita.startswith("“"):
        cita = "“" + cita + "”"
    y = parrafo(c, cita, "serif", 104 * s, c.x0, ya, c.ancho, col="#E9E1D2", centrado=True, lh=1.08)
    y = parrafo(c, dz.get("titular"), "serif", 80 * s, c.x0, y + 6 * s, c.ancho, centrado=True, lh=1.1) + 70 * s
    if dz.get("chip"):
        f = c.f("m", 42 * s)
        lineas = envolver(dz["chip"], f, f, c.ancho - 120 * s, 42 * s)
        w = max(sum(f.getlength(p) for p, _, _ in l) + f.getlength(" ") * (len(l) - 1) for l in lineas)
        h = len(lineas) * 42 * s * 1.22 + 40 * s
        c.rrect(((c.W - w) / 2 - 34 * s, y, (c.W + w) / 2 + 34 * s, y + h), 30 * s, fill="#F4F3EC")
        parrafo(c, dz["chip"], "m", 42 * s, c.x0, y + 20 * s, c.ancho, col="#1B1B1B", centrado=True, lh=1.22)
        y += h + 40 * s
    y = parrafo(c, dz.get("texto"), "b", 42 * s, c.x0, y, c.ancho, centrado=True, lh=1.3) + 34 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, 0, y, centrado_en=c.W / 2, tam=38)
    return y, ya, c.y1, "centro"


def t_evento(c, s):
    dz = c.dz
    tiene_persona = bool(dz.get("persona") or dz.get("foto"))
    if dz.get("foto") and not dz.get("persona"):
        dz["persona"] = dz["foto"]
    if tiene_persona:
        persona(c, c.H * 0.6)
    ancho = c.ancho * (0.62 if tiene_persona else 1)
    ya = cabecera(c, s, c.y0)
    y = etiqueta(c, s, ya)
    y = parrafo(c, dz.get("titular", ""), "serif", 96 * s, c.x0, y, ancho, lh=1.08) + 30 * s
    if dz.get("fecha"):
        f = c.f("serif", 64 * s)
        lineas = envolver(dz["fecha"], f, f, ancho - 70 * s, 64 * s)
        w = max(f.getlength(" ".join(p for p, _, _ in l)) for l in lineas) + 70 * s
        h = len(lineas) * 64 * s * 1.1 + 44 * s
        c.rrect((c.x0, y, c.x0 + w, y + h), 24 * s, fill=c.pal["acento"])
        parrafo(c, dz["fecha"], "serif", 64 * s, c.x0 + 35 * s, y + 18 * s, w, col=c.pal["texto_acento"], lh=1.1)
        y += h + 34 * s
    y = parrafo(c, dz.get("texto"), "m", 38 * s, c.x0, y, ancho, col=c.pal["suave"], lh=1.38, k_acc="sb") + 34 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, c.x0, y)
    return y, ya, c.y1, "centro"


def t_cuenta_atras(c, s):
    dz = c.dz
    ya = cabecera(c, s, c.y0)
    y = etiqueta(c, s, ya)
    y = parrafo(c, dz.get("titular", "Cerramos el"), "serif", 116 * s, c.x0, y, c.ancho, lh=1.05) + 26 * s
    cajas = [(dz.get("dia", ""), dz.get("dia_sub", ""), False), (dz.get("hora", ""), dz.get("hora_sub", ""), True)]
    x = c.x0
    alto_caja = 0
    for grande, sub, dest in cajas:
        if not grande:
            continue
        fg, fs = c.f("serif", 132 * s), c.f("sb", 28 * s)
        tr = 28 * s * 0.22
        w = max(fg.getlength(grande), espaciado(c, sub.upper(), 0, 0, fs, None, tr, medir=True)) + 72 * s
        h = 132 * s * 1.08 + (28 * s * 2.2 if sub else 0) + 56 * s
        c.rrect((x, y, x + w, y + h), 26 * s, fill=c.pal["tarjeta"], outline=c.pal["acento"] if dest else c.pal["borde"],
                width=(4 if dest else 2) * s)
        c.text(x + 36 * s, y + 18 * s, grande, fg, c.acc_letra if dest else c.pal["texto"])
        if sub:
            espaciado(c, sub.upper(), x + 36 * s, y + 18 * s + 132 * s * 1.18, fs, c.pal["suave"], tr)
        x += w + 26 * s
        alto_caja = max(alto_caja, h)
    if x - 26 * s > c.x1:
        y += 4000  # no cabe a lo ancho: fuerza a reducir
    y += alto_caja + 44 * s
    for p in dz.get("puntos", []):
        c.rrect((c.x0, y + 40 * s * 0.66, c.x0 + 28 * s, y + 40 * s * 0.66 + 5 * s), 2, fill=c.pal["acento"])
        y = parrafo(c, p, "sb", 40 * s, c.x0 + 46 * s, y, c.ancho - 46 * s, lh=1.3) + 6 * s
    y += 34 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, c.x0, y)
    return y, ya, c.y1, "centro"


def t_hoy(c, s):
    dz = c.dz
    inv = dz.get("invertido")
    ya = cabecera(c, s, c.y0)
    yb = c.y1
    if dz.get("boton"):
        hb = alto_boton(s, 40, "barra")
        boton(c, dz["boton"], s, c.x0, c.y1 - hb, estilo="barra", fondo=c.pal["acento"] if not inv else c.pal["texto"],
              color=c.pal["texto_acento"] if not inv else c.pal["fondo"], fijo=True)
        yb = c.y1 - hb - 40 * s
    y = etiqueta(c, s, ya)
    if dz.get("tachado"):
        f = c.f("serif", 112 * s)
        col = "#7A7670" if not inv else c.pal["texto"]
        c.text(c.x0, y, dz["tachado"], f, col)
        t, b = f.getbbox(dz["tachado"])[1], f.getbbox(dz["tachado"])[3]
        c.rrect((c.x0 - 4 * s, y + (t + b) / 2 - 4 * s, c.x0 + f.getlength(dz["tachado"]) + 4 * s, y + (t + b) / 2 + 4 * s), 2, fill=col)
        y += 112 * s * 1.0
    if dz.get("grande"):
        lineas = str(dz["grande"]).split("\n")
        f100 = c.f("serif", 100)
        w100 = max(f100.getlength(l) for l in lineas)
        tam = min(250 * s, c.ancho * 0.92 * 100 / w100)
        for l in lineas:
            c.text(c.x0 - tam * 0.02, y - tam * 0.1, l, c.f("serif", tam), c.pal["acento"] if not inv else c.pal["texto"])
            y += tam * 0.98
        y += 26 * s
    y = parrafo(c, dz.get("titular"), "serif", 66 * s, c.x0, y, c.ancho, lh=1.1) + 20 * s
    y = parrafo(c, dz.get("texto"), "r", 40 * s, c.x0, y, c.ancho, lh=1.32, k_acc="b",
                estilo=dz.get("estilo_acento_texto", "marcador" if inv else "subrayado")) + 18 * s
    y = parrafo(c, dz.get("nota"), "r", 34 * s, c.x0, y, c.ancho, col=c.pal["suave"], lh=1.3)
    return y, ya, yb, "centro"


def t_persona(c, s):
    dz = c.dz
    persona(c, c.H * 0.72)
    ya = cabecera(c, s, c.y0)
    ancho = c.ancho * 0.62
    yb = c.y1
    hb = 0
    if dz.get("boton"):
        hb = alto_boton(s, 40, "barra")
        yb = c.y1 - hb - 40 * s
    y = etiqueta(c, s, ya)
    y = parrafo(c, dz.get("titular", ""), "serif", 92 * s, c.x0, y, ancho, lh=1.08) + 30 * s
    y = parrafo(c, dz.get("texto"), "r", 44 * s, c.x0, y, ancho, lh=1.3, k_acc="b",
                estilo=dz.get("estilo_acento_texto", "subrayado")) + 24 * s
    y = parrafo(c, dz.get("nota"), "r", 36 * s, c.x0, y, ancho, col=c.pal["suave"], lh=1.32)
    if dz.get("boton"):
        boton(c, dz["boton"], s, c.x0, c.y1 - hb, estilo="barra", fijo=True)
    return y, ya, yb, "centro"


def t_tabla(c, s):
    dz = c.dz
    if dz.get("marca"):
        f = c.f("sb", 34 * s)
        espaciado(c, dz["marca"].upper(), c.x0, c.y0, f, c.pal["texto"], 34 * s * 0.3, fijo=True)
    if dz.get("cabecera_derecha"):
        f = c.f("m", 30 * s)
        c.text(c.x1 - f.getlength(dz["cabecera_derecha"]), c.y0 + 2 * s, dz["cabecera_derecha"], f, c.pal["suave"], fijo=True)
    ya = c.y0 + (110 * s if dz.get("marca") or dz.get("cabecera_derecha") else 0)
    y = etiqueta(c, s, ya)
    y = parrafo(c, dz.get("titular", ""), "serif", 100 * s, c.x0, y, c.ancho, lh=1.06) + 50 * s
    cols = dz.get("columnas", [])[:3]
    n = max(1, len(cols))
    cw = c.ancho / n
    pad = 30 * s

    def columna(i, col, y0):
        x = c.x0 + i * cw + (pad if i else 0)
        w = cw - pad * (2 if 0 < i < n - 1 else 1)
        dest = col.get("destacada", i == 1 and n == 3)
        yy = y0 + 46 * s
        etiqueta_ajustada(c, col.get("etiqueta", ""), x, yy, 28 * s, w, c.acc_letra if dest else c.pal["suave"], 0.18)
        yy += 28 * s * 2.0
        yy = parrafo(c, col.get("cifra", ""), "serif", 72 * s, x, yy, w, col=c.acc_letra if dest else c.pal["texto"], lh=1.04) + 14 * s
        yy = parrafo(c, col.get("texto", ""), "m", 32 * s, x, yy, w, col=c.pal["suave"], lh=1.32)
        return yy

    fin = max([medir(c, lambda i=i, col=col: columna(i, col, y)) for i, col in enumerate(cols)] or [y])
    c.rrect((c.x0, y, c.x1, y + 2 * s), 0, fill=c.pal["borde"])
    for i, col in enumerate(cols):
        columna(i, col, y)
        if i:
            c.rrect((c.x0 + i * cw - 1, y, c.x0 + i * cw + 1, fin + 20 * s), 0, fill=c.pal["borde"])
    y = fin + 64 * s
    y = parrafo(c, dz.get("texto"), "sb", 40 * s, c.x0, y, c.ancho, lh=1.3) + 40 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, c.x0, y)
    return y, ya, c.y1, "centro"


def t_precio(c, s):
    dz = c.dz
    ya = cabecera(c, s, c.y0)
    y = etiqueta(c, s, ya)
    if dz.get("tachado"):
        f = c.f("b", 62 * s)
        txt = "• " + dz["tachado"].upper()
        tr = 4 * s
        w = espaciado(c, txt, 0, 0, f, None, tr, medir=True)
        pw, ph = int(w + 80 * s), int(62 * s * 2.0)
        if not c.dry:
            st = Image.new("RGBA", (pw + 40, ph + 40), (0, 0, 0, 0))
            sc = Lienzo(st, c.pal, c.fu, c.dz, c.base, (0, 0, pw, ph), False)
            sc.rrect((20, 20, 20 + pw, 20 + ph), 14 * s, fill="#F4F3EC")
            espaciado(sc, txt, 20 + 40 * s, y_centrado(f, txt, 20, ph), f, "#1B1B1B", tr)
            sc.line((6, 20 + ph * 0.86, pw + 34, 20 + ph * 0.28), c.pal["acento"], 12 * s)
            st = st.rotate(3.5, resample=Image.BICUBIC, expand=True)
            c.paste(st, c.x0 - 24, y - 10 * s)
        y += ph * 1.3 + 40 * s
    y = parrafo(c, dz.get("titular", ""), "serif", 122 * s, c.x0, y, c.ancho, lh=1.02) + 44 * s
    antes, despues = dz.get("antes"), dz.get("despues")
    if antes or despues:
        fl = 70 * s
        bw = (c.ancho - fl) / 2
        h = 28 * s * 2.2 + 62 * s * 2.2 + 56 * s
        for i, caja in enumerate((antes, despues)):
            if not caja:
                continue
            x = c.x0 + i * (bw + fl)
            c.rrect((x, y, x + bw, y + h), 24 * s, fill=c.pal["tarjeta"], outline=c.pal["acento"] if i else c.pal["borde"],
                    width=(4 if i else 2) * s)
            etiqueta_ajustada(c, caja.get("etiqueta", ""), x + 30 * s, y + 30 * s, 26 * s, bw - 60 * s, c.pal["suave"])
            parrafo(c, caja.get("valor", ""), "serif", 62 * s, x + 30 * s, y + 30 * s + 26 * s * 2.0, bw - 60 * s, lh=1.02)
        flecha(c, c.x0 + bw + fl * 0.22, y + h / 2, fl * 0.56, 4 * s, c.pal["acento"])
        y += h + 34 * s
    y = parrafo(c, dz.get("texto"), "m", 32 * s, c.x0, y, c.ancho, col=c.pal["suave"], lh=1.35) + 34 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, c.x0, y)
    return y, ya, c.y1, "centro"


def t_requisitos(c, s):
    dz = c.dz
    pad = 70 * s
    cx0, cx1 = c.x0 - 6, c.x1 + 6
    ya = c.y0 + 40 * s
    if not c.dry and c.prev:
        c.sombra((cx0, ya, cx1, c.prev), 28 * s, blur=30, alfa=60)
        c.rrect((cx0, ya, cx1, c.prev), 28 * s, fill=c.pal["tarjeta"])
    x, ancho = cx0 + pad, cx1 - cx0 - 2 * pad
    y = ya + pad
    if dz.get("antetitulo"):
        espaciado(c, dz["antetitulo"], x, y, c.f("sb", 30 * s), c.pal["suave"], 30 * s * 0.06)
        y += 30 * s * 2.2
    y = parrafo(c, dz.get("titular", ""), "serif", 88 * s, x, y, ancho, lh=1.06) + 22 * s
    y = parrafo(c, dz.get("texto"), "sb", 34 * s, x, y, ancho, col="#3B3B3B", lh=1.38) + 30 * s
    lado = 56 * s
    for it in dz.get("puntos", []):
        ok = not (isinstance(it, dict) and it.get("no"))
        txt = it["texto"] if isinstance(it, dict) else it
        check(c, x, y + 4 * s, lado, c.pal["acento"] if ok else c.pal["texto"], "#1B1B1B" if ok else "#FFFFFF", bien=ok, redondo=False)
        y = max(parrafo(c, txt, "sb", 40 * s, x + lado + 24 * s, y, ancho - lado - 24 * s, lh=1.22), y + lado) + 22 * s
    if dz.get("nota"):
        y += 10 * s
        h = medir(c, lambda: parrafo(c, dz["nota"], "sb", 34 * s, x + 36 * s, 0, ancho - 60 * s, lh=1.3)) + 52 * s
        c.rrect((x, y, x + ancho, y + h), 0, fill=rgb(c.pal["acento"], 60))
        c.rrect((x, y, x + 8 * s, y + h), 0, fill=c.pal["acento"])
        parrafo(c, dz["nota"], "sb", 34 * s, x + 36 * s, y + 26 * s, ancho - 60 * s, lh=1.3)
        y += h
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, x, y + 34 * s)
    return y + pad, ya, c.y1, "centro"


def t_post(c, s):
    dz = c.dz
    ya = c.y0
    y = ya
    d = 116 * s
    if dz.get("avatar") and not c.dry:
        c.paste(circulo(c.imagen(dz["avatar"]), int(d)), c.x0, y)
    elif not dz.get("avatar"):
        c.ellipse((c.x0, y, c.x0 + d, y + d), fill=c.pal["tarjeta"])
    c.text(c.x0 + d + 30 * s, y + d * 0.1, dz.get("nombre", ""), c.f("b", 44 * s), c.pal["texto"])
    c.text(c.x0 + d + 30 * s, y + d * 0.52, dz.get("usuario", ""), c.f("m", 34 * s), c.pal["suave"])
    y += d + 50 * s
    pars = dz.get("parrafos") or [p for p in str(dz.get("texto", "")).split("\n\n") if p.strip()]
    for p in pars:
        y = parrafo(c, p, "sb", 52 * s, c.x0, y, c.ancho, lh=1.22) + 36 * s
    t = dz.get("tarjeta")
    if t:
        y += 6 * s

        def cont(y0):
            yy = parrafo(c, t.get("titulo", ""), "serif", 66 * s, c.x0 + 40 * s, y0 + 36 * s, c.ancho - 80 * s, lh=1.05) + 12 * s
            return parrafo(c, t.get("texto", ""), "m", 32 * s, c.x0 + 40 * s, yy, c.ancho - 80 * s, col=c.pal["suave"], lh=1.3) + 34 * s
        h = medir(c, lambda: cont(y)) - y
        c.rrect((c.x0, y, c.x1, y + h), 28 * s, outline=c.pal["borde"], width=2 * s)
        cont(y)
        y += h
    return y, ya, c.y1, "centro"


def t_muro(c, s):
    dz = c.dz
    ya = cabecera(c, s, c.y0, True)
    y = etiqueta(c, s, ya, True)
    y = parrafo(c, dz.get("titular", ""), "serif", 96 * s, c.x0, y, c.ancho, centrado=True, lh=1.06)
    yb = c.y0 + (c.y1 - c.y0) * 0.5
    if c.dry:
        return y, ya, yb, "arriba"
    res = dz.get("resultados", [])
    inicio = c.prev + 30 * s
    if res:
        ch, gap = 92, 16
        fn, fc, fr = c.f("sb", 32), c.f("b", 32), c.f("r", 24)
        fila, ry = 0, inicio
        k = 0
        while ry < c.H - 40:
            x = -((fila * 157) % 260) - 40
            while x < c.W:
                r = res[k % len(res)]
                k += 1
                tx = 22 + (76 if r.get("foto") else 0)
                cw = tx + max(fn.getlength(r.get("nombre", "") + "  ") + fc.getlength(r.get("cifra", "")),
                              fr.getlength(r.get("rol", ""))) + 26
                c.rrect((x, ry, x + cw, ry + ch), 18, fill=c.pal["tarjeta"], outline=c.pal["borde"], width=2, fijo=True)
                if r.get("foto"):
                    c.paste(circulo(c.imagen(r["foto"]), 62), x + 16, ry + 15, fijo=True)
                c.text(x + tx, ry + 14, r.get("nombre", ""), fn, c.pal["texto"], fijo=True)
                c.text(x + tx + fn.getlength(r.get("nombre", "") + "  "), ry + 14, r.get("cifra", ""), fc, c.acc_letra, fijo=True)
                c.text(x + tx, ry + 54, r.get("rol", ""), fr, c.pal["suave"], fijo=True)
                x += cw + gap
            ry += ch + gap
            fila += 1
        # fundidos para que el muro quede detrás
        capa = Image.new("RGBA", (c.W, c.H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(capa)
        fr, fg, fb, _ = rgb(c.pal["fondo"])
        for i in range(180):
            a = int(255 * (1 - i / 180))
            dd.line((i, 0, i, c.H), fill=(fr, fg, fb, a))
            dd.line((c.W - 1 - i, 0, c.W - 1 - i, c.H), fill=(fr, fg, fb, a))
        for j in range(int(c.H - inicio)):
            a = int(110 * j / max(1, c.H - inicio))
            dd.line((0, inicio + j, c.W, inicio + j), fill=(fr, fg, fb, a))
        c.img.alpha_composite(capa)
        c.d = ImageDraw.Draw(c.img, "RGBA")
    persona(c, c.H * 0.55, centro_x=c.W / 2)
    if dz.get("boton"):
        hb = alto_boton(s, 46)
        boton(c, dz["boton"], s, 0, c.y1 - hb, centrado_en=c.W / 2, tam=46, fijo=True)
    return y, ya, yb, "arriba"


def t_capturas(c, s):
    dz = c.dz
    ya = cabecera(c, s, c.y0, True)
    y = parrafo(c, dz.get("titular", ""), "serif", 84 * s, c.x0, ya, c.ancho, centrado=True, lh=1.06)
    yb = c.y0 + (c.y1 - c.y0) * 0.34
    if c.dry:
        return y, ya, yb, "arriba"
    abajo = c.y1
    if dz.get("texto_boton"):
        fsub = 32 * s
        abajo -= fsub * 1.5
        parrafo(c, dz["texto_boton"], "sb", fsub, c.x0, abajo, c.ancho, col=c.pal["suave"], centrado=True, fijo=True)
        abajo -= 20 * s
    if dz.get("boton"):
        hb = alto_boton(s, 50)
        boton(c, dz["boton"], s, 0, abajo - hb, centrado_en=c.W / 2, tam=50, mayusculas=False, fijo=True)
        abajo -= hb + 40 * s
    caps = dz.get("capturas", [])
    if not caps:
        return y, ya, yb, "arriba"
    top = c.prev + 50 * s
    alto_zona = abajo - top
    ncol = 1 if len(caps) == 1 else 2
    gap = 28
    cw = (c.ancho + 40 - gap * (ncol - 1)) / ncol
    ims = [c.imagen(cp["imagen"] if isinstance(cp, dict) else cp) for cp in caps]
    for _ in range(40):
        alturas = [0] * ncol
        pos = []
        for im in ims:
            h = im.height * cw / im.width
            col = alturas.index(min(alturas))
            pos.append((col, alturas[col], h))
            alturas[col] += h + gap
        if max(alturas) - gap <= alto_zona:
            break
        cw *= 0.95
    total_w = cw * ncol + gap * (ncol - 1)
    xi = (c.W - total_w) / 2
    for cp, im, (col, yy, h) in zip(caps, ims, pos):
        x = xi + col * (cw + gap)
        yy = top + yy
        c.sombra((x, yy, x + cw, yy + h), 18, blur=18, alfa=90, fijo=True)
        c.paste(redondear(im.resize((int(cw), int(h)), Image.LANCZOS), 18), x, yy, fijo=True)
        cifra = cp.get("cifra") if isinstance(cp, dict) else None
        if cifra:
            tam = max(28, cw * 0.085)
            f = c.f("b", tam)
            pw, ph = int(f.getlength(cifra) + tam * 1.2), int(tam * 1.7)
            st = Image.new("RGBA", (pw + 20, ph + 20), (0, 0, 0, 0))
            sd = ImageDraw.Draw(st)
            sd.rounded_rectangle((10, 10, 10 + pw, 10 + ph), radius=ph // 2, fill=rgb(c.pal["acento"]), outline=rgb("#1B1B1B"), width=3)
            sd.text((10 + tam * 0.6, y_centrado(f, cifra, 10, ph)), cifra, font=f, fill=rgb(c.pal["texto_acento"]))
            st = st.rotate(-3, resample=Image.BICUBIC, expand=True)
            c.paste(st, x + cw - st.width * 0.85, yy - st.height * 0.45, fijo=True)
    return y, ya, yb, "arriba"


def t_periodico(c, s):
    dz = c.dz
    ya = c.y0
    y = parrafo(c, dz.get("cabecera", dz.get("marca", "El Diario")), "serif", 104 * s, c.x0, ya, c.ancho, centrado=True, lh=1.05) + 14 * s
    c.rrect((c.x0, y, c.x1, y + 3 * s), 0, fill=c.pal["texto"])
    c.rrect((c.x0, y + 9 * s, c.x1, y + 10.5 * s), 0, fill=c.pal["texto"])
    y += 30 * s
    y = parrafo(c, dz.get("edicion"), "serif_r", 32 * s, c.x0, y, c.ancho, centrado=True, lh=1.2) + 12 * s
    c.rrect((c.x0, y, c.x1, y + 1.5 * s), 0, fill=c.pal["texto"])
    y += 44 * s
    y = parrafo(c, dz.get("titular", ""), "serif", 70 * s, c.x0, y, c.ancho, centrado=True, lh=1.12) + 40 * s
    if dz.get("foto"):
        hf = 400 * s
        if not c.dry:
            im = cubrir(c.imagen(dz["foto"]), c.ancho, hf, dz.get("centro_y", 0.3))
            if dz.get("foto_bn", True):
                im = ImageOps.grayscale(im.convert("RGB")).convert("RGBA")
            c.paste(redondear(im, 10 * s), c.x0, y)
        y += hf + 16 * s
        y = parrafo(c, dz.get("pie_foto"), "serif_r", 26 * s, c.x0, y, c.ancho, col=c.pal["suave"], centrado=True, lh=1.2) + 10 * s
    y = parrafo(c, dz.get("texto"), "serif_r", 36 * s, c.x0, y, c.ancho, centrado=True, lh=1.32) + 30 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, 0, y, centrado_en=c.W / 2, tam=36, estilo="caja", fondo=c.pal["texto"], color="#F4F3EC")
    return y, ya, c.y1, "centro"


def t_hoja_de_ruta(c, s):
    dz = c.dz
    tiene_persona = bool(dz.get("persona"))
    if tiene_persona:
        persona(c, c.H * 0.6)
    ya = cabecera(c, s, c.y0)
    y = etiqueta(c, s, ya)
    ancho = c.ancho * (0.66 if tiene_persona else 1)
    y = parrafo(c, dz.get("titular", ""), "serif", 84 * s, c.x0, y, c.ancho * (0.8 if tiene_persona else 1), lh=1.06) + 40 * s
    r = 15 * s
    marcas = []
    for p in dz.get("pasos", []):
        marcas.append((y + 6 * s, p.get("destacado")))
        xx = c.x0 + 52 * s
        if p.get("etiqueta"):
            espaciado(c, p["etiqueta"].upper(), xx, y, c.f("sb", 25 * s), c.acc_letra if p.get("destacado") else c.pal["suave"], 25 * s * 0.14)
            y += 25 * s * 1.7
        y = parrafo(c, p.get("titulo", ""), "serif", 54 * s, xx, y, ancho - 52 * s, col=c.acc_letra if p.get("destacado") else c.pal["texto"], lh=1.08)
        y = parrafo(c, p.get("texto"), "r", 31 * s, xx, y + 2 * s, ancho - 52 * s, col=c.pal["suave"], lh=1.3) + 30 * s
    if len(marcas) > 1:
        c.rrect((c.x0 + r - 1.5 * s, marcas[0][0] + r, c.x0 + r + 1.5 * s, marcas[-1][0] + r), 0, fill=c.pal["borde"])
    for my, dest in marcas:
        c.ellipse((c.x0, my, c.x0 + 2 * r, my + 2 * r), fill=c.pal["acento"] if dest else c.pal["fondo"], outline=c.pal["acento"], width=3 * s)
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, c.x0, y + 10 * s)
    return y, ya, c.y1, "centro"


def t_pilares(c, s):
    dz = c.dz
    ya = cabecera(c, s, c.y0)
    y = etiqueta(c, s, ya)
    y = parrafo(c, dz.get("titular", ""), "serif", 84 * s, c.x0, y, c.ancho, lh=1.06) + 40 * s
    items = dz.get("pilares", [])
    n = len(items)
    cols = 3 if n in (3, 5, 6) or n > 6 else 2
    gap = 18 * s
    cw = (c.ancho - gap * (cols - 1)) / cols

    def tarjeta(i, it, x, y0, h=None):
        dest = it.get("destacado", i == 0)
        if h:
            c.rrect((x, y0, x + cw, y0 + h), 20 * s, fill=c.pal["tarjeta"], outline=c.pal["acento"] if dest else c.pal["borde"], width=(3 if dest else 2) * s)
        pad = 24 * s
        yy = y0 + pad
        fnum = c.f("serif", 38 * s)
        num = f"{i + 1:02d}"
        c.text(x + pad, yy, num, fnum, c.pal["suave"])
        c.text(x + pad + fnum.getlength(num) + 2, yy, ".", fnum, c.acc_letra)
        yy += 38 * s * 1.5
        yy = parrafo(c, it.get("titulo", ""), "serif", 50 * s, x + pad, yy, cw - 2 * pad, lh=1.08)
        yy = parrafo(c, it.get("subtitulo"), "sb", 27 * s, x + pad, yy + 4 * s, cw - 2 * pad, col=c.acc_letra, lh=1.25) + 12 * s
        for p in it.get("puntos", []):
            yy = parrafo(c, p, "r", 28 * s, x + pad, yy, cw - 2 * pad, lh=1.28) + 6 * s
        return yy + pad - 6 * s

    for f0 in range(0, n, cols):
        fila = items[f0:f0 + cols]
        h = max(medir(c, lambda i=i, it=it: tarjeta(f0 + i, it, 0, 0)) for i, it in enumerate(fila))
        for i, it in enumerate(fila):
            tarjeta(f0 + i, it, c.x0 + i * (cw + gap), y, h)
        y += h + gap
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, c.x0, y + 20 * s)
    return y, ya, c.y1, "centro"


def t_si_eres(c, s):
    dz = c.dz
    ya = cabecera(c, s, c.y0, True)
    y = parrafo(c, dz.get("antes", "Si eres").upper(), "m", 62 * s, c.x0, ya, c.ancho, centrado=True, lh=1.1)
    y = parrafo(c, f"*{dz.get('profesion', '').upper()}* {dz.get('despues', 'Y…').upper()}", "b", 112 * s, c.x0, y, c.ancho,
                centrado=True, lh=1.05) + 44 * s
    for p in dz.get("puntos", []):
        pad = 28 * s
        h = medir(c, lambda: parrafo(c, p, "m", 33 * s, 0, 0, c.ancho - 2 * pad - 50 * s, lh=1.3, k_acc="b")) + 2 * pad
        c.rrect((c.x0, y, c.x1, y + h), 6 * s, fill=rgb(c.pal["tarjeta"], 200), outline=c.pal["acento"], width=2 * s)
        c.ellipse((c.x0 + pad, y + h / 2 - 12 * s, c.x0 + pad + 24 * s, y + h / 2 + 12 * s), outline=c.pal["texto"], width=3 * s)
        parrafo(c, p, "m", 33 * s, c.x0 + pad + 50 * s, y + pad, c.ancho - 2 * pad - 50 * s, lh=1.3, k_acc="b")
        y += h + 22 * s
    y += 30 * s
    y = parrafo(c, dz.get("llamada", "Haz *clic aquí abajo*").upper(), "b", 70 * s, c.x0, y, c.ancho, centrado=True, lh=1.1) + 10 * s
    y = parrafo(c, dz.get("texto"), "sb", 30 * s, c.x0, y, c.ancho, col=c.pal["suave"], centrado=True, lh=1.3)
    return y, ya, c.y1, "centro"


def t_lista(c, s):
    dz = c.dz
    ya = cabecera(c, s, c.y0)
    y = etiqueta(c, s, ya)
    y = parrafo(c, dz.get("titular", ""), "serif", 92 * s, c.x0, y, c.ancho, lh=1.06) + 40 * s
    lado = 52 * s
    for p in dz.get("puntos", []):
        check(c, c.x0, y + 2 * s, lado, c.pal["acento"], c.pal["texto_acento"])
        y = max(parrafo(c, p, "sb", 42 * s, c.x0 + lado + 26 * s, y, c.ancho - lado - 26 * s, lh=1.24), y + lado) + 26 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, c.x0, y + 14 * s)
    return y, ya, c.y1, "centro"


def t_comparativa(c, s):
    dz = c.dz
    ya = cabecera(c, s, c.y0)
    y = etiqueta(c, s, ya)
    y = parrafo(c, dz.get("titular", ""), "serif", 100 * s, c.x0, y, c.ancho, lh=1.06) + 44 * s
    cw = (c.ancho - 26 * s) / 2

    def col(i, lado, y0, h=None):
        cc = dz.get(lado, {})
        x = c.x0 + i * (cw + 26 * s)
        if h:
            c.rrect((x, y0, x + cw, y0 + h), 26 * s, fill=c.pal["tarjeta"], outline=c.pal["acento"] if i else c.pal["borde"], width=(4 if i else 2) * s)
        yy = y0 + 36 * s
        yy = parrafo(c, cc.get("titulo", ""), "sb", 46 * s, x + 32 * s, yy, cw - 64 * s, col=c.acc_letra if i else c.pal["suave"]) + 22 * s
        for p in cc.get("puntos", []):
            check(c, x + 30 * s, yy + 4 * s, 48 * s, c.pal["acento"] if i else "#6E6A63", "#1B1B1B", bien=bool(i))
            yy = max(parrafo(c, p, "m", 40 * s, x + 96 * s, yy, cw - 124 * s, lh=1.25), yy + 50 * s) + 24 * s
        return yy + 18 * s

    h = max(medir(c, lambda: col(0, "izquierda", y)), medir(c, lambda: col(1, "derecha", y))) - y
    col(0, "izquierda", y, h)
    col(1, "derecha", y, h)
    y += h + 40 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, 0, y, centrado_en=c.W / 2)
    return y, ya, c.y1, "centro"


def t_testimonio(c, s):
    dz = c.dz
    ya = cabecera(c, s, c.y0)
    c.text(c.x0 - 8 * s, ya - 40 * s, "“", c.f("serif", 230 * s), c.pal["acento"])
    y = ya + 150 * s
    if dz.get("captura"):
        im = c.imagen(dz["captura"])
        alto_max = (c.y1 - y) * 0.62
        r = min(c.ancho / im.width, alto_max / im.height)
        w, h = im.width * r, im.height * r
        x = c.x0 + (c.ancho - w) / 2
        c.sombra((x, y, x + w, y + h), 18, blur=18, alfa=60)
        if not c.dry:
            c.paste(redondear(im.resize((int(w), int(h)), Image.LANCZOS), 18), x, y)
        y += h + 40 * s
    else:
        y = parrafo(c, dz.get("cita", ""), "serif", 76 * s, c.x0, y, c.ancho, lh=1.16) + 36 * s
    if dz.get("autor"):
        y = parrafo(c, "— " + dz["autor"], "sb", 36 * s, c.x0, y, c.ancho, col=c.pal["suave"]) + 30 * s
    if dz.get("boton"):
        y = boton(c, dz["boton"], s, c.x0, y)
    return y, ya, c.y1, "centro"


def t_nota(c, s):
    dz = c.dz
    if not c.dry:
        c.rrect((0, 0, c.W, c.y0 + 70 * s), 0, fill="#F7F7F5", fijo=True)
    c.text(c.x0 - 20, c.y0 - 10, "‹ Notas", c.f("m", 36 * s), "#D9A400", fijo=True)
    ya = c.y0 + 110 * s
    y = parrafo(c, dz.get("titular", ""), "b", 80 * s, c.x0, ya, c.ancho, lh=1.12) + 30 * s
    cuerpo = dz.get("texto", "")
    if dz.get("puntos"):
        cuerpo += ("\n" if cuerpo else "") + "\n".join("– " + p for p in dz["puntos"])
    y = parrafo(c, cuerpo, "r", 46 * s, c.x0, y, c.ancho, lh=1.45, k_acc="b")
    return y, ya, c.y1, "arriba"


PLANTILLAS = {
    "titular": (t_titular, "oscuro"), "foto": (t_foto, "oscuro"), "objecion": (t_objecion, "oscuro"),
    "evento": (t_evento, "oscuro"), "cuenta_atras": (t_cuenta_atras, "oscuro"), "hoy": (t_hoy, "oscuro"),
    "persona": (t_persona, "oscuro"), "tabla": (t_tabla, "oscuro"), "precio": (t_precio, "oscuro"),
    "requisitos": (t_requisitos, "claro"), "post": (t_post, "oscuro"), "muro": (t_muro, "oscuro"),
    "capturas": (t_capturas, "oscuro"), "periodico": (t_periodico, "papel"), "hoja_de_ruta": (t_hoja_de_ruta, "oscuro"),
    "pilares": (t_pilares, "oscuro"), "si_eres": (t_si_eres, "oscuro"), "lista": (t_lista, "oscuro"),
    "comparativa": (t_comparativa, "oscuro"), "testimonio": (t_testimonio, "claro"), "nota": (t_nota, "claro"),
}


# ---------------------------------------------------------------- montaje
def paleta(dz, por_defecto):
    pal = dict(PALETAS[dz.get("paleta", por_defecto)])
    pal.update(dz.get("colores", {}))
    if dz.get("invertido"):
        a, o = pal["acento"], "#1B1B1B"
        pal.update({"fondo": a, "texto": o, "suave": o, "tarjeta": o, "borde": o, "acento": o,
                    "acento_letra": o, "texto_acento": a})
    return pal


def fuentes(dz, base):
    fu = dict(FUENTES)

    def ruta(r):
        r = Path(r)
        return r if r.is_absolute() else Path(base) / r
    if dz.get("fuente_titular"):
        fu["serif"] = fu["serif_r"] = ruta(dz["fuente_titular"])
    if dz.get("fuente_texto"):
        fu["r"] = fu["m"] = ruta(dz["fuente_texto"])
        neg = ruta(dz.get("fuente_texto_negrita", dz["fuente_texto"]))
        fu["sb"] = fu["b"] = neg
    return fu


def fondo(c, plantilla):
    f = c.dz.get("fondo") or {}
    if not (f.get("imagen") or f.get("video")):
        return
    im = cubrir(c.imagen(f), c.W, c.H, f.get("centro_y", 0.4))
    c.img.alpha_composite(im)
    col = c.pal["fondo"] if not c.dz.get("invertido") else "#1B1B1B"
    r, g, b, _ = rgb(col)
    capa = Image.new("RGBA", (c.W, c.H), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    if plantilla in ("foto", "objecion"):
        base = int(255 * f.get("oscurecer_todo", 0.12 if plantilla == "foto" else 0.35))
        desde = f.get("desde", 0.42 if plantilla == "foto" else 0.5)
        tope = int(255 * f.get("oscurecer", 0.94))
        for y in range(c.H):
            a = base if y < c.H * desde else base + int((tope - base) * (y - c.H * desde) / (c.H * (1 - desde)))
            d.line((0, y, c.W, y), fill=(r, g, b, a))
        if c.dz.get("posicion_texto") == "arriba":
            capa = capa.transpose(Image.FLIP_TOP_BOTTOM)
    else:
        capa = Image.new("RGBA", (c.W, c.H), (r, g, b, int(255 * f.get("oscurecer", 0.6))))
    c.img.alpha_composite(capa)
    c.d = ImageDraw.Draw(c.img, "RGBA")


def render(dz, base):
    dz = dict(dz)
    fmt = dz.get("formato", "4:5")
    if fmt not in FORMATOS:
        sys.exit(f"Formato {fmt} no válido: usa 4:5, 9:16 o 1:1")
    W, H = FORMATOS[fmt]
    plantilla = dz.get("plantilla", "titular")
    if plantilla not in PLANTILLAS:
        sys.exit(f"No existe la plantilla «{plantilla}». Hay: {', '.join(PLANTILLAS)}")
    if dz.get("antetitulo") and not dz.get("etiqueta") and plantilla != "requisitos":
        dz["etiqueta"] = dz["antetitulo"]
    tpl, pal_def = PLANTILLAS[plantilla]
    pal = paleta(dz, pal_def)
    fu = fuentes(dz, base)
    x0, y0, x1, y1 = ZONAS[fmt]
    if dz.get("pie"):
        y1 -= 60
    zona = (x0, y0, x1, y1)

    elegido, aviso = None, False
    for i in range(0, 11):
        s = 1.0 - i * 0.05
        c = Lienzo(Image.new("RGBA", (W, H)), pal, fu, dz, base, zona, True)
        fin, ya, yb, al = tpl(c, s)
        elegido = (s, fin, ya, yb, al)
        if fin <= yb + 1:
            break
    else:
        aviso = True
    s, fin, ya, yb, al = elegido

    img = Image.new("RGBA", (W, H), rgb(pal["fondo"]))
    c = Lienzo(img, pal, fu, dz, base, zona, False)
    fondo(c, plantilla)
    c.prev = fin
    c.dy = max(0, (yb - fin)) * {"arriba": 0, "centro": 0.5, "abajo": 1}.get(al, 0.5)
    tpl(c, s)
    if dz.get("pie"):
        f = c.f("m", 30)
        if dz.get("marca_abajo"):
            c.text(x0, ZONAS[fmt][3] - 30, dz["marca_abajo"], c.f("b", 40), pal["texto"], fijo=True)
        c.text(x1 - f.getlength(dz["pie"]), ZONAS[fmt][3] - 24, dz["pie"], f, pal["suave"], fijo=True)

    salida = Path(dz.get("salida", f"04_exportados/IMG_{plantilla}_{fmt.replace(':', 'x')}.png"))
    salida = salida if salida.is_absolute() else Path(base) / salida
    salida.parent.mkdir(parents=True, exist_ok=True)
    out = img.convert("RGB")
    if salida.suffix.lower() in (".jpg", ".jpeg"):
        out.save(salida, quality=92)
    else:
        out.save(salida)
    nota = f" · texto reducido al {int(s * 100)} %" if s < 1 else ""
    print(f"LISTO: {salida} ({W}x{H}, {fmt}, plantilla {plantilla}{nota})")
    if aviso:
        print(f"AVISO: {salida.name} tiene demasiado texto y algo puede quedar cortado o pequeño. Acórtalo.")


def main():
    if len(sys.argv) != 2:
        sys.exit("Uso: python3 imagen.py diseno.json")
    ruta = Path(sys.argv[1])
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    for dz in datos.get("disenos", [datos]):
        render(dz, ruta.parent)


if __name__ == "__main__":
    main()
