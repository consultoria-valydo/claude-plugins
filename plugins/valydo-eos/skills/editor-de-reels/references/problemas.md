# Problemas frecuentes

## No se descarga el modelo de transcripción

Síntoma: `transcribir.py` termina con `NO_SE_PUDO_DESCARGAR_EL_MODELO`, o la descarga se queda en unos pocos MB.

Qué decirle al cliente (en un plan individual lo hace él; en Team o Enterprise, su administrador):

1. En Claude, abre **Ajustes → Capacidades**.
2. Comprueba que están activados **Crear y editar archivos** y, debajo, **Usar internet al crear archivos**.
3. En **Sitios web permitidos**, pulsa **Gestionar**.
4. En **Añadir sitio web**, escribe `huggingface.co` y pulsa **Añadir**. Después escribe `*.hf.co` y pulsa **Añadir**.
5. Si no acepta el asterisco, añade por separado `cas-server.xethub.hf.co` y `us.aws.cdn.hf.co`.
6. Vuelve al chat y dime «ya está».

El permiso vale para toda la cuenta y llega al chat sin reiniciarlo. Si aparece otro servidor de Hugging Face bloqueado, dile cuál.

Si Hugging Face limita las descargas (error 429), espera unos minutos y reintenta. Si urge, prueba con `--modelo small`, revisando con más cuidado los nombres propios.

## No veo los archivos del cliente

- No ha añadido la carpeta: en el cuadro de mensaje, **+** → **Añadir carpeta** y elegir la carpeta de Reels. En cada chat nuevo hay que volver a añadirla.
- La carpeta está en solo lectura: trabaja en tu carpeta de trabajo y entrega el vídeo en el chat.
- Si el cliente adjunta el vídeo en el chat, el límite es de 30 MB por archivo. Para brutos más grandes, mejor la carpeta.

## La transcripción tiene errores

- Repite con un glosario más completo (`--glosario`).
- Corrige en `subtitulos.correcciones`.
- Si una palabra sigue sin entenderse, pregúntasela al cliente. No la inventes.

## Corte que se come una palabra

La comparación de `comprobar.py --retranscribir` lo marca. Mueve el borde del tramo entre 0,05 y 0,15 s hacia fuera y vuelve a montar. Si dos palabras van pegadas sin silencio, corta justo antes de la segunda o deja las dos.

## El vídeo se ve lavado o gris

Suele ser un bruto grabado en HDR (iPhone). `montar.py` lo corrige solo y lo avisa. Para próximas grabaciones, el cliente puede desactivarlo en el iPhone: **Ajustes → Cámara → Grabar vídeo → Vídeo HDR**.

## El vídeo se ve blando

El bruto es de menos de 1080 px de ancho. Baja el zoom a 1,05-1,10 y recomienda grabar en 1080p (o 4K) a 30 fps.

## El bruto es horizontal

Se recorta al centro para pasarlo a vertical. Si la persona no está centrada, ajusta `encuadre.centro_x` (0 = izquierda, 1 = derecha). Avisa de que en vertical se pierde parte de la imagen.

## El cliente abrió otro chat

Cada chat tiene su propio entorno: lo instalado y lo descargado en uno no sirve en el otro, y no veo lo que se hizo allí. Recomiéndale seguir en un solo chat por vídeo.

## Va lento o se corta

- Vídeos de más de 3 minutos: trabaja por partes o elige antes la parte útil.
- Muchas variantes: hazlas de 2 en 2 y entrega según terminen.
