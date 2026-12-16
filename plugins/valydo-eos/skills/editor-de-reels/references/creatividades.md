# Imágenes estáticas: formatos validados y qué funciona

## Estilo base (y por qué no es obligatorio)

Si el cliente no trae marca ni referencias, `imagen.py` usa la estructura de los creativos que Valydo ya ha validado en sus lanzamientos: fondo oscuro, titular con serifa, 1-2 palabras resaltadas, una etiqueta pequeña arriba y un botón grande con flecha. El acento por defecto es amarillo cálido, no el verde de Valydo, para que su anuncio no parezca de Valydo.

Es un ejemplo que funciona, no un uniforme. Si tiene colores o fuentes (`02_marca`, `marca.md`) o referencias (`03_referencias`), manda lo suyo: pasa sus colores en `colores` y sus fuentes en `fuente_titular` / `fuente_texto`. Paletas incluidas: `oscuro` (por defecto), `claro` y `papel`. Con `"invertido": true` el fondo pasa a ser el color de acento.

Fuentes por defecto (libres, OFL): Fraunces para títulos y Poppins para textos.

## Investigar qué funciona

Cuando el cliente pregunte qué hacer, o no tenga ideas, sigue este orden:

1. **Sus propios ganadores.** Si tiene datos (dashboard, capturas del Administrador de anuncios), lo que ya le ha funcionado manda.
2. **Los formatos validados de Valydo** (tabla de abajo). Valydo los ha usado en lanzamientos reales con terapeutas, formadores y expertos. Propón primero 3-5 de aquí, adaptados a su oferta, su público y su fase del lanzamiento.
3. **Sus ejemplos.** Pídele 3-5 capturas de anuncios que le gusten (`03_referencias`). Para cada uno: formato, titular, a quién habla, qué promete y qué pide. Saca el patrón, no copies el anuncio.
4. **La Biblioteca de anuncios de Meta** (facebook.com/ads/library, gratis y sin cuenta). Busca su nicho y sus competidores en su país. Un anuncio que lleva semanas o meses activo, con varias versiones de la misma idea, suele estar funcionando. Si tienes navegador, búscalo tú; si no, pídele las capturas con la fecha «Empezó a circular el…».
5. **Tendencias generales.** Busca en internet qué formatos rinden este año y cita las fuentes. Lo que funciona en otro nicho es una hipótesis; lo que manda son sus datos.

Entrega: 3-5 ideas concretas, cada una con formato, titular propuesto y por qué. Después, crea las que elija.

## Formatos validados por Valydo

Ordenados por la fase del lanzamiento en la que Valydo los usa. En un lanzamiento, prepara una tanda por fase.

| Fase | Formato | Qué lleva | Plantilla |
|---|---|---|---|
| Captación | Muro de resultados | Titular de logro, tarjetas con nombre, cifra y profesión de clientes, foto de la persona y «VER EL VÍDEO» | `muro` |
| Captación | Capturas con cifra | Capturas reales de mensajes de clientes con una pegatina con la cifra | `capturas` |
| Captación | Periódico | «El Diario de…»: titular de noticia, foto en blanco y negro y botón | `periodico` |
| Captación | Objeción | «“Esto a mí no me va a funcionar”… eso pensaban ellos», sobre una foto | `objecion` |
| Captación | Si eres… | «Si eres [profesión] y…» con 3-4 dolores en cajas y «Haz clic aquí abajo» | `si_eres` |
| Captación | Hoja de ruta y pilares | «En 7 días, tu sistema instalado» paso a paso, o los 6 pilares del método | `hoja_de_ruta`, `pilares` |
| Venta | Tabla | «Hoy / Con el programa / Después» con cifras | `tabla` |
| Venta | Fotograma con franja | Fotograma de su vídeo, etiqueta, titular, una línea de para quién es y botón | `foto` |
| Venta | Post | Parece un tuit o un post suyo: foto, nombre, 3-4 frases cortas y una tarjeta del programa | `post` |
| Venta | Requisitos | «Requisitos para entrar»: 3 ✓ y un ✗ («Buscas una fórmula mágica…») | `requisitos` |
| Venta | Precio | «No hacemos descuentos. Subimos el precio» con precio de ahora → precio después | `precio` |
| Cierre | Día y hora | «Cerramos el MIÉ · 23:59» en cajas y 3 líneas de lo que se pierde | `cuenta_atras` |
| Último día | HOY 23:59 | Hora gigante; variantes con el fondo del color de acento o con «Mañana» tachado | `hoy` |
| Último día | Persona | La persona a un lado y «Hoy a las 23:59 cierro plazas» | `persona` |
| Siempre | Clásicos | Titular grande, evento con fecha, lista, comparativa, testimonio, nota del móvil | `titular`, `evento`, `lista`, `comparativa`, `testimonio`, `nota` |

