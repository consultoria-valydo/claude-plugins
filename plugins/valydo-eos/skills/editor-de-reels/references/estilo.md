# Estilo por defecto y formato del montaje

## Estilo por defecto (si el cliente no trae referencias ni marca)

| Elemento | Por defecto | Notas |
|---|---|---|
| Formato | 9:16, 1080x1920, 30 fps, MP4 (H.264 + AAC) | Lo deja así `montar.py` |
| Volumen | -14 LUFS, pico por debajo de -1 dB | Lo ajusta `montar.py` midiendo el vídeo ya montado |
| Fuente | Montserrat ExtraBold (incluida en la skill) | Libre (OFL) y muy legible en móvil |
| Subtítulos | MAYÚSCULAS, blanco con contorno negro, mayúsculas de 64 px | 64 px es el tamaño que se aprobó en la prueba; 80 px resultó grande |
| Palabras por subtítulo | Hasta 3, en una sola línea | Corta en pausas y signos de puntuación; nunca junta dos tramos |
| Palabras destacadas | Amarillo #FFD400, 1 o 2 por frase como mucho | Días, cifras, resultados, el nombre del evento |
| Posición de los subtítulos | `abajo` (y=1130) | `arriba` (y=540) si las caras están en la mitad de abajo; mira la hoja de fotogramas |
| Cortes | Silencios de más de 0,35 s fuera, con 0,08 s de margen | Quita también muletillas que se puedan cortar limpias |
| Zoom | `alterno` 1,10: un tramo normal, el siguiente acercado | Disimula los cortes. Con brutos de 720p, máximo 1,10 para que no se vea blando |
| Caja de texto (gancho o CTA) | Fondo amarillo #FFD400, texto negro en mayúsculas de 40 px, arriba | Opcional: solo cuando lo pida el cliente, en anuncios o si sus referencias la llevan |
| Paso a negro | No | En Reels orgánicos es mejor sin, porque el vídeo se repite en bucle. Ponlo si lo pide |
| Gris con comentario | No | Si lo pide: tramo en `gris` + `textos` con el comentario |
| Música | No | Solo si la aporta el cliente, a volumen 0,10-0,15 |

Si el cliente trae referencias (`03_referencias`), imita su tamaño, posición, mayúsculas, color destacado, cajas y ritmo dentro de lo que permite este formato. Si trae marca, mira `marca.md`.

## Zonas seguras (las aplica `montar.py`)

- Arriba: nada por encima de y=290. El 14 % superior (269 px) lo tapa la interfaz y el feed recorta el vídeo a 4:5 (se pierden 285 px arriba y abajo).
- Abajo: nada por debajo de y=1248 (el 35 % inferior lo tapan el texto del anuncio y los botones). Si el anuncio lleva aviso legal, pon `"aviso_legal": true` en el montaje y el límite sube a y=1152 (40 %).
- Lados: 65 px a cada lado (6 %).

`montar.py` mueve dentro de la zona los textos que se salen y lo avisa. Comprueba después en la hoja que no tapen una cara.

## Formato del montaje (JSON)

Las rutas pueden ser absolutas o relativas a la carpeta del montaje. Los tiempos de `tramos` son del bruto; los de `textos` y `gris`, del vídeo montado (míralos en la salida de `--solo-tramos`).

```json
{
  "entrada": "/ruta/01_brutos/mi_video.mov",
  "salida": "/ruta/04_exportados/mi_video_reel_v1.mp4",
  "transcripcion": "mi_video.palabras.json",

  "tramos": "auto",
  "auto": {
    "silencio_min": 0.35,
    "margen": 0.08,
    "quitar": [[12.4, 15.9]],
    "quitar_palabras": ["eh", "em", "mmm"],
    "inicio": 0,
    "fin": null
  },

  "encuadre": {"centro_x": 0.5, "centro_y": 0.4},
  "zoom": {"modo": "alterno", "factor": 1.1, "tramos": {"4": 1.2}},

  "subtitulos": {
    "activar": true,
    "posicion": "abajo",
    "alto_mayusculas": 64,
    "mayusculas": true,
    "max_palabras": 3,
    "color": "#FFFFFF",
    "contorno": "#000000",
    "destacar": ["martes", "1.500"],
    "color_destacado": "#FFD400",
    "correcciones": {"cierro": "cielo", "más ter ventas": "Máster Ventas"},
    "fondo": false
  },

  "textos": [
    {"texto": "Solo para alumnos de Máster Ventas", "inicio": 0, "fin": 3, "posicion": "arriba", "estilo": "caja"},
    {"texto": "Haz clic abajo ↓", "inicio": 24.5, "fin": null, "posicion": "arriba", "estilo": "caja"}
  ],
  "gris": [{"inicio": 10.2, "fin": 13.0}],
  "fundido_final": 0,
  "musica": {"archivo": "/ruta/02_marca/musica.mp3", "volumen": 0.12},
  "logo": {"archivo": "/ruta/02_marca/logo.png", "ancho": 150, "posicion": "arriba-derecha", "inicio": 0, "fin": null},
  "fuente": {"archivo": "/ruta/02_marca/MiFuente-Bold.ttf"},
  "volumen_lufs": -14
}
```

