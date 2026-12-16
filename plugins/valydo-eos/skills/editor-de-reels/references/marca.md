# Marca del cliente (opcional)

La marca es un extra. Muchos clientes no tienen logo, colores ni fuente, y no pasa nada: el estilo por defecto funciona. Nunca bloquees la edición por falta de marca y no le pidas material que no ha traído.

## Qué mirar en `02_marca`

- **Logo** (PNG con fondo transparente si puede ser).
- **Colores** (en un texto, en una imagen o en el manual de marca).
- **Fuente** (archivo .ttf u .otf).
- **Manual de marca** (PDF): busca colores, tipografías y reglas («verde solo para destacar 1-2 palabras», «evitar sombras», «mayúscula y minúscula»…).
- **Música**.

## Legibilidad primero

En un Reel, el subtítulo tiene que leerse en un móvil en movimiento y sobre cualquier fondo. Si la marca choca con la legibilidad, gana la legibilidad, y se lo dices al cliente en una frase.

- **Fuente del cliente.** Úsala si es una sans serif de peso medio o grueso (Bold, SemiBold, Black). Si es fina (Light, Thin, Regular sobre fondos claros), caligráfica, decorativa o condensada en exceso:
  - mantenla con `fondo: true` (caja semitransparente) o con un contorno más grueso; o
  - usa una fuente libre parecida y más gruesa, y díselo.
- **Fuentes de pago.** Si el manual nombra una fuente de pago y el cliente no te da el archivo, no la busques ni la descargues: usa una libre parecida y díselo. Opciones libres (Google Fonts, licencia OFL): Montserrat, Poppins y Fraunces (incluidas en la skill), Inter, Roboto, Open Sans, Lato, Raleway, Bebas Neue (solo mayúsculas), y para titulares con serifa, DM Serif Display. Si necesitas descargarla y la red no lo permite, sigue con Montserrat y explica por qué.
- **Colores.** Usa el color de marca para destacar palabras (`color_destacado`) y para las cajas (`fondo` del texto), con buen contraste: texto oscuro sobre fondo claro o al revés. No pongas texto de color sobre un fondo parecido.
- **Reglas del manual.** Respétalas mientras no resten legibilidad. Si el manual pide «sin sombras» y el fondo del vídeo es claro, usa una caja de fondo en vez de contorno.

## Imágenes estáticas

En `imagen.py`, sus colores van en `colores` (sobre todo `fondo`, `texto` y `acento`) y sus fuentes en `fuente_titular` y `fuente_texto` (`creatividades.md`). Las mismas reglas de legibilidad: titulares con peso, texto de al menos 30 px y buen contraste. Si su fuente de titulares es muy fina o decorativa, usa Fraunces y díselo.

## Logo

- Pequeño (130-180 px de ancho), arriba a la derecha o a la izquierda, por debajo de y=290. Nunca en el 35 % inferior.
- No es obligatorio. Una alternativa elegante es dejarlo solo en los últimos 1-2 segundos.

## Música

- Solo la que aporte el cliente. Volumen 0,10-0,15, para que la voz se entienda siempre.
- Recuérdale que en anuncios necesita licencia comercial: si no, Meta puede rechazar el anuncio o silenciar el audio.