**Titulares que usa Valydo (adáptalos a su caso):**
- «¿Cuánto factura un [profesión] con [su método]?» (tabla)
- «Más de la mitad de nuestros clientes batió su récord en [mes].» (muro)
- «Te acompaño 1 a 1 hasta [resultado].» (foto)
- «No hacemos descuentos. Subimos el precio.» (precio)
- «Hoy a las 23:59 cierro plazas» y «~~Mañana~~ Hoy 23:59» (hoy, persona)
- «En 7 días, tu [sistema] instalado» (hoja de ruta)
- «“[Su objeción más repetida]”… eso pensaban ellos» (objeción)

**Etiquetas:** «RÉCORD DE OCTUBRE», «10 PLAZAS · HASTA EL MIÉRCOLES», «CASO REAL», «ÚLTIMO DÍA», «CERRAMOS PLAZAS».
**Botones:** «VER EL VÍDEO», «SOLICITA TU LLAMADA», «RESERVA TU PLAZA», «DESCUBRE CÓMO FUNCIONA».

**Para que funcione:**
- **Una idea por imagen.** El titular se tiene que entender en 2 segundos, con 1-2 palabras resaltadas y un solo botón.
- **Variedad de verdad.** Haz formatos distintos, no la misma imagen con otro color. Meta reparte mejor el presupuesto entre ideas diferentes.
- **Conjunto aparte.** Sube las imágenes en un conjunto de anuncios separado de los vídeos. Si van juntos, Meta suele darle casi todo el presupuesto al vídeo.

## Plantillas de `imagen.py`

Un diseño o varios en `{"disenos": [...]}`. Ejemplo:

```json
{"disenos": [
  {"plantilla": "tabla", "formato": "4:5", "salida": "/ruta/04_exportados/IMG1_tabla_4x5.png",
   "marca": "Laura Gómez", "cabecera_derecha": "Nutrición consciente · 1 a 1",
   "titular": "¿Cuánto cambia tu vida *cuando dejas la dieta?*",
   "columnas": [{"etiqueta": "Hoy", "cifra": "5 dietas", "texto": "al año"},
                {"etiqueta": "En el programa", "cifra": "12 semanas", "texto": "sin contar calorías"},
                {"etiqueta": "Después", "cifra": "Sin culpa", "texto": "comes de todo"}],
   "texto": "Abrimos 10 plazas. Hasta el miércoles 25 a las 23:59.", "boton": "Solicita tu llamada"},
  {"plantilla": "hoy", "invertido": true, "marca": "laura.", "etiqueta": "Hoy · últimas horas",
   "grande": "23:59", "titular": "Cerramos las 10 plazas.",
   "texto": "La oportunidad de que te acompañe 1 a 1 hasta *tu peso de paz*.",
   "boton": "Solicita tu llamada", "salida": "/ruta/04_exportados/IMG2_hoy_4x5.png"}
]}
```

**Campos que valen para todas:**
- `formato`: `4:5` (feed, 1080x1350), `9:16` (Stories y Reels, 1080x1920; el texto va en la zona segura) o `1:1`.
- `paleta` (`oscuro`, `claro`, `papel`), `invertido`, y `colores` con cualquiera de estos: `fondo`, `texto`, `suave`, `tarjeta`, `borde`, `acento`, `acento_letra` (palabras resaltadas, si no son del mismo color que el acento) y `texto_acento` (texto sobre el acento).
- `fuente_titular`, `fuente_texto` y `fuente_texto_negrita`: rutas a sus fuentes (`marca.md`).
- `marca` (su nombre o firma, en texto) o `logo` (imagen) con `ancho_logo`; `cabecera_derecha`: texto pequeño arriba a la derecha.
- `etiqueta`, `titular`, `texto`, `boton`.
- Palabras entre `*asteriscos*`: resaltadas. `estilo_acento` (titular): `color` o `marcador`. `estilo_acento_texto` (texto): `color`, `subrayado` (barra por debajo, como en los carteles de cierre de Valydo) o `marcador`.
- `fondo`: `{"imagen": "foto.jpg"}` o `{"video": "bruto.mov", "t": 12.5}` (un fotograma de su vídeo). Con `oscurecer` (0-1) y `centro_y` (recorte).
- `centrado`, `alinear` (`arriba`, `centro`, `abajo`), `pie` y `marca_abajo` (línea final, como «Récord de facturación · Octubre 2026  1/3»).

