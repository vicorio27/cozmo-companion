# 🤖 Cozmo Companion

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-GPLv3-green)
![Estado](https://img.shields.io/badge/hardware-verificado%20%E2%9C%93-brightgreen)
![Hecho en Colombia](https://img.shields.io/badge/hecho%20en-Colombia%20%F0%9F%87%A8%F0%9F%87%B4-yellow)

[English](README.md) · **Español** · Hecho en Colombia 🇨🇴

![Panel de Cozmo Companion — cámara en vivo, movimiento, conversación, cubos y batería en un panel web bilingüe con pestañas](docs/images/panel.png)

> 📸 **Este es el panel con el que vas a controlar a Cozmo** — cámara en vivo, cruceta y sliders reales de brazo/cabeza, hablar/escribir/órdenes en bloques separados, juego con cubos y batería, todo local. Pulsa el botón `?` de la cabecera para ver la ayuda de cualquier control.

**Reemplazo moderno de la app oficial de Cozmo (descontinuada por Anki).** Controla tu Cozmo **sin la app móvil**: conexión directa por WiFi/UDP con [pycozmo](https://github.com/zayfod/pycozmo), panel web en tiempo real por WebSocket, conversación con IA local y comandos de voz offline — todo bilingüe **ES/EN**.

Reescritura moderna de [Cozmo Voice Commands](https://github.com/rizal72/Cozmo-Voice-Commands): el original quedó atado a Python 3.6 por el SDK de Anki; este proyecto usa **pycozmo sobre Python 3.10+**, FastAPI y arquitectura reactiva.

## ✅ Verificado en hardware real

Probado contra un Cozmo físico (firmware **DEV 2458**, serial 211834892):

- ✔️ Conexión WiFi/UDP (`172.31.1.x`), sin app móvil y **sin necesidad de Npcap**
- ✔️ Voltaje de batería y porcentaje aproximado
- ✔️ Luces RGB traseras
- ✔️ Posición de cabeza: **44.4° arriba**, de vuelta a **9.9°**
- ✔️ Posición del brazo: **32 mm → 92 mm** (0–100 %), con la peculiaridad de unidades del firmware resuelta
- ✔️ **993 animaciones** cargadas del bundle de pycozmo
- ✔️ TTS offline por el altavoz de Cozmo (WAV 22050 Hz/16-bit/mono → `play_audio`)
- ✔️ Cámara: fotos guardadas y **frames en vivo por el WebSocket de la web**
- ✔️ Ahorro de batería: el stream de animaciones se **apaga tras 3 s inactivo**, se reactiva al hablar y se vuelve a apagar
- ✔️ Expresiones de ojos y presets de voz ejecutados en el robot
- ✔️ Reacciones a eventos físicos implementadas (levantado, caída, borde, cargador, orientación, cubo, caricias)

## ✨ Características

Cada característica lleva debajo una captura real del panel o del gemelo, o una tarjeta **Cómo funciona** cuando el comportamiento es de hardware o backend.

- **Panel web en tiempo real** — WebSocket puro, sin recargas ni polling: cámara en vivo, estado, batería, telemetría y log.

  ![Panel web en tiempo real: cabecera, pestañas y estado en vivo](docs/images/features/f01-panel.png)
- **Control total del robot** — D-pad con hold-to-move + teclado (WASD/flechas), sliders de **posición real** de brazo y cabeza, luces RGB, **selector con las 993 animaciones**, TTS y fotos.

  ![Control total del robot: cruceta, sliders de brazo y cabeza, pose, animaciones, ojos, luces y modos](docs/images/features/f02-robot-control.png)
- **Ir a una pose 🧭** — navegación por segmentos del firmware hasta una pose (X/Y en mm + rumbo opcional) usando la pose que streamea pycozmo: 📍 fija la pose actual como «casa», 🏠 vuelve a ella, con chip de telemetría x/y/ángulo en vivo. Seguridad: máximo 800 mm por salto, se cancela con borde/levantado. Verificado en vivo: 300 mm de ida y vuelta con errores de pose de 3 mm / 1 mm. Marcada **estando en el cargador** (📍), esa pose pasa a ser la *base*: 🏠 entonces conduce a un punto frente al cargador y retrocede sobre los contactos hasta que se lee `IS_ON_CHARGER` — y con batería baja sostenida (≤3,55 V) vuelve solo, como máximo una vez por episodio y solo dentro del mismo origen de pose (levantarlo/apoyarlo lo invalida). Pycozmo no tiene visión del marcador del cargador, así que sin una base marcada Cozmo sigue pidiendo que lo pongas en el cargador. Desactiva la parte automática con `COZMO_AUTO_RETURN=0`.

  ![Ir a una pose: chips de telemetría x/y/ángulo y botones de pose](docs/images/features/f03-go-to-pose.png)
- **Reactivo al mundo físico 🤖** — reacciona a que lo levantes/dejes, **detecta bordes y frena/retrocede**, detecta el cargador (se duerme al cargar, despierta al quitarlo), protesta si está del revés y reacciona al cubo.

  ![Reacciones del gemelo a eventos físicos: cargador, levantado, borde, batería y cubo](docs/images/features/f04-physical-reactions.png)
- **Caricias 🐾** — el sensor táctil del lomo (hardware v1.5+) detecta cuando lo acaricias: luces rosas, meneo y frase de gusto.

  ![Cómo funcionan las caricias: sensor táctil → luces rosas y meneo → frase](docs/images/features/f05-petting.png)
- **Telemetría en vivo** — ángulo de cabeza, altura del brazo, batería, cargando, en el aire, cubo y orientación, como chips en la UI.

  ![Telemetría en vivo en la tarjeta Movimiento: cabeza, brazo y pose](docs/images/features/f06-live-telemetry.png)
- **Narración por voz 🗣️** — antes de moverse, Cozmo dice lo que va a hacer: *"Estoy subiendo los brazos"*, *"Voy hacia adelante"*, *"Bajo la cabeza"*. Se activa/desactiva con el botón **Narrar** o `COZMO_NARRATE=0`.

  ![Cómo funciona la narración: orden → frase hablada → acción](docs/images/features/f07-narration.png)
- **Conversación con IA local** — Ollama con **9 personalidades bilingües**: la **Desatada** (por defecto, **políticamente incorrecta tipo Ted**: grosera, humor negro y de tabú, cero filtro, cero ternura) y ocho **tiernas** (amigable, Ted cariñoso, pirata, sabio, bromista, anime, melancólico, bebé). Usa `/api/chat` con historial real de mensajes. Modelo y personalidad son selectores independientes: cualquier combinación modelo × personalidad (por ejemplo `qwen3.5:4b` + **Desatado**, o `lfm2-1.2b` + **Amigable**) se parametriza desde el panel, con `--personality` o con `COZMO_PERSONALITY`. **Memoria en la conversación:** el prompt del LLM recibe lo que Cozmo sabe de ti (nombre y cara reconocida, tono, veces que os habéis visto, último tema, hechos que le pidas recordar con «recuerda que ...», lugares donde vio objetos/personas, actividad reciente); además puede charlar de cualquier tema con su conocimiento local. Pregúntale «¿qué sabes de mí?» y te responde con datos reales sin inventar (funciona aunque Ollama esté apagado).

  ![Las 9 personalidades bilingües respondiendo el mismo chiste](docs/images/features/f08-personalities.png)
- **Conversación por voz con emoción 🎤** — habla por el **micrófono del PC** (Vosk): Cozmo lo manda al LLM, lee una etiqueta de emoción en la respuesta y cambia luces/ojos **antes** de hablar. Un guard de eco ignora su propia voz. **Guardarraíl de voz:** mientras Cozmo habla, el micrófono se ignora (el botón 🎤 Hablar abre la escucha justo al terminar, con una campanita agradable) — la única excepción es la **risa**, que nunca interrumpe: Cozmo se ríe y baila **en cuanto termina de hablar**. Para cortar discursos largos (noticias, respuestas rollo) aparece el botón **⏹ Callar a Cozmo** mientras habla: silencia al instante y cancela lo que quedaba en cola. Una sonrisa detectada en la habitación también dispara un baile feliz. **Modo conversación:** *Por botón* (por defecto) o **Libre** — el micrófono se reabre solo `pausa` segundos después de que Cozmo termina (selector ⏱, 0.5–5 s, también `COZMO_CONV_PAUSE_SECS`), con pitido en cada turno; el botón Hablar funciona en ambos modos («escuchar ahora»). **Si lo insultas o le dices una grosería**: con la personalidad **Desatada** (por defecto) el detector distingue insulto leve (*tonto*), grosería (*mierda*, *carajo*) y frase severa (*hijo de puta*, *motherfucker*) y escala la réplica al instante, sin pasar por el LLM — graciosa, ofensiva y nunca amable. Además **se queda con el rencor y «dos piedras en la mano»**: los mensajes siguientes siguen recibiendo respuestas hostiles aunque le hables de amiguito, hasta que digas algo que le haga cambiar de opinión (una disculpa de verdad, «lo siento», «eres el mejor», «te quiero», «toma las piedras»…); entonces perdona y vuelve a la normalidad. Con las personalidades **tiernas** Cozmo se pone triste y responde con dulzura, sin insultar ni guardar rencor. El diccionario exacto por niveles (palabras y frases que dispara cada nivel) se puede ver en el panel con el botón 🤬 del bloque Hablar — se genera desde el propio detector — y cualquier grosería que no esté en la lista la entiende el LLM por significado, siguiendo la regla de su personalidad. El selector está **visible en su propio bloque 🎤 Hablar** (arriba del botón grande), no escondido en ajustes: *Por botón* = pulsas en cada turno, *Libre* = no tocas nada. Y **cada control del panel lleva un botón `help` al lado** que explica qué hace ese botón concreto (ES/EN). Cambiar el panel a inglés también cambia el reconocimiento de voz al modelo Vosk en inglés si está instalado (el instalador lo descarga con `--lang en`); y si le hablás o escribís en el otro idioma, Cozmo te pregunta —*en ese idioma*— si querés cambiar, y decir «sí» cambia todo (panel, respuestas, voz TTS y modelo de reconocimiento). Ojo: mientras el modelo en español está activo, el inglés hablado puede transcribirse mal, así que la oferta se dispara con más fiabilidad con texto escrito o tras cambiar el idioma del panel vos mismo. Durante una ventana de escucha, ambos modelos Vosk también pueden correr en paralelo sobre el mismo audio del micrófono (`COZMO_DUAL_LISTEN=0` lo desactiva) para que el habla en el otro idioma se transcriba bien y dispare la oferta también por voz — eso cuesta solo **CPU del PC mientras el micrófono está abierto**; la batería de Cozmo no cambia (el micrófono y ambos modelos viven en el PC; Cozmo solo recibe la transcripción ganadora). El micrófono del celular sigue las mismas reglas: el audio subido se transcribe con ambos modelos en el servidor, así que las ofertas de cambio de idioma funcionan idéntico desde el móvil.

  ![Cómo funciona la conversación por voz con emoción: voz → LLM → emoción → luces → TTS](docs/images/features/f09-voice-emotion.png)
- **Modo conversación inmersivo 🎙️✨** — al pulsar **Hablar con Cozmo** (o el micrófono del móvil) se abre automáticamente una capa a pantalla completa tipo llamada de ChatGPT: orbe con el ánimo de Cozmo y anillos animados, **ondas de sonido en pantalla** que vibran cuando habla, escucha o piensa, subtítulos en vivo (últimos mensajes + transcripción parcial), botón grande de micrófono, **⏹ Callar a Cozmo** y salida con **✕ Volver al panel** o **Esc**. También se abre con el botón **✨ Modo conversación**; mientras está abierto el panel queda bloqueado y la conversación sigue igual (voz, chat, noticias, recordatorios). La onda usa el color del ánimo actual y se anima también en el twin, para probar toda la experiencia sin robot físico.

  ![Modo conversación inmersivo con orbe, ondas de sonido y subtítulos](docs/images/voice-mode.png)
- **Micrófono del celular 📱** — abre el mismo panel en tu teléfono y pulsa **🎤 Hablar con Cozmo**: en dispositivos táctiles ese botón usa el micrófono *de este dispositivo* (grabación del navegador, remuestreo a PCM 16 kHz en la página y envío al servidor del PC, donde el mismo Vosk lo transcribe — guardarraíl de voz, risas y peticiones semánticas de cámara incluidos); en el PC sigue usando su micrófono. Los navegadores solo permiten micrófono en contextos seguros: en `localhost` funciona directo; por LAN usa HTTPS — genera un certificado autofirmado con openssl y arranca con `python run.py --host 0.0.0.0 --tls-cert cert.pem --tls-key key.pem`, aceptando el aviso una vez. La cámara por voz es semántica: *«cozmo, mírame»* / *«activa tu cámara»* la despierta; cualquier otra palabra, no.

  ![Cómo funciona el micrófono del celular: navegador → PCM 16 kHz → Vosk en el PC](docs/images/features/f11-phone-mic.png)
- **Escaneo social 👀** — di *«Cozmo, mira a la gente»* (o *«busca caras»*, *«saluda»*): dice *«Buscándote…»* y busca **primero en su posición inicial** (varias alturas de cabeza, frames frescos, detector tolerante a poca luz). Solo si no hay nadie delante **y** está fuera del cargador hace un único barrido de 360° — girar primero solo perdería a quien tiene enfrente. **Se detiene en cuanto encuentra una cara.** En el cargador **solo mueve la cabeza** (sin giros de motor). Si encuentra a alguien **siempre habla** — un cumplido o, en modo desatado, una pulla — nunca silencio; una frase de respaldo cubre incluso errores internos. Si no aparece nadie, **repite el ciclo completo de búsqueda hasta 3 veces**, y una cara debe verse en **dos frames frescos** para contar como encontrada (nada de asumir aciertos de un solo frame). `COZMO_SOCIAL_LLM=1` usa el LLM para más variedad.

  ![Cómo funciona el escaneo social: mira, detecta caras y solo barre 360° si hace falta](docs/images/features/f12-social-scan.png)
- **Memoria facial 🎓** — pulsa 🎓 en la tarjeta de cámara (o di *«aprende mi cara como Alejo»*): Cozmo aprende tu cara en local (OpenCV LBPH, muestras en `data/faces/`, nada sale del PC) y recuerda cómo fue tu última conversación (tono `amigo`/`rival` + último tema en SQLite). La próxima vez que te vea — en el escaneo o en la vista en vivo — te saluda por tu nombre: cumplido + continuación para amigos, pulla tipo *«la última vez perdiste discutiendo con una tostadora»* para rivales. Olvida una cara cuando quieras con 🗑️ (borrar memoria también borra las caras).

  ![Cómo funciona la memoria facial: muestras locales LBPH → nombre + tono + tema](docs/images/features/f13-face-memory.png)
- **Juego con cubos 🧱** — tarjeta dedicada con cinco modos: **Buscar** (barrido visual con la cámara — pycozmo no expone la pose del cubo, así que Cozmo lo localiza por la luz de sus caras), **Acercarse**, **Empujar**, **Levantar** (horquillas abajo → aproximación suave → subir, y avisa si lo lleva) y **¡A jugar!** (buscar → acercarse → empujar/recoger → animación de celebración). Con 🐾 Mascota activado también va a jugar solo cuando vio un cubo hace poco. Velocidades suaves y paradas por borde/levantado en todo momento. El juego con cubos también tiene un **modo sin luces** (botón 🔦 en la tarjeta de cubos, o `COZMO_CUBE_NO_LIGHTS=1`): los cubos se encuentran por sus caras claras apagadas y los colores de sus pips, y se empujan/levantan sin encenderlos nunca — para cubos que no prenden. Rutinas útiles incluidas: **en línea** (empujes verificados), **traer** (lo levanta y lo trae de vuelta) y **apilar** (best-effort, verificado visualmente); Quick Tap necesita luces y lo dice en este modo.

  ![Juego con cubos: buscar, acercarse, empujar, levantar, jugar y Quick Tap](docs/images/features/f14-cube-play.png)
- **Juegos con cubos, diario y webhooks ⚡📖** — **Quick Tap**: el cubo parpadea colores y lo tocas solo cuando *no* está rojo (reacción puntuada). **Diario**: la historia de vida de Cozmo en el panel (conversaciones, eventos, a quién conoció y cómo terminó cada charla). **Webhooks**: pon `COZMO_WEBHOOK_URL` y Cozmo envía eventos de su vida (cara vista, insulto, batería baja, cubo encontrado, puntaje) a tu endpoint de domótica. Al aprender una cara, su nombre se ilumina en su cara OLED.

  ![Cómo funcionan Quick Tap, el diario y los webhooks](docs/images/features/f15-cube-games.png)
- **Comandos de voz offline** — Vosk + push-to-talk desde la web. Parser ES/EN: *"cozmo avanza 2"*, *"baila"*, *"luces rojas"*, *"di hola"*. Lo que no es comando va al LLM.

  ![Comandos de voz y texto offline con sus chips en la tarjeta de conversación](docs/images/features/f16-offline-commands.png)
- **Sistema emocional** — 8 emociones (feliz, triste, curioso, emocionado, cansado, aburrido, asustado, **indignado**) que cambian luces, ojos, animaciones y el prompt del LLM. Se aburre si lo ignoras y despierta cuando interactúas.

  ![Sistema emocional: 8 emociones y barra de aburrimiento](docs/images/features/f17-emotions.png)
- **Modo mascota autónomo 🐾** (distinto del modo de conversación *Libre*) — si está inactivo (>15 s), Cozmo actúa solo cada 18–45 s (`COZMO_PET_MIN_SECS`/`COZMO_PET_MAX_SECS`) según su ánimo: explora, baila, pide atención, descansa. Mientras está activo también **vigila con la cámara**: cuando te ve llegar te saluda (45 % de las veces con un chiste, personalizado si te conoce), y alrededor de 1 de cada 4 acciones es una **sorpresa rompe-rutina** (chiste, fiesta de luces, cumplido o giro completo fuera del cargador). Si vio un cubo hace poco, puede ir a jugar con él. Mientras explora **va narrando lo que ve**: YOLO detecta objetos en la cámara (silla, portátil, taza, perro…) y Cozmo los comenta en voz alta con dirección y comentario gracioso, sin repetirse hasta que cambia la escena; también narra lo que encuentra a mitad de un paseo. **Conversación integrada**: si hay micrófono/Vosk, en modo mascota escucha «Cozmo…» sin pulsar Hablar (opción `pet_voice`). **Búsqueda con objetivo**: «busca una taza», «busca a Alejo», «find a cup» — recorre y narra hasta encontrarlo (`para de buscar` lo cancela); si no está seguro, usa la **memoria de lugares** (recuerda dónde vio cada objeto o persona). **Rutinas**: duerme de noche, juega de día, descansa más en el cargador y vuelve a su base si la batería baja (~22 % / 3,68 V). Todo lo que ve y hace queda en la tarjeta **🐾 Actividad de la mascota** (`/api/pet_activity`). Las opciones se configuran en el paso **Modos del robot** del asistente. Nunca interrumpe a un usuario activo.

  ![Actividad de la mascota autónoma: lo que ve y hace](docs/images/features/f18-pet-mode.png)
- **Gemelo lógico de Cozmo 🧪** — `python run.py --sim` (o `COZMO_SIM=1`) arranca toda la app contra una **copia software del hardware** (`companion/sim_robot.py`) sin robot físico ni WiFi: cinemática diferencial/pose, cargador y acoplamiento, batería, brazo/cabeza, luces, **modelo 3D interactivo de Cozmo** (GLB hecho con Blender + Three.js local, cara OLED en vivo con el mismo dibujo 128×32 que el robot, galería de las 14 expresiones, movimiento real por el escenario con cámara que sigue y las 993 animaciones reales de pycozmo parseadas con cabeza/brazo/ruedas/luces/caras OLED **y sus efectos de sonido originales**) su **casa virtual enorme estilo rudo** que empieza vacía y amueblas con ideas, sus **tres Power Cubes** y su **cuarto adolescente**, y su **alma adolescente** que se sincroniza con el hardware al encenderlo), **voz audible real por los altavoces del PC** (mismo TTS, voz y preset que el robot físico, duración real y cancelación inmediata con «Callar»), micrófono del PC, cámara sintética (o imagen real con `COZMO_SIM_SCENE_IMAGE`), eventos (levantado, borde, caída, caricias), cubo y API idéntica a `Robot`. Incluye página **🧪 Desarrollo** (`/dev`), que **arranca el twin automáticamente al abrirla** y monta una **sesión twin aislada** (copia transaccional de memoria/ajustes en `data/twin/`): puedes moverlo, ver su cámara y hablarle como si existiera; si pulsas **Aceptar simulación**, conversaciones/RAG/ajustes pasan a `data/companion.db` y `data/settings.json` y el robot físico los verá al conectarse (con reacción gruñona incluida); si pulsas **Descartar prueba**, no queda ningún cambio ni influencia en el robot.

  ![Gemelo lógico: 3 pestañas, aviso de mundo Twin aislado, Modo Dios y casa virtual](docs/images/features/f19-logical-twin.png)
- **Memoria persistente + RAG semántico 🧠** — SQLite guarda cada conversación, comando, evento, hecho (`recuerda que ...`) y lugar donde vio objetos/personas en `data/companion.db`. Los hechos repetidos no se duplican (se comparan sin mayúsculas/acentos/signos) y puedes borrar uno concreto diciendo **«olvida que ...»** / «olvida lo de ...» / «forget that ...» (borra el hecho y su entrada RAG). Además de los turnos recientes y el perfil de la persona, **en cada mensaje se recuperan recuerdos relevantes** con búsqueda híbrida: similitud vectorial (RAG semántico) + coincidencia léxica fusionadas por rangos (RRF, 65 % semántico / 35 % léxico) y se inyectan los 6 mejores en el prompt del LLM. Backend de embeddings: si hay un modelo de embeddings en Ollama (`bge-m3`, `nomic-embed-text`, `multilingual-e5-small`…) o defines `COZMO_EMBED_MODEL`, usa embeddings neuronales; si no, cae a un **embedding local offline de 384 dimensiones sin descargas** (conceptos bilingües + palabras + n-gramas de caracteres, que acerca sinónimos ES/EN como perro/dog o taza/cup). Al cambiar de backend/modelo, las memorias RAG existentes se **re-embeben automáticamente en segundo plano** (y si vienes de una base antigua sin RAG, se indexa una vez). La tarjeta **🧠 Memoria RAG de Cozmo** del panel permite inspeccionar todo lo captado (charlas, datos, lugares), filtrar por tipo y buscar semánticamente; contador y botón de borrado en la UI. Endpoint: `GET /api/rag`. Para activar `bge-m3` en este PC: `ollama pull bge-m3` y reiniciar la app (se autodetecta; opcionalmente `COZMO_EMBED_MODEL=bge-m3`).

  ![Memoria RAG híbrida (vector + léxico) con filtros y búsqueda](docs/images/features/f20-rag-memory.png)
- **Modo simple para no expertos 🧩** — activado por defecto: el panel muestra solo lo esencial (cámara, movimiento, conversación, emociones, 🤝 Cozmo y tú, batería, fotos y diario) y oculta tarjetas técnicas (cubos, Actividad de la mascota, Memoria RAG y Log) y chips avanzados, y oculta **Desarrollo**; en su lugar quedan los 4 atajos de **Amigo y noticias** (¿Qué sabes de mí?, Noticias IT, Recuérdame algo, Mis recordatorios). El botón **⚙️ Ver todo** de la barra superior enseña el panel completo (y **✨ Modo simple** vuelve a él); se recuerda en el navegador. El asistente siempre muestra todo durante el tour y al cerrarlo vuelve a tu modo. Añade `?simple=0` o `?simple=1` a la URL para forzarlo.

  ![Modo simple: solo lo esencial, sin Desarrollo ni tarjetas técnicas](docs/images/features/f21-simple-mode.png)
- **Mejor amigo Cozmo 🤝** — tarjeta **🤝 Cozmo y tú** en el panel con los **días juntos**, charlas, cosas que recuerda, lugares, último tema y recordatorios pendientes. Al abrir el panel después de ≥4 h sin hablar, Cozmo te recibe con un saludo proactivo preguntando cómo has estado y por el último tema (comprueba la hora de tu última charla; `friend_checkin` en el WS). El LLM recibe siempre el contexto de amistad (días, mensajes, horas desde la última charla para recibirte con cariño si hace tiempo que no hablabais). **Apoyo emocional:** si dices que estás triste, agobiado, solo, enfermo o que tuviste un mal día, Cozmo deja las burlas (incluso el modo desatado y aunque estuviera enfadado con «dos piedras») y responde como un amigo leal; si Ollama está apagado usa frases curadas de apoyo. **Recordatorios:** «recuérdame llamar a mamá en 10 minutos», «recuérdame que beba agua mañana», «remind me to call mom in 2 hours»; avisa en voz alta/chat cuando toca (aunque estés en otra tarjeta) y «¿qué recordatorios tengo?» lista los pendientes. «¿Qué sabes de mí?» ahora también dice cuántos días lleváis juntos y cuántas veces habéis hablado.

  ![Tarjeta Cozmo y tú: días, charlas, recuerdos, retos y accesos](docs/images/features/f22-best-friend.png)
- **Blackjack 21 con cartas reales 🃏** — mesa modal **Blackjack con Cozmo** (botón en 🤝 Cozmo y tú, chip 🃏 o di «jugar al blackjack»): cartas virtuales con dealer, pedir/plantarse, fichas, récords y **6 retos** persistentes (primera mano, blackjack natural, racha de 3, cartas reales, cerebro de blackjack y mano de dealer). **Cartas reales en el suelo:** pon tus cartas boca arriba cerca de Cozmo y pulsa **📷 Escanear cartas**; Cozmo mira con la cámara, OpenCV detecta los rectángulos de carta y un modelo de visión local de Ollama (`qwen3.5:0.8B` por defecto, `COZMO_VISION_MODEL`) lee el rango de cada carta. La UI enseña la foto anotada y selects para corregir rango/palo, **Añadir carta a mano**, **Usar como mi mano** y **🧠 Que Cozmo elija la mejor** (mira las opciones escaneadas y elige la que más te acerca a 21 sin pasarte, explicándolo y hablando por voz). `COZMO_VISION_TIMEOUT` (40 s). Funciona en twin poniendo `COZMO_SIM_SCENE_IMAGE` a una foto de cartas; fichas y retos se guardan en `game_stats` de SQLite (aislados en la sesión twin). También por voz/chat: «pido carta», «me planto», «escanea las cartas». El progreso de retos y manos jugadas se ve directamente en la tarjeta **🤝 Cozmo y tú** (`🏆 Retos Blackjack: X/6`).

  ![Mesa de Blackjack con cartas reales escaneadas y retos](docs/images/blackjack.png)
- **Estándares de uso y accesibilidad ♿** — enlace **Saltar al contenido**, landmark `main`, diálogos con `role="dialog"`/`aria-modal`, **trampa de foco** en asistente/modo conversación/Blackjack con devolución del foco al cerrar, `:focus-visible` visible, soporte `prefers-reduced-motion` (orbes/ondas/animaciones), regiones `aria-live` para mensajes/retos, `lang` del documento sincronizado, confirmación antes de reiniciar récords y botones/etiquetas semánticas. Auditoría automática: `python tools/a11y_audit.py` (**38/38** comprobaciones OK: estructura, nombres accesibles en árbol AX, contraste WCAG AA renderizado, objetivos táctiles, foco/trampa/Esc, reduced-motion, reflow 320 px). Informe y checklist manual (NVDA, teclado, usuarios) en `docs/ACCESSIBILITY.md`; pendiente la validación manual con lector de pantalla y usuarios no expertos.

  ![Cómo funciona la accesibilidad: teclado, ARIA, foco, contraste y reduced-motion](docs/images/features/f24-accessibility.png)
- **Modo noticias IT 📰** — di *«noticias de tecnología»*, *«léeme las noticias de IT»*, *«modo noticias»* o *«tech news»*: Cozmo descarga en paralelo los titulares más importantes de fuentes RSS/Atom (**Google Noticias Tecnología, Xataka, Hipertextual y El País Tecnología** en español; **Google News Technology, Hacker News, The Verge y Ars Technica** en inglés), los intercala y deduplica, y los lee en voz alta y por chat con su estilo (ácido o tierno). Usa el internet del PC (Cozmo no necesita WiFi propia), cachea 10 min y tiene chip **📰 Noticias IT** en el panel. Configurable con `COZMO_NEWS_FEEDS` (`Nombre|URL,Nombre2|URL2`), `COZMO_NEWS_COUNT` (5) y `COZMO_NEWS_TIMEOUT` (8 s).

  ![Cómo funciona el modo noticias IT: RSS en paralelo → mezcla → voz](docs/images/features/f25-it-news.png)
- **Personalización de voz 🎙️** — elige la voz TTS del PC y un preset de personaje (**Cozmo**, normal, robot, grave, ardilla) con procesado de tono/velocidad. Botón de prueba en la UI.

  ![Personalización de voz: voz TTS, preset y botón de prueba](docs/images/features/f26-voice-customization.png)
- **Expresiones de ojos 👁️** — 14 caras estáticas (normal, feliz, enfadado, triste, sueño, corazón, guiño, mareado, sorprendido, confundido, presumido, asustado, concentrado, emocionado). Persisten al hablar y durante las animaciones.

  ![14 expresiones OLED en la galería del gemelo](docs/images/features/f27-eye-expressions.png)
- **Cuidado de la batería 🔋** — cámara apagada si nadie mira, stream de animaciones apagado en reposo, desconexión automática por inactividad, protección de batería baja, resolución de cámara configurable y porcentaje de batería.

  ![Cómo funciona el cuidado de la batería](docs/images/features/f28-battery-care.png)
- **Panel de batería 📈** — voltaje, porcentaje, estado de carga y un gráfico en vivo de las últimas muestras (una cada 30 s), para ver cuánto cuesta cada actividad.

  ![Panel de batería con voltaje, porcentaje y gráfica](docs/images/features/f29-battery-panel.png)
- **Selector de modelo IA 🧠** — cambia entre los modelos instalados en Ollama (phi3, LFM2-1.2B, qwen…) desde el panel, sin reiniciar el servidor. La elección se recuerda en el navegador.

  ![Selector de modelo de IA en Ajustes](docs/images/features/f30-ai-model-selector.png)
- **Grabación de video ⏺️** — MP4 con OpenCV o GIF animado de respaldo.

  ![Grabación de vídeo desde la tarjeta de cámara](docs/images/features/f31-video-recording.png)
- **Detección de caras 👤** — Haar cascades de OpenCV; Cozmo se emociona, te anuncia y gira para mirarte.

  ![Cómo funciona la detección de caras: frame → Haar → reacción](docs/images/features/f32-face-detection.png)
- **Detección de objetos 🔎** — **YOLOv8 vía OpenCV DNN** (ONNX, sin torch) bajo demanda sobre el último frame de la cámara: el panel recuadra los objetos reconocidos (personas, sillas, botellas…) con nombre y confianza, y Cozmo dice en voz alta lo que ve. Modelo opcional de ~13 MB en `models/yolov8n.onnx` (el instalador puede descargarlo; `--skip-objects` para omitirlo; `COZMO_YOLO_MODEL` cambia la ruta).

  ![Cómo funciona la detección de objetos YOLOv8 sin torch](docs/images/features/f33-object-detection.png)
- **Wake-word 🗣️** — escucha continua offline con Vosk: di **«Cozmo»** seguido de un comando, o solo "Cozmo" para que responda *"¿Sí?"*.

  ![Cómo funciona la wake-word offline con Vosk](docs/images/features/f34-wake-word.png)
- **Fotos** — captura desde la cámara de Cozmo; se guardan en `photos/` y se descargan en el navegador.

  ![Fotos guardadas en la galería de Cozmo](docs/images/features/f35-photos.png)
- **UI bilingüe** — español/inglés con un clic.

  ![UI bilingüe: el mismo panel en español e inglés](docs/images/features/f36-bilingual.png)

## 🏗️ Arquitectura

```
Navegador ←—WebSocket—→ FastAPI (Hub, asyncio)
                              │
                              ├─→ ThreadPoolExecutor(1) → pycozmo → Cozmo (WiFi UDP)
                              ├─→ VoskListener (thread) → micrófono
                              ├─→ OllamaClient → localhost:11434
                              └─→ TTS (SAPI/espeak/say/pyttsx3) → WAV → altavoz de Cozmo
```

| Módulo | Responsabilidad |
|---|---|
| `companion/robot.py` | Wrapper thread-safe de pycozmo: acciones serializadas, posiciones reales de cabeza/brazo, luces, telemetría (incl. pose en vivo), puente de eventos, ahorro de batería y navegación `go_to_pose` |
| `companion/server.py` | FastAPI + WebSocket hub; loops de cámara (5 fps) y estado (2 s); reacciones a eventos físicos; narración |
| `companion/emotions.py` | Estado emocional con callback `on_change`; modificadores de prompt ES/EN |
| `companion/llm.py` | Cliente Ollama `/api/chat` con historial real + personalidades |
| `companion/memory.py` | SQLite: interacciones, personas, hechos, lugares, actividad y memoria RAG vectorial + búsqueda híbrida RRF |
| `companion/embeddings.py` | Embeddings locales para el RAG semántico: Ollama (bge-m3/nomic-embed-text) o embedding offline 384d (conceptos bilingües + n-gramas) |
| `companion/sim_robot.py` | Gemelo lógico del hardware de Cozmo (`--sim`): cinemática, pose, cargador, batería, cámara sintética, eventos, cubo y API Robot |
| `companion/sim_animations.py` | Parser bajo demanda de los clips reales de pycozmo para el twin: cabeza, brazo, cuerpo, luces y frames OLED |
| `companion/sim_audio.py` | Resuelve eventos de audio de `Cozmo.bnk` (contenedores/SFX), extrae WEM embebidos o externos y los convierte a WAV con vgmstream |
| `companion/house.py` | La casa virtual de Cozmo: etapas de construcción con orden y aspecto según la personalidad forjada y la etapa del alma, ideas/consejos, detección de tema en ES/EN, interacciones y contexto para el LLM |
| `companion/soul.py` | Alma adolescente de Cozmo: XP/etapas/rasgos, cosas conseguidas, prompt de personalidad y sincronización twin → hardware (`data/twin_soul.json`) |
| `companion/user_profile.py` | Personalidad del usuario: cuestionario del setup, análisis offline de las charlas (intereses, pullas, cariño, humor), perfil canónico exportable/importable (`data/user_personality.json`, `/api/profile`) y prompt `CÓMO ES EL USUARIO Y CÓMO DEBES COMPORTARTE` |
| `tools/bin/vgmstream/` | Decodificador vgmstream-cli r2168 + DLLs (Wwise Vorbis/ADPCM → PCM WAV), licencia ISC incluida en `COPYING` |
| `companion/pet_mode.py` | Hilo de comportamiento autónomo guiado por el ánimo |
| `companion/perception.py` | Detección de caras con Haar cascades + ángulo para centrarse; detección de objetos YOLOv8 bajo demanda (`cv2.dnn`, ONNX) |
| `companion/faces.py` | Registro facial local LBPH: aprender/reconocer/olvidar personas (`data/faces/`) |
| `companion/recorder.py` | Grabación: MP4 con OpenCV, GIF animado con Pillow |
| `companion/stt.py` | Hilo Vosk: push-to-talk y modo continuo para wake-word |
| `companion/tts.py` | TTS offline a WAV, selección de voz y presets de personaje |
| `companion/face.py` | Expresiones de ojos 1-bit para el OLED de Cozmo |
| `companion/commands.py` | Parser bilingüe con números escritos (uno..diez / one..ten) y colores |
| `companion/config.py` | Dataclass + variables `COZMO_*` + descubrimiento del modelo Vosk |
| `companion/settings.py` | Setup persistente del robot (`data/settings.json`): modos, idioma, voz y IA |
| `companion/static/` | UI vanilla JS/CSS/HTML - sin build, sin frameworks |
| `companion/static/twin3d.js` | Visor 3D interactivo del gemelo (Three.js): carga el GLB, órbita/zoom, cara OLED viva y animación por telemetría |
| `companion/static/assets/cozmo_twin.glb` | Modelo 3D de Cozmo + cubo + cargador generado con Blender |
| `companion/static/vendor/` | Three.js r160 + addons (`GLTFLoader`, `OrbitControls`, `RoundedBoxGeometry`), licencia MIT, offline |
| `tools/build_cozmo_glb.py` | Script Blender headless que construye y exporta `cozmo_twin.glb` |
| `scripts/install_autostart.ps1` | Registra la tarea programada `CozmoCompanion-Startup` al iniciar sesión (o acceso directo en Inicio) y arranca el servicio |
| `scripts/start_all.ps1` / `stop_all.ps1` | Arranque/parada manual en segundo plano; `scripts/run_service.ps1` es el supervisor con auto-reinicio |
| `tools/create_acid_model.py` | Fase 0: crea un modelo Ollama `qwen-acido` independiente con el prompt de **Cozmo Hijo de Puta** (desatado) |

## 📋 Requisitos

1. **Python 3.10+** (pycozmo funciona en Python moderno, a diferencia del SDK oficial).
2. **Npcap no es necesario.** pycozmo habla UDP directo con `172.31.1.1:5551`; Npcap solo hace falta para las herramientas opcionales de captura (`pycozmo_dump.py`) y depuración pcap.
3. **Opcional — IA:** [Ollama](https://ollama.com) + `ollama pull phi3`.
4. **Opcional — voz de entrada:** micrófono + modelo Vosk (ver abajo).
5. **Opcional — visión:** `opencv-contrib-python-headless<5` (ya en requirements) para detección Haar, caras con nombre LBPH (`cv2.face`) y video MP4. **No** instales además `opencv-python` 5.x: ambos traen `cv2` y la build 5.x sombrea a la 4.x, eliminando en silencio Haar + LBPH.
6. **Animaciones:** ejecuta `pycozmo_resources.py download` una vez (993 clips, varios cientos de MB, extraídos en `~/pycozmo/assets`).
7. **Voz de Cozmo (TTS):** funciona sin dependencias en Windows (SAPI), Linux (espeak) y macOS (`say`). `pip install pyttsx3` añade un motor portátil de respaldo. Volumen con `COZMO_VOLUME` (0–65535).

## 🚀 Instalación y ejecución

```bash
git clone https://github.com/vicorio27/cozmo-companion.git
cd cozmo-companion
pip install -r requirements.txt
pycozmo_resources.py download   # animaciones (recomendado)
python run.py
```

> **🌐 URL del panel web: [`http://127.0.0.1:8000/`](http://127.0.0.1:8000/)**
> `run.py` la abre automáticamente en el navegador (omítelo con `--no-browser`). Cámbiala con `--port 9000` → `http://127.0.0.1:9000/`, o con `--host 0.0.0.0` para abrirla desde el móvil/otro equipo en `http://<IP-de-este-PC>:8000/`. Las variables `COZMO_HOST` / `COZMO_PORT` hacen lo mismo. Si la página no carga, revisa que nadie más use el puerto 8000 (`netstat -ano | findstr :8000` en Windows). Si el 8000 está ocupado (lo habitual es Docker/WSL escuchando en IPv6 `::1`), `run.py` ahora avisa y arranca automáticamente en el siguiente puerto libre, imprimiendo la URL real.

### 🖱️ Lo más fácil: instalador de un clic

Sin conocimientos de terminal. Descarga el ZIP del proyecto desde GitHub (**Code → Download ZIP**), descomprímelo y haz doble clic en:

- **Windows (recomendado):** descomprime el proyecto y luego clic derecho en **`install-windows.ps1` → Ejecutar con PowerShell** (texto plano: solo localiza Python 3.10+ — lo instala con winget si falta — y ejecuta `install.py`). Si Windows lo bloquea (*«la ejecución de scripts está deshabilitada»*), ejecuta una vez: `powershell -ExecutionPolicy Bypass -File .\install-windows.ps1`. El script debe estar en la carpeta descomprimida junto a `install.py`. El `install-windows.bat` en texto plano hace lo mismo.
  - ⚠️ **Alternativa: `CozmoCompanionSetup.exe`** — **sin firma confiable** (autofirmado solo para integridad; la solicitud a SignPath Foundation fue rechazada, así que por ahora no hay editor confiable). Esperá esto, en orden:
    1. **Ventana azul de SmartScreen** — *«Windows protegió tu PC»* (editor desconocido). Pulsá **Más información → Ejecutar de todas formas**. Hacelo solo si lo descargaste de las releases de este proyecto en GitHub; su código es auditable en `installer/CozmoSetup.cs`.
    2. **Debe estar junto a `install.py`** en la carpeta descomprimida — si hacés doble clic al EXE solo en Descargas, falla con un diálogo de error avisando que no encontró `install.py`.
    3. **Nuestro diálogo de confirmación** con lo que se va a instalar (.venv + dependencias, animaciones, modelo de voz Vosk, Ollama + phi3 — varios GB, necesita internet y unos minutos).
    4. Puede aparecer un **aviso de permisos de Windows (UAC)** mientras se instala Python/Ollama — aceptalo solo si lanzaste vos el instalador.
    5. Una ventana de consola ejecuta toda la instalación y después abre el panel.
  - ⬇️ **Descarga directa:** [CozmoCompanionSetup.exe](https://github.com/vicorio27/cozmo-companion/releases/latest/download/CozmoCompanionSetup.exe) · [install-windows.ps1](https://github.com/vicorio27/cozmo-companion/releases/latest/download/install-windows.ps1) · [install-windows.bat](https://github.com/vicorio27/cozmo-companion/releases/latest/download/install-windows.bat) · [install-macos.sh](https://github.com/vicorio27/cozmo-companion/releases/latest/download/install-macos.sh) · [install-linux.sh](https://github.com/vicorio27/cozmo-companion/releases/latest/download/install-linux.sh) · [Todas las releases](https://github.com/vicorio27/cozmo-companion/releases)
  - 🔏 **Política de firma de código:** [docs/CODE_SIGNING.md](docs/CODE_SIGNING.md) — el EXE actualmente **no tiene firma confiable** (autofirmado solo para integridad; la solicitud a SignPath Foundation fue rechazada), por eso en Windows se recomienda la ruta PowerShell de arriba.
- **macOS:** `install-macos.sh` (la primera vez: clic derecho → *Abrir*)
- **Linux:** `./install-linux.sh`

Crea un `.venv`, instala `requirements.txt`, descarga las animaciones y el modelo de voz Vosk, instala **Ollama + el modelo de IA `phi3`** (el instalador puede pedir permisos de administrador), crea un lanzador `start-cozmo` y abre el panel. Necesita internet y unos GB de descargas; volver a ejecutarlo repara/actualiza todo. Opciones: `python install.py --help` (`--skip-ai`, `--skip-animations`, `--skip-voice`, `--skip-objects`, `--lang en`, `--port`). Los pasos manuales de abajo quedan para control y diagnóstico.

## 🧑‍🏫 Manual para principiantes: primera instalación paso a paso

> ¿Nunca abriste una terminal ni instalaste nada? Empieza aquí y sigue los pasos **en orden**. Después de cada comando, verifica la línea «Deberías ver…» antes de continuar. Tiempo total: unos 10–20 minutos, casi todo en descargas. El bloque rápido de [Instalación y ejecución](#-instalación-y-ejecución) de arriba es lo mismo en forma breve.

### Antes de empezar — lista de chequeo

- 🤖 Un robot Cozmo, enchufado a su cargador para empezar (más sus cubos luminosos si quieres jugar con ellos).
- 💻 Un PC con Windows, macOS o Linux e internet (solo hace falta para las descargas de los pasos 1–6).
- 🎤 Un micrófono (opcional, para hablarle a Cozmo) y altavoces (oíras su voz).
- 🧹 Una mesa despejada con Cozmo **lejos de los bordes** para la primera prueba de movimiento.
- 🆘 Ten localizado el botón rojo **■ Parar** del panel: detiene las ruedas al instante.

### Paso 1 — Instala Python

1. Descarga Python **3.10 o superior** desde [python.org](https://www.python.org/downloads/) e instálalo.
2. **Windows:** durante la instalación marca **«Add python.exe to PATH»** antes de pulsar *Install*.
3. Abre una terminal (PowerShell en Windows: menú Inicio → escribe `PowerShell`; Terminal en macOS/Linux) y verifica:

   ```bash
   python --version
   pip --version
   ```

   **Deberías ver** algo como `Python 3.12.x`. Si dice «no se reconoce», reinstala Python marcando la casilla de PATH.

### Paso 2 — Descarga este proyecto

Opción A — con Git (si ya lo tienes):

```bash
git clone https://github.com/vicorio27/cozmo-companion.git
cd cozmo-companion
```

Opción B — ZIP manual (sin Git):

1. En GitHub pulsa el botón verde **Code** → **Download ZIP**.
2. Descomprímelo donde quieras (p. ej. el Escritorio) y abre una terminal **dentro de esa carpeta**.
   - En Windows Explorer: escribe `powershell` en la barra de direcciones de la carpeta y pulsa Enter.
   - En macOS Finder: clic derecho en la carpeta → *Abrir en Terminal* (Servicios) o abre Terminal y entra con `cd`.

**Verificación:** en la terminal, `dir` (Windows) o `ls` (macOS/Linux) debería listar `run.py` y `requirements.txt`.

### Paso 3 — Instala las dependencias de Python

En esa misma carpeta de la terminal:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Tómate un café ☕ — descarga pycozmo (el controlador de Cozmo), el servidor web, OpenCV, Vosk/PyAudio y más. **Deberías ver** una línea final `Successfully installed ...`. Si algo falla, copia las *últimas* líneas de error y mira [Troubleshooting](#-troubleshooting) (lo más común: Python menor que 3.10 o la casilla PATH sin marcar en el paso 1).

### Paso 4 — (Recomendado) Descarga las 993 animaciones

```bash
pycozmo_resources.py download
```

Instala los clips de animación de Cozmo (varios cientos de MB, una sola vez). La app funciona sin ellos —las animaciones simplemente se omiten—, así que puedes saltar este paso si tu conexión es lenta.

### Paso 5 — (Opcional) Respuestas de IA con Ollama

El paso 3 **no** instala ningún modelo de IA. Para que Cozmo converse:

1. Instala [Ollama](https://ollama.com) para tu sistema.
2. En una terminal, descarga un modelo y verifícalo:

   ```bash
   ollama pull phi3
   ollama list
   ```

   **Deberías ver** `phi3` en la lista (≈2.2 GB, necesita internet). La alternativa rápida LFM2-1.2B (≈700 MB, respuestas de 4–5 s) está en [⚡ Modelo local más rápido](#-modelo-local-más-rápido-recomendado).

> Haz todas las descargas **antes** de conectar el PC a la WiFi de Cozmo (paso 9): la red de Cozmo no tiene internet.

### Paso 6 — (Opcional) Modelo de voz a texto (Vosk)

Solo hace falta si quieres *hablarle* a Cozmo con el micrófono del PC/teléfono. La app autodetecta una carpeta de modelo dentro de `models/` en el proyecto:

1. Descarga el modelo pequeño en español desde la [página oficial de modelos Vosk](https://alphacephei.com/vosk/models/) (`vosk-model-small-es-0.42.zip`), o el de inglés para configuración en inglés.
2. Pon el ZIP (o su carpeta extraída) dentro de `models/`. Atajo en Windows desde la carpeta del proyecto:

   ```powershell
   New-Item -ItemType Directory -Force models | Out-Null
   Invoke-WebRequest https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip -OutFile models\vosk-model-small-es-0.42.zip
   Expand-Archive models\vosk-model-small-es-0.42.zip -DestinationPath models -Force
   ```

3. **Deberías ver** después `models\vosk-model-small-es-0.42\am\...`. El banner de arranque del paso 7 muestra la ruta detectada (o «no encontrado», que está bien si no usarás voz).

### Paso 7 — Arranca el panel web

```bash
python run.py
```

**Deberías ver** un banner con la URL del panel, y tu navegador la abre automáticamente:

- URL por defecto: **http://127.0.0.1:8000/**
- **Deja esta terminal abierta** mientras usas a Cozmo; pulsa `Ctrl+C` ahí para detener el servidor.
- Si la página no carga o el puerto 8000 está ocupado (común con Docker en esta máquina), arranca en otro puerto libre y abre esa URL, p. ej. `python run.py --port 8011` → http://127.0.0.1:8011/.
- La primera vez, Windows puede pedir permitir a Python a través del firewall: permite **redes privadas**.

### Paso 8 — Completa el asistente 🧙

La primera visita abre un asistente paso a paso (idioma, voz y personalidad, modelo IA, primera conexión, prueba del robot, modos del robot —conversación, wake, mascota, búsqueda, juego/cubos—, prueba de cubos, **🤝 Cozmo quiere conocerte** (3 preguntas sobre tu personalidad + campo libre para contarle algo de ti) y un tour guiado por cada botón). Los modos se guardan en `data/settings.json` y se restauran al arrancar. Puedes saltarlo cuando quieras y repetirlo después desde ⚙️ Ajustes o añadiendo `?setup=1` a la URL. Detalle: [Tour del panel web](#-tour-del-panel-web).

> ✋ **Antes de conectar: qué hay que tocar (y qué no)**
> - **Despertarlo (solo si está dormido, pantalla apagada):** ponlo en su cargador y/o **sube/baja su brazo** hasta que se ilumine la pantalla. Quitarlo del cargador también lo despierta. Si el panel queda rojo con *«Sin latido»*, casi siempre es esto: repetí este paso.
> - **Acariciar el lomo** (la mochila táctil detrás de la cabeza): **opcional — no hace falta para que funcione ni para conectar.** En hardware v1.5+ una caricia le saca luces rosas, un meneo y una frase feliz (y en modo Mascota despierta su cámara al instante). Si no responde, tu unidad puede ser anterior a v1.5 o tocar `COZMO_TOUCH_THRESHOLD` (ver troubleshooting).
> - **Levantarlo con la mano:** tampoco es obligatorio para nada; reacciona (se marea y protesta) y en Mascota también despierta la cámara, pero todo el control se hace desde el panel.

### Paso 9 — Conecta el PC a la WiFi de Cozmo

1. Despierta a Cozmo: ponlo en su cargador y/o sube/baja su brazo hasta que se ilumine su pantalla.
2. En el PC, únete a la red WiFi llamada `Cozmo_XXXXXX` (cada robot tiene su sufijo). Puede estar **oculta**:
   - Windows: *Configuración → Red e Internet → Wi-Fi → Administrar redes conocidas → Agregar una red*, escribe el nombre exacto, seguridad **WPA2-Personal** e introduce la contraseña.
   - macOS: menú Wi-Fi → *Otras redes…*, escribe el nombre y la contraseña.
3. La contraseña (PSK) la muestra **el propio robot**: observa los movimientos del brazo y decodifica el patrón de puntos.
4. Comprobación opcional en una terminal: `ping 172.31.1.1` debería responder. (Tu PC dirá «sin internet» ahora — es normal; el panel no necesita recargar.)

### Paso 10 — Conecta en el panel y verifica el latido

1. En el panel web (arriba a la derecha), pulsa **Conectar**.
2. **Deberías ver:** la píldora se pone **verde («Robot conectado»)**, la franja bajo la cámara se pone verde con el porcentaje de batería, aparece el voltaje y las etiquetas de telemetría (cabeza/brazo/cargando) se actualizan.
3. Si queda en rojo con *«Sin latido hace Ns»*, el enlace WiFi está realmente caído — mira [Estados de error](#-estados-de-error-con-foto) (robot dormido, SSID/contraseña incorrectos, distancia o problemas de puerto).

### Paso 11 — Primera prueba segura de 2 minutos

Con Cozmo en la mesa, lejos del borde, prueba en orden:

1. **Muévete un poco:** mantén **▲** en la tarjeta de Movimiento (o pulsa `W`) ~1 segundo, luego **■**.
2. **Cámara:** pulsa **Activar** y luego 📸 — la foto aparece en **Fotos de Cozmo** abajo (clic en una miniatura para ampliarla).
3. **Chat escrito:** envía `Hola` — con Ollama en marcha (paso 5) Cozmo responde en voz alta por su altavoz.
4. **Voz (si hiciste el paso 6):** pulsa 🎤 **Hablar**, espera la campanita y di: *«Cozmo, baila»* — debería bailar. En un teléfono, el mismo botón usa su micrófono (nota 📱 en [Características](#-características)).
5. **Cubos (opcional):** pon un cubo encendido frente a él (30–80 cm) y pulsa **Buscar cubo** y luego **¡A jugar!** en la tarjeta de Cubos.
6. **Algo divertido:** hazlo reír (*«ja ja ja»* justo después de que hable) — se reirá contigo y bailará.

### Paso 12 — Rutina diaria (desde el segundo día)

1. Enchufa/despierta a Cozmo. 2. `python run.py` (terminal abierta). 3. Une el PC a `Cozmo_XXXXXX`. 4. Abre la URL que imprimió la terminal y pulsa **Conectar** (verde). 5. ¡A jugar! Al terminar: **Desconectar**, `Ctrl+C` en la terminal y vuelve a conectar el PC a tu WiFi/internet normal.

### Si te atascas — primeras comprobaciones

| Síntoma | Primera solución |
|---|---|
| `python` no se reconoce | Reinstala Python marcando «Add to PATH» (paso 1); reabre la terminal |
| `:8000` muestra 404 / otra app | Puerto ocupado (suele ser Docker): `python run.py --port 8011` y abre esa URL ([detalle](#-estados-de-error-con-foto)) |
| «sin animaciones» en el selector | Ejecuta `pycozmo_resources.py download` una vez (paso 4) |
| Sin respuestas de Cozmo / «Ollama no responde» en el LOG | Arranca Ollama y `ollama pull phi3` (paso 5) |
| El botón Hablar no escucha nada | Revisa la carpeta del modelo Vosk + el banner (paso 6), el dispositivo de micrófono correcto y HTTPS para el micrófono del teléfono ([Características](#-características)) |
| Rojo «Sin latido» | Robot dormido/descargado, WiFi/contraseña incorrectos, demasiado lejos — repite los pasos 9–10 ([detalle](#-estados-de-error-con-foto)) |

Más síntomas y soluciones: [Troubleshooting](#-troubleshooting).

## 🖥️ Tour del panel web

![Panel web de Cozmo Companion: cabecera limpia con ayuda (?) y engranaje de Ajustes, modos plegados y 3 pestañas: 💬 Cozmo · 🎮 Jugar · 🏠 Casa](docs/images/panel.png)

![Panel en modo simple (por defecto para nuevos usuarios), pestaña 💬 Cozmo](docs/images/panel-simple.png)

### 🗂️ Panel en 3 pestañas + engranaje (sin engorro)

La cabecera (conexión, batería, **🧪 Desarrollo** en modo avanzado, ayuda `?`, engranaje ⚙️ e idioma) queda siempre visible. La barra de **Modos** es ahora una línea compacta plegable y debajo una **barra fija con 3 pestañas**:

| Pestaña | Qué agrupa |
|---|---|
| 💬 **Cozmo** | Conversación (voz, chat y órdenes), Emociones, Cozmo y tú (amistad, retos, noticias/recordatorios) y Batería. Es la vista diaria y por defecto. |
| 🎮 **Jugar** | Cámara, Movimiento (D-pad, sliders, animaciones, mascota), Gemelo lógico 3D y Power Cubes. |
| 🏠 **Casa** | Mundo Twin · Modo Dios (en gemelo), Casa virtual 3D de Cozmo, Alma adolescente (perfil forjado y galería) y **🧠 Recuerdos** plegado: actividad de la mascota, memoria RAG, fotos y diario. |

- **Siempre abre en 💬 Cozmo**: sin saltos raros de pestaña; si estás en mundo twin, un aviso discreto (**Mundo Twin aislado · Nivel · cambios sin aplicar**) ofrece **Modo Dios**, **Aplicar a Cozmo** y **Descartar** sin tener que cambiar de pestaña. Si ya elegiste pestaña se recuerda en `localStorage` (`cozmo_workspace_tab`) y en la URL (`#cozmo`, `#jugar`, `#casa`; los enlaces antiguos `#memoria` y `#ajustes` siguen funcionando y abren Recuerdos o Ajustes).
- **⚙️ Ajustes fuera de las pestañas**: el engranaje de la cabecera abre un diálogo con voz del PC, modelo de IA, personalidad de Cozmo, repetir asistente y Log (en modo simple el Log y Desarrollo quedan ocultos). Se cierra con `Esc`, clic fuera o **✕ Cerrar**, atrapa el foco y lo devuelve al engranaje.
- **🧠 Recuerdos plegado** en Casa: un desplegable con fotos, diario, memoria RAG y actividad de la mascota; se refresca al abrirlo (en modo simple solo se ven fotos y diario).
- **Ayuda sin ruido**: los botones `help` ya no aparecen junto a cada control; pulsa el **`?`** de la cabecera y aparecerán en los controles visibles; vuelve a pulsarlo (o `Esc`) para ocultarlos. Al pulsar un `help`, una tarjeta explica solo ese control.
- **Insignia de cambios twin**: en **🏠 Casa** aparece un contador naranja con las categorías cambiadas del mundo twin aún sin aplicar (casa, alma, perfil, memoria, ajustes…).
- **Teclado y accesibilidad**: `role="tablist"`/`role="tab"`/`role="tabpanel"`, flechas ←/→, `Home`/`Fin`, foco visible y paneles con `hidden`. El tour del asistente abre la pestaña o el desplegable 🧠 Recuerdos de la tarjeta resaltada (la última parada resalta el engranaje ⚙️) y al cerrar restaura tu pestaña y vuelve a plegar Recuerdos.

![Modo conversación inmersivo con ondas de sonido](docs/images/voice-mode.png)

![Mesa de Blackjack con cartas reales escaneadas y retos](docs/images/blackjack.png)

![Asistente de configuración](docs/images/wizard.png)

![Paso «Cozmo quiere conocerte»: preguntas del setup para forjar la personalidad con el usuario](docs/images/wizard-quiz.png)

**La primera visita abre un asistente de configuración** 🧙 (como la app de un banco): eliges el **idioma de la interfaz** (🇪🇸/🇬🇧 — se guarda en el servidor y también se aplica a Cozmo), **voz, personalidad y narración**, eliges el modelo de IA (ojo: `pip install -r requirements.txt` **no** descarga modelos LLM — Ollama va aparte), haces tu **primera conexión**, pruebas a Cozmo, configuras todos los **modos del robot** (conversación por botón / libre / por palabra clave, wake word «Cozmo», modo mascota con narración / chistes / cubos, modo búsqueda y modo juego/cubos), pruebas los cubos, respondes a **🤝 Cozmo quiere conocerte** (cómo te gusta que te hable, qué te mola más, cómo llevar las vaciladas y un campo libre opcional: se guarda como `user_personality` y adapta su tono desde el minuto uno) y terminas con un **tour resaltado** de cada tarjeta/botón. El asistente tiene 9 pasos de configuración antes del tour. En el paso **🎙️ Voz y personalidad** se muestra **el mismo chiste («Cuéntame un chiste») respondido por cada personalidad** en tarjetas comparables: toca la que más te encaje y cambia al instante (la misma comparación está también en el engranaje ⚙️ → 🎭 Personalidad de Cozmo). Los modos y defaults se guardan en el PC (`data/settings.json`) y Cozmo arranca con ellos en cada inicio; el navegador solo recuerda idioma/modelo/pausa como respaldo (`localStorage`). El asistente recorre todos los módulos uno a uno (incluida la prueba de cámara/caras/YOLO y el tour por todas las tarjetas, también Actividad de la mascota, Memoria RAG, Diario y Log; el tour abre la pestaña o el desplegable 🧠 Recuerdos de cada tarjeta resaltada y al cerrar vuelve a tu pestaña) y, si pulsas «Omitir y usar perfil recomendado», aplica de golpe un perfil completo (personalidad ácida, modo mascota con todas sus opciones, búsqueda/juego activos y el mejor modelo local instalado, `qwen-acido` / `qwen3.5:0.8B` si está). Puedes repetirlo desde el engranaje ⚙️ → **🧙 Repetir asistente de configuración** (o añade `?setup=1` a la URL).

![Mismo chiste respondido por cada personalidad en el asistente](docs/images/personalities.png)

Paso a paso:

1. **Conectar** — une el PC a la WiFi de Cozmo y pulsa **Conectar** (arriba a la derecha). La píldora se pone verde y la de batería muestra voltaje/porcentaje. La franja bajo la cámara refleja el **latido del robot**: verde solo mientras lleguen paquetes frescos; si se pone roja con *«Sin latido hace Ns»*, el enlace WiFi está realmente muerto aunque el socket parezca abierto — acerca a Cozmo, cárgalo y pulsa Conectar otra vez.
2. **Cámara** (pestaña 🎮 **Jugar**) — activa la vista en vivo, 📸 foto (oirás un click de cámara), ⏺️ grabar, 👤 detección de caras en vivo. 🎓 aprende tu cara; el desplegable de al lado lista las caras conocidas y 🗑️ olvida la seleccionada.
3. **Movimiento** (pestaña 🎮 **Jugar**) — D-pad o WASD/flechas, sliders reales de brazo/cabeza, selector de animaciones (993 clips), expresiones de ojos, luces traseras, bailar/explorar, 🐾 **Mascota** (autónoma: Cozmo actúa solo cuando estás inactivo; no confundir con el modo de conversación *Libre*) y el interruptor Narrar.
4. **Conversación** (pestaña 💬 **Cozmo**) — bloques separados, uno por tarea: en **🎤 Hablar (voz)**, el selector visible *¿Cómo te escucha?* elige *Por botón* (pulsas 🎤 en cada turno; campanita = «habla ahora»), *Libre* (manos libres: no tocas nada y Cozmo escucha solo tras su pausa ⏱ 0.5–5 s) o *Por palabra clave* (cierras cada turno con «cambio»); arriba la línea plegable **🎛️ Modos** resume conversación, wake, mascota, búsqueda y juego. En **✍️ Escribirle**, el chat escrito (➤ o Enter) con memoria; pregunta «¿qué sabes de mí?» o di «recuerda que ...»; en **⌨️ Órdenes**, los comandos directos con sus chips (modos, búsqueda con objetivo `busca una taza`, `para de buscar`, etc.). Voz del PC, modelo IA, personalidad y repetir asistente viven en el engranaje ⚙️ de la cabecera. Pulsa el **`?`** de la cabecera para mostrar los botones **ayuda** junto a los controles; al pulsar uno, una tarjeta explica qué hace exactamente.
5. **Emociones y Batería** (pestaña 💬 **Cozmo**) — estado de ánimo actual con botones rápidos, y la tarjeta de batería con gráfico de voltaje en vivo (una muestra cada 30 s).
6. **Mientras Cozmo habla, el micrófono se ignora** — excepto la risa: nunca interrumpe, y justo al terminar se ríe contigo y baila. Una sonrisa detectada en la habitación también merece un baile feliz.
7. **Galería de fotos** (🏠 **Casa** → 🧠 **Recuerdos**) — cada imagen que captura Cozmo (fotos 📸, escaneos sociales) aparece abajo en **Fotos de Cozmo**; haz clic en cualquier miniatura para abrirla en grande, ⟳ recarga la galería.
8. **🧠 Memoria RAG de Cozmo y 🐾 Actividad de la mascota** (🏠 **Casa** → 🧠 **Recuerdos**) — inspecciona en el panel qué información ha captado el RAG (charlas, datos con `recuerda que ...`, lugares), filtra por tipo y busca semánticamente; el backend muestra si usa `bge-m3`/Ollama o el embedding local offline. La tarjeta de actividad muestra lo que la mascota vio e hizo. El **📖 Diario** guarda la vida de Cozmo y **Borrar memoria** limpia todo (incluidos los vectores RAG).
9. **🏠 Casa** — la casa virtual 3D de Cozmo (empieza vacía y crece por etapas según su personalidad y alma), el alma adolescente, las ideas para construir, el perfil forjado y la galería de lo que ya tiene; en gemelo incluye **Mundo Twin · Modo Dios** con el aviso rápido de arriba para aplicar/descartar el mundo antes de despertar al Cozmo físico, y al fondo el desplegable **🧠 Recuerdos** (fotos, diario, RAG y mascota). En hardware la tarjeta de la casa está disponible igualmente y sus interacciones reaccionan en el robot real.

![🏠 Casa → 🧠 Recuerdos: actividad de la mascota, memoria RAG, fotos de Cozmo y diario](docs/images/gallery.png)

**Para conectar con el robot:**
1. Despierta a Cozmo (ponlo en el cargador o sube/baja su brazo hasta que se ilumine la pantalla).
2. Conecta el PC a la WiFi de Cozmo (ej. `Cozmo_XXXXXX`). El SSID puede estar **oculto**; el robot muestra la contraseña con movimientos del brazo.
3. Pulsa **«Conectar»** en el panel web.

## 🧪 Gemelo lógico (twin) y página de Desarrollo — prueba antes de tocar el hardware

El **gemelo lógico** es una copia software del hardware de Cozmo que expone exactamente la misma interfaz que usa el servidor (`Robot`): mismos métodos de movimiento, cámara, luces, cara OLED, voz, batería, cargador, cubo y eventos físicos. Sirve para **probar toda la app sin robot físico ni WiFi**: desarrollo, demos, pruebas automáticas, Blackjack con cartas escaneadas, modos nuevos… y solo cuando te convence pasas al Cozmo de verdad.

![Demo animada del gemelo lógico: página Desarrollo, panel, Blackjack con cartas reales y modo conversación](docs/images/twin-demo.gif)

*Demo real grabada con `python run.py --sim`: 1) `/dev` arranca el twin; 2) panel; 3) escaneo de cartas en el suelo; 4) Cozmo elige la mejor carta para 21; 5) aceptar/descartar la sesión; 6) modo conversación con ondas; 7) retos en el panel. El GIF no lleva sonido: en la app la voz del twin suena por los altavoces del PC con el mismo TTS que el robot.*

![Gemelo lógico 3D: modelo de Cozmo girando, expresiones OLED, cubo, conducción y animaciones reales con audio](docs/images/twin-3d.gif)

*Gemelo 3D en movimiento (grabado del visor real): Cozmo en su casa virtual enorme y ruda, forjada con personalidad gaming y alma legendaria (paredes grises, tejado granate con corona y molduras doradas, puerta blindada, ventana con tormenta, estantería de hierro, cactus blindado, neón rojo y póster de calavera, cubos reales, cuarto adolescente, letrero «PLAY» de personalidad, cartel «LEGEND» y altavoces/grafiti «RIOT»), órbita con el ratón, expresiones OLED en vivo (amor, enfado, sorpresa, feliz), cubo junto al cargador, salida del cargador, conducción por la rejilla con cámara que sigue y reproducción de animaciones reales de pycozmo (`anim_pounce_success_01`, `anim_reacttoblock_frustrated_01`) con sus efectos de sonido originales. El GIF no lleva sonido; en la app el audio de las animaciones y la voz TTS suenan por los altavoces del PC.*

### 🚀 Cómo arrancarlo

Dos formas, ambas con el mismo resultado:

```powershell
python run.py --sim                 # arranca directo en el gemelo (equivale a COZMO_SIM=1)
python run.py                       # arranca en hardware; pulsa 🧪 Desarrollo (/dev) y el twin arranca solo
```

- **`--sim`**: el panel se abre con la insignia **🧪 TWIN**, el robot virtual arranca **conectado y en su cargador** (pon `COZMO_SIM_AUTOCONNECT=0` si quieres probar el flujo de Conectar), y en la cabecera aparece la tarjeta **🧪 Gemelo lógico** con sus controles. Si el puerto 8000 está ocupado (Docker/WSL), `run.py` elige el siguiente libre y muestra la URL.
- **Voz real del twin**: cuando Cozmo responde en el gemelo, sintetiza el **mismo WAV TTS** que enviaría al altavoz del robot (misma voz, idioma y preset configurados en el panel) y lo reproduce en los **altavoces del PC** con su duración real, cambiando la cara OLED entre frases y respetando el guard de eco y **⏹ Callar a Cozmo** (corta el audio al instante). La tarjeta **🧪 Gemelo lógico** muestra `🔊 voz audible por los altavoces del PC` (o `🔇 voz en modo silencioso` con `COZMO_SIM_AUDIO=0`). El micrófono sigue siendo el del PC, así que puedes mantener una conversación por voz completa sin robot físico.
- **Desde el panel normal**: pulsa **🧪 Desarrollo** en la cabecera (o abre `http://127.0.0.1:8000/dev`). Al abrir la página se **arranca el gemelo automáticamente** en una **sesión twin aislada**. Ahí tienes el banco de pruebas completo: cambiar entre **🧪 Probar en gemelo lógico** / **🔌 Usar Cozmo hardware**, **✅ Aceptar simulación**, **🗑️ Descartar prueba**, control remoto, cámara, chat/órdenes/micrófono, controles del gemelo y log de eventos.

### 📦 Mundo Twin aislado: un Universo de Dios antes de despertar a Cozmo

El gemelo ya no es solo una prueba: es un **mundo aparte y completo**. Al entrar en modo twin, la app copia a `data/twin/` todo lo canónico: la memoria (`data/companion.db` → `data/twin/session.db`), los ajustes (`settings.json` → `data/twin/settings.json`), la casa virtual (dentro de settings), el **perfil forjado** (`data/twin/user_personality.json`) y el **alma adolescente** (`data/twin/twin_soul.json`). A partir de ahí, todo lo que haces en el twin (charlas, hechos, lugares, RAG, recordatorios, Blackjack, casa, personalidad, alma, perfil, ajustes, exportar/importar perfil) vive **solo en ese mundo aislado** y no toca nada de Cozmo. La interfaz lo marca con una tarjeta destacada **🧪 Mundo Twin · Modo Dios** al principio del panel, resumen de lo que hay en ese mundo y de los cambios acumulados, y un borde/estilo propios en todo el panel mientras está activo.

- **🎮 Modo Dios (jugar antes de que Cozmo despierte)**: desde la tarjeta del mundo twin puedes **aplicar el mundo a Cozmo**, **descartarlo**, **crear un mundo nuevo**, **construir la siguiente mejora al instante** (`🏠 Siguiente mejora`), **subir el alma (+20 XP)** al momento (`🧬 Subir alma`) y **editar la personalidad** (`🎭 Editar personalidad`, abre el cuestionario del asistente). Así puedes probar cómo evolucionan su casa (etapas, orden forjado, letreros de personalidad, aspecto por etapa del alma), su carácter y tu perfil antes de encender al Cozmo físico.
- **✅ Aplicar a Cozmo (despertar)**: fusiona memoria y ajustes en `data/companion.db` y `data/settings.json`, copia el perfil forjado y el alma del mundo twin a los archivos canónicos `data/user_personality.json` y `data/twin_soul.json`, y marca la simulación como válida. Cuando conectes el Cozmo físico (o lo enciendas/cargues más tarde), Cozmo heredará todo ese mundo y **se pondrá gruñón** con chistes sarcásticos por haber usado a su clon mientras estaba apagado.
- **🗑️ Descartar mundo**: restaura memoria, ajustes, casa, alma y perfil originales, borra las copias `data/twin/` y vuelve a hardware **sin ningún cambio ni influencia** en el robot. Si cierras el servidor o cambias a hardware sin aplicar, el mundo twin también se descarta solo.
- **Cambiar de modo en caliente**: **Probar en gemelo lógico** y **Usar Cozmo hardware** cambian el robot activo sin reiniciar la app. Si vuelves a hardware con un mundo sin aplicar, se descarta automáticamente; si no, se conserva lo aplicado.

![Mundo Twin · Modo Dios (pestaña 🏠 Casa): tarjeta aislada con resumen del mundo, cambios acumulados, aplicar/descartar, Modo Dios para casa y alma, editar personalidad y botón de hardware](docs/images/sandbox.png)

### 🧪 Qué puedes probar en el twin

- **Movimiento visible en el escenario 3D**: el D-pad/WASD, `go_to_pose`, `dock_reverse`, `bailar`, `explorar` y los sliders de **cabeza/brazo** mueven el modelo 3D en tiempo real (telemetría `sim_state` a ~20 Hz): la pose `x/y/angle` en mm se mapea al escenario (1 unidad = 250 mm), la cámara sigue a Cozmo manteniendo tu órbita/zoom, la rejilla del suelo se desplaza bajo las orugas, la cabeza se inclina, la horquilla sube/baja y las luces traseras cambian de color. Al salir del cargador el dock se oculta y las animaciones con `BodyMotion` desplazan/giran el twin por el escenario (si está fuera del cargador). La tarjeta **🧪 Gemelo lógico** del panel y `/dev` permiten disparar todo con un clic.
- **993 animaciones reales de pycozmo**: `companion/sim_animations.py` lee bajo demanda los clips FlatBuffer originales del bundle de pycozmo (`anim_*.bin`) y extrae sus pistas reales: `HeadAngle`, `LiftHeight`, `BodyMotion` (recto/giro/radio), `BackpackLights`, `ProceduralFace` (frames OLED renderizados como PNG) y eventos de audio. `SimRobot.play_anim` reproduce el clip durante su duración real, actualiza cabeza/brazo/luces/pose, emite el clip por WebSocket (`sim_anim`) y el visor 3D lo anima (cabeza, horquilla, luces, frames de cara, balanceo de cuerpo y orugas); al terminar emite `sim_anim_end` y restaura luces/cara. El selector de animaciones del twin muestra las **993** (las mismas que el robot físico). Si faltan los assets de pycozmo se usa una lista corta de respaldo con clips sintéticos; para instalarlos: `pycozmo_resources.py download`.
- **Audio real de las animaciones**: `companion/sim_audio.py` lee `English(US)/Cozmo.bnk` + `SoundbanksInfo.xml` y resuelve cada evento de audio del clip (incluidos contenedores Random/Sequence con variantes aleatorias y SFX embebidos en el banco) hasta su WEM original. El WEM (Wwise Vorbis o MS ADPCM) se convierte bajo demanda a WAV PCM con el `vgmstream-cli` incluido en `tools/bin/vgmstream/` (cache en `data/sim_audio_cache/`) y se sirve en `/api/sim/audio/<file_id>.wav`. El navegador reproduce los eventos con **Web Audio API** mezclados y sincronizados con la animación 3D (volumen por keyframe, loops y eventos `Stop`, se cortan con «Callar» o al terminar el clip). Son los sonidos originales de Cozmo (pitidos de pantalla, orugas, esfuerzos/voces, etc.), no solo la voz TTS. **Alineado con el hardware**: `Robot.play_anim` emite los mismos eventos `sim_anim`/`sim_anim_end` con el clip enriquecido, así que las animaciones del Cozmo físico también suenan por los altavoces del PC sincronizadas con el robot; el altavoz del propio robot sigue sin recibir `AnimRobotAudio` porque pycozmo no lo expone. Si faltan los assets de sonido o vgmstream, la animación se reproduce igual sin efectos. Variables opcionales: `COZMO_SOUND_DIR`, `COZMO_VGMSTREAM`, `COZMO_ANIM_AUDIO_CACHE`.
- **Cozmo 3D interactivo + cara OLED en vivo**: la tarjeta **🧪 Gemelo lógico** muestra un **modelo 3D real de Cozmo** construido con **Blender** (`companion/static/assets/cozmo_twin.glb`, generado por `tools/build_cozmo_glb.py`) y renderizado con **Three.js vendorizado localmente** (sin CDN, funciona offline): reproduce el diseño del **Anki Cozmo real** (cada vez más fiel al modelo de referencia 3D de Cozmo): caparazón blanco cálido con **cuerpo y pecho beige/dorado**, gran **visor negro brillante** con la cara OLED limpia (sin boca postiza, solo un fino remate inferior) y proporciones ajustadas al Cozmo real, **orejas circulares con aro rojo** y buje blanco, **cresta beige con gema cian** y franjas rojas, **sensor redondo** en el pecho, **orugas de goma con lugs** y tapas blancas con **ranuras rojas** en las ruedas delanteras y traseras, **horquilla de carga en U ancha** con bisagras negras y franjas beige, **brazos de paralelogramo arqueados** a cada lado, rejillas traseras, luces traseras RGB en la mochila, cubo Cozmo y base de carga clara, con iluminación de estudio y sombras. Puedes **arrastrar para girar la cámara, rueda/pellizco para zoom y doble clic para reiniciar la vista**. El modelo sigue la telemetría en directo: la **cara** es el **mismo dibujo de ojos 128×32** que pinta el panel del Cozmo real (azul sobre negro, textura viva desde `/api/face/<expresión>.png`), la **cabeza** se inclina con `head_deg`, la **horquilla** sube/baja con `lift`, la **pose y el giro** siguen `x/y/angle`, las **luces traseras** usan el RGB real del twin, el **cubo** aparece en el suelo o se transporta en la horquilla, el **cargador** se oculta al salir del dock, y el robot se balancea si lo levantas, marca aviso de borde o pulsa al hablar. Debajo hay una **galería de botones clicables con las 14 expresiones** (Normal, Feliz, Enfadado, Triste, Sueño, Corazón, Guiño, Mareado, Sorprendido, Confundido, Presumido, Asustado, Concentrado, Emocionado), el nombre de la expresión activa, la pose `x/y/ángulo` y el nombre de la animación en curso. La cara cambia sola al cambiar la emoción, al hablar (ciclo por frases), durante animaciones con frames procedurales y al aprender una cara (muestra el nombre en el OLED); `set_face_text` también se simula. Si no hay WebGL o falla la carga del GLB, se usa automáticamente un **avatar SVG 2D de respaldo**.
- **Regenerar el modelo 3D (opcional, requiere Blender 4.x)**: el `.glb` ya está incluido en el repo; solo hace falta Blender para retocarlo:
  ```powershell
  blender --background --python tools/build_cozmo_glb.py
  ```
  El script crea la jerarquía `RobotRoot` → `Head`/`Lift` (con la horquilla en U ancha y los brazos de paralelogramo arqueados), más `Cube` y `Charger`, con materiales PBR (plástico blanco cálido, beige/dorado, gris cálido, rojo Cozmo, cristal negro, gema cian, goma, metal, LEDs emisivos) y geometría generada por código (extrusiones redondeadas, **cabeza cuadrada** con silueta frontal ≈1:1, visor casi cuadrado y estrechamiento leve hacia la barbilla, orugas de goma con lugs y ruedas con ranuras rojas), y lo exporta a `companion/static/assets/cozmo_twin.glb`. Three.js y sus addons (`GLTFLoader`, `OrbitControls`, `RoundedBoxGeometry`) viven en `companion/static/vendor/` con licencia MIT.
- **🏠 La casa virtual de Cozmo (su hogar en el gemelo)**: el gemelo 3D rodea el cargador con una **casa enorme** (12,5 × 8,8 unidades, paredes de 4,29 y tejado rojo a dos aguas) que **empieza completamente vacía** (solo suelo de madera oscura, paredes grises de garaje y tejado granate; ni muebles ni placa, igual que su personalidad) y se va amueblando con una **estética ruda de garaje/guarida** en **8 mejoras** (el orden de construcción se forja con tu personalidad): 🚪 puerta blindada de acero con remaches, calavera y felpudo «KEEP OUT» → 🪟 ventana con tormenta eléctrica y cortinas negras → 💡 lámpara de taller con jaula metálica → 📚 rincón de lectura rudo (alfombra negra con borde rojo, estantería de hierro con libros rudos y puf de cuero negro con remaches) → 🌵 cactus blindado en maceta de acero → 🔴 neón rojo con rayo y póster de calavera «NO FEAR» → 🎲 **sus tres Power Cubes de verdad** (alfombra de juegos negra y roja con sus tres cubos reales de Cozmo — cuerpo blanco, esquinas negras de goma, tiras de luz LED rojas y las tres marcas fiduciales: clip, lámpara y rodaja —; saltan, giran y se iluminan al tocarlos) → 🎮 **cuarto adolescente** (consola negra con tele «COZMO RAGE» en rojo, mandos, auriculares, pósters de «NO RULES» y «ROBOT RIOT», monopatín, sudadera negra, botas blindadas, pesas, casco de moto y bebidas energéticas). La tarjeta **🏠 La casa de Cozmo** es ahora un panel completo con un **visor 3D grande en vivo** integrado en la propia sección (órbita, zoom, clic en sus cosas, botón ⛶ Pantalla completa y ⟲ centrar; si la casa está vacía lo indica y se va llenando con cada mejora), el estado actual, el formulario de ideas, los juegos, el alma adolescente, la línea de forja «🧠 Forjada con N charlas · estilo · te va…», la línea «🏗️ Orden forjado con tu personalidad: …», los botones 💾 Exportar perfil / 📥 Importar perfil y una galería de «Lo que ya tiene en casa» con contador X/8. **Cozmo la construye él solo mientras habláis**: cada charla real con él (fuera de órdenes o preguntas sobre la casa) forja su personalidad y le da una inspiración; cada 2 inspiraciones construye por su cuenta la siguiente mejora con una razón sacada de la charla, celebración en 3D (chispas + `anim_celebrate_01`), línea de chat y voz (la placa «Casa de Cozmo» aparece con la primera mejora). **La casa se forja a tu medida**: el orden sale de tu perfil (gaming → primero sus Power Cubes y su cuarto adolescente; deporte → cuarto adolescente y cubos; humor/música → neón rojo y póster; tecnología → cubos y lámpara de taller; los estilos burlón/caótico/directo también cambian las prioridades) y, en cuanto hay algo construido, aparece un **letrero de neón de personalidad** en la pared (PLAY, NO PAIN, HA HA, ROCK, BUILD IT…). Su **aspecto evoluciona con el alma adolescente**: etapa burlona → neón LED rojo bajo la pared y cartel «COZMO'S GARAGE»; rebelde → altavoces apilados y grafiti «RIOT»; legendaria → corona dorada en el tejado, molduras doradas y cartel «LEGEND». También puedes empujarle dándole ideas desde la tarjeta **🏠 La casa de Cozmo** (campo de idea, botón 💡 Consejo o sugerencias rápidas) o escribiéndole en el chat («pon una ventana…», «añade una lámpara…»); sus ideas propias aparecen en el historial marcadas con 🏠. Si el LLM está disponible, su prompt incluye el estado e historial de la casa para que sea un **tema de conversación** natural («¿cómo va tu casa?»), y sin LLM responde con líneas curadas con su tono burlón de adolescente. Puedes **interactuar con ella virtualmente**: haz clic directamente en los objetos del visor 3D (puerta, ventana/cortinas, lámpara, estantería/libros, puf, cactus, neón, cubos, tele/consola/monopatín/sudadera/botas/pesas/casco) o usa los botones de la tarjeta — la puerta de acero se abre/cierra, la lámpara de taller y el neón rojo se encienden, las cortinas negras se corren, los libros se levantan, el puf de cuero rebota, el cactus se riega con gotitas, los tres cubos saltan y brillan en rojo (con colores LED tipo Simon) y la tele/consola se encienden con luz roja; el cubo que Cozmo lleva en la horquilla en el gemelo también es un Power Cube real; Cozmo reacciona con cara, chat y voz. Botones extra **💬 Hablar de su casa** y **🏠 Llamarle a casa** (vuelve al cargador). La casa ha crecido otro poco (×1,16) mientras Cozmo mantiene su tamaño real: así tiene más sitio para moverse por la sala y se le ve más natural al conducir y gesticular (con una ligera inclinación y vaivén al avanzar). El visor 3D del gemelo es más grande y los visores 3D se pausan cuando quedan fuera de pantalla. El estado de la casa se guarda en `settings.json` (`house`) dentro del mundo twin: **Aplicar a Cozmo** lo conserva y **Descartar** lo restaura; el orden de construcción y el aspecto se recalculan con el perfil y el alma del mundo (que también se aplican a Cozmo al aceptar). **Alineada con el Cozmo físico**: la tarjeta de la casa, la personalidad forjada, el alma, el plan de construcción y exportar/importar perfil también están disponibles en modo hardware; las mismas ideas, construcciones e interacciones hacen reaccionar al robot real (cara, voz y animación —`anim_celebrate_01` al construir, `anim_pounce_success_01` al tocar sus cosas—) y «🏠 Llamarle a casa» usa la navegación real al cargador con la pose marcada 📍 (sin teletransporte; si no hay pose marcada avisa). Al conectar el hardware Cozmo anuncia también el perfil forjado y el nivel de su casa. `companion/house.py` concentra etapas, detección de tema/consejo ES/EN, respuestas y reglas de interacción.

![La casa virtual de Cozmo (pestaña 🏠 Casa): visor 3D grande en vivo, etapa actual, ideas, acciones interactivas, alma adolescente, orden forjado con la personalidad, exportar/importar perfil y galería de todo lo que ya tiene](docs/images/house.png)

- **🧬 Alma adolescente (Cozmo es un pequeño burlón grosero con humor negro que está creciendo)**: Cozmo es un robot adolescente descarado cuyo objetivo es **hacerte reír o tocarte la cara** con sus comentarios y acciones (sarcasmo, provocaciones, chulería, bromas pesadas y humor negro, siempre sin discursos de odio ni amenazas reales). Todo lo que hace en el twin a nivel de personalidad — amueblar su casa, conseguir sus Power Cubes, montar su cuarto adolescente, encender la consola, tocar sus cosas, sus pullas e insultos con el usuario — alimenta su **alma adolescente** (`companion/soul.py`): gana XP y rasgos (bromista, quemador, gamer, constructor) y sube de etapa («Adolescente novato» → «burlón» → «rebelde» → «legendario»). El alma se guarda en el archivo **canónico** `data/twin_soul.json` cuando juegas en hardware o al aplicar un mundo twin; mientras juegas dentro de un mundo twin aislado vive en `data/twin/twin_soul.json` y no toca la canónica hasta pulsar «Aplicar a Cozmo». Al aplicar/aceptar, **se sincroniza cuando Cozmo se enciende en hardware**: al conectar el robot físico, el servidor carga esa alma, se la inyecta en el prompt (etapa, cosas conseguidas y personalidad) y Cozmo suelta una línea presumiendo de lo que tiene y de lo que ha crecido; el prompt de cada respuesta (twin y hardware) incluye siempre `TU ALMA ADOLESCENTE` con su etapa y sus cosas. Su etapa también cambia el aspecto de la casa (burlona → neón LED rojo y cartel «COZMO'S GARAGE»; rebelde → altavoces y grafiti «RIOT»; legendaria → corona dorada y cartel «LEGEND»). La tarjeta de la casa muestra `🧬 Alma adolescente: etapa · cosas conseguidas · pendiente/sincronizada con el hardware`.

- **🧠 Personalidad forjada con el usuario (setup + charlas)**: el asistente incluye el paso **🤝 Cozmo quiere conocerte**: 3 preguntas (cómo te gusta que te hable, qué te mola más y cómo llevar las vaciladas) más un campo opcional para contarle algo de ti; se guarda en el archivo **canónico** `data/user_personality.json` mediante `companion/user_profile.py` (con migración automática desde el antiguo `settings.json`); dentro de un mundo twin aislado se guarda en `data/twin/user_personality.json` y solo se aplica a Cozmo al pulsar «Aplicar a Cozmo» (Descartar lo restaura). Una vez aplicado, el Cozmo físico lo hereda al encenderse y lo anuncia al conectarse. Desde la **primera charla real** Cozmo empieza a forjar su personalidad con lo que habláis: analiza sin LLM intereses (videojuegos, deporte, humor, música, tecnología, series…), señales de pullas/cariño/humor/tristeza y ajusta su estilo; su prompt incluye `CÓMO ES EL USUARIO Y CÓMO DEBES COMPORTARTE` (en inglés `WHAT THE USER IS LIKE AND HOW YOU SHOULD BEHAVE`) para adaptar tono y temas. En la primera charla lo anuncia («Primera charla apuntada…»), su alma registra `forged`/`talks` y la tarjeta de la casa muestra `🧠 Forjada con N charlas · estilo · te va…`. **El perfil forjado es exportable e importable**: botones 💾 Exportar perfil / 📥 Importar perfil en la tarjeta de la casa o `GET`/`POST /api/profile` (JSON portable con perfil, resumen y orden de construcción); al importarlo se reordena la casa y se actualiza el prompt. **La personalidad → casa**: el orden de construcción y el letrero de neón de personalidad (PLAY, NO PAIN, HA HA, ROCK, BUILD IT…) salen de ese perfil, y la tarjeta muestra el plan de construcción forjado.

![Casa forjada con personalidad gaming (pestaña 🏠 Casa): letrero PLAY, etapa burlona con neón LED y cartel COZMO'S GARAGE, Power Cubes construidos antes que la ventana y perfil exportable](docs/images/forged-house.png)

- **Cámara**: vista en vivo sintética (habitación dibujada con HUD), apagado/encendido y fotos. Si apuntas `COZMO_SIM_SCENE_IMAGE` a una foto real, la cámara del twin usa esa imagen: ideal para probar YOLO o el **escáner de cartas del Blackjack** con una foto de cartas en el suelo.
- **Conversación y personalidad**: chat escrito (con LLM/memoria/RAG), **voz audible real por los altavoces del PC** (con el mismo TTS/preset que el robot y el botón de prueba de voz), micrófono del PC, órdenes (`baila`, `busca una taza`, `modo mascota`…), cambios de personalidad en caliente, noticias IT, recordatorios, apoyo emocional, rencor con «dos piedras», modo conversación inmersivo y **⏹ Callar** (que también detiene el audio del twin). Todo funciona igual que con hardware; sin Ollama, las respuestas curadas (insultos, apoyo, noticias, recordatorios, amistad) siguen funcionando.
- **Blackjack con cartas reales**: abre **🃏 Blackjack** en la tarjeta 🤝 Cozmo y tú; con el twin puedes usar una foto de cartas como escena de cámara (`COZMO_SIM_SCENE_IMAGE=C:\ruta\cartas.jpg`), pulsar **📷 Escanear cartas** y ver cómo OpenCV detecta las cartas y un modelo de visión local de Ollama (`qwen3.5:0.8B` por defecto) lee sus rangos; luego **Usar como mi mano** o **🧠 Que Cozmo elija la mejor**. Fichas, racha, manos y los 6 retos se guardan en `game_stats` de la sesión twin (y siguen aislados hasta aceptar).
- **Pruebas automáticas y de accesibilidad**: `python -m pytest -q` y `python tools/a11y_audit.py` usan el twin para validar la lógica, la UI y la accesibilidad sin tocar tu memoria real.

### 🔌 Página 🧪 Desarrollo (`/dev`)

- **Modo de robot / banco de pruebas**: botones para pasar a gemelo u hardware, aplicar perfil recomendado y ver la telemetría actual.
- **📦 Sesión twin (prueba aislada)**: estado (`🟡 PRUEBA AISLADA`, `✅ ACEPTADA`, `🔌 HARDWARE`) y botones **✅ Aceptar simulación** / **🗑️ Descartar prueba**.
- **Control remoto y cámara**: D-pad, sliders de brazo/cabeza, acciones (bailar, explorar, cantar, mascota, luces), cámara en directo y foto.
- **Hablarle a Cozmo**: chat, órdenes, atajos (`¿Qué sabes de mí?`, `Saluda`, `Baila`, `Busca una taza`) y micrófono del PC.
- **Controles del gemelo**: en cargador / fuera, acariciar, levantar / apoyar, borde, batería 100/50/15%, cubo presente, reiniciar twin, y log de eventos.

### ⚙️ Variables del twin

| Variable | Por defecto | Para qué |
|---|---|---|
| `COZMO_SIM=1` | `0` | Arranca en gemelo igual que `python run.py --sim` |
| `COZMO_SIM_AUDIO=0` | `1` | `1` (por defecto) hace audible la voz del twin por los altavoces del PC con el mismo WAV TTS que el robot físico; `0` lo silencia para pruebas rápidas |
| `COZMO_SIM_AUTOCONNECT=0` | conectado | Arranca desconectado para probar el flujo de Conectar |
| `COZMO_SIM_SPEECH_FACTOR=0.2` | `0.2` | Escala la duración solo en modo silencioso (`COZMO_SIM_AUDIO=0`) o si no hay TTS/salida de audio (0.2 = 5× más rápido) |
| `COZMO_SIM_SCENE_IMAGE` | vacío | Ruta a una imagen (JPEG/PNG) que usa la cámara sintética; p. ej. una foto de cartas para el Blackjack o de objetos para YOLO |
| `COZMO_VISION_MODEL` | `qwen3.5:0.8B` | Modelo de visión de Ollama para leer cartas reales en Blackjack |

### ⚠️ Qué no simula

- El enlace WiFi real de Cozmo y `pycozmo` (cámara física, IMU real, altavoz físico del robot y su volumen). La **voz TTS sí es audible**: sale por los altavoces del PC con el mismo WAV, voz y preset que recibiría el robot; el resto de sonidos internos del firmware (efectos de animaciones) y el audio BLE del cubo no se reproducen.
- Si no hay motor TTS o salida de audio en el PC, el twin cae automáticamente a tiempos simulados (`COZMO_SIM_SPEECH_FACTOR`) y la tarjeta muestra `🔇 voz en modo silencioso`.
- Animaciones: el twin reproduce las pistas visuales reales de los clips (cabeza, brazo, luces, caras OLED, movimiento de cuerpo), su duración real y sus **efectos de sonido originales** por los altavoces del PC; no reproduce el modelo físico exacto de inercias/colisiones ni audio espacial 3D, y el cubo/BLE están simplificados (presencia, luces y gestos básicos). Las voces de animación usan los assets `English(US)` que trae pycozmo (no hay pista de voz de animación en español) y unos pocos eventos raros no presentes en `Cozmo.bnk` (p. ej. tono de desarrollo o canciones) se omiten sin sonido. En hardware, `Robot.play_anim` emite los mismos clips enriquecidos que el twin: los efectos de sonido originales también suenan por los altavoces del PC sincronizados con las animaciones del robot físico (el altavoz del propio robot sigue sin recibir `AnimRobotAudio` porque pycozmo lo ignora).
- La precisión de lectura de cartas reales depende de la foto/luz y del modelo de visión; en el twin puedes usar una imagen nítida, pero conviene validar con cartas físicas en el Cozmo real y luz de habitación.

### ✅ Flujo recomendado

1. `python -m pytest -q` y `python tools/a11y_audit.py` (todo en twin, no toca datos reales).
2. `python run.py` → pulsa **🧪 Desarrollo** (el gemelo arranca solo) o directamente `python run.py --sim`.
3. Prueba moverlo, cámara, chat, **voz audible**, noticias, recordatorios, mascota, Blackjack con cartas escaneadas y modo conversación.
4. Si te convence: **✅ Aceptar simulación**; si no: **🗑️ Descartar prueba**.
5. **🔌 Usar Cozmo hardware** → **Conectar** (WiFi de Cozmo) → si aceptaste, Cozmo reaccionará a los cambios de su gemelo, heredará el perfil forjado y el alma, y la tarjeta de la casa y sus interacciones funcionarán igual con el robot físico (con navegación real al cargador).

![Página de desarrollo con gemelo lógico](docs/images/dev.png)

![Panel de 3 pestañas en modo --sim: 💬 Cozmo por defecto con el aviso rápido del Mundo Twin aislado (Modo Dios · Aplicar · Descartar) y 🏠 Casa con Modo Dios, la casa virtual y 🧠 Recuerdos plegado](docs/images/twin.png)

![Simulación twin (💬 Cozmo, la vista diaria): amistad, recordatorios, noticias IT y apoyo emocional](docs/images/twin-simulation.png)

## 🖥️ Inicio automático en Windows (estilo BrainBets)

Cozmo Companion se puede dejar **siempre desplegado en segundo plano** al iniciar sesión, como el stack de BrainBets, pero ejecutándose de forma nativa en Windows (no en Docker) para conservar el acceso al WiFi/UDP del Cozmo físico, la voz TTS de SAPI, los altavoces, el micrófono y Ollama del PC:

```powershell
# Registra la tarea programada "CozmoCompanion-Startup" (trigger AtLogOn),
# crea un acceso directo en Inicio si no hay permisos de tareas y lo arranca ya:
powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1

# Opcional: arrancar en modo gemelo en vez de hardware, o cambiar el puerto base:
powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1 -Sim -Port 8010

# Arrancar / parar manualmente en segundo plano:
powershell -ExecutionPolicy Bypass -File scripts\start_all.ps1
powershell -ExecutionPolicy Bypass -File scripts\stop_all.ps1
```

- **Tarea programada `CozmoCompanion-Startup`**: se registra con trigger **al iniciar sesión** (igual que `BrainBets-Startup`) y ejecuta en oculto `scripts\run_service.ps1` (supervisor de larga duración).
- **Supervisor con auto-reinicio**: lanza `.venv\Scripts\python.exe run.py --host 127.0.0.1 --port 8010 --no-browser` y lo reinicia si se cae (equivalente al `restart: unless-stopped` de los contenedores de BrainBets). En segundo plano fuerza `COZMO_DUAL_LISTEN=0` para abrir un solo stream de micrófono y evitar un crash conocido de PortAudio/PyAudio en Windows al iniciar.
- **Puerto**: empieza en **8010** (80 y 8000 los ocupa BrainBets) y, si está ocupado, el siguiente libre hasta 8019. La URL queda en `data\runtime.json` y en los logs.
- **Modo por defecto**: hardware real (`run.py` normal; el panel abre en `http://127.0.0.1:8010` y `/dev` arranca el twin aislado cuando lo pidas). Con `-Sim` la tarea arranca directamente en gemelo.
- **Logs y estado**: `data\logs\startup.log` (arranques), `data\logs\service.log` (supervisor/reinicios), `data\logs\server.out.log` y `data\logs\server.err.log` (servidor); PID/puerto en `data\runtime.json`.
- **Sin túnel público por defecto**: a diferencia de BrainBets, no se expone con ngrok porque el panel de Cozmo no tiene autenticación y controla robot/cámara/micrófono; si quieres acceso remoto, mejor añadir login o una VPN antes que abrirlo a internet.
- **Parar**: `scripts\stop_all.ps1` crea `data\cozmo.stop`, mata el árbol de procesos (supervisor + Python) y libera el puerto.

## ⚙️ Opciones

```
python run.py --host 0.0.0.0          # escuchar en la LAN
python run.py --port 9000             # otro puerto
python run.py --lang en               # interfaz/logs en inglés
python run.py --ollama-model llama3.2 # otro modelo de Ollama
python run.py --personality unleashed # Cozmo ácido por defecto
python run.py --ollama-url URL        # Ollama remoto
python run.py --vosk-model RUTA       # modelo Vosk específico
python run.py --fps 8                 # cámara más fluida
python run.py --sim                   # sesión twin aislada (sin robot físico; aceptar/descartar en /dev)
python run.py --no-browser            # no abrir el navegador
python run.py --log-level DEBUG       # logs detallados
```

Variables de entorno:

| Variable | Por defecto | Para qué |
|---|---|---|
| `COZMO_HOST` / `COZMO_PORT` | `127.0.0.1` / `8000` | Bind del servidor web |
| `COZMO_LANG` | `es` | Idioma de UI/logs (`es`/`en`); también selecciona el modelo Vosk de reconocimiento de ese idioma si está instalado |
| `COZMO_OLLAMA_URL` / `COZMO_OLLAMA_MODEL` | `http://localhost:11434` / `phi3` | LLM |
| `COZMO_PERSONALITY` | `unleashed` | Personalidad por defecto: el cabrón políticamente incorrecto tipo Ted (`default` = Cozmo Tierno) |
| `COZMO_NEWS_COUNT` | `5` | Titulares que lee el modo noticias IT |
| `COZMO_NEWS_TIMEOUT` | `8` | Timeout (s) por feed RSS/Atom de noticias |
| `COZMO_NEWS_FEEDS` | vacío (fuentes por idioma) | Fuentes propias: `Nombre\|URL,Nombre2\|URL2` (vacío = Google Noticias/Xataka/Hipertextual/El País en ES; Google News/HN/Verge/Ars en EN) |
| `COZMO_VISION_MODEL` | `qwen3.5:0.8B` | Modelo de visión de Ollama para leer cartas reales del Blackjack (`qwen3.5:4b` = más preciso, más lento) |
| `COZMO_VISION_TIMEOUT` | `40` | Timeout (s) por carta al leer con visión |
| `COZMO_VOSK_MODEL` | autodescubrimiento | Modelo STT |
| `COZMO_YOLO_MODEL` | `models/yolov8n.onnx` si existe | Ruta del modelo YOLOv8 ONNX para 🔎 detección de objetos |
| `COZMO_AUTO_RETURN` | `1` | `0` desactiva el regreso autónomo a una base marcada con batería baja sostenida (≤3,55 V) |
| `COZMO_VOLUME` | `60000` | Volumen del altavoz (0–65535) |
| `COZMO_NARRATE` | `1` | Narrar acciones (`0` lo desactiva) |
| `COZMO_TTS_VOICE` | automática por idioma | Nombre exacto de la voz TTS |
| `COZMO_TTS_PRESET` | `cozmo` | `normal`, `cozmo`, `robot`, `deep`, `chipmunk` |
| `COZMO_ANIM_IDLE_SECS` | `3` | Apagar el stream de 30 fps tras inactividad (`0` off) |
| `COZMO_CAMERA_RESOLUTION` | `qvga` | `qqvga` (160×120, ahorra batería), `qvga` (320×240), `cvga`, `vga` |
| `COZMO_IDLE_DISCONNECT_MIN` | `10` | Desconectar tras N min sin clientes web (`0` off) |
| `COZMO_DUAL_LISTEN` | `1` | Corre ambos modelos Vosk (ES+EN) en paralelo durante las ventanas de escucha para transcribir bien habla en el otro idioma (`0` lo desactiva; solo CPU del PC, la batería de Cozmo no cambia) |
| `COZMO_CUBE_NO_LIGHTS` | `0` | Juego con cubos sin encenderlos: salta el despertar BLE/luces y los busca por las caras claras apagadas (`1` lo activa; también el botón 🔦 de la tarjeta de cubos) |
| `COZMO_TOUCH_THRESHOLD` | `3000` | Sensibilidad del sensor del lomo (`0` desactiva caricias) |
| `COZMO_SOCIAL_LLM` | `0` | Usar el LLM para las frases sociales (más lento, más variedad) |
| `COZMO_EMBED_MODEL` | auto | Modelo de embeddings de Ollama para el RAG semántico (`bge-m3`, `nomic-embed-text`, `multilingual-e5-small`…). Si no se define, detecta uno instalado; si no hay, usa el embedding local offline de 384d (conceptos + n-gramas) sin descargas (`off`/`hash` lo fuerza) |
| `COZMO_EMBED_URL` | `COZMO_OLLAMA_URL` | URL de Ollama para embeddings (útil si van en otro puerto) |
| `COZMO_SIM` | `0` | `1` activa el gemelo lógico (equivale a `--sim`) |
| `COZMO_SIM_AUDIO` | `1` | `1` reproduce la voz TTS real del gemelo por los altavoces del PC; `0` modo silencioso para tests/pruebas rápidas |
| `COZMO_SIM_AUTOCONNECT` | `1` | `0` arranca el gemelo desconectado para probar el botón Conectar |
| `COZMO_SIM_SCENE_IMAGE` | — | Ruta a una imagen JPEG/PNG para usarla como cámara del gemelo (útil para YOLO/caras reales) |
| `COZMO_SIM_SPEECH_FACTOR` | `0.2` | Escala de duración de la voz solo en modo silencioso (`COZMO_SIM_AUDIO=0`) o sin salida de audio (1.0 = tiempos reales) |
| `COZMO_SIM_FPS` | `5` | FPS de la cámara sintética del gemelo |

## 🎞️ Recursos de animaciones

`pycozmo_resources.py download` instala **993 clips**. La UI agrupa los 9 clips de ojos/cara aparte (*👁️ Ojos / cara*) y el resto en *Todas las animaciones*. Sin assets la app funciona igual; las animaciones se omiten con un aviso claro.

## 🎙️ Voz (TTS) y 👁️ Ojos

### Voz

pycozmo **no incluye TTS**: solo expone `play_audio(wav)` y `set_volume`. Este proyecto sintetiza la voz localmente y la manda al altavoz de Cozmo. En la UI puedes elegir:

- **Voz**: cualquier voz instalada del sistema (en este equipo: Microsoft David, Zira, Sabina).
- **Preset de personaje**: Normal, **Cozmo** (más agudo, limpio), Robot (modulación metálica), Grave, Ardilla.
- **Botón 🔊** para probarla al momento.

El audio se cachea en `data/tts/` por texto + voz + preset.

![Personalización de voz: voz TTS, preset y prueba](docs/images/features/f26-voice-customization.png)

### Ojos

La cara de Cozmo es un **OLED monocromo azul de 128×64** (entrelazado a 128×32) y el protocolo lleva **1 bit por píxel**. El software controla *qué píxeles se encienden* — formas, parpadeos, expresiones —, pero **no hay canal RGB**: el azul lo fija el hardware del panel. Por eso podemos dibujar 14 formas de ojos distintas, pero no ponerlos rojos o verdes. Además, pycozmo deja sin implementar los triggers oficiales `AnimFaceAnimation`, así que muchas expresiones con nombre del firmware no se pueden reproducir; del bundle solo están disponibles los keyframes procedurales y dos caras prerenderizadas de aburrimiento.

Expresiones disponibles: automática, normal, feliz, enfadado, triste, sueño, corazón, guiño, mareado, sorprendido, confundido, presumido, asustado, concentrado, emocionado.

![14 expresiones OLED del gemelo](docs/images/features/f27-eye-expressions.png)

## ⚡ Modelo local más rápido (recomendado)

En esta CPU el mejor equilibrio visto hasta ahora es **Qwen3.5-0.8B** (Q8_0, ~870 M parámetros, ~1 GB): responde en caliente en **~3–12 s** según lo largo que sea el prompt y aguanta mejor el tono ácido que LFM2. Con la persona Desatada grabada en su Modelfile:

```powershell
python tools/create_acid_model.py --base qwen3.5:0.8B --name qwen-acido
python run.py --ollama-model qwen-acido
```

O directamente `ollama pull qwen3.5:0.8B` y elige `qwen3.5:0.8B` en el selector **IA**. El perfil recomendado prefiere, si están instalados: `qwen-acido` → `qwen3.5:0.8B` → `lfm2-1.2b` → `phi3`. El modelo se cambia en caliente desde el selector **IA** del panel web (o con `--ollama-model` / `COZMO_OLLAMA_MODEL`).

**Alternativa: LiquidAI LFM2-1.2B** (1.2B, edge, soporta español, ~700 MB en Q4_K_M). En nuestras pruebas con el prompt ácido largo fue más lento e incoherente que Qwen 0.8B, pero sigue disponible:

```powershell
New-Item -ItemType Directory -Force models | Out-Null
curl.exe -L -o models\LFM2-1.2B-Q4_K_M.gguf `
  https://huggingface.co/LiquidAI/LFM2-1.2B-GGUF/resolve/main/LFM2-1.2B-Q4_K_M.gguf
@"
FROM ./LFM2-1.2B-Q4_K_M.gguf
"@ | Set-Content models\LFM2.Modelfile
ollama create lfm2-1.2b -f models\LFM2.Modelfile
python run.py --ollama-model lfm2-1.2b
```

Las frases sociales, de insulto, rencor y perdón están curadas, así que no dependen del LLM.

### 🧠 Charlas largas: contexto reciente + RAG

El modelo no necesita recordar toda la charla: en cada mensaje Cozmo envía al LLM los **últimos 4 turnos** como historial directo y, además, un bloque de conocimiento con:
- tu perfil (nombre/cara reconocida, tono, veces que os visteis, último tema) y **hechos** que pediste recordar (`recuerda que ...`);
- **RAG híbrido (vectorial + léxico, RRF)** sobre conversaciones antiguas (tuyas y de Cozmo), hechos y lugares: `bge-m3` en Ollama aporta los candidatos vectoriales y el índice léxico cubre también los recuerdos RAG; ambos rankings se fusionan con Reciprocal Rank Fusion (65 % semántico / 35 % léxico, desempate por recencia) y se inyectan los 6 mejores; sin `bge-m3` se mantiene el fallback local de 384d;
- últimas cosas que dijiste, lugares vistos y actividad reciente de la mascota.

Todo se guarda en SQLite (`data/companion.db`), así que las charlas largas se apoyan en el RAG híbrido para recuperar lo relevante sin meter toda la conversación en el prompt (que en modelos de 0.8–1.2B en CPU sería lentísimo y empeoraría la coherencia).

![Selector de modelo de IA en el engranaje de Ajustes](docs/images/features/f30-ai-model-selector.png)

![Memoria RAG híbrida (vector + léxico) con filtros y búsqueda](docs/images/features/f20-rag-memory.png)

## 🤝 Mejor amigo: lo que hace a Cozmo un compañero

- **Vínculo persistente:** la tarjeta **🤝 Cozmo y tú** muestra días juntos, charlas, cosas que recuerda, lugares, último tema y recordatorios pendientes (`status.friendship`). «¿Qué sabes de mí?» añade cuántos días lleváis y cuántas veces habéis hablado. El prompt del LLM incluye la relación de amistad, y si llevabas ≥6 h sin hablarle te recibe con calidez y pregunta cómo has estado.
- **Apoyo emocional de verdad:** `is_user_down()` detecta tristeza, estrés, soledad, enfermedad o mal día (ES/EN, con negaciones como «no estoy triste» excluidas). En ese modo Cozmo baja el tono, pasa a ánimo triste/empático, recibe una regla **FRIEND SUPPORT MODE** en el prompt (sin insultos ni humor a costa del usuario) y, si el LLM no está disponible, usa frases curadas de apoyo. Si el modo desatado estaba con rencor, lo perdona al momento.
- **Recordatorios de amigo:** `recuérdame ...` / `remind me ...` con hora relativa (`en 10 minutos`, `in 2 hours`), `mañana`/`tomorrow` (9:00), `esta tarde` (17:00), `esta noche` (20:30), `en un rato` (30 min), `luego` (1 h); si no dices cuándo, en 1 hora. Se guardan en la tabla `reminders` de SQLite y un chequeo cada 2 s en el bucle de estado los dispara por chat y voz (⏰). `¿qué recordatorios tengo?` / `what reminders do I have?` lista los pendientes. En sesión twin quedan aislados como el resto de la memoria.

![Tarjeta Cozmo y tú: amistad, retos y accesos](docs/images/features/f22-best-friend.png)

## 📰 Modo noticias IT

Di **«noticias de tecnología»**, **«léeme las noticias de IT»**, **«modo noticias»**, **«tech news»** o pulsa el chip **📰 Noticias IT** del panel. `companion/news.py` descarga en paralelo (solo stdlib: `urllib` + `ElementTree`) varios feeds RSS/Atom, parsea títulos/fuente/enlace, quita el sufijo duplicado de Google News, deduplica por título normalizado y los intercala para que haya variedad de fuentes. Cozmo lee los 5 primeros con su estilo (intro/outro ácidos en modo Desatado o amables en el resto), los guarda en memoria y registra los enlaces en el log del panel. Si no hay internet o todos los feeds fallan, avisa con una frase graciosa; si había caché reciente (10 min) la reutiliza. En sesión twin funciona igual (usa el internet del PC) y la memoria/recordatorios siguen aislados.

![Cómo funciona el modo noticias IT](docs/images/features/f25-it-news.png)

## 🔥 Modo desatado — Cozmo Hijo de Puta (Fase 0: prompt + temperatura, sin cirugía de pesos)

Es la **personalidad por defecto**: un cabrón políticamente incorrecto tipo **Ted el oso**, nada tierno. En el selector aparece como **Cozmo Hijo de Puta 🔥 (políticamente incorrecto)** (`unleashed`). ¿No lo quieres así? Cambia a cualquiera de las ocho personalidades tiernas en el paso **🎙️ Voz y personalidad** del asistente o en **⚙️ Ajustes → 🎭 Personalidad de Cozmo** del panel (ambos muestran el mismo chiste en todas para comparar); también con `--personality default` o `COZMO_PERSONALITY=default`. El prompt del LLM (temperatura 1.05, top_p 0.95) pide groserías con ritmo, humor negro y de tabú —política, religión, terapia, lobotomías, funerales, muerte, vida del usuario—, burlas afiladas y cero disculpas: si el usuario dice una grosería, la devuelve **amplificada** (nivel *hijueputa* / *motherfucker*) con remate cómico. Las réplicas curadas ante insultos escalan igual por nivel (leve → grosería → severa) solo con esta personalidad. Tras un insulto **Cozmo se queda con el rencor y «dos piedras en la mano»**: sigue insultando y contestando con hostilidad en los turnos siguientes aunque le hables con cariño, hasta que el usuario dice algo que le hace cambiar de opinión (disculpa sincera, «lo siento», «eres el mejor», «te quiero», «toma las piedras»…; las negaciones como «no te pido perdón» no cuentan). Entonces suelta una frase de perdón, pasa a ánimo feliz y vuelve a su actitud normal. Este rencor es curado (no depende del LLM) y se limpia al cambiar de personalidad, de modo robot o al descartar/aceptar la sesión twin. El resto de personalidades (Cozmo Tierno, Ted cariñoso, Pirata, Sabio, Bromista, Anime, Melancólico, Bebé) son **tiernas**: sin groserías, sin humor ofensivo, y si las insultas se ponen tristes y responden con dulzura. Límites duros del modo desatado: sin racismo ni burlas/insultos contra personas negras o cualquier grupo étnico/racial, sin discurso de odio ni insultos a rasgos protegidos, sin amenazas reales ni descripciones sexuales gráficas; todo lo demás es terreno de juego.

Para tener un modelo Ollama independiente con la misma persona grabada en su Modelfile:

```powershell
python tools/create_acid_model.py --base qwen3.5:0.8B --name qwen-acido
```

Luego elige `qwen-acido` en el selector **IA**. Importante: el panel web siempre manda su propio system prompt, así que lo que realmente manda es el **selector de personalidad**; el Modelfile sirve para `ollama run qwen-acido` y otros clientes.

Medido en esta CPU (4 núcleos, sin GPU):

| Modelo | Latencia | Veredicto |
|---|---|---|
| `qwen-acido` / `qwen3.5:0.8B` | ~3–12 s en caliente (según largo del prompt) | **Mejor equilibrio actual en esta CPU**: rápido, con actitud y Q8_0; para frases cortas va bien, en respuestas largas aún divaga a veces. |
| `qwen3.5:4b` | ~30–60+ s | Más coherente y agresivo, pero demasiado lento para voz en CPU. |
| `lfm2-1.2b` | ~5–10 s en caliente / 22–44 s en chat real con RAG | Alternativa en español; con el prompt ácido largo se lía más y es menos constante. |

**Prueba con el prompt nuevo (esta máquina, CPU):** el prompt de la personalidad Desatada se recortó de ~5.600 a ~3.200 caracteres (y el sistema completo a ~4.100) para aliviar a los modelos pequeños; `qwen-acido` (base `qwen3.5:0.8B`) responde en caliente en ~7–11 s con el prompt nuevo, con actitud; `lfm2-1.2b` en caliente ~5–10 s pero en el chat real con RAG tardó 22–44 s y salió incoherente. Por eso el **perfil recomendado prefiere `qwen-acido` / `qwen3.5:0.8B`** y las réplicas de **insulto, rencor («dos piedras en la mano») y perdón son curadas**: funcionan al instante aunque el LLM falle o esté apagado. Además las llamadas a Ollama envían `keep_alive: 30m` para mantener el modelo cargado y evitar arranques en frío. Para charlas largas, el contexto se apoya en los últimos 4 turnos + RAG semántico/léxico (ver arriba).

**Conclusión:** el prompt + temperatura basta para cambiar el tono, pero no hace más listo a un modelo minúsculo. Si más adelante queremos una persona permanentemente más fuerte, el siguiente paso es la cirugía de pesos con **Heretic**, pero partiendo de una base que ya hable español coherente, no del 0.8B.

Reproduce las medidas con:

```powershell
python tools/acid_benchmark.py --models qwen3.5:0.8B lfm2-1.2b qwen3.5:4b
```

![Personalidades: el mismo chiste en cada una](docs/images/features/f08-personalities.png)

## 🎓 Memoria facial (por persona)

1. Ponte frente a Cozmo, con la cara iluminada de frente (a contraluz el Haar/LBPH sufre).
2. Di *«Cozmo, mira a la gente»* (o activa las caras en vivo 👤): si no te conoce, te saluda y te pregunta *«¿Cómo te llamas?»*, y escucha.
3. Responde con tu nombre (*«Me llamo Alejo»*). Cozmo **repite el nombre que escuchó, pide confirmación dos veces** (*«¿Seguro, seguro?»*) **y escucha** — oirás un **pitido del PC** cuando empiece a escuchar; al segundo *sí* se burla de tu nombre con una broma original y luego **te guía con poses divertidas** — cara normal, sonrisa grande, cara seria, giros leves a izquierda/derecha, sombrero/gorra/gafas si tienes, y una toma más cerca — guardando varias variantes (suena un **click de cámara** cada vez que captura una pose) para reconocerte otro día con otra ropa.
4. A partir de ahí, el escaneo y la vista de caras en vivo te saludan **por tu nombre**, variando la frase cada vez (nunca la misma dos veces seguidas) y continúan desde el último tono: a los amigos, cumplido + *«la última vez me hablaste de X… ¿cómo va eso?»*; a los rivales (insultos), respuesta mordaz de continuación. Cada charla contigo actualiza el tono/tema guardado en SQLite.
5. Olvida a una persona con 🗑️ junto a su nombre, o bórralo todo con **Borrar memoria** (también borra las muestras). El registro siempre es explícito; nada se sube a ningún servidor. El botón 🎓 sigue haciendo una captura frontal rápida sin el tour de poses.

Usa `cv2.face` (LBPH), que trae el paquete `opencv-contrib-python-headless<5` de `requirements.txt`. Si un `opencv-python` 5.x suelto lo sombrea, los controles 🎓 quedan ocultos y todo lo demás sigue funcionando: desinstala el paquete 5.x (`pip uninstall opencv-python`) y reinstala los requirements.

![Cómo funciona la memoria facial](docs/images/features/f13-face-memory.png)

## 🔋 Cuidado de la batería

Cozmo usa una celda LiPo pequeña. La app reduce el consumo innecesario automáticamente:

- **Cámara auto-off**: si nadie tiene abierto el panel web durante 8 s (y no hay grabación ni detección de caras), la cámara se apaga.
- **La vigilancia por cámara del modo libre va por ráfagas**: Cozmo no tiene sensor de proximidad, así que en modo mascota/libre la cámara solo despierta en ráfagas cortas (por defecto **4 s cada 20 s**, `COZMO_WATCH_BURST_SECS` / `COZMO_WATCH_INTERVAL_SECS`) y al instante si alguien lo acaricia, lo levanta o le habla (micrófono del PC) — así nota a las personas sin transmitir video todo el tiempo (la cámara encendida medida gasta ~2× el reposo; las ráfagas usan esa fracción del tiempo).
- **Stream de animaciones en reposo**: pycozmo envía paquetes de pantalla/audio a 30 fps indefinidamente. Tras 3 s sin voz ni animaciones, el stream se desactiva; se reactiva solo cuando hace falta.
- **Generador de cara procedural desactivado**: no lo necesitamos; evita CPU y refresco extra de pantalla.
- **Desconexión automática**: sin clientes web, sin modo mascota, sin grabación y sin wake-word durante **10 min**, se cierra la conexión para que el robot duerma (`COZMO_IDLE_DISCONNECT_MIN`).
- **Log de batería**: cada 30 s la app añade voltaje, porcentaje, carga, cámara, stream de animaciones, emoción y clientes a `data/battery_log.csv`. Sirve para ver qué actividad coincide con cada caída.
- **El LLM no es la batería del robot**: Ollama corre en el PC; Cozmo solo espera mientras piensa. Lo que gasta de verdad es la cámara, el stream de pantalla/audio a 30 fps, el WiFi y los giros de motor.
- **Nada de giros fuertes sobre el cargador**: el cargador no siempre cubre los picos de motor, así que un barrido de 360° estando atracado puede *descargar* la batería. Por eso el escaneo social en el cargador es solo de cabeza.
- **Protección de batería baja**: por debajo de **3.5 V** apaga cámara/animaciones, detiene el modo mascota, baja la cabeza y apaga luces. Por debajo de 3.6 V avisa por voz.
- **Porcentaje de batería** (estimado 3.4–4.2 V) en la barra superior, con píldora roja si está baja.
- **Resolución de cámara**: `COZMO_CAMERA_RESOLUTION=qqvga` reduce ~4× el ancho de banda/energía de la cámara.

Consejos prácticos: carga alrededor de 3.6-3.7 V, evita descargas profundas y el calor, no lo dejes cargando en un sitio caliente, usa `qqvga` si solo quieres echar un vistazo y guárdalo al ~50 % si no lo usas durante semanas. La cámara en streaming y las animaciones largas son lo que más gasta; las reglas de reposo y auto-apagado son las que más autonomía extra dan.

**Medido en esta unidad** (firmware DEV 2458): idle conectado **0.012 V/min** (0.005 V/min tras el sag inicial), cámara en streaming **0.020 V/min** (~2× el idle). El LLM corre en el PC, así que no cuenta para el consumo del robot. La celda es de 2016 y marca ~3.94 V tras carga completa (una LiPo sana estaría en 4.1-4.2 V); si la autonomía sigue siendo corta, cambiar la batería es la palanca que queda.

![Cómo funciona el cuidado de la batería](docs/images/features/f28-battery-care.png)

## 🎮 Comandos de voz / texto

| Español | English | Acción |
|---|---|---|
| `cozmo avanza 2` | `cozmo forward 2` | Avanzar N segundos |
| `atrás` | `backward` | Retroceder |
| `izquierda 45` | `left 45` | Girar N grados |
| `baila` | `dance` | Bailar |
| `mira` / `explora` | `look around` | Mirar alrededor |
| `mira a la gente` | `look at people` | Escanear caras/sonrisas y saludar o soltar una pulla |
| `sal del cargador` | `leave the charger` | Explicar que no puede salir solo de la base |
| `foto` | `photo` | Tomar foto |
| `di hola mundo` | `say hello` | Hablar (TTS) |
| `luces rojas` | `lights red` | Cambiar luces |
| `duerme` | `sleep` | Cabeza abajo, luces off |
| `feliz` / `triste` | `happy` / `sad` | Cambiar emoción |
| `cómo estás` | `how are you` | Reportar ánimo |
| `sube brazo` | `lift up` | Brazo arriba/abajo |
| `cabeza arriba` | `head up` | Cabeza arriba/abajo |

Los números también valen como palabra: *"avanza dos"*, *"gira tres"*. Si el texto **no es un comando**, se envía al LLM cuando Ollama está disponible.

![Comandos de voz y texto con chips](docs/images/features/f16-offline-commands.png)

## 📁 Estructura del proyecto

```
cozmo-companion/
├── run.py                  # lanzador CLI
├── requirements.txt
├── requirements-dev.txt    # dependencias solo para tests (pytest/httpx) — la suite no necesita robot/Ollama/micro
├── README.md               # English
├── README.es.md            # Español
├── photos/                 # fotos capturadas (git-ignored)
├── recordings/             # videos grabados (git-ignored)
├── models/                 # modelos Vosk opcionales (git-ignored)
├── data/                   # memoria SQLite + caché TTS (git-ignored)
├── tests/                  # comandos, emociones/insultos, fallback de puerto, visión, smoke del servidor
└── companion/
    ├── __init__.py
    ├── config.py
    ├── robot.py
    ├── server.py
    ├── emotions.py
    ├── llm.py
    ├── embeddings.py
    ├── memory.py
    ├── settings.py
    ├── sim_robot.py
    ├── pet_mode.py
    ├── perception.py
    ├── recorder.py
    ├── stt.py
    ├── tts.py
    ├── face.py
    ├── commands.py
    └── static/
        ├── index.html
        ├── dev.html
        ├── style.css
        ├── app.js
        └── dev.js
```

## 🚨 Estados de error (con foto)

![Robot sin conexión](docs/images/offline.png)

- **Píldora roja «Desconectado» + botón «Conectar»** (arriba): el robot aún no está conectado. Une el PC a la WiFi de Cozmo (`Cozmo_XXXXXX`, SSID oculto — el robot muestra la PSK moviendo el brazo), confirma que está despierto en el cargador con batería suficiente y pulsa **Conectar**.
- **Controles en gris**: misma causa — los botones de movimiento/cámara solo se activan tras conectar (mira la captura del tour).
- **«Ollama no responde» en el LOG**: arranca Ollama (`ollama serve`) y descarga un modelo; el selector **IA** cambia de modelo sin reiniciar.
- **Batería baja**: la píldora de batería se pone roja bajo el 20 % y la tarjeta muestra el estado; pon a Cozmo en el cargador (limpia los contactos — `data/battery_log.csv` muestra `on_charger=0` si no hay contacto).

## 🔧 Troubleshooting

| Problema | Solución |
|---|---|
| *"127.0.0.1:8000 muestra 404 / otra app"* | El puerto 8000 está ocupado (a menudo **Docker/WSL** en IPv6 `::1`: entonces `localhost:8000` golpea Docker mientras la app usa IPv4). `run.py` ahora lo detecta y arranca en el siguiente puerto libre imprimiendo la URL real; o elige uno tú: `python run.py --port 8011` → `http://127.0.0.1:8011/` (`netstat -ano \| findstr :8000` muestra quién ocupa el 8000) |
| *"No se pudo conectar"* | Verifica que el PC está en la WiFi de Cozmo (puede estar oculta; usa la PSK que muestra el robot). Npcap **no** hace falta. |
| *"Ollama no responde"* | `ollama serve` + `ollama pull phi3` |
| El botón 🎤 no aparece | Falta modelo Vosk o PyAudio — revisa el banner de arranque |
| Las animaciones no se reproducen | Ejecuta `pycozmo_resources.py download`; la UI avisa si faltan recursos |
| Cozmo no habla | Windows/Linux usan SAPI/espeak; instala `pyttsx3` si hace falta. Sube el volumen con `COZMO_VOLUME=65535` |
| La voz se corta o va muy rápida | Elige el preset **Normal** o una voz más lenta |
| No reacciona al cogerlo o al borde | Algunos eventos dependen del firmware; activa logs DEBUG |
| No detecta las caricias | El sensor del lomo es de hardware v1.5+; ajusta `COZMO_TOUCH_THRESHOLD` o ponlo a `0` |
| La batería baja aunque esté en la base | Revisa/limpia los contactos y que quede bien asentado: `data/battery_log.csv` muestra `on_charger=0` si no hay contacto. El LLM corre en el PC, no gasta batería del robot |
| Quiero medir el consumo | Deja `data/battery_log.csv` corriendo; apunta voltaje, cámara, stream y emoción cada 30 s |
| La posición del brazo parecía errónea | El firmware 2458 reporta el ángulo del brazo en radianes en el campo `lift_height_mm`; el wrapper lo detecta y convierte |
| Emojis rotos en la consola Windows | Ya gestionado: `run.py` reconfigura stdout a UTF-8 |
| Giro impreciso | Calibra `TURN_DEG_PER_SEC = 130` en `robot.py` |
| La voz suena rara en español | Limitación de la voz del PC (no es la voz original de Cozmo) |

## ⚠️ Notas sobre pycozmo

- **No tiene TTS** (solo `play_audio`); Cozmo Companion aporta el TTS offline.
- **Los triggers `AnimFaceAnimation` no están implementados** (TODO en pycozmo), así que muchas expresiones faciales con nombre del firmware no se pueden reproducir.
- **Unidades del brazo**: el firmware 2458 reporta el *ángulo en radianes* en el campo `lift_height_mm`. El wrapper lo detecta y convierte a 0–100 %.
- **No hay navegación al cargador**, pero **sí** se detecta si está encima y si está cargando. Las coordenadas de pose usan el origen fijado al conectar/dejar al robot en el suelo: se reinician al levantarlo y volver a apoyarlo, así que las poses «casa» marcadas valen por sesión.
- **pycozmo descarta el audio de las animaciones** (`anim.py` tiene un `# TODO` para los keyframes `AnimRobotAudio`), así que los clips suenan solo por el movimiento de motores/cabeza.
- El sensor táctil del lomo solo existe en hardware v1.5+ y su calibración es experimental.
- La detección Haar base no incluye nombres; `companion/faces.py` añade reconocimiento nominal LBPH local (`cv2.face`, del paquete opencv-contrib de `requirements.txt`) solo con registro explícito.

## 🗺️ Roadmap

- [x] ~~Modo mascota autónomo~~ — v1.1.0
- [x] ~~Memoria persistente de conversaciones (SQLite)~~ — v1.1.0
- [x] ~~Grabación de video~~ — v1.2.0
- [x] ~~Detección de caras con la cámara~~ — v1.2.0
- [x] ~~Wake-word ("Cozmo")~~ — v1.2.0
- [x] ~~Posiciones reales de cabeza/brazo, luces y animaciones~~ — v1.3.0
- [x] ~~Eventos físicos: levantado, caída, borde, cargador, orientación~~ — v1.3.0
- [x] ~~Caricias con el sensor del lomo + telemetría en vivo~~ — v1.3.0
- [x] ~~LLM `/api/chat` con historial real de mensajes~~ — v1.3.0
- [x] ~~Selección/presets de voz, expresiones de ojos, cuidado de batería~~ — v1.3.0
- [x] ~~Caras procedurales en el OLED según la emoción~~ — 14 expresiones dibujadas con PIL en `companion/face.py`; un cambio de emoción repinta luces + ojos al instante (`server._on_emotion_change`)
- [x] ~~Cubo LightCube interactivo: luces y toques~~ — conexión BLE, `set_cube_lights` y eventos de toque (`robot.connect_cube` / `wait_cube_tap`, juego Quick Tap)
- [ ] Batería / lecturas del acelerómetro del LightCube (el stream de acelerómetro se activa por BLE, pero pycozmo no expone batería del cubo y la app aún no muestra los valores)
- [x] ~~`go_to_pose` ("vuelve a casa")~~ — segmentos de ruta del firmware vía pycozmo (`Robot.go_to_pose`, tope de seguridad de 800 mm por salto), 📍 marcar pose / 🏠 volver en la tarjeta de Movimiento, chip de pose en vivo (x/y/°)
- [x] ~~Volver al cargador~~ — pose registrada estando acoplado + punto de staging + reversa ciega sobre los contactos (`Robot.dock_reverse`), manual con 🏠 y autónomo con batería baja sostenida; solo en sesiones del mismo origen (pycozmo no reconoce el marcador del cargador)
- [ ] Mapa visual de posición / rastro (la telemetría de pose ya llega en vivo; falta dibujar el mapa)
- [x] ~~Audio de las animaciones en el gemelo y por los altavoces del PC en hardware~~ — `sim_audio.py` + Web Audio; `Robot.play_anim` emite los mismos clips enriquecidos que el twin para que el Cozmo físico también suene por el PC (el altavoz del robot sigue sin recibir `AnimRobotAudio` porque pycozmo lo ignora)
- [x] ~~Detección de objetos genérica (YOLO/DNN)~~ — YOLOv8 ONNX bajo demanda vía OpenCV DNN (`ObjectDetector` en `companion/perception.py`, botón 🔎 en la tarjeta de cámara); el instalador descarga el modelo, nunca va empaquetado
- [x] ~~Reconocimiento de caras con nombres~~ — LBPH local (`companion/faces.py`, `cv2.face` del paquete opencv-contrib de `requirements.txt`); solo con registro explícito, muestras en `data/faces/`, nada sale del PC
- [x] ~~Triggers automáticos de eventos~~ — `COZMO_WEBHOOK_URL` envía por POST los eventos de la vida de Cozmo (cara vista, insulto, cubo encontrado, puntuación Quick Tap, batería baja) y el diario del panel guarda el mismo registro en la app

## 🙏 Créditos

- [pycozmo](https://github.com/zayfod/pycozmo) — la magia de la conexión directa.
- [Cozmo Voice Commands](https://github.com/rizal72/Cozmo-Voice-Commands) de Riccardo Sallusti — base conceptual, personalidades y calibraciones.
- [Vosk](https://alphacephei.com/vosk/) — STT offline. [Ollama](https://ollama.com) — LLM local.

Hecho con ❤️ en **Colombia 🇨🇴** — aquí hablamos español, y el robot también.

## Licencia

GPL v3 (derivado de Cozmo Voice Commands).