Campos:

- `tramos`: `"auto"` o una lista en el orden en que se verán. Con la lista puedes reordenar, por ejemplo, para poner delante una frase como gancho. Cada elemento puede ser:
  - `[inicio, fin]`: un trozo del bruto principal (`entrada`).
  - `[inicio, fin, "otro_clip.mov"]`: un trozo de otro clip.
  - `{"archivo": "clip.mov", "auto": true}`: ese clip entero sin silencios (admite `quitar`, `quitar_palabras`, `inicio`, `fin`).
  - `{"archivo": "pantalla.mov", "inicio": 0, "fin": 12, "encuadre": {"modo": "fondo_desenfocado"}}`: con encuadre propio.
- `transcripcion`: la del bruto principal, o un diccionario `{"clip1.mov": "clip1.palabras.json", "clip2.mov": "clip2.palabras.json"}` si hay varios clips con voz.
- `auto.quitar`: trozos del bruto que se eliminan (tomas falladas, repeticiones, chistes que alargan). `auto.inicio` y `auto.fin` acotan la parte del bruto que se usa.
- `encuadre.centro_y`: dónde se centra el recorte y el zoom en vertical (0 = arriba, 1 = abajo). Usa 0,35-0,45 si las caras están arriba.
- `encuadre.modo`: `recorte` (por defecto: llena la pantalla recortando) o `fondo_desenfocado` (el vídeo entero en el centro sobre una copia desenfocada; para pantallas, videollamadas y vídeos horizontales).
- `inserciones`: imágenes o clips encima del vídeo, sin tocar el audio. Cada una: `{"archivo", "inicio", "fin", "modo": "completa" | "ventana", "desde": 0}` (tiempos del vídeo montado; `desde` es el segundo del clip insertado por el que empieza). `completa` tapa toda la pantalla (B-roll); `ventana` la muestra centrada con un borde blanco (capturas de testimonios, de mensajes o de resultados).
- `tambien_4x5`: `true` saca además una versión 1080x1350 para el feed (`_4x5.mp4`).
- `aviso_legal`: `true` si el anuncio lleva aviso legal (sube el límite inferior al 40 %).
- `zoom.modo`: `alterno` o `ninguno`. `zoom.tramos`: zoom fijo para tramos concretos (el número es la posición del tramo empezando por 0); sirve para dar énfasis a una frase.
- `subtitulos.posicion`: `abajo`, `centro`, `arriba` o un número (el centro del texto en píxeles).
- `subtitulos.correcciones`: arreglos de palabras mal transcritas. Las claves pueden ser una palabra o varias.
- `subtitulos.fondo`: `true` pone una caja negra semitransparente detrás de cada subtítulo; úsalo cuando la fuente de marca sea fina o el fondo sea muy claro.
- `textos`: textos fijos en pantalla. `estilo` puede ser `caja` (fondo de color: `fondo`, `color`) o `plano` (blanco con contorno). También admite `alto_mayusculas` (40 por defecto) y `mayusculas` (`true` por defecto). Un salto de línea en el texto fuerza una línea nueva; si no, se parte solo.
- `gris`: tramos del vídeo montado en blanco y negro (para un comentario o un «antes»).
- `fundido_final`: segundos de paso a negro al final (0,6-0,8). Si lo usas, deja en el último tramo unas décimas de imagen después de la última palabra para que no se oscurezca mientras habla.

## Cómo traducir lo que pide el cliente

| Pide | Cambia |
|---|---|
| «Subtítulos más pequeños / más grandes» | `alto_mayusculas` -10 / +10 (entre 48 y 80) |
| «Súbelos / bájalos» | `posicion` (`arriba`, `centro`, `abajo` o un número) |
| «En minúsculas» | `mayusculas: false` |
| «Que se lean mejor» | `fondo: true` o un contorno más grueso (`grosor_contorno`) |
| «Más rápido / más ritmo» | `silencio_min` 0,25 y `margen` 0,05, o quitar frases de relleno con `quitar` |
| «Más natural, que no se note el corte» | `silencio_min` 0,5 y `margen` 0,12 |
| «Sin zooms» | `zoom.modo: "ninguno"` |
| «Un zoom en tal frase» | `zoom.tramos` con el número de ese tramo |
| «Pon un texto arriba al principio» | un elemento en `textos`, de 0 a 3 s, `estilo: "caja"` |
| «Paso a negro al final» | `fundido_final: 0.8` |
| «En gris con un comentario» | un tramo en `gris` y un elemento en `textos` con el comentario a la vez |
| «Con mi logo / mi música / mi fuente» | `logo`, `musica`, `fuente` (mira `marca.md`) |
| «Quita esta frase» | busca sus tiempos en la transcripción y añádelos a `auto.quitar` |
| «Pon esta captura cuando hablo de…» | una `inserciones` en `ventana` en ese momento |
| «Mete imágenes de recurso» | `inserciones` a pantalla `completa` |
| «Que se vea la pantalla entera» | `encuadre.modo: "fondo_desenfocado"` en ese tramo |
| «También para el feed» | `tambien_4x5: true` |