**Campos propios de cada plantilla:**
- `titular`: lo común. `centrado` para todo centrado.
- `foto`: `fondo` con foto o fotograma; `posicion_texto: "arriba"` si la cara está abajo.
- `objecion`: `fondo`, `cita` (sin comillas, se ponen solas), `titular` («eso pensaban ellos…»), `chip` (frase en una caja clara), `texto`, `boton`.
- `evento`: `fecha` (caja de acento) y `persona` opcional a la derecha.
- `cuenta_atras`: `titular` («Cerramos el»), `dia`, `dia_sub`, `hora`, `hora_sub`, `puntos` (2-3), `boton`.
- `hoy`: `tachado` (palabra tachada encima, opcional), `grande` (líneas separadas con `\n`, por ejemplo `"HOY\n23:59"`), `titular`, `texto`, `nota`, `boton` (barra ancha abajo).
- `persona`: `persona` (foto), `titular`, `texto`, `nota`, `boton`.
- `tabla`: `columnas` (2-3, cada una con `etiqueta`, `cifra`, `texto` y opcional `destacada`), `texto`, `boton`. `marca` sale arriba en mayúsculas espaciadas.
- `precio`: `tachado` (pegatina tachada, por ejemplo «Black Friday»), `titular`, `antes` y `despues` con `etiqueta` y `valor`, `texto`, `boton`.
- `requisitos` (fondo claro): `antetitulo`, `titular`, `texto`, `puntos` (texto o `{"texto": "…", "no": true}` para la ✗), `nota`, `boton`.
- `post`: `avatar` (foto), `nombre`, `usuario`, `parrafos` (lista), `tarjeta` con `titulo` y `texto`.
- `muro`: `titular`, `resultados` (lista con `nombre`, `cifra`, `rol` y opcional `foto`), `persona` (una foto o una lista de dos), `boton`.
- `capturas`: `titular`, `capturas` (lista de `{"imagen", "cifra"}`), `boton`, `texto_boton`, `pie`, `marca_abajo`.
- `periodico` (fondo papel): `cabecera` («El Diario de…»), `edicion`, `titular`, `foto` (`foto_bn: false` para color), `pie_foto`, `texto`, `boton`.
- `hoja_de_ruta`: `pasos` (lista con `etiqueta`, `titulo`, `texto`, opcional `destacado`), `persona` opcional, `boton`.
- `pilares`: `pilares` (3-6, con `titulo`, `subtitulo` y `puntos`), `boton`.
- `si_eres`: `profesion`, `puntos` (3-4 dolores, con lo importante entre asteriscos), `llamada` («Haz *clic aquí abajo*»), `texto`.
- `lista`: `puntos` (3-5). `comparativa`: `izquierda` y `derecha` con `titulo` y `puntos`. `testimonio` (fondo claro): `cita` y `autor`, o `captura`. `nota`: `titular`, `texto` y/o `puntos`.

**Fotos de personas.** Lo ideal es un PNG sin fondo. En el iPhone: en Fotos, mantener pulsada la persona → «Copiar» o «Compartir» → «Guardar imagen». En el ordenador, cualquier quitafondos (Canva, remove.bg). Si es una foto normal, la plantilla funde los bordes para que se integre.

Si el texto no cabe, la plantilla lo reduce todo a la vez y lo dice; si aun así no cabe, avisa con «AVISO»: acorta el texto. Si ningún formato encaja, compón la imagen con Pillow con los mismos márgenes y reglas.

## Normas de Meta que afectan a las imágenes

- **Sin «tú» más un rasgo personal:** nada de «¿Tienes ansiedad?» o «¿Estás endeudada?». Mejor «Para coaches que quieren…» o «Si eres fisioterapeuta…».
- **Resultados y cifras (ingresos, kilos, clientes): se pueden enseñar, con aviso.** Tienen que ser reales, de clientes que han dado permiso, y no deben prometer que quien lo ve conseguirá lo mismo ni en cuánto tiempo. Valydo los usa, pero Meta puede rechazarlos o limitar su alcance. Díselo al cliente y prepárale también una versión sin cifras por si se la rechazan.
- **Salud y cuerpo:** sin fotos de antes y después ni promesas de curar enfermedades.
- **Testimonios reales y con permiso.** Nada inventado.
- **La imagen y la página tienen que prometer lo mismo.**
