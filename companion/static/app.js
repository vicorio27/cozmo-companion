/* Cozmo Companion — WebSocket client */
"use strict";

const $ = (id) => document.getElementById(id);

/* ---------------- i18n ---------------- */
const I18N = {
  es: {
    offline: "Desconectado", connected: "Conectado", connecting: "Conectando...",
    robot_connected: "Robot conectado", robot_offline: "Sin robot", robot_connecting: "Conectando…",
    robot_no_heartbeat: "Sin latido hace",
    onboard_steps: "1) Conecta el PC a la WiFi de Cozmo · 2) Pulsa «Conectar» arriba · 3) ¡A jugar! 🎉",
    ob_step1: "📶 Conecta el PC a la WiFi de Cozmo",
    ob_step2: "🔵 Pulsa «Conectar»",
    ob_step3: "🎉 ¡A jugar!",
    wake_label: "Wake «Cozmo»", wake_title: "Wake-word: di «Cozmo» y habla",
    adv_settings: "⚙️ Voz del PC, modelo IA y personalidad",
    cmd_send_title: "Ejecutar comando",
    sec_talk_title: "🎤 Hablar (voz)", sec_write_title: "✍️ Escribirle", sec_cmd_title: "⌨️ Órdenes",
    conv_mode_caption: "¿Cómo te escucha?", conv_pause_label: "⏱ Pausa en Libre",
    talk_listen_now: "🎤 Escuchar ahora", talk_stop: "⏹ Parar de escuchar", talk_wake_active: "🗣️ Wake «Cozmo» activo",
    stop_speaking: "⏹ Callar a Cozmo",
    voice_mode: "Modo conversación", voice_exit: "✕ Volver al panel",
    voice_hint: "Modo conversación envolvente · Esc para salir",
    voice_state_idle: "Toca el micrófono para hablar",
    voice_state_listening: "Te escucho…",
    voice_state_speaking: "Cozmo está hablando…",
    voice_state_thinking: "Pensando…",
    voice_state_wake: "Di «Cozmo…» y habla",
    voice_state_error: "No se pudo activar el micrófono",
    skip_to_content: "Saltar al contenido",
    anim_select_aria: "Animación", chat_input_aria: "Escribirle a Cozmo",
    cmd_input_aria: "Orden para Cozmo", rag_search_aria: "Buscar en la memoria",
    bj_open_btn: "🃏 Blackjack",
    bj_title: "Blackjack con Cozmo", bj_sub: "Cartas virtuales o reales en el suelo",
    bj_close: "✕ Cerrar", bj_chips: "fichas", bj_wins: "ganadas", bj_losses: "perdidas", bj_streak: "racha",
    bj_dealer: "Cozmo (dealer)", bj_player: "Tú",
    bj_new: "🃏 Nueva mano", bj_hit: "➕ Pedir carta", bj_stand: "✋ Me planto", bj_reset: "↺ Reiniciar récords",
    bj_real_title: "📷 Cartas reales en el suelo",
    bj_real_hint: "Pon tus cartas boca arriba cerca de Cozmo y pulsa Escanear. Puedes corregir el rango antes de usarlas.",
    bj_scan: "📷 Escanear cartas",
    bj_scanning: "Mirando las cartas del suelo… (puede tardar unos segundos)",
    bj_scan_done: "Cartas detectadas. Corrige el rango si hace falta y elige qué hacer.",
    bj_scan_no_cards: "No he detectado cartas. Colócalas boca arriba y cerca de Cozmo, o añádelas a mano.",
    bj_scan_no_robot: "Conecta a Cozmo o usa el twin para escanear cartas.",
    bj_scan_no_frame: "No pude capturar la cámara; prueba otra vez.",
    bj_scan_error: "No se pudo leer la cámara.",
    bj_add_card: "➕ Añadir carta a mano", bj_use_cards: "🖐️ Usar como mi mano",
    bj_choose_best: "🧠 Que Cozmo elija la mejor",
    bj_challenges: "🏆 Retos",
    bj_no_cards: "Aún no hay cartas detectadas; escanea el suelo o añádelas a mano.",
    bj_idle_msg: "Pulsa «Nueva mano» para jugar. También puedes poner cartas reales en el suelo y escanearlas.",
    bj_need_cards: "Añade al menos una carta para continuar.",
    bj_hidden: "?",
    bj_ch_first_hand: "Primera mano — juega tu primera mano",
    bj_ch_blackjack: "Blackjack natural — 21 con dos cartas",
    bj_ch_streak3: "En racha — gana 3 manos seguidas",
    bj_ch_real_cards: "Cartas de verdad — juega con cartas escaneadas",
    bj_ch_smart_choice: "Cerebro de blackjack — deja que Cozmo elija la mejor",
    bj_ch_floor_master: "Mano de dealer — gana tras elegir Cozmo",
    voice_label: "🔊 Voz del PC (así suena Cozmo)", personality_label: "🎭 Personalidad de Cozmo",
    talk_hint_idle: "🎤 Modo Por botón: pulsa 🎤 Hablar, espera la campanita 🔔 y habla. Una pulsación por turno.",
    talk_hint_listening: "🔴 Escuchando… habla ahora y haz una pausa al terminar la frase.",
    talk_hint_free: "🆓 Modo Libre: no tienes que tocar nada. Cozmo escucha solo tras su pausa — habla cuando suene el pitido.",
    talk_hint_keyword: "🔑 Por palabra clave: habla de corrido y termina cada turno con «cambio» — ahí sabe que es su turno. Di «salir» para volver al botón.",
    talk_hint_wake: "🗣️ Wake «Cozmo» activo: di «Cozmo…» y habla. El botón Hablar está desactivado en este modo.",
    wizard_restart: "🧙 Repetir asistente de configuración", help_label: "❓ Ayuda",
    phone_mic: "📱 Micrófono del celular", phone_mic_stop: "⏹ Enviar y parar",
    phone_mic_sent: "📱 Audio del celular enviado", phone_mic_error: "📱 Micrófono no disponible (¿HTTPS?)",
    wizard_kicker: "🧙 Asistente de configuración",
    cam_empty: "Sin imagen: conecta el robot y pulsa Activar",
    photo_title: "Tomar foto", record_title: "Grabar video", faces_title: "Detección de caras en vivo",
    objects_title: "Detectar objetos (YOLO)", objects_none: "🔎 Sin objetos detectados",
    chat_welcome: "¡Hola! Escríbeme o pulsa 🎤 Hablar: charlamos de lo que quieras o pregúntame «¿qué sabes de mí?».",
    conv_label: "Conversar", conv_button: "🎤 Por botón", conv_free: "🆓 Libre", conv_keyword: "🔑 Por palabra", insult_dict_btn: "🤬 Palabras que reconoce",
    modes_bar_title: "🎛️ Modos", mode_conv_short: "Conversación", mode_search: "Búsqueda", mode_game_short: "Juego/cubos",
    conv_short_button: "Por botón", conv_short_free: "Libre", conv_short_keyword: "Palabra clave",
    mode_on: "ACTIVO", mode_off: "apagado", mode_ready: "listo",
    conv_title: "Modo de conversación", conv_pause_title: "Pausa tras hablar Cozmo (modo libre)",
    connect: "Conectar", disconnect: "Desconectar",
    camera: "Cámara", cam_on: "Activar", cam_off: "Apagar",
    movement: "Movimiento", drive_hint: "Mantén pulsado o usa WASD / flechas",
    gamepad_none: "🎮 Xbox: conecta el mando y pulsa un botón",
    gamepad_ready: "🎮 Xbox listo: mantén LB para conducir",
    gamepad_active: "🎮 Xbox activo (LB pulsado)",
    gamepad_unsupported: "🎮 Este navegador no admite mandos",
    lift: "Brazo", head: "Cabeza", dance: "Bailar", look: "Explorar", lights: "Luces", sing: "Cantar",
    chat: "Conversación", chat_ph: "Escríbele algo a Cozmo...",
    cmd_ph: "Comando: «cozmo avanza 2», «baila»...",
    cmd_help_title: "📋 Comandos que puedes decir — toca uno para usarlo:",
    emotions: "Emociones", listening: "Escuchando...", pet: "Mascota",
    boredom_label: "Aburrimiento",
    friend_title: "🤝 Cozmo y tú", friend_badge: "💛 Mejor amigo",
    friend_days: "días juntos", friend_chats: "charlas",
    friend_facts: "cosas que recuerda", friend_places: "lugares",
    friend_no_topic: "Todavía no hemos hablado mucho; cuéntame algo de ti.",
    friend_reminders_none: "⏰ Sin recordatorios pendientes",
    friend_news_btn: "📰 Noticias IT", friend_reminders_btn: "⏰ Recordatorios",
    friend_hint: "Pídele «recuérdame ...» y Cozmo te lo recordará; dile «recuerda que ...» y lo guardará para siempre.",
    talk: "🎤 Hablar con Cozmo",
    narrate: "Narrar",
    pet_hint: "🐾 Mascota autónoma: actúa solo cada 10–25 s, explora, narra lo que ve, te escucha con «Cozmo…», busca objetos o personas («busca una taza», «busca a Alejo»), recuerda dónde los vio, tiene rutinas por hora/batería y juega con cubos. (Esto no es el modo de conversación Libre.)",
    voice_title: "Voz del PC (TTS)", voice_preset_title: "Tipo de voz",
    voice_test_title: "Probar voz", voice_auto: "Automática (idioma)",
    anim_none: "— sin animaciones —", anim_assets_missing: "Faltan recursos de pycozmo",
    anim_play_title: "Reproducir animación", anim_refresh_title: "Recargar lista",
    anim_group_face: "👁️ Ojos / cara", anim_group_all: "Todas las animaciones",
    face_label: "Ojos", face_title: "Expresión de ojos (el color azul es fijo del panel)",
    tele_charging: "Cargando", tele_picked: "En el aire", tele_cube: "Con cubo",
    pose_label: "Pose", mark_pose_title: "Fijar la pose actual como casa (📍)", goto_pose_title: "Ir a la pose X/Y (mm)", go_home_title: "Volver a la pose marcada (🏠)", go_home_base_title: "Volver a mi base (¡estaba en el cargador!) (🏠)",
    tele_cliff: "Borde", tele_tilted: "Del revés",
    model_label: "🧠 Modelo de IA", model_title: "Modelo de IA (Ollama)",
    model_refresh: "Recargar modelos",
    battery_title: "Batería", battery_hint: "Voltaje registrado cada 30 s (últimas muestras).",
    battery_charging: "Cargando", battery_on_base: "En la base", battery_unplugged: "Sin cargador",
    learn_face_title: "Aprender mi cara (memoria por persona)",
    forget_face_title: "Olvidar la cara seleccionada",
    photos_title: "Fotos de Cozmo",
    cubes_title: "🧱 Cubos", cube_search: "Buscar cubo", cube_approach: "Acercarse",
    cube_push: "Empujar", cube_pickup: "Levantar", cube_play: "¡A jugar con el cubo!",
    cube_line: "En línea", cube_bring: "Traer", cube_stack: "Apilar", cube_nolights: "Sin luces",
    cube_state_unknown: "Sin cubo visto", cube_state_seen: "Cubo visto hace", cube_state_carrying: "🧱 ¡En pinzas!",
    cube_game: "⚡ Quick Tap",
    diary_title: "📖 Diario de Cozmo", diary_refresh: "Recargar diario",
    diary_empty: "Todavía sin recuerdos: habla con Cozmo y quedarán aquí.",
    pet_activity_title: "🐾 Actividad de la mascota", pet_activity_refresh: "Recargar actividad",
    pet_activity_empty: "Todavía sin actividad: activa 🐾 Mascota y aquí verás lo que ve y hace.",
    pet_activity_searching: "🕵️ Buscando",
    rag_title: "🧠 Memoria RAG de Cozmo", rag_refresh: "Recargar memoria RAG",
    rag_empty: "Todavía sin recuerdos RAG: charla con Cozmo o pídele «recuerda que ...».",
    rag_all: "Todo", rag_conversation: "Charlas", rag_fact: "Datos", rag_place: "Lugares",
    rag_search_ph: "Buscar en la memoria (semántico)...",
    rag_backend_label: "Backend", rag_records_label: "recuerdos",
    rag_local_hash: "embedding local (conceptos + n-gramas, sin descargas)", rag_ollama: "Ollama embeddings",
    rag_kind_conversation: "Charla", rag_kind_fact: "Dato", rag_kind_place: "Lugar",
    sim_title: "🧪 Gemelo lógico", sim_hint: "Copia software del hardware de Cozmo: prueba aquí los cambios antes de bajarlos al robot físico. Movimiento, cámara, voz audible por los altavoces del PC, micrófono, mascota y modos funcionan igual que con el Cozmo real.",
    sim_on_charger: "🔌 En cargador", sim_off_charger: "🧲 Fuera del cargador", sim_pet: "Acariciar",
    sim_pickup: "⬆️ Levantar", sim_putdown: "⬇️ Apoyar", sim_cliff_on: "⚠️ Borde", sim_cliff_off: "✅ Quitar borde",
    sim_cube: "Cubo presente", sim_reset: "♻️ Reiniciar twin",
    sim_charger: "en cargador", sim_floor: "en el suelo", sim_cube_yes: "cubo", sim_cube_no: "sin cubo",
    sim_audio_on: "voz audible por los altavoces del PC", sim_audio_off: "voz en modo silencioso",
    sim_face_title: "Cara OLED en vivo", sim_face_hint: "Cozmo 3D del gemelo: la cara es el mismo dibujo OLED del Cozmo real y el cuerpo sigue cabeza, brazo, luces, cubo y emociones. Pulsa una expresión para probarla.",
    sim_3d_hint: "🖱️ Arrastra para girar · rueda o pellizco para zoom · doble clic para reiniciar",
    sim_face_gallery_aria: "Expresiones faciales de Cozmo", sim_face_alt: "Cara OLED de Cozmo", sim_avatar_alt: "Cozmo 3D, gemelo lógico",
    house_title: "🏠 La casa de Cozmo",
    house_hint: "Cozmo construye su casa virtual él solo mientras habláis: empieza vacía, igual que su personalidad, y crece con lo que compartís tanto en el gemelo como con el Cozmo físico. El orden de construcción y el aspecto cambian según cómo se forja su personalidad y su alma adolescente. Aquí puedes verla en 3D, darle ideas o jugar con sus cosas: Cozmo reacciona con cara, voz y animación.",
    house_now_title: "Ahora mismo",
    house_advice_title: "Dale ideas para su casa",
    house_play_title: "Juega con sus cosas",
    house_parts_title: "Lo que ya tiene en casa",
    house_3d_pill: "Vista 3D de su casa",
    house_3d_aria: "Vista 3D de la casa de Cozmo y todo lo que ha conseguido",
    house_3d_hint: "Arrastra para girar · rueda para zoom · doble clic para centrar",
    house_3d_click: "Haz clic en sus cosas: puerta, neón, puf, cactus, cubos, tele…",
    house_3d_fullscreen: "⛶ Pantalla completa",
    house_3d_exit: "✕ Salir",
    house_3d_reset: "Centrar vista",
    house_3d_empty: "Su casa está completamente vacía, igual que su personalidad. Habla con Cozmo y la irá construyendo él solo con lo que hablemos.",
    house_3d_fallback: "No se pudo cargar la vista 3D en este navegador.",
    house_level: "Nivel", house_complete: "¡Casa completa!",
    house_advice_ph: "Dale una idea para su casa…", house_advice_aria: "Idea para la casa de Cozmo",
    house_advice_btn: "💡 Consejo",
    house_talk_btn: "💬 Hablar de su casa", house_home_btn: "🏠 Llamarle a casa",
    house_tip: "También cuenta en el chat: «pon una puerta…», «añade una lámpara…». Cada 2 ideas buenas construye la siguiente mejora en el orden forjado con tu personalidad; su alma adolescente cambia el aspecto de la casa y viaja con Cozmo al hardware: en el gemelo y en hardware, cada mejora o interacción le hace reaccionar.",
    house_ideas_title: "Ideas que le has dado", house_ideas_none: "Aún no le has dado ideas. ¡Cuéntale cómo mejorar su casa!",
    house_progress: "{p}/{n} ideas para «{name}»", house_maxed: "¡Mi casa está completa! Sigue dándome ideas para redecorar.",
    house_built_badge: "Hecho", house_stage_next: "Siguiente", house_stage_pending: "Pendiente",
    house_act_door: "Puerta", house_act_lamp: "Lámpara", house_act_window: "Ventana",
    house_act_books: "Leer", house_act_cushion: "Puf", house_act_plant: "Regar cactus", house_act_fairy: "Neón",
    house_act_cubes: "Cubos", house_act_gamer: "Consola",
    house_locked_title: "Aún no construido: consigue «{name}»",
    house_state_on: "ON", house_state_off: "OFF",
    house_chip_1: "Pon una puerta de acero con felpudo KEEP OUT", house_chip_2: "Una ventana con tormenta y cortinas negras",
    house_chip_3: "Una lámpara de taller con jaula metálica", house_chip_4: "Una alfombra negra con estantería y libros",
    house_chip_5: "Un cactus con espinas en maceta de acero", house_chip_6: "Neón rojo y un póster de calavera",
    house_chip_7: "Sus tres Power Cubes", house_chip_8: "Consola, pósters, monopatín y pesas",
    house_ask_text: "¿Cómo va tu casa, Cozmo? Cuéntame y te doy ideas.",
    house_empty_idea: "Escribe o elige una idea para su casa 💡",
    house_forge_blank: "🧠 Personalidad en blanco: habla con Cozmo y su casa empezará a crecer con lo que hablemos.",
    house_forge_quiz: "🧠 Personalidad lista para forjarse: {style}{interest}. Habla con Cozmo y empezará a construir su casa solo.",
    house_forge_line: "🧠 Forjada con {n} charlas · {style}{interest}",
    house_forge_line_one: "🧠 Forjada con 1 charla · {style}{interest}",
    house_forge_interest: "te va {interest}",
    house_plan_order: "🏗️ Orden forjado con tu personalidad: {list}",
    house_plan_done: "🏗️ Casa completa, forjada con tu personalidad",
    house_tier_rookie: "🏠 Casa ruda de garaje",
    house_tier_sassy: "🏠 Casa burlona: neón LED rojo y cartel «COZMO'S GARAGE»",
    house_tier_rebel: "🏠 Casa rebelde: altavoces y grafiti «RIOT»",
    house_tier_legend: "🏠 Casa legendaria: corona dorada y cartel «LEGEND»",
    profile_export_btn: "💾 Exportar perfil",
    profile_import_btn: "📥 Importar perfil",
    profile_import_btn_title: "Importar un perfil exportado (.json)",
    profile_export_ok: "💾 Perfil exportado como cozmo-user-profile.json",
    profile_import_ok: "📥 Perfil importado y casa reordenada según tu personalidad.",
    profile_import_err: "❌ No se pudo exportar o importar ese archivo de perfil.",
    profile_style_sarcastic: "Sarcástico y burlón",
    profile_style_gentle: "Cercano y cariñoso",
    profile_style_chaotic: "Caótico y bromista",
    profile_style_direct: "Directo y seco",
    profile_interest_gaming: "Videojuegos y tecnología",
    profile_interest_sport: "Deporte y acción",
    profile_interest_humor: "Chistes y memes",
    profile_interest_music: "Música y series",
    profile_interest_tech: "Trastear y construir",
    sandbox_title: "🧪 Mundo Twin · Modo Dios",
    sandbox_hint: "Esto es un mundo aparte: juega con Cozmo, su casa, su alma y tu perfil forjado todo lo que quieras antes de que despierte el Cozmo físico. Nada de lo que hagas aquí toca a Cozmo hasta que pulses «Aplicar a Cozmo»; si descartas, este mundo se borra sin dejar rastro.",
    sandbox_state_active: "🟡 AISLADO · Cozmo sigue dormido",
    sandbox_state_accepted: "✅ APLICADO A COZMO",
    sandbox_state_none: "🧪 SIN MUNDO ACTIVO",
    sandbox_accept: "✅ Aplicar a Cozmo (despertar)",
    sandbox_discard: "🗑️ Descartar mundo",
    sandbox_new: "🧪 Crear nuevo mundo twin",
    sandbox_go_hardware: "🔌 Ir a Cozmo hardware",
    sandbox_god_house: "🏠 Siguiente mejora",
    sandbox_god_soul: "🧬 Subir alma (+20 XP)",
    sandbox_quiz: "🎭 Editar personalidad",
    sandbox_god_hint: "⚡ Modo Dios: construye o sube el alma al instante para probar cómo evolucionan su casa y su carácter antes de aplicar los cambios a Cozmo.",
    sandbox_no_changes: "Mundo idéntico a Cozmo por ahora. Habla con él, dale ideas o usa el Modo Dios para cambiarlo.",
    sandbox_summary: "🌍 En este mundo: 🏠 Nivel {level}/8 ({tier}) · 🧬 {stage} · 🧠 {profile}",
    sandbox_changes_title: "Cambios en este mundo:",
    sandbox_change_house: "🏠 +{n} mejora(s) · nivel {level}/8",
    sandbox_change_soul: "🧬 +{n} XP · {stage}",
    sandbox_change_profile: "🧠 +{n} charla(s) forjadas · {style}",
    sandbox_change_memory: "🗂️ +{n} recuerdo(s)",
    sandbox_change_settings: "⚙️ Ajustes cambiados",
    sandbox_change_house_play: "🎮 Jugaste con sus cosas",
    sandbox_change_other: "✨ Cambios en este mundo",
    sandbox_accepted_hint: "✅ Aplicado: cuando enciendas o pongas en el cargador al Cozmo físico heredará este mundo (memoria, casa, alma y perfil forjado).",
    sandbox_blank_profile: "Personalidad en blanco",
    sandbox_confirm_discard: "¿Descartar este mundo twin y volver a Cozmo sin aplicar nada?",
    tabs_aria: "Secciones del panel",
    tab_cozmo: "Cozmo", tab_play: "Jugar", tab_house: "Casa",
    tab_badge_pending: "Cambios del mundo twin sin aplicar",
    adv_settings_title: "⚙️ Ajustes de voz, IA y personalidad",
    settings_title: "Ajustes",
    settings_kicker: "⚙️ Cozmo Companion",
    settings_close: "✕ Cerrar",
    settings_open_aria: "Abrir ajustes",
    help_mode_show: "Mostrar ayudas",
    help_mode_hide: "Ocultar ayudas",
    help_pill: "ayuda",
    memories_title: "Recuerdos",
    memories_hint: "Fotos, diario, memoria RAG y actividad de la mascota.",
    twin_quick_title: "Mundo Twin aislado",
    twin_quick_status_same: "Nivel {level}/8 · idéntico a Cozmo por ahora",
    twin_quick_status_changes: "Nivel {level}/8 · {n} cambios sin aplicar",
    twin_quick_god: "🏠 Modo Dios",
    twin_quick_apply: "✅ Aplicar a Cozmo",
    twin_quick_discard: "🗑️ Descartar",
    soul_line: "🧬 Alma adolescente: {stage} · {n} cosas conseguidas · {sync}",
    soul_sync_pending: "pendiente de encender el hardware",
    soul_sync_done: "sincronizada con el hardware",
    dev_tab: "Desarrollo",
    photos_refresh: "Recargar galería",
    photos_empty: "Sin fotos todavía. Pulsa 📸 y aparecerán aquí.",
  },
  en: {
    offline: "Offline", connected: "Connected", connecting: "Connecting...",
    robot_connected: "Robot connected", robot_offline: "No robot", robot_connecting: "Connecting…",
    robot_no_heartbeat: "No heartbeat for",
    onboard_steps: "1) Join this PC to Cozmo's WiFi · 2) Press \"Connect\" above · 3) Have fun! 🎉",
    ob_step1: "📶 Join this PC to Cozmo's WiFi",
    ob_step2: "🔵 Press \"Connect\"",
    ob_step3: "🎉 Have fun!",
    wake_label: "Wake \"Cozmo\"", wake_title: "Wake-word: say \"Cozmo\" and talk",
    adv_settings: "⚙️ PC voice, AI model & personality",
    cmd_send_title: "Run command",
    sec_talk_title: "🎤 Talk (voice)", sec_write_title: "✍️ Type to Cozmo", sec_cmd_title: "⌨️ Commands",
    conv_mode_caption: "How does he listen?", conv_pause_label: "⏱ Pause in Hands-free",
    talk_listen_now: "🎤 Listen now", talk_stop: "⏹ Stop listening", talk_wake_active: "🗣️ Wake \"Cozmo\" on",
    stop_speaking: "⏹ Shush Cozmo",
    voice_mode: "Conversation mode", voice_exit: "✕ Back to panel",
    voice_hint: "Immersive conversation mode · Esc to exit",
    voice_state_idle: "Tap the mic to talk",
    voice_state_listening: "I'm listening…",
    voice_state_speaking: "Cozmo is speaking…",
    voice_state_thinking: "Thinking…",
    voice_state_wake: "Say \"Cozmo…\" and speak",
    voice_state_error: "Couldn't enable the microphone",
    skip_to_content: "Skip to content",
    anim_select_aria: "Animation", chat_input_aria: "Type to Cozmo",
    cmd_input_aria: "Command for Cozmo", rag_search_aria: "Search memory",
    bj_open_btn: "🃏 Blackjack",
    bj_title: "Blackjack with Cozmo", bj_sub: "Virtual cards or real ones on the floor",
    bj_close: "✕ Close", bj_chips: "chips", bj_wins: "wins", bj_losses: "losses", bj_streak: "streak",
    bj_dealer: "Cozmo (dealer)", bj_player: "You",
    bj_new: "🃏 New hand", bj_hit: "➕ Hit", bj_stand: "✋ Stand", bj_reset: "↺ Reset records",
    bj_real_title: "📷 Real cards on the floor",
    bj_real_hint: "Place your cards face up near Cozmo and press Scan. You can correct the rank before using them.",
    bj_scan: "📷 Scan cards",
    bj_scanning: "Looking at the cards on the floor… (may take a few seconds)",
    bj_scan_done: "Cards detected. Correct the rank if needed and choose what to do.",
    bj_scan_no_cards: "No cards detected. Place them face up near Cozmo, or add them manually.",
    bj_scan_no_robot: "Connect Cozmo or use the twin to scan cards.",
    bj_scan_no_frame: "Couldn't capture the camera; try again.",
    bj_scan_error: "Couldn't read the camera.",
    bj_add_card: "➕ Add card manually", bj_use_cards: "🖐️ Use as my hand",
    bj_choose_best: "🧠 Let Cozmo pick the best",
    bj_challenges: "🏆 Challenges",
    bj_no_cards: "No cards detected yet; scan the floor or add them manually.",
    bj_idle_msg: "Press \"New hand\" to play. You can also put real cards on the floor and scan them.",
    bj_need_cards: "Add at least one card to continue.",
    bj_hidden: "?",
    bj_ch_first_hand: "First hand — play your first hand",
    bj_ch_blackjack: "Natural blackjack — 21 with two cards",
    bj_ch_streak3: "On a streak — win 3 hands in a row",
    bj_ch_real_cards: "Real cards — play with scanned cards",
    bj_ch_smart_choice: "Blackjack brain — let Cozmo pick the best card",
    bj_ch_floor_master: "Dealer's touch — win after Cozmo picks for you",
    voice_label: "🔊 PC voice (how Cozmo sounds)", personality_label: "🎭 Cozmo's personality",
    talk_hint_idle: "🎤 Push-to-talk: press 🎤 Talk, wait for the chime 🔔 and speak. One press per turn.",
    talk_hint_listening: "🔴 Listening… speak now, then pause when your sentence ends.",
    talk_hint_free: "🆓 Hands-free: don't touch anything. Cozmo listens on his own after his pause — speak at the beep.",
    talk_hint_keyword: "🔑 Keyword turns: talk in flow and end each turn with 'over' — that's how he knows it's his turn. Say 'exit' to go back to the button.",
    talk_hint_wake: "🗣️ Wake \"Cozmo\" on: say \"Cozmo…\" and talk. The Talk button is disabled in this mode.",
    wizard_restart: "🧙 Replay setup wizard", help_label: "❓ Help",
    phone_mic: "📱 Phone microphone", phone_mic_stop: "⏹ Send & stop",
    phone_mic_sent: "📱 Phone audio sent", phone_mic_error: "📱 Mic unavailable (HTTPS?)",
    wizard_kicker: "🧙 Setup wizard",
    cam_empty: "No image yet: connect the robot and press Enable",
    photo_title: "Take a photo", record_title: "Record video", faces_title: "Live face detection",
    objects_title: "Detect objects (YOLO)", objects_none: "🔎 No objects detected",
    chat_welcome: "Hi! Type to me or press 🎤 Talk: we can chat about anything or ask me \"what do you know about me?\"",
    conv_label: "Talk mode", conv_button: "🎤 Push-to-talk", conv_free: "🆓 Hands-free", conv_keyword: "🔑 Keyword", insult_dict_btn: "🤬 Words he recognizes",
    modes_bar_title: "🎛️ Modes", mode_conv_short: "Conversation", mode_search: "Search", mode_game_short: "Game/cubes",
    conv_short_button: "Push-to-talk", conv_short_free: "Hands-free", conv_short_keyword: "Keyword",
    mode_on: "ON", mode_off: "off", mode_ready: "ready",
    conv_title: "Conversation mode", conv_pause_title: "Pause after Cozmo speaks (free mode)",
    connect: "Connect", disconnect: "Disconnect",
    camera: "Camera", cam_on: "Enable", cam_off: "Disable",
    movement: "Movement", drive_hint: "Hold or use WASD / arrow keys",
    gamepad_none: "🎮 Xbox: connect the controller and press a button",
    gamepad_ready: "🎮 Xbox ready: hold LB to drive",
    gamepad_active: "🎮 Xbox active (LB held)",
    gamepad_unsupported: "🎮 This browser does not support gamepads",
    lift: "Lift", head: "Head", dance: "Dance", look: "Look around", lights: "Lights", sing: "Sing",
    chat: "Conversation", chat_ph: "Say something to Cozmo...",
    cmd_ph: "Command: \"cozmo forward 2\", \"dance\"...",
    cmd_help_title: "📋 Commands you can say — tap one to use it:",
    emotions: "Emotions", listening: "Listening...", pet: "Pet",
    boredom_label: "Boredom",
    friend_title: "🤝 Cozmo & you", friend_badge: "💛 Best friend",
    friend_days: "days together", friend_chats: "chats",
    friend_facts: "things he remembers", friend_places: "places",
    friend_no_topic: "We haven't talked much yet; tell me something about you.",
    friend_reminders_none: "⏰ No pending reminders",
    friend_news_btn: "📰 IT news", friend_reminders_btn: "⏰ Reminders",
    friend_hint: "Ask him \"remind me ...\" and Cozmo will remind you; say \"remember that ...\" and he'll keep it forever.",
    talk: "🎤 Talk to Cozmo",
    narrate: "Narrate",
    pet_hint: "🐾 Pet autonomy: acts on his own every 10–25 s, explores, narrates what he sees, listens for \"Cozmo…\", searches for objects or people (\"find a cup\", \"find Alejo\"), remembers where he saw them, follows time/battery routines and plays with cubes. (This is not the Hands-free conversation mode.)",
    anim_none: "— no animations —", anim_assets_missing: "pycozmo resources missing",
    anim_play_title: "Play animation", anim_refresh_title: "Reload list",
    anim_group_face: "👁️ Eyes / face", anim_group_all: "All animations",
    face_label: "Eyes", face_title: "Eye expression (the blue panel color is fixed)",
    tele_charging: "Charging", tele_picked: "In the air", tele_cube: "Holding cube",
    pose_label: "Pose", mark_pose_title: "Mark the current pose as home (📍)", goto_pose_title: "Go to pose X/Y (mm)", go_home_title: "Return to the marked pose (🏠)", go_home_base_title: "Return to my base (was on the charger!) (🏠)",
    tele_cliff: "Edge", tele_tilted: "Upside down",
    model_label: "🧠 AI model", model_title: "AI model (Ollama)",
    model_refresh: "Reload models",
    battery_title: "Battery", battery_hint: "Voltage recorded every 30 s (latest samples).",
    battery_charging: "Charging", battery_on_base: "On the base", battery_unplugged: "Unplugged",
    learn_face_title: "Learn my face (per-person memory)",
    forget_face_title: "Forget the selected face",
    photos_title: "Cozmo's photos",
    cubes_title: "🧱 Cubes", cube_search: "Find cube", cube_approach: "Approach",
    cube_push: "Push", cube_pickup: "Pick up", cube_play: "Play with the cube!",
    cube_line: "Line up", cube_bring: "Bring", cube_stack: "Stack", cube_nolights: "No lights",
    cube_state_unknown: "No cube seen", cube_state_seen: "Cube seen", cube_state_carrying: "🧱 In its lift!",
    cube_game: "⚡ Quick Tap",
    diary_title: "📖 Cozmo's diary", diary_refresh: "Reload diary",
    diary_empty: "No memories yet: talk to Cozmo and they'll land here.",
    pet_activity_title: "🐾 Pet activity", pet_activity_refresh: "Reload activity",
    pet_activity_empty: "No activity yet: turn on 🐾 Pet and you'll see what he sees and does here.",
    pet_activity_searching: "🕵️ Searching",
    rag_title: "🧠 Cozmo's RAG memory", rag_refresh: "Reload RAG memory",
    rag_empty: "No RAG memories yet: chat with Cozmo or say «remember that ...».",
    rag_all: "All", rag_conversation: "Chats", rag_fact: "Facts", rag_place: "Places",
    rag_search_ph: "Search memory (semantic)...",
    rag_backend_label: "Backend", rag_records_label: "memories",
    rag_local_hash: "local embedding (concepts + n-grams, no downloads)", rag_ollama: "Ollama embeddings",
    rag_kind_conversation: "Chat", rag_kind_fact: "Fact", rag_kind_place: "Place",
    sim_title: "🧪 Logical twin", sim_hint: "Software copy of Cozmo's hardware: test changes here before flashing/trusting the physical robot. Movement, camera, voice audible on the PC speakers, microphone, pet and modes work the same as with real Cozmo.",
    sim_on_charger: "🔌 On charger", sim_off_charger: "🧲 Off charger", sim_pet: "Pet",
    sim_pickup: "⬆️ Pick up", sim_putdown: "⬇️ Put down", sim_cliff_on: "⚠️ Cliff", sim_cliff_off: "✅ Clear cliff",
    sim_cube: "Cube present", sim_reset: "♻️ Reset twin",
    sim_charger: "on charger", sim_floor: "on floor", sim_cube_yes: "cube", sim_cube_no: "no cube",
    sim_audio_on: "voice audible on PC speakers", sim_audio_off: "voice in silent mode",
    sim_face_title: "Live OLED face", sim_face_hint: "3D twin Cozmo: the face is the same OLED drawing as the real Cozmo and the body follows head, lift, lights, cube and moods. Tap an expression to try it.",
    sim_3d_hint: "🖱️ Drag to orbit · wheel or pinch to zoom · double-click to reset",
    sim_face_gallery_aria: "Cozmo facial expressions", sim_face_alt: "Cozmo OLED face", sim_avatar_alt: "Cozmo 3D, logical twin",
    house_title: "🏠 Cozmo's house",
    house_hint: "Cozmo builds his virtual house on his own while you talk: it starts empty, just like his personality, and grows from what you share both in the twin and with the physical Cozmo. The build order and look change with how his personality is forged and with his teen soul. Here you can view it in 3D, give him ideas or play with his things: Cozmo reacts with face, voice and animation.",
    house_now_title: "Right now",
    house_advice_title: "Give him ideas for his house",
    house_play_title: "Play with his things",
    house_parts_title: "What he already has at home",
    house_3d_pill: "His house in 3D",
    house_3d_aria: "3D view of Cozmo's house and everything he has acquired",
    house_3d_hint: "Drag to orbit · wheel to zoom · double-click to center",
    house_3d_click: "Click his things: door, neon, pouf, cactus, cubes, TV…",
    house_3d_fullscreen: "⛶ Fullscreen",
    house_3d_exit: "✕ Exit",
    house_3d_reset: "Center view",
    house_3d_empty: "His house is completely empty, just like his personality. Talk to Cozmo and he'll build it on his own from your chats.",
    house_3d_fallback: "3D view could not load in this browser.",
    house_level: "Level", house_complete: "House complete!",
    house_advice_ph: "Give him an idea for his house…", house_advice_aria: "Idea for Cozmo's house",
    house_advice_btn: "💡 Advice",
    house_talk_btn: "💬 Talk about his house", house_home_btn: "🏠 Call him home",
    house_tip: "It also works in chat: \"put a door…\", \"add a lamp…\". Every 2 good ideas he builds the next upgrade in the order forged from your personality; his teen soul changes the look of the house and travels with Cozmo to the hardware: in the twin and on hardware, every upgrade or interaction makes him react.",
    house_ideas_title: "Ideas you've given him", house_ideas_none: "No ideas yet. Tell him how to improve his house!",
    house_progress: "{p}/{n} ideas for \"{name}\"", house_maxed: "My house is complete! Keep the redecorating ideas coming.",
    house_built_badge: "Done", house_stage_next: "Next", house_stage_pending: "Pending",
    house_act_door: "Door", house_act_lamp: "Lamp", house_act_window: "Window",
    house_act_books: "Read", house_act_cushion: "Pouf", house_act_plant: "Water cactus", house_act_fairy: "Neon",
    house_act_cubes: "Cubes", house_act_gamer: "Console",
    house_locked_title: "Not built yet: unlock \"{name}\"",
    house_state_on: "ON", house_state_off: "OFF",
    house_chip_1: "Put in a steel door with a KEEP OUT mat", house_chip_2: "A storm window with black curtains",
    house_chip_3: "A caged workshop lamp", house_chip_4: "A black rug with an iron shelf and books",
    house_chip_5: "A spiky cactus in a steel pot", house_chip_6: "Red neon and a skull poster",
    house_chip_7: "His three Power Cubes", house_chip_8: "Black console, posters, skateboard and dumbbells",
    house_ask_text: "How's your house doing, Cozmo? Tell me and I'll give you ideas.",
    house_empty_idea: "Type or pick an idea for his house 💡",
    house_forge_blank: "🧠 Blank personality: talk to Cozmo and his house will start growing from your chats.",
    house_forge_quiz: "🧠 Personality ready to be forged: {style}{interest}. Talk to Cozmo and he'll start building his house on his own.",
    house_forge_line: "🧠 Forged through {n} chats · {style}{interest}",
    house_forge_line_one: "🧠 Forged through 1 chat · {style}{interest}",
    house_forge_interest: "into {interest}",
    house_plan_order: "🏗️ Order forged from your personality: {list}",
    house_plan_done: "🏗️ House complete, forged from your personality",
    house_tier_rookie: "🏠 Tough garage house",
    house_tier_sassy: "🏠 Sassy house: red LED underglow and «COZMO'S GARAGE» banner",
    house_tier_rebel: "🏠 Rebellious house: stacked speakers and «RIOT» graffiti",
    house_tier_legend: "🏠 Legendary house: golden crown and «LEGEND» sign",
    profile_export_btn: "💾 Export profile",
    profile_import_btn: "📥 Import profile",
    profile_import_btn_title: "Import an exported profile (.json)",
    profile_export_ok: "💾 Profile exported as cozmo-user-profile.json",
    profile_import_ok: "📥 Profile imported and house reordered to your personality.",
    profile_import_err: "❌ Could not export or import that profile file.",
    profile_style_sarcastic: "Sarcastic and teasing",
    profile_style_gentle: "Warm and caring",
    profile_style_chaotic: "Chaotic and playful",
    profile_style_direct: "Direct and blunt",
    profile_interest_gaming: "Gaming and technology",
    profile_interest_sport: "Sports and action",
    profile_interest_humor: "Jokes and memes",
    profile_interest_music: "Music and shows",
    profile_interest_tech: "Tinkering and building",
    sandbox_title: "🧪 Twin World · God Mode",
    sandbox_hint: "This is a separate world: play with Cozmo, his house, his soul and your forged profile as much as you want before the physical Cozmo wakes up. Nothing you do here touches Cozmo until you press \"Apply to Cozmo\"; if you discard, this world is erased without a trace.",
    sandbox_state_active: "🟡 ISOLATED · Cozmo is still asleep",
    sandbox_state_accepted: "✅ APPLIED TO COZMO",
    sandbox_state_none: "🧪 NO ACTIVE WORLD",
    sandbox_accept: "✅ Apply to Cozmo (wake up)",
    sandbox_discard: "🗑️ Discard world",
    sandbox_new: "🧪 Create new twin world",
    sandbox_go_hardware: "🔌 Go to Cozmo hardware",
    sandbox_god_house: "🏠 Next upgrade",
    sandbox_god_soul: "🧬 Raise soul (+20 XP)",
    sandbox_quiz: "🎭 Edit personality",
    sandbox_god_hint: "⚡ God Mode: build or raise the soul instantly to test how his house and personality evolve before applying the changes to Cozmo.",
    sandbox_no_changes: "World identical to Cozmo for now. Talk to him, give him ideas or use God Mode to change it.",
    sandbox_summary: "🌍 In this world: 🏠 Level {level}/8 ({tier}) · 🧬 {stage} · 🧠 {profile}",
    sandbox_changes_title: "Changes in this world:",
    sandbox_change_house: "🏠 +{n} upgrade(s) · level {level}/8",
    sandbox_change_soul: "🧬 +{n} XP · {stage}",
    sandbox_change_profile: "🧠 +{n} forged chat(s) · {style}",
    sandbox_change_memory: "🗂️ +{n} memory item(s)",
    sandbox_change_settings: "⚙️ Settings changed",
    sandbox_change_house_play: "🎮 You played with his things",
    sandbox_change_other: "✨ Changes in this world",
    sandbox_accepted_hint: "✅ Applied: when you power on or dock the physical Cozmo it will inherit this world (memory, house, soul and forged profile).",
    sandbox_blank_profile: "Blank personality",
    sandbox_confirm_discard: "Discard this twin world and return to Cozmo without applying anything?",
    tabs_aria: "Panel sections",
    tab_cozmo: "Cozmo", tab_play: "Play", tab_house: "House",
    tab_badge_pending: "Unapplied twin world changes",
    adv_settings_title: "⚙️ Voice, AI and personality settings",
    settings_title: "Settings",
    settings_kicker: "⚙️ Cozmo Companion",
    settings_close: "✕ Close",
    settings_open_aria: "Open settings",
    help_mode_show: "Show help tips",
    help_mode_hide: "Hide help tips",
    help_pill: "help",
    memories_title: "Memories",
    memories_hint: "Photos, diary, RAG memory and pet activity.",
    twin_quick_title: "Isolated Twin World",
    twin_quick_status_same: "Level {level}/8 · identical to Cozmo for now",
    twin_quick_status_changes: "Level {level}/8 · {n} unapplied changes",
    twin_quick_god: "🏠 God Mode",
    twin_quick_apply: "✅ Apply to Cozmo",
    twin_quick_discard: "🗑️ Discard",
    soul_line: "🧬 Teen soul: {stage} · {n} things acquired · {sync}",
    soul_sync_pending: "pending hardware power-up",
    soul_sync_done: "synced to the hardware",
    dev_tab: "Developer",
    photos_refresh: "Reload gallery",
    photos_empty: "No photos yet. Press 📸 and they'll appear here.",
  },
};
let lang = localStorage.getItem("cozmo_lang") || "es";
let uiSimple = true;
const t = (k) => (I18N[lang] && I18N[lang][k]) || k;

function applySimpleMode() {
  document.body.classList.toggle("simple-mode", uiSimple);
  const btn = $("btn-simple-mode");
  if (btn) {
    btn.textContent = uiSimple
      ? (lang === "es" ? "⚙️ Ver todo" : "⚙️ Show all")
      : (lang === "es" ? "✨ Modo simple" : "✨ Simple mode");
  }
}

function applyI18n() {
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => { el.title = t(el.dataset.i18nTitle); });
  document.querySelectorAll("[data-i18n-opt]").forEach((el) => { el.textContent = t(el.dataset.i18nOpt); });
  document.querySelectorAll("[data-i18n-aria]").forEach((el) => { el.setAttribute("aria-label", t(el.dataset.i18nAria)); });
  document.querySelectorAll("[data-welcome]").forEach((el) => { el.textContent = t("chat_welcome"); });
  document.querySelectorAll(".btn-help").forEach((b) => {
    b.title = t("help_label"); b.setAttribute("aria-label", t("help_label"));
    b.textContent = t("help_pill");
  });
  if (helpOpenBtn) renderHelpContent();
  updateTalkHint();
  applySimpleMode();
  applyHelpMode();
  updateVoiceOverlay();
  document.documentElement.lang = lang === "es" ? "es" : "en";
  if ($("blackjack-overlay")) {
    renderBlackjack(state.blackjack || null);
    renderBjDetected();
  }
  $("btn-lang").textContent = lang === "es" ? "EN" : "ES";
  document.documentElement.lang = lang;
  renderEmotionButtons();
  renderCommandChips();
  updateConnUI();
  syncHouseExpandButton(!!(window.CozmoHouse3D && window.CozmoHouse3D.isExpanded && window.CozmoHouse3D.isExpanded()));
  renderProfileLine(state.user_personality || null);
  renderSandbox(state);
}

function syncHouseExpandButton(expanded) {
  const b = document.getElementById("btn-house-3d-expand");
  if (!b) return;
  b.setAttribute("aria-expanded", expanded ? "true" : "false");
  b.title = t(expanded ? "house_3d_exit" : "house_3d_fullscreen");
}

/* ---------------- Per-control help ----------------
   Every annotated control ([data-help]) gets a small "help" button right
   beside it; clicking it opens a card explaining only that control. */
const HELP_TEXTS = {
  es: {
    connect: "Pulsa «Conectar» para enlazar con Cozmo por WiFi (el PC debe estar en su red Cozmo_XXXXXX). Sin conectar, el robot no se mueve ni habla, aunque el chat escrito sí responde.",
    lang: "Cambia todo el panel (y lo que Cozmo dice) entre español e inglés. Se guarda en este navegador. Cambiar el idioma también cambia el modelo de reconocimiento Vosk si está instalado el del otro idioma; y si le hablás/escribís en el otro idioma, Cozmo te pregunta en ese idioma si querés cambiar (respondé «sí»).",
    camera: "Enciende o apaga la cámara de Cozmo. Encendida gasta más batería: úsala solo cuando quieras ver o buscar algo.",
    photo: "Toma una foto con la cámara de Cozmo y la guarda en la galería de abajo.",
    record: "Graba video con la cámara. Pulsa otra vez para parar y guardar la grabación.",
    faces_live: "Activa la detección de caras en vivo sobre la imagen: recuadra a las personas que ve y detecta sonrisas.",
    detect_objects: "Analiza el último frame de la cámara con YOLO (OpenCV, sin IA pesada extra): recuadra los objetos que reconoce (personas, sillas, botellas…) con su nombre y confianza, y Cozmo dice en voz alta lo que ve. Activa la cámara primero. La detección tarda un instante en el PC y no mueve al robot.",
    learn_face: "Abre el registro guiado de tu cara: Cozmo te pide poses (sonrisa, giros…) para reconocerte otro día por tu nombre.",
    known_faces: "Personas que Cozmo ya conoce. Elige una para gestionarla (por ejemplo olvidarla con la papelera).",
    forget_face: "Borra la cara seleccionada y todo su recuerdo (nombre, tono y temas). No se puede deshacer.",
    pose_goto: "Ir a una pose (X/Y en mm del sistema de pose de Cozmo, ángulo opcional en °). 📍 fija la pose actual como «casa» y 🏠 vuelve a ella. Por seguridad no acepta destinos a más de 80 cm de la pose actual, y cancela si detecta borde o si lo levantan. El firmware conduce en línea recta: mantén siempre al robot lejos del borde de la mesa.",
    dpad: "Conducir: mantén pulsada una flecha (o WASD/flechas del teclado) para avanzar o girar; el botón ■ para. Soltarlo = parar.",
    gamepad: "Mando Xbox: mantén LB como interruptor de seguridad. Stick izquierdo conduce, stick derecho mueve la cabeza, LT/RT baja/sube el brazo, cruceta mueve cabeza/brazo y RB acelera. A baila, B para, X juega con el cubo, Y alterna la cámara, y View toma una foto. Soltar LB detiene las ruedas.",
    lift: "Sube o baja el brazo de Cozmo (posición real, 32–92 mm). Útil para recoger cubos o despertarlo.",
    head: "Mueve la cabeza arriba/abajo (posición real en grados). También se mueve sola al buscar caras.",
    anim_select: "Elige una de las 993 animaciones precargadas de Cozmo.",
    anim_play: "Reproduce la animación elegida en el desplegable de la izquierda.",
    anim_refresh: "Vuelve a cargar la lista de animaciones desde los recursos de pycozmo.",
    eyes: "Cambia la expresión de los ojos de Cozmo en su pantalla OLED (el color azul del panel es decorativo).",
    dance: "Cozmo baila una animación de fiesta. También baila cuando detecta tu risa o sonrisas.",
    sing: "Cozmo canta una canción corta grosera con humor negro verso a verso (voz rotando por verso). También por voz: «canta una canción». En modo mascota también canta al azar de vez en cuando, sin que nadie se lo pida.",
    look: "Explorar: Cozmo mira alrededor girando la cabeza (y el cuerpo si no está en el cargador).",
    pet: "Mascota autónoma: Cozmo actúa solo cada 10–25 s (explora, narra lo que ve con YOLO, te escucha con «Cozmo…», busca objetos o personas, recuerda dónde los vio, tiene rutinas por hora/batería, baila, cuenta chistes y juega con cubos). En el asistente eliges si arranca así y sus opciones. También tiene historial de actividad. Ojo: esto NO es el modo de conversación Libre del micrófono.",
    narrate: "Narración: Cozmo va diciendo en voz alta lo que hace (recoge, se asusta, se duerme…).",
    lights: "Luces traseras: toca un color para encender la mochila de ese color.",
    color_custom: "Elige cualquier color personalizado para la luz trasera.",
    memory_clear: "Borra todo el historial de conversación guardado (diario y memoria). Las caras conocidas se conservan.",
    conv_mode: "Aquí eliges cómo te escucha: Por botón = pulsas Hablar en cada turno (control total). Libre = no tocas nada: Cozmo escucha solo tras su pausa, con un pitido. Por palabra clave = hablas de corrido y terminas cada turno con «cambio»: Cozmo sabe que es su turno y responde; sin «cambio» sigue escuchando. Di «salir» para volver al botón.",
    conv_pause: "Solo se usa en modo Libre: segundos que Cozmo espera tras terminar de hablar antes de volver a escuchar. En Por botón no hace nada (por eso se ve apagado).",
    talk: "El botón grande de voz. En Por botón: pulsa, espera la campanita y habla una frase; al hacer pausa, Cozmo responde. En Libre: pulsa para saltarte la pausa y escuchar ahora. Mientras Cozmo habla, el micrófono se ignora (excepto tu risa). Si le hablás/escribís en el otro idioma, te ofrece cambiar en ese idioma: respondé «sí» y cambia todo.",
    stop_speaking: "Calla a Cozmo al instante y cancela lo que quedaba por decir (útil con las noticias largas o si se enrolla).",
    voice_mode: "Abre el modo conversación envolvente a pantalla completa (como una llamada): orbe animado, ondas de sonido cuando Cozmo habla, subtítulos en vivo y un botón grande de micrófono. Se abre solo al pulsar Hablar o el micrófono del móvil.",
    blackjack: "Blackjack 21 con Cozmo: juega con cartas virtuales o pon tus cartas reales boca arriba en el suelo cerca de Cozmo y pulsa «Escanear cartas». Cozmo las mira con su cámara, las reconoce y tú puedes corregir el rango antes de usarlas. «Usar como mi mano» juega con ellas; «Que Cozmo elija la mejor» hace que mire las opciones y elija la que más te acerca a 21 sin pasarte. Los retos y fichas se guardan en tu memoria local.",
    simple_mode: "Modo simple: deja el panel limpio con lo esencial (cámara, movimiento, conversación, emociones, Cozmo y tú, batería, fotos y diario) y oculta tarjetas técnicas (RAG, actividad, cubos, log) y chips avanzados. Púlsalo otra vez para ver todo.",
    wake: "Wake-word: escucha continua esperando que digas «Cozmo…». Mientras está activo, el botón Hablar está desactivado. Púlsalo otra vez para apagarlo.",
    chat_send: "Envía lo escrito en «Escribirle» como mensaje de chat normal: Cozmo lo responde por voz y con su personalidad. Sabe lo que tiene guardado de ti (nombre reconocido, tono, último tema, lugares que vio y lo que le pidas con «recuerda que ...»); pregúntale «¿qué sabes de mí?». También vale la tecla Enter.",
    cmd_send: "Ejecuta lo escrito en «Órdenes» como orden directa (avanzar, bailar, buscar caras…). No pasa por el LLM.",
    cmd_chips: "Atajos: toca un chip y esa orden se ejecuta al momento. Son las frases que también puedes decir por voz.",
    voice_select: "Voz del PC que lee lo que Cozmo dice (TTS). «Automática» elige según el idioma del panel.",
    voice_preset: "Tipo/efecto de voz: normal, aguda, grave, robótica… Cambia el carácter sin cambiar la voz base.",
    voice_test: "Suena una frase de prueba con la voz y el tipo elegidos, para oírla en los altavoces del PC.",
    model_select: "Modelo de IA local (Ollama) que responde los chats. Puedes cambiarlo sin reiniciar; se recuerda en este navegador.",
    model_refresh: "Vuelve a buscar los modelos instalados en Ollama.",
    personality: "Quién es Cozmo al responder: Desatado (por defecto, políticamente incorrecto tipo Ted: grosero, humor negro y cero filtro) o los tiernos (amigable, Ted cariñoso, pirata, sabio, bromista, anime, melancólico, bebé). Independiente del modelo: cualquier combinación vale.",
    setup_restart: "Reabre el asistente de configuración paso a paso (idioma, voz, conexión, modos —conversación, wake, mascota, búsqueda, juego/cubos—) como si fuera la primera vez.",
    emotions: "Ánimo de Cozmo ahora (define luces, ojos y tono). Toca una cara para forzar ese ánimo; la barra es su aburrimiento si nadie le hace caso.",
    cube_search_h: "Busca un cubo con la cámara mirando alrededor. Necesita el cubo encendido y a la vista.",
    cube_approach_h: "Se acerca al cubo que ve. Primero búscalo con Buscar si no lo ha visto hace poco.",
    cube_push_h: "Empuja el cubo con el brazo (suavecito, con paradas de seguridad).",
    cube_pickup_h: "Intenta levantar el cubo con las pinzas. Si lo consigue, lo verás en la etiqueta de estado de la tarjeta.",
    cube_play_h: "Modo combo: busca el cubo, se acerca, lo empuja/recoge e intenta jugar, celebrando con una animación.",
    cube_line_h: "Rutina en línea: empuja el cubo tres veces seguidas (verifica cada empuje) para dejarlo alineado frente a Cozmo.",
    cube_bring_h: "Rutina traer: levanta el cubo, gira 180° y lo trae de vuelta hacia donde estaba Cozmo al empezar.",
    cube_stack_h: "Rutina apilar: levanta un cubo y busca otro para ponerlo encima. Es un intento con verificación visual; si no sale, lo deja en el suelo.",
    cube_nolights_h: "Modo sin luces: Cozmo busca y juega con los cubos tal como están (caras claras/colores), sin intentar encenderlos por Bluetooth. Útil si el cubo no prende. Quick Tap aquí no corre: ese juego es de luces.",
    cube_game_h: "Quick Tap: el cubo parpadea colores; tócalo solo cuando NO esté rojo. 8 rondas con puntuación y burla final. Cubo encendido y cerca (BLE).",
    photos_refresh_h: "Vuelve a cargar la galería de fotos tomadas con la cámara.",
    diary_refresh_h: "Vuelve a cargar el diario: interacciones, eventos y personas que Cozmo recuerda.",
    clear_log: "Limpia el registro de mensajes del panel (solo esta vista; no borra memoria ni fotos).",
    insult_dict: "Abre el diccionario exacto por niveles (insulto leve · grosería · severa) que el detector usa para reconocer qué Cozmo devuelve peor. Se genera desde el detector real, nunca se desincroniza.",
    wizard_prev: "Vuelve al paso anterior del asistente.",
    wizard_next: "Avanza al siguiente paso del asistente. En el último paso termina y guarda tu configuración.",
  },
  en: {
    connect: "Click Connect to link with Cozmo over WiFi (this PC must be on his Cozmo_XXXXXX network). Without a connection the robot neither moves nor speaks, although typed chat still answers.",
    lang: "Switches the whole panel (and what Cozmo says) between Spanish and English. Saved in this browser. Switching language also switches the Vosk speech-recognition model when one for the other language is installed; and if you speak/write in the other language, Cozmo asks in that language whether you want to switch (answer 'yes').",
    camera: "Turns Cozmo's camera on or off. On it drains more battery: only use it when you want to see or search something.",
    photo: "Takes a picture with Cozmo's camera and saves it to the gallery below.",
    record: "Records video from the camera. Click again to stop and save the recording.",
    faces_live: "Turns on live face detection over the image: boxes the people he sees and detects smiles.",
    detect_objects: "Runs YOLO (OpenCV DNN) once over the latest camera frame: boxes the objects it recognizes (people, chairs, bottles…) with name and confidence, and Cozmo says out loud what he sees. Enable the camera first. Detection takes a moment on the PC and never moves the robot.",
    learn_face: "Starts guided face enrollment: Cozmo asks for poses (smile, turns…) so he can recognize you by name another day.",
    known_faces: "People Cozmo already knows. Pick one to manage it (for example forget it with the trash button).",
    forget_face: "Deletes the selected face and everything remembered about that person (name, tone, topics). Cannot be undone.",
    pose_goto: "Go to a pose (X/Y in mm of Cozmo's pose frame, optional angle in °). 📍 marks the current pose as “home” and 🏠 returns to it. For safety it refuses targets more than 80 cm from the current pose, and cancels on a cliff edge or pick-up. The firmware drives in a straight line: always keep the robot away from the table edge.",
    dpad: "Drive: hold an arrow (or WASD/arrow keys) to move or turn; the ■ button stops. Releasing = stop.",
    gamepad: "Xbox controller: hold LB as the safety switch. Left stick drives, right stick moves the head, LT/RT lowers/raises the lift, D-pad moves head/lift, and RB boosts speed. A dances, B stops, X plays with the cube, Y toggles the camera and View takes a photo. Releasing LB stops the wheels.",
    lift: "Raises or lowers Cozmo's lift (real position, 32–92 mm). Handy to pick up cubes or wake him.",
    head: "Tilts the head up/down (real position in degrees). It also moves on its own when searching for faces.",
    anim_select: "Pick one of Cozmo's 993 preloaded animations.",
    anim_play: "Plays the animation chosen in the dropdown on the left.",
    anim_refresh: "Reloads the animation list from the pycozmo resources.",
    eyes: "Changes Cozmo's eye expression on his OLED face (the panel blue color is decorative).",
    dance: "Cozmo dances a party animation. He also dances when he detects your laughter or smiles.",
    sing: "Cozmo sings a short rude dark-humour song line by line (rotating voice per line). Also by voice: 'sing a song'. In pet mode he also sings randomly every now and then, unprompted.",
    look: "Explore: Cozmo looks around turning his head (and body if he is off the charger).",
    pet: "Autonomous Pet: Cozmo acts on his own every 10–25 s (explores, narrates what he sees with YOLO, listens for \"Cozmo…\", searches for objects or people, remembers where he saw them, follows time/battery routines, dances, jokes and plays with cubes). The setup wizard chooses whether he starts this way and its options; he also keeps an activity history. Note: this is NOT the Hands-free microphone mode.",
    narrate: "Narration: Cozmo says out loud what he is doing (picking up, startled, falling asleep…).",
    lights: "Backpack lights: tap a color to light the backpack in that color.",
    color_custom: "Pick any custom color for the backpack light.",
    memory_clear: "Deletes all saved conversation history (diary and memory). Known faces are kept.",
    conv_mode: "Choose how he listens: Push-to-talk = you press Talk every turn (full control). Hands-free = touch nothing: Cozmo listens on his own after his pause, with a beep. Keyword = talk in flow and end each turn with 'over': Cozmo knows it's his turn and replies; without 'over' he keeps listening. Say 'exit' to go back to the button.",
    conv_pause: "Only used in Hands-free: seconds Cozmo waits after he finishes speaking before listening again. Does nothing in Push-to-talk (that is why it looks dimmed).",
    talk: "The big voice button. Push-to-talk: press, wait for the chime, speak one sentence; when you pause, Cozmo answers. Hands-free: press to skip the pause and listen now. While Cozmo speaks the mic is ignored (except your laughter). If you speak/write in the other language, he offers to switch in that language: say 'yes' and everything switches.",
    stop_speaking: "Silences Cozmo immediately and cancels anything still queued to be said (handy with long news briefings or when he rambles on).",
    voice_mode: "Opens the immersive full-screen conversation mode (like a call): animated orb, sound waves when Cozmo speaks, live captions and a big mic button. It opens automatically when you press Talk or the phone microphone.",
    blackjack: "Blackjack 21 with Cozmo: play with virtual cards or place your real cards face up on the floor near Cozmo and press \"Scan cards\". Cozmo looks at them with his camera, recognizes them, and you can correct ranks before using them. \"Use as my hand\" plays with them; \"Let Cozmo pick the best\" makes him look at the options and choose the card that brings you closest to 21 without busting. Chips and challenges are stored in your local memory.",
    simple_mode: "Simple mode: keeps the panel clean with the essentials (camera, movement, conversation, emotions, Cozmo & you, battery, photos and diary) and hides technical cards (RAG, activity, cubes, log) and advanced chips. Tap again to show everything.",
    wake: "Wake-word: continuous listening that waits for you to say «Cozmo…». While on, the Talk button is disabled. Click again to turn it off.",
    chat_send: "Sends the «Type to Cozmo» text as a normal chat message: Cozmo answers by voice in his personality. He knows what he has saved about you (recognized name, tone, last topic, places he saw and anything you ask him to keep with «remember that ...»); ask him «what do you know about me?». Enter also works.",
    cmd_send: "Runs the «Commands» text as a direct order (forward, dance, find faces…). It bypasses the LLM.",
    cmd_chips: "Shortcuts: tap a chip and that order runs right away. They are the phrases you can also say by voice.",
    voice_select: "PC voice that reads what Cozmo says (TTS). «Automatic» picks by the panel language.",
    voice_preset: "Voice type/effect: normal, high, low, robotic… Changes the character without changing the base voice.",
    voice_test: "Plays a test sentence with the chosen voice and preset, so you can hear it on the PC speakers.",
    model_select: "Local AI model (Ollama) that answers chats. You can switch it without restarting; it is remembered in this browser.",
    model_refresh: "Reloads the models installed in Ollama.",
    personality: "Who Cozmo is when answering: Unleashed (default, politically incorrect Ted-style: rude, dark humour, zero filter) or the sweet ones (friendly, cuddly Ted, pirate, sage, playful, anime, melancholic, baby). Independent from the model: any combination works.",
    setup_restart: "Reopens the step-by-step setup wizard (language, voice, connection, modes —conversation, wake, pet, search, game/cubes—) as if it were the first time.",
    emotions: "Cozmo's current mood (drives lights, eyes and tone). Tap a face to force that mood; the bar is his boredom when nobody pays attention.",
    cube_search_h: "Searches for a cube with the camera, looking around. Needs the cube powered and in sight.",
    cube_approach_h: "Approaches the cube he sees. Search first if he has not seen it recently.",
    cube_push_h: "Pushes the cube with his lift (gently, with safety stops).",
    cube_pickup_h: "Tries to pick the cube up with his forks. If he manages, you will see it in the card status label.",
    cube_play_h: "Combo mode: finds the cube, approaches, pushes/picks it up and tries to play, celebrating with an animation.",
    cube_line_h: "Line routine: pushes the cube three times in a row (verifying each nudge) to leave it lined up in front of Cozmo.",
    cube_bring_h: "Bring routine: picks the cube up, turns 180° and carries it back toward where Cozmo started.",
    cube_stack_h: "Stack routine: picks one cube up and looks for another to place it on. Best-effort with visual verification; if it fails, he sets it down.",
    cube_nolights_h: "No-lights mode: Cozmo finds and plays with the cubes as they are (pale faces/colors), without trying to light them over Bluetooth. Handy if a cube won't light up. Quick Tap doesn't run here: that game is all about lights.",
    cube_game_h: "Quick Tap: the cube flashes colors; tap it only when it is NOT red. 8 rounds with scoring and a final mock. Cube powered and near (BLE).",
    photos_refresh_h: "Reloads the gallery of photos taken with the camera.",
    diary_refresh_h: "Reloads the diary: interactions, events and people Cozmo remembers.",
    clear_log: "Clears the panel message log (this view only; it does not delete memory or photos).",
    insult_dict: "Opens the exact by-tier dictionary (mild insult · swear · severe) the detector uses to decide how much worse Cozmo answers. Generated from the real detector, so it can never drift out of sync.",
    wizard_prev: "Goes back to the previous wizard step.",
    wizard_next: "Moves to the next wizard step. On the last step it finishes and saves your setup.",
  },
};
const HELP_TITLES = {
  es: { dpad: "Cruceta de conducción", emotions: "Emociones", lights: "Luces traseras", cmd_chips: "Chips de comandos", conv_mode: "Modo de conversación", known_faces: "Caras conocidas", insult_dict: "Palabras que Cozmo reconoce", pose_goto: "Ir a una pose (📍/➡/🏠)", simple_mode: "Modo simple", stop_speaking: "Callar a Cozmo", blackjack: "Blackjack con Cozmo" },
  en: { dpad: "Drive D-pad", emotions: "Emotions", lights: "Backpack lights", cmd_chips: "Command chips", conv_mode: "Conversation mode", known_faces: "Known faces", insult_dict: "Words Cozmo recognizes", pose_goto: "Go to pose (📍/➡/🏠)", simple_mode: "Simple mode", stop_speaking: "Shush Cozmo", blackjack: "Blackjack with Cozmo" },
};
let helpOpenBtn = null;
let helpOpenEl = null;
let helpOpenKey = null;
let helpModeOn = false;
let insultWords = null;
const helpPills = new Set();
let helpSyncQueued = false;
function syncAllHelp() {
  helpPills.forEach(({ el, btn }) => syncHelpVisibility(el, btn));
}
function applyHelpMode() {
  document.body.classList.toggle("help-mode", helpModeOn);
  const btn = $("btn-help-mode");
  if (btn) {
    const label = t(helpModeOn ? "help_mode_hide" : "help_mode_show");
    btn.setAttribute("aria-pressed", helpModeOn ? "true" : "false");
    btn.classList.toggle("active", helpModeOn);
    btn.title = label;
    btn.setAttribute("aria-label", label);
  }
  if (!helpModeOn) closeHelp();
  syncAllHelp();
}
function queueHelpSync() {
  if (helpSyncQueued) return;
  helpSyncQueued = true;
  requestAnimationFrame(() => { helpSyncQueued = false; syncAllHelp(); });
}
// A pill must vanish while its control (or an ancestor like the mode row or a
// closed <details>) is hidden, and come back when it shows again.
if (typeof MutationObserver !== "undefined") {
  new MutationObserver(queueHelpSync).observe(document.documentElement, {
    attributes: true, subtree: true, attributeFilter: ["style", "class", "open"],
  });
}
document.addEventListener("toggle", queueHelpSync, true);

function helpText(key) {
  return (HELP_TEXTS[lang] && HELP_TEXTS[lang][key]) || HELP_TEXTS.en[key] || key;
}
function helpTitleFor(el, key) {
  const over = (HELP_TITLES[lang] && HELP_TITLES[lang][key]) || HELP_TITLES.en[key];
  if (over) return over;
  let title = el.getAttribute("title") || "";
  if (!title) {
    const lab = el.closest("label");
    title = lab ? lab.textContent : el.textContent;
  }
  title = (title || "").replace(/\s+/g, " ").trim().slice(0, 70);
  return title || key;
}
function syncHelpVisibility(el, pill) {
  const d = helpModeOn && el.getClientRects().length ? "" : "none";
  if (pill.style.display !== d) pill.style.display = d;
}
function buildInsultDictHtml() {
  // insultWords comes from the server status (the detector's own sets):
  // plain [a-z ] words only, so joining them as HTML is safe.
  if (!insultWords) return lang === "es" ? "Cargando el diccionario…" : "Loading the dictionary…";
  const sec = (title, words) => `<b>${title}</b><br>${(words || []).join(" · ")}<br><br>`;
  if (lang === "es") {
    return sec("Nivel 1 · insulto leve", insultWords.mild)
      + sec("Nivel 2 · grosería", insultWords.strong)
      + sec("Nivel 3 · severa (palabras)", insultWords.severe)
      + sec("Nivel 3 · frases severas", insultWords.severe_phrases)
      + "¿Una que no está en la lista? El LLM la entiende por significado y Cozmo responde igual de peor.";
  }
  return sec("Tier 1 · mild insult", insultWords.mild)
    + sec("Tier 2 · swear", insultWords.strong)
    + sec("Tier 3 · severe (words)", insultWords.severe)
    + sec("Tier 3 · severe phrases", insultWords.severe_phrases)
    + "A word that is not on the list? The LLM understands it by meaning and Cozmo answers just as worse.";
}
function renderHelpContent() {
  if (!helpOpenEl) return;
  $("help-pop-title").textContent = helpTitleFor(helpOpenEl, helpOpenKey);
  if (helpOpenKey === "insult_dict") $("help-pop-body").innerHTML = buildInsultDictHtml();
  else $("help-pop-body").textContent = helpText(helpOpenKey);
}
function closeHelp() {
  const pop = $("help-popover");
  if (pop) { pop.style.display = "none"; pop.classList.remove("dictionary"); }
  const body = $("help-pop-body");
  if (body) body.classList.remove("dictionary-body");
  if (helpOpenBtn) helpOpenBtn.classList.remove("active");
  helpOpenBtn = null; helpOpenEl = null; helpOpenKey = null;
}
function toggleHelp(btn, el, key) {
  if (helpOpenBtn === btn) { closeHelp(); return; }
  closeHelp();
  helpOpenBtn = btn; helpOpenEl = el; helpOpenKey = key;
  btn.classList.add("active");
  const pop = $("help-popover");
  renderHelpContent();
  pop.classList.toggle("dictionary", key === "insult_dict");
  $("help-pop-body").classList.toggle("dictionary-body", key === "insult_dict");
  pop.style.display = "block";
  pop.style.left = "0px"; pop.style.top = "0px";
  const r = btn.getBoundingClientRect();
  const pw = pop.offsetWidth, ph = pop.offsetHeight;
  let x = r.left, y = r.bottom + 8;
  if (x + pw > window.innerWidth - 8) x = window.innerWidth - pw - 8;
  if (x < 8) x = 8;
  if (y + ph > window.innerHeight - 8) y = r.top - ph - 8;
  if (y < 8) y = 8;
  pop.style.left = x + "px"; pop.style.top = y + "px";
}
function decorateHelp(scope) {
  (scope || document).querySelectorAll("[data-help]:not([data-help-done])").forEach((el) => {
    el.dataset.helpDone = "1";
    const key = el.dataset.help;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn-help";
    btn.textContent = t("help_pill");
    btn.title = t("help_label");
    btn.setAttribute("aria-label", t("help_label"));
    btn.addEventListener("click", (ev) => { ev.stopPropagation(); toggleHelp(btn, el, key); });
    el._helpBtn = btn;
    el.insertAdjacentElement("afterend", btn);
    helpPills.add({ el, btn });
    syncHelpVisibility(el, btn);
  });
}
document.addEventListener("click", (ev) => {
  if (!helpOpenBtn) return;
  const pop = $("help-popover");
  if (pop && !pop.contains(ev.target)) closeHelp();
});
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") closeHelp(); });
window.addEventListener("scroll", () => closeHelp(), true);
window.addEventListener("resize", () => { closeHelp(); queueHelpSync(); });
$("help-pop-close").addEventListener("click", (ev) => { ev.stopPropagation(); closeHelp(); });
$("btn-insult-dict").addEventListener("click", (ev) => {
  ev.stopPropagation();
  const btn = $("btn-insult-dict");
  toggleHelp(btn, btn, "insult_dict");
});

/* ---------------- State ---------------- */
let ws = null;
let reconnectTimer = null;
let state = { connected: false, camera: false, stt_listening: false, stt_available: false, animations_loaded: false };

/* ---------------- Workspace tabs ---------------- */
const WORKSPACE_TABS = ["cozmo", "jugar", "casa"];
let activeWorkspaceTab = "cozmo";
let workspaceTabChosen = false;
let workspaceInitialLocked = false;

function normalizeWorkspaceTab(name) {
  const key = String(name || "").replace(/^#/, "").toLowerCase();
  if (WORKSPACE_TABS.includes(key)) return key;
  const aliases = {
    chat: "cozmo", talk: "cozmo", play: "jugar", game: "jugar",
    house: "casa", mind: "casa", memoria: "casa", memory: "casa", recuerdos: "casa",
  };
  return aliases[key] || "";
}

// Legacy deep links from the 5-tab layout: #memoria opens Casa → Recuerdos,
// #ajustes opens the settings gear dialog.
function legacyWorkspacePanel(name) {
  const key = String(name || "").replace(/^#/, "").toLowerCase();
  if (key === "memoria" || key === "memory" || key === "recuerdos") return "memoria";
  if (key === "ajustes" || key === "settings") return "settings";
  return "";
}

function refreshMemories() {
  loadPhotos();
  loadDiary();
  loadPetActivity();
  loadRagMemory();
}

function openMemories(opts = {}) {
  const details = $("card-memories");
  if (!details) return;
  if (!details.open) details.open = true;
  else refreshMemories();
  if (opts.scroll !== false) {
    try { details.scrollIntoView({ block: "start" }); } catch (_) { /* noop */ }
  }
}

function activateWorkspaceTab(name, opts = {}) {
  const key = normalizeWorkspaceTab(name);
  if (!key) return false;
  activeWorkspaceTab = key;
  if (opts.user) workspaceTabChosen = true;
  WORKSPACE_TABS.forEach((tab) => {
    const btn = $("tab-" + tab);
    const panel = $("panel-" + tab);
    const on = tab === key;
    if (btn) {
      btn.setAttribute("aria-selected", on ? "true" : "false");
      btn.tabIndex = on ? 0 : -1;
      btn.classList.toggle("active", on);
    }
    if (panel) {
      if (on) panel.removeAttribute("hidden");
      else panel.setAttribute("hidden", "");
    }
  });
  if (opts.focus) {
    const btn = $("tab-" + key);
    if (btn) btn.focus();
  }
  try {
    if (opts.user && opts.store !== false) localStorage.setItem("cozmo_workspace_tab", key);
  } catch (_) { /* private mode */ }
  try {
    if (opts.user && opts.hash !== false) history.replaceState(null, "", "#" + key);
  } catch (_) { /* file/old browser */ }
  if (key === "casa") {
    renderProfileLine(state.user_personality || null);
    if (window.__cozmoHouse && window.CozmoHouse3D && typeof window.CozmoHouse3D.setHouse === "function") {
      try { window.CozmoHouse3D.setHouse(window.__cozmoHouse); } catch (_) { /* preview */ }
    }
  }
  try { window.dispatchEvent(new Event("resize")); } catch (_) { /* noop */ }
  return true;
}

function initTabs() {
  const tabButtons = [...document.querySelectorAll("#workspace-tabs [role=tab]")];
  tabButtons.forEach((btn, idx) => {
    btn.addEventListener("click", () => activateWorkspaceTab(btn.dataset.tab, { user: true }));
    btn.addEventListener("keydown", (e) => {
      let next = null;
      if (e.key === "ArrowRight") next = (idx + 1) % tabButtons.length;
      else if (e.key === "ArrowLeft") next = (idx - 1 + tabButtons.length) % tabButtons.length;
      else if (e.key === "Home") next = 0;
      else if (e.key === "End") next = tabButtons.length - 1;
      if (next == null) return;
      e.preventDefault();
      tabButtons[next].focus();
      activateWorkspaceTab(tabButtons[next].dataset.tab, { user: true, focus: true });
    });
  });
  const rawHash = location.hash;
  const hashTab = normalizeWorkspaceTab(rawHash);
  const hashPanel = legacyWorkspacePanel(rawHash);
  let saved = "";
  try { saved = localStorage.getItem("cozmo_workspace_tab") || ""; } catch (_) { /* ignore */ }
  const initial = hashTab || normalizeWorkspaceTab(saved) || "cozmo";
  workspaceInitialLocked = !!(hashTab || normalizeWorkspaceTab(saved) || hashPanel);
  activeWorkspaceTab = initial;
  activateWorkspaceTab(initial, { store: false, hash: false });
  if (hashPanel === "memoria") openMemories({ scroll: false });
  if (hashPanel === "settings") setTimeout(openSettings, 0);
  window.addEventListener("hashchange", () => {
    const raw = location.hash;
    const panel = legacyWorkspacePanel(raw);
    if (panel === "memoria") {
      activateWorkspaceTab("casa", { user: true, hash: false });
      openMemories();
      return;
    }
    if (panel === "settings") { openSettings(); return; }
    const h = normalizeWorkspaceTab(raw);
    if (h) activateWorkspaceTab(h, { user: true, hash: false });
  });
  window.activateTab = (name, opts = {}) => {
    const raw = String(name || "").replace(/^#/, "").toLowerCase();
    const panel = legacyWorkspacePanel(raw);
    if (panel === "memoria") {
      const ok = activateWorkspaceTab("casa", {
        user: opts.user !== false, store: false, hash: false, ...opts,
      });
      openMemories();
      return ok;
    }
    if (panel === "settings") { openSettings(); return true; }
    return activateWorkspaceTab(name, {
      user: opts.user !== false, store: false, hash: false, ...opts,
    });
  };
  window.getActiveTab = () => activeWorkspaceTab;
  window.openSettings = openSettings;
  window.openMemories = openMemories;
  const memCard = $("card-memories");
  if (memCard) {
    memCard.addEventListener("toggle", () => { if (memCard.open) refreshMemories(); });
  }
}
let cameraOn = false;
let listening = false;
let animRequested = false;
let voiceOverlayOpen = false;
let voicePendingReply = false;
let voiceWaveRaf = null;
let voiceWaveMode = "idle";
let voiceMicErrorUntil = 0;
let voiceLocalSpeakingUntil = 0;
let voiceFocusReturn = null;
let bjOpen = false;
let bjScanned = [];
let bjScanBusy = false;
let bjFocusReturn = null;
let bjCurrentState = null;
let wizardFocusReturn = null;

const EMOTION_EMOJIS = {
  happy: "😊", sad: "😢", curious: "🤔", excited: "🤩",
  tired: "😴", bored: "🙄", scared: "😨", angry: "😠",
};
const EMOTION_LABELS = {
  es: { happy: "Feliz", sad: "Triste", curious: "Curioso", excited: "Emocionado", tired: "Cansado", bored: "Aburrido", scared: "Asustado", angry: "Enfadado" },
  en: { happy: "Happy", sad: "Sad", curious: "Curious", excited: "Excited", tired: "Tired", bored: "Bored", scared: "Scared", angry: "Angry" },
};
const SWATCH_COLORS = ["red", "green", "blue", "yellow", "purple", "orange", "white", "off"];
const SWATCH_RGB = {
  red: "#ff0000", green: "#00ff00", blue: "#0000ff", yellow: "#ffff00",
  purple: "#800080", orange: "#ffa500", white: "#ffffff", off: "#202020",
};

/* ---------------- WebSocket ---------------- */
function connectWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws`);

  ws.onopen = () => {
    log("WebSocket conectado", "ok");
    send({ action: "get_status" });
    // Greet before heavier voice/model discovery so the check-in is immediate.
    send({ action: "friend_checkin" });
    send({ action: "voices" });
    send({ action: "models" });
  };
  ws.onclose = () => {
    log("WebSocket cerrado, reintentando...", "warn");
    setConnState(false);
    reconnectTimer = setTimeout(connectWS, 2000);
  };
  ws.onerror = () => {};
  ws.onmessage = (ev) => {
    let msg;
    try { msg = JSON.parse(ev.data); } catch { return; }
    handleMessage(msg);
  };
}

function send(obj) {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(obj));
}

function handleMessage(msg) {
  switch (msg.type) {
    case "status": onStatus(msg); break;
    case "camera": onCameraFrame(msg); break;
    case "objects": onObjects(msg); break;
    case "log": log(msg.message, msg.level); break;
    case "error": log(msg.message, "error"); break;
    case "chat": addChat(msg.role, msg.text, msg.via); appendWizardChat(msg); break;
    case "blackjack": if (msg.event === "open") openBlackjack(); break;
    case "blackjack_scan": handleBlackjackScan(msg); break;
    case "stt": onSTT(msg); break;
    case "photo": onPhoto(msg); break;
    case "recording_saved": log(`🎬 ${msg.file} → ${msg.url}`, "ok"); break;
    case "anim_list": onAnimList(msg); break;
    case "voices": onVoices(msg); break;
    case "models": onModels(msg); break;
    case "pet_activity": renderPetActivity(msg.entries); break;
    case "sim_state": onSimState(msg); break;
    case "sim_anim": onSimAnim(msg); break;
    case "sim_anim_end": onSimAnimEnd(msg); break;
    case "house": onHouse(msg); break;
    case "soul": onSoul(msg); break;
    case "pong": break;
  }
}

/* ---------------- Live twin state & animations (~20 Hz) ---------------- */
function onSimState(msg) {
  if (!msg || !msg.telemetry) return;
  const tel = msg.telemetry;
  state = { ...state, telemetry: tel };
  if (Array.isArray(msg.lights)) state.sim_lights = msg.lights;
  if (msg.face !== undefined) state.face = msg.face;
  if (msg.face_shown !== undefined) state.face_shown = msg.face_shown;
  if (msg.face_text !== undefined) state.face_text = msg.face_text;
  if (msg.speaking !== undefined) {
    state.speaking = !!msg.speaking;
    if (state.speaking) voiceLocalSpeakingUntil = 0;
  }
  if (msg.cube_seen !== undefined) {
    state.cube = { ...(state.cube || {}), seen: !!msg.cube_seen };
  }
  renderTelemetry(tel);
  if (state.face_expressions) renderSimFace(state);
  updateVoiceOverlay();
  const stopSpeakBtn = $("btn-stop-speaking");
  if (stopSpeakBtn) stopSpeakBtn.style.display = state.speaking ? "" : "none";
  const simStatus = $("sim-status");
  if (simStatus && state.sim_mode) {
    const parts = [];
    const pose = tel.pose || {};
    if (pose.x !== undefined) {
      parts.push(`📍 ${Math.round(pose.x)}, ${Math.round(pose.y)} · ${Math.round(pose.angle_deg)}°`);
    }
    parts.push(tel.on_charger ? `🔌 ${t("sim_charger")}` : `🧲 ${t("sim_floor")}`);
    parts.push(state.cube && state.cube.seen ? `🧱 ${t("sim_cube_yes")}` : `🚫 ${t("sim_cube_no")}`);
    if (state.battery_pct != null) parts.push(`🔋 ${state.battery_pct}%`);
    if (tel.picked_up) parts.push("⬆️ picked");
    if (tel.cliff) parts.push("⚠️ cliff");
    parts.push(state.sim_audio ? `🔊 ${t("sim_audio_on")}` : `🔇 ${t("sim_audio_off")}`);
    simStatus.textContent = parts.join(" · ");
  }
}

function onSimAnim(msg) {
  if (!msg || !msg.clip) return;
  window.__cozmoTwinPendingAnim = msg.clip;
  const el = $("sim-anim-label");
  if (el) el.textContent = `🎬 ${msg.name || msg.clip.name || ""}`;
  const api = window.CozmoTwin3D;
  if (api && typeof api.playAnimation === "function") api.playAnimation(msg.clip);
}

function onSimAnimEnd(msg) {
  window.__cozmoTwinPendingAnim = null;
  const el = $("sim-anim-label");
  if (el) el.textContent = "";
  const api = window.CozmoTwin3D;
  if (api && typeof api.stopAnimation === "function") api.stopAnimation(msg && msg.name);
}

/* ---------------- Cozmo's virtual house ---------------- */
function tf(key, vars) {
  let s = t(key);
  for (const [k, v] of Object.entries(vars || {})) {
    s = s.replace(new RegExp("\\{" + k + "\\}", "g"), String(v));
  }
  return s;
}

function onHouse(msg) {
  if (!msg || !msg.house) return;
  state.house = msg.house;
  renderHouse(msg.house);
  if (msg.soul) {
    state.soul = msg.soul;
    renderSoul(msg.soul);
  }
  if (msg.profile !== undefined) {
    state.user_personality = msg.profile;
    renderProfileLine(msg.profile);
  }
  if (msg.sandbox) state.sandbox = msg.sandbox;
  renderSandbox(state);
}

function onSoul(msg) {
  if (!msg || !msg.soul) return;
  state.soul = msg.soul;
  renderSoul(msg.soul);
  if (msg.profile !== undefined) {
    state.user_personality = msg.profile;
    renderProfileLine(msg.profile);
  }
  if (msg.sandbox) state.sandbox = msg.sandbox;
  renderSandbox(state);
}

function applySoulTier(stageId) {
  const tier = stageId || "rookie";
  const twin = window.CozmoTwin3D;
  if (twin && typeof twin.setSoulTier === "function") twin.setSoulTier(tier);
  const hp = window.CozmoHouse3D;
  if (hp && typeof hp.setSoulTier === "function") hp.setSoulTier(tier);
}

function renderSoul(soul) {
  const el = $("house-soul");
  if (!el || !soul) return;
  state.soul = soul;
  el.textContent = tf("soul_line", {
    stage: soul.stage || "—",
    n: (soul.acquired || []).length,
    sync: soul.pending_hardware ? t("soul_sync_pending") : t("soul_sync_done"),
  });
  el.title = (soul.acquired || []).map((i) => i.name).join(", ");
  if (soul.stage_id) applySoulTier(soul.stage_id);
}

function applyHousePersonality(profile) {
  const p = profile || state.user_personality || null;
  const twin = window.CozmoTwin3D;
  if (twin && typeof twin.setPersonality === "function") {
    try { twin.setPersonality(p); } catch (_) { /* 3D not ready yet */ }
  }
  const hp = window.CozmoHouse3D;
  if (hp && typeof hp.setPersonality === "function") {
    try { hp.setPersonality(p); } catch (_) { /* preview not ready yet */ }
  }
}

function renderHousePlan(h) {
  const el = $("house-plan");
  if (!el) return;
  const house = h || state.house;
  if (!house) { el.textContent = ""; return; }
  const built = new Set(house.built || []);
  const stages = house.stages || [];
  const nameOf = (id) => {
    const st = stages.find((s) => s.id === id);
    return st ? st.name : id;
  };
  const pending = (house.order || []).filter((id) => !built.has(id));
  const bits = [];
  if (pending.length) {
    const list = pending.slice(0, 3).map(nameOf).join(" → ");
    bits.push(tf("house_plan_order", { list }));
  } else {
    bits.push(t("house_plan_done"));
  }
  const tier = house.tier || "rookie";
  bits.push(t("house_tier_" + (["rookie", "sassy", "rebel", "legend"].includes(tier) ? tier : "rookie")));
  el.textContent = bits.join(" · ");
  el.title = house.tier_desc || "";
}

function renderProfileLine(profile) {
  const el = $("house-forge");
  const p = profile || state.user_personality || (state.settings && state.settings.user_personality) || null;
  applyHousePersonality(p);
  renderHousePlan(state.house || null);
  if (!el) return;
  if (!p || (!p.chats && !p.style && !p.interest && !p.banter && !p.note)) {
    el.textContent = t("house_forge_blank");
    return;
  }
  const chats = Number(p.chats || 0);
  const styleLbl = t("profile_style_" + (p.style_effective || p.style || "sarcastic"));
  const intKey = p.interest_effective || p.interest || "";
  const intLbl = intKey ? t("profile_interest_" + intKey) : "";
  const intTxt = intLbl ? " · " + tf("house_forge_interest", { interest: intLbl }) : "";
  if (chats <= 0) {
    el.textContent = tf("house_forge_quiz", { style: styleLbl, interest: intTxt });
  } else {
    el.textContent = tf(chats === 1 ? "house_forge_line_one" : "house_forge_line", { n: chats, style: styleLbl, interest: intTxt });
  }
}

function renderSandbox(s) {
  const card = $("card-sandbox");
  if (!card || !s) return;
  const sim = !!s.sim_mode;
  const active = !!s.twin_session;
  const accepted = !active && !!s.twin_accepted;
  card.style.display = sim ? "" : "none";
  document.body.classList.toggle("twin-sandbox", sim && active);
  const quickbar = $("twin-quickbar");
  if (!sim) {
    if (quickbar) quickbar.hidden = true;
    const hiddenBadge = $("tab-badge-casa");
    if (hiddenBadge) hiddenBadge.textContent = "";
    return;
  }
  const sb = s.sandbox || {};
  const stats = sb.stats || {};
  if (quickbar) {
    quickbar.hidden = !active;
    if (active) {
      const qStatus = $("twin-quick-status");
      if (qStatus) {
        const n = Object.keys(sb.changes || {}).length;
        const level = Number(stats.house_level || 0);
        qStatus.textContent = n
          ? tf("twin_quick_status_changes", { level, n })
          : tf("twin_quick_status_same", { level });
      }
    }
  }
  const stateEl = $("sandbox-state");
  if (stateEl) {
    stateEl.textContent = active
      ? t("sandbox_state_active")
      : accepted ? t("sandbox_state_accepted") : t("sandbox_state_none");
  }
  const activeOnly = ["btn-sandbox-accept", "btn-sandbox-discard", "btn-sandbox-god-house", "btn-sandbox-god-soul", "btn-sandbox-quiz"];
  activeOnly.forEach((id) => {
    const el = $(id);
    if (el) el.style.display = active ? "" : "none";
  });
  const newBtn = $("btn-sandbox-new");
  if (newBtn) newBtn.style.display = !active && sim ? "" : "none";
  const hwBtn = $("btn-sandbox-hardware");
  if (hwBtn) hwBtn.style.display = accepted ? "" : "none";
  const godHint = $("sandbox-god-hint");
  if (godHint) godHint.style.display = active ? "" : "none";
  const box = $("sandbox-summary");
  const casaBadge = $("tab-badge-casa");
  if (casaBadge) {
    const n = active ? Object.keys(sb.changes || {}).length : 0;
    casaBadge.textContent = n ? String(n) : "";
    casaBadge.title = n ? t("tab_badge_pending") : "";
  }
  if (!box) return;
  box.innerHTML = "";
  const worldLine = document.createElement("div");
  worldLine.className = "sandbox-world-line";
  const profileTxt = stats.profile_style_name
    ? stats.profile_style_name + (stats.profile_interest_name ? " · " + stats.profile_interest_name : "")
    : t("sandbox_blank_profile");
  worldLine.textContent = tf("sandbox_summary", {
    level: Number(stats.house_level || 0),
    tier: stats.house_tier_name || "",
    stage: stats.soul_stage_name || "—",
    profile: profileTxt,
  });
  box.appendChild(worldLine);
  if (active) {
    const changes = sb.changes || {};
    const line = document.createElement("div");
    line.className = "sandbox-changes-line";
    if (sb.changed) {
      const bits = [];
      if (changes.house_level) bits.push(tf("sandbox_change_house", { n: changes.house_level, level: stats.house_level || 0 }));
      if (changes.soul_xp || changes.soul_stage) bits.push(tf("sandbox_change_soul", { n: changes.soul_xp || 0, stage: stats.soul_stage_name || "" }));
      if (changes.profile || changes.profile_chats) bits.push(tf("sandbox_change_profile", { n: changes.profile_chats || 1, style: stats.profile_style_name || t("sandbox_blank_profile") }));
      if (changes.memory) bits.push(tf("sandbox_change_memory", { n: changes.memory }));
      if (changes.settings) bits.push(t("sandbox_change_settings"));
      if (changes.house_play) bits.push(t("sandbox_change_house_play"));
      if (!bits.length) bits.push(t("sandbox_change_other"));
      line.textContent = "✨ " + t("sandbox_changes_title") + " " + bits.join(" · ");
    } else {
      line.textContent = t("sandbox_no_changes");
    }
    box.appendChild(line);
  } else if (accepted) {
    const line = document.createElement("div");
    line.className = "sandbox-changes-line";
    line.textContent = t("sandbox_accepted_hint");
    box.appendChild(line);
  }
}

function initSandbox() {
  const accept = $("btn-sandbox-accept");
  if (accept) accept.addEventListener("click", () => send({ action: "twin_session", cmd: "accept" }));
  const discard = $("btn-sandbox-discard");
  if (discard) discard.addEventListener("click", () => {
    if (!confirm(t("sandbox_confirm_discard"))) return;
    send({ action: "twin_session", cmd: "discard" });
  });
  const newBtn = $("btn-sandbox-new");
  if (newBtn) newBtn.addEventListener("click", () => send({ action: "twin_session", cmd: "start" }));
  const hwBtn = $("btn-sandbox-hardware");
  if (hwBtn) hwBtn.addEventListener("click", () => send({ action: "dev_mode", mode: "hardware" }));
  const godHouse = $("btn-sandbox-god-house");
  if (godHouse) godHouse.addEventListener("click", () => send({ action: "sandbox", cmd: "god_house" }));
  const godSoul = $("btn-sandbox-god-soul");
  if (godSoul) godSoul.addEventListener("click", () => send({ action: "sandbox", cmd: "god_soul" }));
  const quiz = $("btn-sandbox-quiz");
  if (quiz) quiz.addEventListener("click", () => openWizard(8));
  const quickAccept = $("btn-twin-quick-accept");
  if (quickAccept) quickAccept.addEventListener("click", () => send({ action: "twin_session", cmd: "accept" }));
  const quickDiscard = $("btn-twin-quick-discard");
  if (quickDiscard) quickDiscard.addEventListener("click", () => {
    if (!confirm(t("sandbox_confirm_discard"))) return;
    send({ action: "twin_session", cmd: "discard" });
  });
  const quickCasa = $("btn-twin-quick-casa");
  if (quickCasa) quickCasa.addEventListener("click", () => {
    activateWorkspaceTab("casa", { store: false, hash: false });
    const sbCard = $("card-sandbox");
    if (sbCard) setTimeout(() => { try { sbCard.scrollIntoView({ block: "start" }); } catch (_) { /* noop */ } }, 40);
  });
}

const HOUSE_TOGGLES = new Set(["door", "lamp", "window", "fairy", "gamer"]);

function renderHouse(h) {
  if (!h) return;
  state.house = h;
  window.__cozmoHouse = h;
  const card = $("card-house");
  if (card) card.style.display = "";
  const twin = window.CozmoTwin3D;
  if (twin && typeof twin.setHouse === "function") twin.setHouse(h);
  const hp = window.CozmoHouse3D;
  if (hp && typeof hp.setHouse === "function") hp.setHouse(h);
  const badge = $("house-level-badge");
  if (badge) badge.textContent = h.complete ? t("house_complete") : `${t("house_level")} ${h.level}/${h.max_level}`;
  const badgeText = h.complete ? t("house_complete") : `${t("house_level")} ${h.level}/${h.max_level}`;
  const preview = $("house-preview");
  if (preview) preview.dataset.level = String(h.level || 0);
  const previewLevel = $("house-preview-level");
  if (previewLevel) previewLevel.textContent = badgeText;
  const partsCount = $("house-parts-count");
  if (partsCount) {
    const built = (h.stages || []).filter((s) => s.built).length;
    partsCount.textContent = `${built}/${(h.stages || []).length}`;
  }
  const cur = h.current || {};
  const emoji = $("house-stage-emoji");
  if (emoji) emoji.textContent = cur.emoji || "🏠";
  const nameEl = $("house-stage-name");
  if (nameEl) nameEl.textContent = cur.name || "";
  const descEl = $("house-stage-desc");
  if (descEl) descEl.textContent = cur.desc || "";
  const fill = $("house-progress-fill");
  const label = $("house-progress-label");
  const bar = $("house-progressbar");
  const nxt = h.next;
  if (nxt) {
    const pct = nxt.cost ? Math.round((nxt.progress / nxt.cost) * 100) : 0;
    if (fill) fill.style.width = pct + "%";
    if (bar) bar.setAttribute("aria-valuenow", String(pct));
    if (label) label.textContent = tf("house_progress", { p: nxt.progress, n: nxt.cost, name: nxt.name });
  } else {
    if (fill) fill.style.width = "100%";
    if (bar) bar.setAttribute("aria-valuenow", "100");
    if (label) label.textContent = t("house_maxed");
  }
  const parts = $("house-parts");
  if (parts) {
    parts.innerHTML = "";
    for (const st of h.stages || []) {
      const row = document.createElement("div");
      row.className = "house-part" + (st.built ? " built" : st.active ? " active" : "");
      const check = document.createElement("span");
      check.className = "house-part-check";
      check.textContent = st.built ? "✅" : st.active ? "🔨" : "🔒";
      check.setAttribute("aria-hidden", "true");
      const em = document.createElement("span");
      em.textContent = st.emoji || "";
      em.setAttribute("aria-hidden", "true");
      const nm = document.createElement("span");
      nm.className = "house-part-name";
      nm.textContent = st.name;
      const tag = document.createElement("span");
      tag.className = "house-part-tag";
      tag.textContent = st.built ? t("house_built_badge") : st.active ? t("house_stage_next") : t("house_stage_pending");
      row.appendChild(check);
      row.appendChild(em);
      row.appendChild(nm);
      row.appendChild(tag);
      parts.appendChild(row);
    }
  }
  const chips = $("house-idea-chips");
  if (chips) {
    chips.innerHTML = "";
    for (let i = 1; i <= 8; i++) {
      const txt = t("house_chip_" + i);
      const b = document.createElement("button");
      b.type = "button";
      b.className = "house-chip";
      b.dataset.houseChip = txt;
      b.textContent = txt;
      chips.appendChild(b);
    }
  }
  const ideasBox = $("house-ideas");
  if (ideasBox) {
    ideasBox.innerHTML = "";
    const title = document.createElement("div");
    title.className = "house-ideas-title";
    title.textContent = `${t("house_ideas_title")} (${h.ideas_count || 0})`;
    ideasBox.appendChild(title);
    const ideas = (h.ideas || []).slice().reverse();
    if (!ideas.length) {
      const empty = document.createElement("div");
      empty.className = "hint";
      empty.textContent = t("house_ideas_none");
      ideasBox.appendChild(empty);
    } else {
      for (const idea of ideas.slice(0, 3)) {
        const item = document.createElement("div");
        item.className = "house-idea";
        item.textContent = (idea.source === "cozmo" ? "🏠 " : "«") + idea.text + (idea.source === "cozmo" ? "" : "»");
        if (idea.stage) {
          const st = (h.stages || []).find((x) => x.id === idea.stage);
          if (st) {
            const tag = document.createElement("span");
            tag.className = "house-idea-tag";
            tag.textContent = "🏗️ " + st.name;
            item.appendChild(tag);
          }
        }
        ideasBox.appendChild(item);
      }
    }
  }
  const TARGET_STAGE = {
    door: "door", window: "window", lamp: "lamp", books: "reading",
    cushion: "reading", plant: "plant", fairy: "garden", cubes: "cubes", gamer: "teen",
  };
  const builtSet = new Set(h.built || []);
  const reqs = h.requirements || {};
  const flags = h.flags || {};
  const counters = h.counters || {};
  if (h.tier) applySoulTier(h.tier);
  applyHousePersonality(state.user_personality || null);
  renderHousePlan(h);
  document.querySelectorAll("#house-actions [data-house-target]").forEach((btn) => {
    const target = btn.dataset.houseTarget;
    const need = Number(reqs[target] || 0);
    const reqStageId = TARGET_STAGE[target] || "";
    const built = Array.isArray(h.built)
      ? builtSet.has(reqStageId)
      : Number(h.level || 0) >= need;
    btn.disabled = !built;
    const stage = (h.stages || []).find((s) => s.id === reqStageId)
      || (h.stages || []).find((s) => s.level === need);
    btn.title = built ? "" : tf("house_locked_title", { name: stage ? stage.name : "" });
    const stEl = $("house-state-" + target);
    if (HOUSE_TOGGLES.has(target)) {
      const on = !!flags[target];
      btn.classList.toggle("active", on && built);
      btn.setAttribute("aria-pressed", built ? (on ? "true" : "false") : "false");
      if (stEl) stEl.textContent = built ? (on ? t("house_state_on") : t("house_state_off")) : "";
    } else {
      btn.classList.remove("active");
      const n = target === "books" ? counters.books : target === "cushion" ? counters.cushion : target === "cubes" ? counters.cubes : counters.water;
      if (stEl) stEl.textContent = built && n ? "×" + n : "";
    }
  });
  window.__cozmoHouseRendered = true;
}

function initHouse() {
  const input = $("house-advice-input");
  const btn = $("btn-house-advice");
  const submit = () => {
    const text = (input && input.value ? input.value : "").trim();
    if (!text) {
      if (input) input.focus();
      return;
    }
    input.value = "";
    send({ action: "house", cmd: "advice", text });
  };
  if (btn) btn.addEventListener("click", submit);
  if (input) input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); submit(); }
  });
  document.querySelectorAll("#house-actions [data-house-target]").forEach((b) => {
    b.addEventListener("click", () => {
      if (b.disabled) return;
      send({ action: "house", cmd: "interact", target: b.dataset.houseTarget });
    });
  });
  const chips = $("house-idea-chips");
  if (chips) chips.addEventListener("click", (e) => {
    const chip = e.target.closest("[data-house-chip]");
    if (!chip) return;
    send({ action: "house", cmd: "advice", text: chip.dataset.houseChip });
  });
  const talk = $("btn-house-talk");
  if (talk) talk.addEventListener("click", () => {
    send({ action: "chat", text: t("house_ask_text") });
  });
  const home = $("btn-house-home");
  if (home) home.addEventListener("click", () => send({ action: "house", cmd: "go_home" }));
  const expand3d = $("btn-house-3d-expand");
  if (expand3d) expand3d.addEventListener("click", () => {
    const api = window.CozmoHouse3D;
    if (api && typeof api.toggleExpand === "function") api.toggleExpand();
    syncHouseExpandButton(!!(api && api.isExpanded && api.isExpanded()));
  });
  window.addEventListener("cozmo-house-expand", (ev) => {
    syncHouseExpandButton(!!(ev.detail && ev.detail.expanded));
  });
  const reset3d = $("btn-house-3d-reset");
  if (reset3d) reset3d.addEventListener("click", () => {
    const api = window.CozmoHouse3D;
    if (api && typeof api.resetView === "function") api.resetView();
  });
  // Hook used by the 3D viewer when the user clicks a house object.
  window.__cozmoHouseInteract = (target) => {
    if (!target) return;
    send({ action: "house", cmd: "interact", target });
  };
  window.__cozmoHouseAdvice = (text) => {
    if (!text) return;
    send({ action: "house", cmd: "advice", text });
  };
  const exportBtn = $("btn-profile-export");
  if (exportBtn) exportBtn.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/profile");
      if (!res.ok) throw new Error("export failed");
      const data = await res.json();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "cozmo-user-profile.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1500);
      log(t("profile_export_ok"), "ok");
    } catch (_) {
      log(t("profile_import_err"), "error");
    }
  });
  const importBtn = $("btn-profile-import");
  const importFile = $("profile-import-file");
  if (importBtn && importFile) {
    importBtn.addEventListener("click", () => importFile.click());
    importFile.addEventListener("change", async () => {
      const file = importFile.files && importFile.files[0];
      if (!file) return;
      try {
        const text = await file.text();
        const payload = JSON.parse(text);
        const res = await fetch("/api/profile", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (!res.ok) throw new Error("import failed");
        log(t("profile_import_ok"), "ok");
      } catch (_) {
        log(t("profile_import_err"), "error");
      } finally {
        importFile.value = "";
      }
    });
  }
  renderProfileLine(null);
}

/* ---------------- Status ---------------- */
function onStatus(s) {
  const wasConnected = state.connected;
  const wasAnimLoaded = !!state.animations_loaded;
  state = { ...state, ...s };
  if (s.speaking) voiceLocalSpeakingUntil = 0;
  // Effective connection = socket open AND fresh robot heartbeat.
  const robotOn = s.robot_link_ok !== undefined ? !!s.robot_link_ok : !!s.connected;
  state.robot_on = robotOn;
  if (s.lang && s.lang !== lang) { lang = s.lang; applyI18n(); }
  if (!window._langRestored) {
    window._langRestored = true;
    const savedLang = localStorage.getItem("cozmo_lang");
    if (savedLang && savedLang !== s.lang) send({ action: "lang", lang: savedLang });
  }

  $("version").textContent = "v" + (s.version || "?");
  setConnState(robotOn);
  if (s.battery) {
    const pct = (s.battery_pct !== null && s.battery_pct !== undefined)
      ? ` · ${s.battery_pct}%` : "";
    $("battery").textContent = s.battery.toFixed(2) + "V" + pct;
  } else {
    $("battery").textContent = "—";
  }
  $("battery-pill").classList.toggle(
    "low", !!s.low_battery || (s.battery_pct != null && s.battery_pct < 20)
  );
  if (state.robot_on) setRobotState("on");
  else if (s.connected && s.heartbeat_age_s != null)
    setRobotState("off", `${Math.round(s.heartbeat_age_s)}s`);
  renderBattery(s);
  renderFriendship(s);
  if (s.blackjack) renderBlackjack(s.blackjack);
  updateWizardConn();

  // AI model (Ollama)
  if (s.llm_model) {
    const msel = $("model-select");
    if (![...msel.options].some((o) => o.value === s.llm_model)) {
      msel.appendChild(new Option(s.llm_model, s.llm_model));
    }
    if (!msel.matches(":focus")) msel.value = s.llm_model;
  }

  // Emotion
  if (s.emotion) {
    $("emotion-emoji").textContent = s.emotion.emoji || "🤔";
    $("emotion-name").textContent = s.emotion.name || "?";
    $("boredom-fill").style.width = Math.min(100, (s.emotion.boredom / 30) * 100) + "%";
    document.querySelectorAll(".emotion-btn").forEach((b) =>
      b.classList.toggle("active", b.dataset.emotion === s.emotion.name));
  }

  // Personalities (rebuild on language change too)
  if (s.personalities) {
    const sel = $("personality");
    if (sel.dataset.lang !== lang || sel.options.length !== Object.keys(s.personalities).length) {
      sel.innerHTML = "";
      for (const [key, label] of Object.entries(s.personalities)) {
        const opt = document.createElement("option");
        opt.value = key; opt.textContent = label;
        sel.appendChild(opt);
      }
      sel.dataset.lang = lang;
    }
    sel.value = s.personality;
    updatePersonalityPreviews(s.personality);
  }

  // Voice (TTS) presets and selected voice
  if (s.tts_presets) {
    const sel = $("voice-preset");
    if (sel.dataset.lang !== lang || sel.options.length !== Object.keys(s.tts_presets).length) {
      sel.innerHTML = "";
      for (const [key, label] of Object.entries(s.tts_presets)) {
        sel.appendChild(new Option(label, key));
      }
      sel.dataset.lang = lang;
    }
    if (s.tts_preset) sel.value = s.tts_preset;
  }
  const vsel = $("voice-select");
  if (vsel.options.length > 1 && !vsel.matches(":focus")) {
    vsel.value = s.tts_voice || "";
  }

  // Eye expression (shape only; panel color is fixed)
  if (s.face_expressions) {
    const fsel = $("face-select");
    if (fsel.dataset.lang !== lang || fsel.options.length !== Object.keys(s.face_expressions).length) {
      fsel.innerHTML = "";
      for (const [key, label] of Object.entries(s.face_expressions)) {
        fsel.appendChild(new Option(label, key));
      }
      fsel.dataset.lang = lang;
    }
    fsel.value = s.face || "auto";
    renderSimFace(s);
  }

  // Cozmo's virtual house card: visible in both the twin and physical hardware.
  const houseCard = $("card-house");
  if (houseCard) houseCard.style.display = "";
  if (s.house) renderHouse(s.house);
  if (s.soul) renderSoul(s.soul);
  if (s.user_personality !== undefined) state.user_personality = s.user_personality;
  if (houseCard && houseCard.offsetParent !== null) renderProfileLine(state.user_personality || null);
  renderSandbox(s);

  // Telemetry + animation picker
  renderTelemetry(s.telemetry);
  syncAnimations(s, wasConnected, wasAnimLoaded);

  // STT button
  listening = !!s.stt_listening;
  $("btn-talk").style.display = s.stt_available ? "" : "none";
  const stopSpeakBtn = $("btn-stop-speaking");
  if (stopSpeakBtn) stopSpeakBtn.style.display = s.speaking ? "" : "none";
  updateVoiceOverlay();
  const sttInfo = $("stt-lang-info");
  if (sttInfo) {
    sttInfo.textContent = !s.stt_available
      ? (lang === "es" ? "🎤 Reconocimiento de voz: no disponible (falta modelo Vosk)" : "🎤 Voice recognition: unavailable (no Vosk model)")
      : s.stt_lang === "en"
        ? (lang === "es" ? "🎤 Reconocimiento de voz: inglés (Vosk EN)" : "🎤 Voice recognition: English (Vosk EN)")
        : (lang === "es" ? "🎤 Reconocimiento de voz: español (Vosk ES)" : "🎤 Voice recognition: Spanish (Vosk ES)");
  }
  $("btn-talk").classList.toggle("active", listening);
  $("btn-talk").disabled = !!s.wake_mode;
  updateTalkHint();

  if (s.insult_words) insultWords = s.insult_words;

  // Conversation mode: visible segmented control in the Talk subsection.
  // The pause only applies to Hands-free, so it is disabled in Push-to-talk.
  const cmodeRow = $("conv-mode-row");
  const cpause = $("conv-pause-select");
  if (cmodeRow && cpause) {
    cmodeRow.style.display = s.stt_available ? "" : "none";
    const mode = s.conv_mode || "button";
    $("conv-mode-button").classList.toggle("active", mode === "button");
    $("conv-mode-free").classList.toggle("active", mode === "free");
    const kwBtn = $("conv-mode-keyword");
    if (kwBtn) kwBtn.classList.toggle("active", mode === "keyword");
    $("conv-mode-button").setAttribute("aria-pressed", mode === "button" ? "true" : "false");
    $("conv-mode-free").setAttribute("aria-pressed", mode === "free" ? "true" : "false");
    if (kwBtn) kwBtn.setAttribute("aria-pressed", mode === "keyword" ? "true" : "false");
    const pauseApplies = mode === "free" || mode === "keyword";
    cpause.disabled = !pauseApplies;
    $("conv-pause-wrap").classList.toggle("dimmed", !pauseApplies);
    if (!cpause.matches(":focus") && s.conv_pause !== undefined) {
      cpause.value = String(s.conv_pause);
    }
    const savedPause = localStorage.getItem("cozmo_conv_pause");
    if (savedPause && !cpause.dataset.applied && String(s.conv_pause) !== savedPause) {
      cpause.dataset.applied = savedPause;
      cpause.value = savedPause;
      send({ action: "conv_mode", mode: mode, pause: parseFloat(savedPause) });
    }
  }

  // Pet mode + memory
  $("btn-pet").classList.toggle("active", !!s.pet_mode);
  $("btn-narrate").classList.toggle("active", !!s.narrate);
  if (s.memory_count !== undefined) $("mem-count").textContent = s.memory_count;

  // Setup modes: cube/game card visibility follows the persisted cubes mode.
  if (s.settings) {
    const cubeCard = document.querySelector(".cube-card");
    if (cubeCard) cubeCard.style.display = s.settings.cubes_enabled === false ? "none" : "";
  }
  const searchState = $("pet-search-state");
  if (searchState) {
    searchState.textContent = s.pet_search
      ? `${t("pet_activity_searching")}: ${s.pet_search}` : "";
  }
  // Software twin mode (--sim): badge + sensor/actuator control card.
  const simBadge = $("sim-badge");
  if (simBadge) simBadge.style.display = s.sim_mode ? "" : "none";
  const simCard = $("card-sim");
  if (simCard) {
    simCard.style.display = s.sim_mode ? "" : "none";
    if (s.sim_mode) {
      const tel = s.telemetry || {};
      const pose = tel.pose || {};
      const simStatus = $("sim-status");
      if (simStatus) {
        const parts = [];
        if (pose.x !== undefined) {
          parts.push(`📍 ${Math.round(pose.x)}, ${Math.round(pose.y)} · ${Math.round(pose.angle_deg)}°`);
        }
        parts.push(tel.on_charger ? `🔌 ${t("sim_charger")}` : `🧲 ${t("sim_floor")}`);
        parts.push(s.cube && s.cube.seen ? `🧱 ${t("sim_cube_yes")}` : `🚫 ${t("sim_cube_no")}`);
        if (s.battery_pct != null) parts.push(`🔋 ${s.battery_pct}%`);
        parts.push(s.sim_audio ? `🔊 ${t("sim_audio_on")}` : `🔇 ${t("sim_audio_off")}`);
        if (tel.picked_up) parts.push("⬆️ picked");
        if (tel.cliff) parts.push("⚠️ cliff");
        simStatus.textContent = parts.join(" · ");
      }
      const cubeBox = $("sim-cube-on");
      if (cubeBox && !cubeBox.matches(":active")) {
        cubeBox.checked = !!(s.cube && s.cube.seen);
      }
    }
  }

  // At-a-glance mode strip (conversation / wake / pet / search / cubes).
  const setChip = (id, text, on, extraOff) => {
    const el = $(id);
    const val = $(id + "-val");
    if (val) val.textContent = text;
    if (el) {
      el.classList.toggle("on", !!on);
      el.classList.toggle("off", !on && !extraOff);
    }
  };
  if ($("mode-chip-conv-val")) {
    const cmode = s.conv_mode || "button";
    setChip("mode-chip-conv", t("conv_short_" + cmode) || cmode, true);
    setChip("mode-chip-wake",
      s.stt_available ? (s.wake_mode ? t("mode_on") : t("mode_off")) : "—",
      !!s.wake_mode);
    setChip("mode-chip-pet", s.pet_mode ? t("mode_on") : t("mode_off"), !!s.pet_mode);
    if (s.pet_search) {
      setChip("mode-chip-search", `🕵️ ${s.pet_search}`, true);
    } else {
      const searchReady = !(s.settings && s.settings.search_enabled === false);
      setChip("mode-chip-search", searchReady ? t("mode_ready") : t("mode_off"), searchReady);
    }
    const cubesReady = !(s.settings && s.settings.cubes_enabled === false);
    setChip("mode-chip-cubes", cubesReady ? t("mode_ready") : t("mode_off"), cubesReady);
    const brief = $("modes-brief");
    if (brief) {
      const val = (id) => ($(id) ? $(id).textContent.trim() : "—");
      brief.textContent = [
        `💬 ${val("mode-chip-conv-val")}`,
        `🗣️ ${val("mode-chip-wake-val")}`,
        `🐾 ${val("mode-chip-pet-val")}`,
        `🔍 ${val("mode-chip-search-val")}`,
        `🎮 ${val("mode-chip-cubes-val")}`,
      ].join(" · ");
    }
  }

  // Recording + faces + wake-word
  $("btn-record").classList.toggle("recording", !!s.recording);
  $("btn-faces").style.display = s.faces_available ? "" : "none";
  $("btn-faces").classList.toggle("active", !!s.faces_enabled);
  $("btn-objects").style.display = s.objects_available ? "" : "none";
  $("btn-go-home").title = (s.marked_pose && s.marked_pose.on_charger)
    ? t("go_home_base_title") : t("go_home_title");

  // Cube state (seen recently / in its lift)
  const cube = s.cube || {};
  const nlBtn = $("btn-cube-nolights");
  if (nlBtn) nlBtn.classList.toggle("active", !!s.cube_no_lights);
  const cubeEl = $("cube-state");
  if (cubeEl) {
    cubeEl.classList.toggle("charging", !!cube.carrying);
    cubeEl.textContent = cube.carrying
      ? t("cube_state_carrying")
      : cube.seen
        ? `${t("cube_state_seen")} · ${cube.age_s ?? "?"}s`
        : t("cube_state_unknown");
  }

  // Per-person face memory (learn/forget known faces)
  const showKnown = !!s.face_recognition_available;
  $("btn-learn-face").style.display = showKnown ? "" : "none";
  $("known-face-select").style.display = showKnown ? "" : "none";
  $("btn-forget-face").style.display = showKnown ? "" : "none";
  if (Array.isArray(s.known_faces)) {
    const ksel = $("known-face-select");
    const sig = s.known_faces.map((p) => `${p.face_id}:${p.name}`).join("|");
    if (ksel.dataset.sig !== sig) {
      const prev = ksel.value;
      ksel.innerHTML = "";
      ksel.appendChild(new Option("—", ""));
      for (const p of s.known_faces) ksel.appendChild(new Option(p.name, p.face_id));
      if (prev) ksel.value = prev;
      ksel.dataset.sig = sig;
    }
    $("btn-forget-face").disabled = !ksel.value;
  }
  $("btn-wake").style.display = s.stt_available ? "" : "none";
  $("btn-wake").classList.toggle("active", !!s.wake_mode);

  // Camera button
  cameraOn = !!s.camera;
  $("btn-camera").textContent = cameraOn ? t("cam_off") : t("cam_on");

  enableControls(robotOn);
  if (s.connected !== wasConnected) updateConnUI();

  // One-time friendly welcome in an empty chat (re-translated on lang switch).
  if (!window._welcomed && !$("chat-messages").children.length) {
    window._welcomed = true;
    addChat("cozmo", t("chat_welcome"));
    const welcomeEl = $("chat-messages").lastElementChild;
    if (welcomeEl) welcomeEl.dataset.welcome = "1";
  }
}

/* ---------------- Models ---------------- */
function onModels(msg) {
  const sel = $("model-select");
  const models = msg.models || [];
  wzModelsCache = models;
  const current = msg.current || state.llm_model || "";
  sel.innerHTML = "";
  for (const name of models) sel.appendChild(new Option(name, name));
  if (current && !models.includes(current)) sel.appendChild(new Option(current, current));
  if (!models.length) sel.appendChild(new Option(current || "—", current));
  const saved = localStorage.getItem("cozmo_model");
  const desired = saved && models.includes(saved) ? saved : current;
  sel.value = desired;
  if (desired && desired !== current) send({ action: "model", name: desired });
  fillWizardModelSelect();
}

/* ---------------- Battery panel ---------------- */
function renderFriendship(s) {
  const f = s.friendship;
  if (!f) return;
  const set = (id, val) => { const el = $(id); if (el) el.textContent = val; };
  set("friend-days", f.days_together ?? 1);
  set("friend-chats", f.user_messages ?? 0);
  set("friend-facts", f.facts ?? 0);
  set("friend-places", f.places ?? 0);
  const topic = (f.last_topic || "").trim();
  set("friend-last-topic", topic
    ? (lang === "es" ? `Lo último que hablamos: «${topic}»` : `Last thing we talked about: "${topic}"`)
    : t("friend_no_topic"));
  const rem = Number(f.pending_reminders || 0);
  set("friend-reminders", rem > 0
    ? (lang === "es" ? `⏰ Recordatorios pendientes: ${rem}` : `⏰ Pending reminders: ${rem}`)
    : t("friend_reminders_none"));
  const bj = s.blackjack || state.blackjack || {};
  const ch = bj.challenges || {};
  const chTotal = 6;
  const chDone = Object.values(ch).filter(Boolean).length;
  const hands = Number((bj.stats && bj.stats.hands_played) || 0);
  set("friend-challenges", chDone >= chTotal
    ? (lang === "es" ? `🏆 ¡Todos los retos de Blackjack completados! (${chDone}/${chTotal})` : `🏆 All Blackjack challenges completed! (${chDone}/${chTotal})`)
    : (lang === "es"
        ? `🏆 Retos Blackjack: ${chDone}/${chTotal} · ${hands} mano${hands === 1 ? "" : "s"} jugada${hands === 1 ? "" : "s"}`
        : `🏆 Blackjack challenges: ${chDone}/${chTotal} · ${hands} hand${hands === 1 ? "" : "s"} played`));
}

function renderBattery(s) {
  const tel = s.telemetry || {};
  const voltage = typeof s.battery === "number" ? s.battery : null;
  $("battery-big").textContent = voltage !== null ? voltage.toFixed(2) + " V" : "—";
  const parts = [];
  if (s.battery_pct !== null && s.battery_pct !== undefined) parts.push(`${s.battery_pct}%`);
  $("battery-detail").textContent = parts.join(" · ");
  const base = tel.on_charger
    ? (tel.charging ? "⚡ " + t("battery_charging") : "🔌 " + t("battery_on_base"))
    : "🔋 " + t("battery_unplugged");
  $("battery-state").textContent = base;
  $("battery-state").classList.toggle("charging", !!tel.charging);
  drawBatteryChart(s.battery_history || []);
}

function drawBatteryChart(history) {
  const canvas = $("battery-chart");
  if (!canvas) return;
  const dpr = window.devicePixelRatio || 1;
  const width = Math.max(canvas.clientWidth || canvas.parentElement.clientWidth || 260, 160);
  const height = 90;
  if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);

  const values = history
    .map((p) => (typeof p.v === "number" ? p.v : parseFloat(p.v)))
    .filter((v) => Number.isFinite(v));
  if (values.length < 2) {
    ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--text-dim").trim() || "#8b96ad";
    ctx.font = "12px system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("—", width / 2, height / 2);
    return;
  }

  const min = Math.min(...values) - 0.02;
  const max = Math.max(...values) + 0.02;
  const span = Math.max(max - min, 0.05);
  const pad = { left: 6, right: 6, top: 10, bottom: 16 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;
  const x = (i) => pad.left + (i / (values.length - 1)) * plotW;
  const y = (v) => pad.top + (1 - (v - min) / span) * plotH;

  const accent = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#4da3ff";
  const low = values[values.length - 1] < 3.5;

  // Area fill
  const grad = ctx.createLinearGradient(0, pad.top, 0, pad.top + plotH);
  grad.addColorStop(0, low ? "rgba(231,76,60,0.35)" : "rgba(77,163,255,0.30)");
  grad.addColorStop(1, "rgba(77,163,255,0.02)");
  ctx.beginPath();
  ctx.moveTo(x(0), pad.top + plotH);
  values.forEach((v, i) => ctx.lineTo(x(i), y(v)));
  ctx.lineTo(x(values.length - 1), pad.top + plotH);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();

  // Line
  ctx.beginPath();
  values.forEach((v, i) => (i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v))));
  ctx.strokeStyle = low ? "#e74c3c" : accent;
  ctx.lineWidth = 2;
  ctx.lineJoin = "round";
  ctx.stroke();

  // Last point
  const lastX = x(values.length - 1);
  const lastY = y(values[values.length - 1]);
  ctx.beginPath();
  ctx.arc(lastX, lastY, 3, 0, Math.PI * 2);
  ctx.fillStyle = low ? "#e74c3c" : accent;
  ctx.fill();

  // Min/max labels
  const dim = getComputedStyle(document.documentElement).getPropertyValue("--text-dim").trim() || "#8b96ad";
  ctx.fillStyle = dim;
  ctx.font = "10px system-ui, sans-serif";
  ctx.textAlign = "left";
  ctx.fillText(max.toFixed(2) + "V", pad.left, height - 4);
  ctx.textAlign = "right";
  ctx.fillText(min.toFixed(2) + "V", width - pad.right, height - 4);
}

/* ---------------- Telemetry ---------------- */
function renderTelemetry(tel) {
  const box = $("telemetry");
  if (!tel || !Object.keys(tel).length) { box.innerHTML = ""; return; }
  const chips = [];
  chips.push(`<span class="chip">${t("head")} ${Math.round(tel.head_deg)}°</span>`);
  chips.push(`<span class="chip">${t("lift")} ${Math.round((tel.lift || 0) * 100)}%</span>`);
  if (tel.on_charger) chips.push(`<span class="chip on">${tel.charging ? "⚡" : "🔌"} ${t("tele_charging")}</span>`);
  if (tel.picked_up) chips.push(`<span class="chip warn">✋ ${t("tele_picked")}</span>`);
  if (tel.carrying_block) chips.push(`<span class="chip">🧱 ${t("tele_cube")}</span>`);
  if (tel.cliff) chips.push(`<span class="chip warn">⚠️ ${t("tele_cliff")}</span>`);
  if (tel.orientation && tel.orientation !== "ON_THREADS")
    chips.push(`<span class="chip warn">🙃 ${t("tele_tilted")}</span>`);
  if (tel.pose && tel.pose.fresh)
    chips.push(`<span class="chip">📍 ${Math.round(tel.pose.x)}, ${Math.round(tel.pose.y)} · ${Math.round(tel.pose.angle_deg)}°</span>`);
  box.innerHTML = chips.join("");

  // Keep sliders in sync with the real position unless the user is dragging.
  if (!sliderDrag.lift && tel.lift !== undefined) {
    $("slider-lift").value = Math.round(tel.lift * 100);
  }
  if (!sliderDrag.head && tel.head_deg !== undefined) {
    const pct = ((tel.head_deg + 25) / 69.5) * 100; // -25°..+44.5°
    $("slider-head").value = Math.max(0, Math.min(100, Math.round(pct)));
  }
}

/* ---------------- Animations ---------------- */
function setAnimPlaceholder(label) {
  const sel = $("anim-select");
  if (sel.dataset.placeholder === label) return;
  sel.dataset.placeholder = label;
  sel.innerHTML = "";
  const opt = document.createElement("option");
  opt.value = ""; opt.textContent = label;
  sel.appendChild(opt);
  sel.disabled = true;
  $("btn-anim-play").disabled = true;
}

function syncAnimations(s, wasConnected, wasAnimLoaded) {
  if (!s.connected) {
    animRequested = false;
    setAnimPlaceholder(t("anim_none"));
    $("btn-anim-refresh").disabled = true;
    return;
  }
  $("btn-anim-refresh").disabled = false;
  if (s.animations_loaded) {
    if (!wasConnected || !wasAnimLoaded) requestAnimList();
  } else {
    setAnimPlaceholder(t("anim_assets_missing"));
  }
}

function requestAnimList() {
  if (animRequested) return;
  animRequested = true;
  send({ action: "anim_list" });
}

function onAnimList(msg) {
  const sel = $("anim-select");
  const names = msg.names || [];
  sel.dataset.placeholder = "";
  sel.innerHTML = "";
  if (!names.length) {
    setAnimPlaceholder(t("anim_assets_missing"));
    return;
  }
  const faceWords = ["eyes", "eyeson", "eye_", "neutral_eyes"];
  const faceNames = names.filter((n) => faceWords.some((k) => n.includes(k)));
  const rest = names.filter((n) => !faceNames.includes(n));
  for (const [label, list] of [[t("anim_group_face"), faceNames], [t("anim_group_all"), rest]]) {
    if (!list.length) continue;
    const group = document.createElement("optgroup");
    group.label = label;
    for (const name of list) group.appendChild(new Option(name, name));
    sel.appendChild(group);
  }
  sel.disabled = false;
  $("btn-anim-play").disabled = false;
}

/* ---------------- Voices ---------------- */
function onVoices(msg) {
  wzVoicesCache = msg.voices || [];
  const sel = $("voice-select");
  const current = sel.value;
  sel.innerHTML = "";
  sel.appendChild(new Option(t("voice_auto"), ""));
  for (const voice of msg.voices || []) {
    const label = voice.culture ? `${voice.name} (${voice.culture})` : voice.name;
    sel.appendChild(new Option(label, voice.name));
  }
  sel.value = state.tts_voice || current || "";
  fillWizardVoiceControls();
}

function setConnState(connected) {
  state.connected = connected;
  updateConnUI();
  enableControls(connected);
}

function setRobotState(kind, suffix = "") {
  const el = $("robot-state");
  if (!el) return;
  el.className = "robot-state " + kind;
  let text =
    kind === "on" ? t("robot_connected")
    : kind === "busy" ? t("robot_connecting")
    : t("robot_offline");
  if (kind === "off" && suffix) text = `${t("robot_no_heartbeat")} ${suffix}`;
  if (kind === "on" && state.battery_pct !== null && state.battery_pct !== undefined) {
    text += ` · 🔋 ${state.battery_pct}%`;
  }
  $("robot-state-text").textContent = text;
  const hint = $("onboard-hint");
  if (hint) hint.style.display = kind === "on" ? "none" : "";
}

function updateConnUI() {
  const dot = $("conn-dot");
  dot.className = "dot" + (state.connected ? " on" : "");
  const pill = $("conn-pill");
  pill.classList.toggle("on", !!state.connected);
  pill.classList.toggle("off", !state.connected);
  $("conn-text").textContent = state.connected ? t("robot_connected") : t("robot_offline");
  $("btn-connect").textContent = state.connected ? t("disconnect") : t("connect");
  setRobotState(state.connected ? "on" : "off");
}

function enableControls(on) {
  ["btn-camera", "btn-photo", "btn-record", "btn-faces", "btn-objects", "btn-learn-face", "btn-dance", "btn-sing", "btn-look", "btn-stop",
   "btn-cube-search", "btn-cube-approach", "btn-cube-push", "btn-cube-pickup", "btn-cube-play", "btn-cube-game",
   "btn-cube-line", "btn-cube-bring", "btn-cube-stack",
   "slider-lift", "slider-head", "color-picker",
   "pose-x", "pose-y", "pose-angle", "btn-mark-pose", "btn-go-to-pose", "btn-go-home"].forEach((id) => { $(id).disabled = !on; });
  $("btn-forget-face").disabled = !on || !$("known-face-select").value;
  $("btn-go-home").disabled = !on || !state.marked_pose;
  document.querySelectorAll(".dpad-btn").forEach((b) => { b.disabled = !on; });
  document.querySelectorAll(".swatch").forEach((s) => s.classList.toggle("disabled", !on));
}

/* ---------------- Camera ---------------- */
function onCameraFrame(msg) {
  const img = $("cam");
  img.src = "data:image/jpeg;base64," + msg.image;
  img.style.display = "block";
  $("cam-placeholder").style.display = "none";
}

let objectsClearTimer = null;

function onObjects(msg) {
  const dets = msg.detections || [];
  const line = $("objects-line");
  line.style.display = "";
  line.textContent = msg.summary || (dets.length
    ? "🔎 " + dets.map((d) => `${d.name} ${Math.round(d.confidence * 100)}%`).join(" · ")
    : t("objects_none"));
  drawObjectBoxes(msg);
}

function drawObjectBoxes(msg) {
  const canvas = $("cam-overlay");
  const box = canvas ? canvas.parentElement : null;
  if (!canvas || !box) return;
  const W = box.clientWidth, H = box.clientHeight;
  if (!W || !H) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(W * dpr);
  canvas.height = Math.round(H * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);
  canvas.style.display = "block";
  const [fw, fh] = msg.image_size || [0, 0];
  if (!fw || !fh) return;
  // The <img> uses object-fit: contain, so map frame coords into the
  // centered content rect inside the box.
  const scale = Math.min(W / fw, H / fh);
  const ox = (W - fw * scale) / 2, oy = (H - fh * scale) / 2;
  ctx.lineWidth = 2;
  ctx.font = "12px system-ui, sans-serif";
  for (const d of msg.detections || []) {
    const [x, y, w, h] = d.box;
    const X = ox + x * scale, Y = oy + y * scale;
    ctx.strokeStyle = "#37d67a";
    ctx.strokeRect(X, Y, w * scale, h * scale);
    const label = `${d.name} ${Math.round(d.confidence * 100)}%`;
    const tagY = Math.max(0, Y - 18);
    ctx.fillStyle = "rgba(20, 120, 60, 0.85)";
    ctx.fillRect(X, tagY, ctx.measureText(label).width + 8, 18);
    ctx.fillStyle = "#fff";
    ctx.fillText(label, X + 4, tagY + 13);
  }
  clearTimeout(objectsClearTimer);
  objectsClearTimer = setTimeout(() => {
    ctx.clearRect(0, 0, W, H);
    canvas.style.display = "none";
  }, 10000);
}

function onPhoto(msg) {
  log("📸 " + (msg.saved || "photo"), "ok");
  loadPhotos();  // refresh the gallery with the new shot
  if (msg.image) {
    const link = document.createElement("a");
    link.href = "data:image/jpeg;base64," + msg.image;
    link.download = msg.saved || "cozmo.jpg";
    link.click();
  }
}

/* ---------------- Photo gallery ---------------- */
async function loadPhotos() {
  const box = $("photo-gallery");
  if (!box) return;
  try {
    const resp = await fetch("/api/photos");
    const data = await resp.json();
    const photos = data.photos || [];
    box.innerHTML = "";
    if (!photos.length) {
      const p = document.createElement("p");
      p.className = "hint";
      p.textContent = t("photos_empty");
      box.appendChild(p);
      return;
    }
    for (const photo of photos) {
      const a = document.createElement("a");
      a.href = photo.url;
      a.target = "_blank";
      a.rel = "noopener";
      a.title = photo.name;
      const img = document.createElement("img");
      img.src = photo.url;
      img.alt = photo.name;
      img.loading = "lazy";
      a.appendChild(img);
      box.appendChild(a);
    }
  } catch (e) { /* gallery is best-effort */ }
}
$("btn-photos-refresh").addEventListener("click", loadPhotos);

/* ---------------- Diary (Cozmo's life log) ---------------- */
async function loadDiary() {
  const box = $("diary-list");
  if (!box) return;
  try {
    const resp = await fetch("/api/diary");
    const data = await resp.json();
    const entries = data.entries || [];
    const people = {};
    for (const p of data.people || []) people[p.face_id] = p.name;
    for (const p of state.known_faces || []) people[p.face_id] = p.name;
    box.innerHTML = "";
    if (!entries.length) {
      const p = document.createElement("p");
      p.className = "hint";
      p.textContent = t("diary_empty");
      box.appendChild(p);
      return;
    }
    const icons = { user: "🧑", cozmo: "🤖", command: "⌨️", event: "✨" };
    for (const e of entries) {
      const div = document.createElement("div");
      div.className = "diary-item";
      const when = document.createElement("span");
      when.className = "diary-when";
      when.textContent = new Date(e.ts * 1000).toLocaleString();
      const who = document.createElement("b");
      who.textContent = ` ${(icons[e.kind] || "•")} `;
      const name = e.person_id && people[e.person_id] ? ` (${people[e.person_id]})` : "";
      const body = document.createElement("span");
      body.textContent = `${e.text}${name}`;
      div.append(when, who, body);
      box.appendChild(div);
    }
  } catch (err) { /* diary is best-effort */ }
}
$("btn-diary-refresh").addEventListener("click", loadDiary);

/* ---------------- Pet activity history ---------------- */
function renderPetActivity(entries) {
  const box = $("pet-activity-list");
  if (!box) return;
  const list = entries || [];
  box.innerHTML = "";
  if (!list.length) {
    const p = document.createElement("p");
    p.className = "hint";
    p.textContent = t("pet_activity_empty");
    box.appendChild(p);
    return;
  }
  for (const e of list) {
    const div = document.createElement("div");
    div.className = "diary-item";
    const when = document.createElement("span");
    when.className = "diary-when";
    when.textContent = e.time || new Date((e.ts || 0) * 1000).toLocaleTimeString();
    const icon = document.createElement("b");
    icon.textContent = ` ${e.kind === "action" ? "🐾" : "•"} `;
    const body = document.createElement("span");
    body.textContent = e.text;
    div.append(when, icon, body);
    box.appendChild(div);
  }
}

async function loadPetActivity() {
  try {
    const resp = await fetch("/api/pet_activity");
    const data = await resp.json();
    renderPetActivity(data.entries || []);
  } catch (e) { /* activity is best-effort */ }
}
$("btn-pet-activity-refresh").addEventListener("click", loadPetActivity);

/* ---------------- Software twin control card (--sim) ---------------- */
function simSend(cmd, extra) {
  send({ action: "sim", cmd, ...(extra || {}) });
}
$("sim-on-charger").addEventListener("click", () => simSend("place_on_charger"));
$("sim-off-charger").addEventListener("click", () => simSend("take_off_charger"));
$("sim-pet").addEventListener("click", () => simSend("pet"));
$("sim-pickup-true").addEventListener("click", () => simSend("pickup", { value: true }));
$("sim-pickup-false").addEventListener("click", () => simSend("pickup", { value: false }));
$("sim-cliff-on").addEventListener("click", () => simSend("cliff", { value: true }));
$("sim-cliff-off").addEventListener("click", () => simSend("cliff", { value: false }));
$("sim-cube-on").addEventListener("change", (e) => simSend("cube", { value: e.target.checked }));
$("sim-reset").addEventListener("click", () => simSend("reset"));
document.querySelectorAll("[data-sim-battery]").forEach((btn) => {
  btn.addEventListener("click", () =>
    simSend("battery", { pct: parseFloat(btn.dataset.simBattery) }));
});

/* ---------------- Semantic RAG memory inspector ---------------- */
let ragFilter = "all";
let ragMeta = { backend: "hash", embed_model: "", dim: 0, counts: { all: 0, conversation: 0, fact: 0, place: 0 } };

function ragBackendText(backend, model, dim) {
  if (backend === "ollama") return `${t("rag_ollama")}: ${model || "?"} (${dim || "?"}d)`;
  return `${t("rag_local_hash")} (${dim || "?"}d)`;
}

function renderRagMemory(entries) {
  const box = $("rag-list");
  const metaEl = $("rag-meta");
  if (!box) return;
  const c = ragMeta.counts || {};
  if (metaEl) {
    metaEl.textContent = `${t("rag_backend_label")}: ${ragBackendText(ragMeta.backend, ragMeta.embed_model, ragMeta.dim)} · ${c.all || 0} ${t("rag_records_label")} · 💬 ${c.conversation || 0} · 📝 ${c.fact || 0} · 📍 ${c.place || 0}`;
  }
  const list = entries || [];
  box.innerHTML = "";
  if (!list.length) {
    const p = document.createElement("p");
    p.className = "hint";
    p.textContent = t("rag_empty");
    box.appendChild(p);
    return;
  }
  for (const e of list) {
    const div = document.createElement("div");
    div.className = "diary-item";
    const when = document.createElement("span");
    when.className = "diary-when";
    when.textContent = e.time || new Date((e.ts || 0) * 1000).toLocaleString();
    const badge = document.createElement("span");
    badge.className = "rag-kind " + (e.kind || "conversation");
    badge.textContent = t("rag_kind_" + (e.kind || "conversation")) || e.kind;
    const body = document.createElement("span");
    let prefix = "";
    if (e.kind === "conversation") prefix = e.speaker === "cozmo" ? "🤖 " : "🧑 ";
    else if (e.kind === "place") prefix = e.speaker ? `(${e.speaker}) ` : "";
    body.textContent = prefix + (e.text || "");
    div.append(when, badge, body);
    if (e.score !== undefined && e.score !== null) {
      const sc = document.createElement("span");
      sc.className = "rag-score";
      sc.textContent = Number(e.score).toFixed(2);
      div.appendChild(sc);
    }
    box.appendChild(div);
  }
}

async function loadRagMemory() {
  const q = ($("rag-search")?.value || "").trim();
  const kind = ragFilter === "all" ? "" : ragFilter;
  let url = "/api/rag?limit=150";
  if (kind) url += `&kind=${encodeURIComponent(kind)}`;
  if (q) url += `&q=${encodeURIComponent(q)}`;
  try {
    const resp = await fetch(url);
    const data = await resp.json();
    ragMeta = {
      backend: data.backend || "hash",
      embed_model: data.embed_model || "",
      dim: data.dim || 0,
      counts: data.counts || { all: 0, conversation: 0, fact: 0, place: 0 },
    };
    renderRagMemory(data.entries || []);
  } catch (e) { /* RAG inspector is best-effort */ }
}
document.querySelectorAll(".rag-filter").forEach((btn) => {
  btn.addEventListener("click", () => {
    ragFilter = btn.dataset.ragKind || "all";
    document.querySelectorAll(".rag-filter").forEach((b) => b.classList.toggle("active", b === btn));
    loadRagMemory();
  });
});
let ragSearchTimer = null;
$("rag-search").addEventListener("input", () => {
  clearTimeout(ragSearchTimer);
  ragSearchTimer = setTimeout(loadRagMemory, 350);
});
$("btn-rag-refresh").addEventListener("click", loadRagMemory);

/* ---------------- STT ---------------- */
function updateTalkHint() {
  const hint = $("talk-hint");
  if (!hint) return;
  if (state.wake_mode) hint.textContent = t("talk_hint_wake");
  else if (listening) hint.textContent = t("talk_hint_listening");
  else if (state.conv_mode === "keyword") hint.textContent = t("talk_hint_keyword");
  else if (state.conv_mode === "free") hint.textContent = t("talk_hint_free");
  else hint.textContent = t("talk_hint_idle");
  // The big button always states what pressing it will do in the current mode.
  const btn = $("btn-talk");
  if (btn) {
    if (state.wake_mode) btn.textContent = t("talk_wake_active");
    else if (btn.classList.contains("recording")) btn.textContent = t("phone_mic_stop");
    else if (listening && state.conv_mode !== "free" && state.conv_mode !== "keyword") btn.textContent = t("talk_stop");
    else if (state.conv_mode === "free" || state.conv_mode === "keyword") btn.textContent = t("talk_listen_now");
    else btn.textContent = t("talk");
  }
}

function onSTT(msg) {
  const bar = $("stt-bar");
  const voiceStt = $("voice-stt");
  if (msg.state === "listening") {
    listening = true;
    bar.style.display = "flex";
    $("stt-partial").textContent = msg.partial || t("listening");
    if (voiceStt) voiceStt.textContent = msg.partial || "";
    $("btn-talk").classList.add("active");
  } else {
    listening = false;
    bar.style.display = "none";
    if (voiceStt) voiceStt.textContent = "";
    $("btn-talk").classList.remove("active");
  }
  updateTalkHint();
  updateVoiceOverlay();
}

/* ---------------- Chat ---------------- */
function addChat(role, text, via) {
  const box = $("chat-messages");
  const div = document.createElement("div");
  div.className = "msg " + role;
  div.textContent = (via === "voice" ? "🎤 " : "") + text;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  if (role === "user") voicePendingReply = true;
  else if (role === "cozmo") {
    voicePendingReply = false;
    if (state.robot_on || state.sim_mode) {
      voiceLocalSpeakingUntil = Date.now() + Math.min(12000, 1200 + String(text || "").length * 30);
    }
  }
  renderVoiceCaptions();
  updateVoiceOverlay();
  if (role === "cozmo" && typeof text === "string" && text.startsWith("⏰")) {
    try { playTalkChime(); } catch (e) { /* audio not ready */ }
    if (document.hidden && "Notification" in window && Notification.permission === "granted") {
      try { new Notification("Cozmo", { body: text }); } catch (e) { /* ignore */ }
    }
  }
}

/* ---------------- Immersive conversation mode ---------------- */
function emotionCssColor(em) {
  const c = em && em.color;
  if (Array.isArray(c) && c.length >= 3) {
    const [r, g, b] = c;
    if (r > 240 && g > 240 && b > 240) return "#6cb8ff";
    return `rgb(${r}, ${g}, ${b})`;
  }
  if (typeof c === "string" && c) return c;
  return "#4da3ff";
}

function renderVoiceCaptions() {
  const caps = $("voice-captions");
  if (!caps) return;
  const msgs = [...document.querySelectorAll("#chat-messages .msg")].slice(-4);
  caps.innerHTML = "";
  for (const m of msgs) {
    const div = document.createElement("div");
    const role = m.classList.contains("user") ? "user" : "cozmo";
    div.className = "voice-cap " + role;
    div.textContent = m.textContent;
    caps.appendChild(div);
  }
  caps.scrollTop = caps.scrollHeight;
}

function updateVoiceOverlay() {
  const ov = $("voice-overlay");
  if (!ov) return;
  const listeningNow = !!listening || !!phoneRecorder;
  const speaking = !!state.speaking
    || (Date.now() < voiceLocalSpeakingUntil && (state.robot_on || state.sim_mode));
  const errorNow = Date.now() < voiceMicErrorUntil;
  let mode = "idle";
  if (errorNow) mode = "error";
  else if (speaking) mode = "speaking";
  else if (listeningNow) mode = "listening";
  else if (voicePendingReply) mode = "thinking";
  else if (state.wake_mode) mode = "wake";
  ov.classList.toggle("listening", mode === "listening");
  ov.classList.toggle("speaking", mode === "speaking");
  ov.classList.toggle("thinking", mode === "thinking");
  voiceWaveMode = mode === "error" ? "idle" : mode;
  const stateEl = $("voice-state");
  if (stateEl) {
    if (mode === "error") stateEl.textContent = t("voice_state_error");
    else if (mode === "speaking") stateEl.textContent = t("voice_state_speaking");
    else if (mode === "listening") stateEl.textContent = t("voice_state_listening");
    else if (mode === "thinking") stateEl.textContent = t("voice_state_thinking");
    else if (mode === "wake") stateEl.textContent = t("voice_state_wake");
    else stateEl.textContent = t("voice_state_idle");
  }
  const pers = $("voice-personality");
  if (pers) pers.textContent = state.personality_display || "Cozmo";
  const face = $("voice-face");
  if (face) face.textContent = (state.emotion && state.emotion.emoji) || "🤖";
  const orb = $("voice-orb");
  if (orb) orb.style.setProperty("--orb-color", emotionCssColor(state.emotion));
  const pill = $("voice-mode-pill");
  if (pill) {
    const m = state.wake_mode ? "wake" : (state.conv_mode || "button");
    pill.textContent = m === "free" ? (lang === "es" ? "🆓 Manos libres" : "🆓 Hands-free")
      : m === "keyword" ? (lang === "es" ? "🔑 Palabra clave" : "🔑 Keyword")
      : m === "wake" ? (lang === "es" ? "🗣️ Wake «Cozmo»" : "🗣️ Wake \"Cozmo\"")
      : (lang === "es" ? "🎤 Por botón" : "🎤 Push-to-talk");
  }
  const micIcon = $("voice-mic-icon");
  if (micIcon) micIcon.textContent = listeningNow ? "⏹" : "🎤";
  const micBtn = $("voice-mic");
  if (micBtn) {
    micBtn.classList.toggle("recording", !!phoneRecorder);
    micBtn.title = listeningNow
      ? (lang === "es" ? "Parar de escuchar" : "Stop listening")
      : (lang === "es" ? "Hablar" : "Talk");
  }
  const stopBtn = $("voice-stop-speaking");
  if (stopBtn) stopBtn.style.display = speaking ? "" : "none";
  if (voiceOverlayOpen) drawVoiceWave(performance.now());
}

function drawVoiceWave(ts) {
  const canvas = $("voice-wave");
  if (!canvas) return;
  const rect = canvas.getBoundingClientRect();
  if (rect.width < 2 || rect.height < 2) return;
  const dpr = window.devicePixelRatio || 1;
  const cw = Math.max(1, Math.round(rect.width * dpr));
  const ch = Math.max(1, Math.round(rect.height * dpr));
  if (canvas.width !== cw || canvas.height !== ch) {
    canvas.width = cw;
    canvas.height = ch;
  }
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const w = rect.width, h = rect.height;
  ctx.clearRect(0, 0, w, h);
  const mode = voiceWaveMode;
  const t = ts / 1000;
  const bars = 44;
  const gap = Math.max(3, (w / bars) * 0.36);
  const barW = Math.max(2, (w - gap * (bars - 1)) / bars);
  const color = emotionCssColor(state.emotion);
  const grad = ctx.createLinearGradient(0, 0, w, 0);
  grad.addColorStop(0, "rgba(77, 163, 255, 0.28)");
  grad.addColorStop(0.5, color);
  grad.addColorStop(1, "rgba(255, 159, 67, 0.7)");
  ctx.fillStyle = grad;
  ctx.globalAlpha = 0.95;
  for (let i = 0; i < bars; i++) {
    const x = i * (barW + gap);
    const center = Math.abs(i - (bars - 1) / 2) / ((bars - 1) / 2);
    const env = 0.35 + 0.65 * Math.cos((center * Math.PI) / 2);
    let amp;
    if (mode === "speaking") {
      amp = 0.3 + 0.62 * Math.pow(0.5 + 0.5 * Math.sin(t * 11 + i * 0.72), 2)
        * (0.55 + 0.45 * Math.sin(t * 17.3 + i * 1.9));
    } else if (mode === "listening") {
      amp = 0.16 + 0.26 * (0.5 + 0.5 * Math.sin(t * 4.2 + i * 0.55));
    } else if (mode === "thinking") {
      amp = 0.12 + 0.15 * (0.5 + 0.5 * Math.sin(t * 6.5 + i * 0.6));
    } else {
      amp = 0.05 + 0.035 * (0.5 + 0.5 * Math.sin(t * 2.0 + i * 0.45));
    }
    const barH = Math.max(3, Math.min(h * 0.92, amp * env * h * 2.0));
    const y = (h - barH) / 2;
    const r = Math.min(barW / 2, 3);
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x, y, barW, barH, r);
    else ctx.rect(x, y, barW, barH);
    ctx.fill();
  }
}

function startVoiceWave() {
  if (voiceWaveRaf) return;
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    drawVoiceWave(performance.now());
    return;
  }
  const step = (ts) => {
    if (!voiceOverlayOpen) { voiceWaveRaf = null; return; }
    drawVoiceWave(ts);
    voiceWaveRaf = requestAnimationFrame(step);
  };
  voiceWaveRaf = requestAnimationFrame(step);
}

function stopVoiceWave() {
  if (voiceWaveRaf) cancelAnimationFrame(voiceWaveRaf);
  voiceWaveRaf = null;
}

function enterVoiceOverlay() {
  const ov = $("voice-overlay");
  if (!ov) return;
  if (voiceOverlayOpen) { updateVoiceOverlay(); return; }
  voiceOverlayOpen = true;
  voiceMicErrorUntil = 0;
  voiceFocusReturn = document.activeElement;
  closeHelp();
  ov.classList.add("active");
  ov.setAttribute("aria-hidden", "false");
  document.body.classList.add("voice-mode-open");
  renderVoiceCaptions();
  updateVoiceOverlay();
  startVoiceWave();
  drawVoiceWave(performance.now());
  const mic = $("voice-mic");
  if (mic) mic.focus();
}

function exitVoiceOverlay() {
  const ov = $("voice-overlay");
  if (!ov) return;
  if (phoneRecorder) {
    try { phoneRecorder.stop(); } catch (e) { /* ignore */ }
  } else if (listening) {
    listening = false;
    send({ action: "stt", enabled: false });
    $("stt-bar").style.display = "none";
    $("btn-talk").classList.remove("active");
    updateTalkHint();
  }
  voiceOverlayOpen = false;
  ov.classList.remove("active", "listening", "speaking", "thinking");
  ov.setAttribute("aria-hidden", "true");
  document.body.classList.remove("voice-mode-open");
  stopVoiceWave();
  if (voiceFocusReturn && typeof voiceFocusReturn.focus === "function") {
    try { voiceFocusReturn.focus(); } catch (e) { /* ignore */ }
  }
  voiceFocusReturn = null;
}

/* ---------------- Blackjack table ---------------- */
const BJ_CHALLENGES = ["first_hand", "blackjack", "streak3", "real_cards", "smart_choice", "floor_master"];
const BJ_RANKS = ["", "A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"];
const BJ_SUITS = [["", "—"], ["S", "♠"], ["H", "♥"], ["D", "♦"], ["C", "♣"]];

function bjCardEl(card, mini = false) {
  const el = document.createElement("div");
  const hidden = !card || card.hidden || !card.rank;
  el.className = "bj-card" + (mini ? " mini" : "") + (hidden ? " back" : "");
  if (hidden) {
    el.textContent = "🂠";
    return el;
  }
  const suit = String(card.suit || "").toUpperCase();
  const sym = { S: "♠", H: "♥", D: "♦", C: "♣" }[suit] || "";
  if (suit === "H" || suit === "D") el.classList.add("red");
  const r = document.createElement("span");
  r.className = "bj-rank";
  r.textContent = card.rank;
  const s = document.createElement("span");
  s.className = "bj-suit";
  s.textContent = sym || "·";
  el.append(r, s);
  return el;
}

function renderBlackjack(bj) {
  if (bj) bjCurrentState = bj;
  const st = bjCurrentState;
  if (!st) return;
  const set = (id, val) => { const el = $(id); if (el) el.textContent = val; };
  const stats = st.stats || {};
  set("bj-chips", st.chips ?? stats.chips ?? 100);
  set("bj-wins", stats.wins ?? 0);
  set("bj-losses", stats.losses ?? 0);
  set("bj-streak", stats.streak ?? 0);
  const dealerHand = $("bj-dealer-hand");
  const playerHand = $("bj-player-hand");
  if (dealerHand) {
    dealerHand.innerHTML = "";
    for (const c of st.dealer || []) dealerHand.appendChild(bjCardEl(c));
  }
  if (playerHand) {
    playerHand.innerHTML = "";
    for (const c of st.player || []) playerHand.appendChild(bjCardEl(c));
  }
  const dt = $("bj-dealer-total");
  if (dt) dt.textContent = st.dealer_hidden ? "?" : String(st.dealer_total ?? "—");
  const pt = $("bj-player-total");
  if (pt) pt.textContent = String(st.player_total ?? "—");
  const msg = $("bj-message");
  if (msg) msg.textContent = st.message || t("bj_idle_msg");
  const active = st.phase === "player";
  const hitBtn = $("bj-hit"), standBtn = $("bj-stand");
  if (hitBtn) hitBtn.disabled = !active;
  if (standBtn) standBtn.disabled = !active;
  const chBox = $("bj-challenges");
  if (chBox) {
    chBox.innerHTML = "";
    for (const cid of BJ_CHALLENGES) {
      const div = document.createElement("div");
      const done = !!(st.challenges && st.challenges[cid]);
      div.className = "bj-challenge" + (done ? " done" : "");
      div.textContent = (done ? "✅ " : "⬜ ") + t("bj_ch_" + cid);
      chBox.appendChild(div);
    }
  }
  const nou = st.new_challenges || [];
  if (nou.length) {
    const live = $("sr-live");
    if (live) live.textContent = nou.map(cid => t("bj_ch_" + cid)).join(". ");
  }
}

function updateBjButtons() {
  const valid = bjScanned.filter(c => c.rank).map(c => ({ rank: c.rank, suit: c.suit || "" }));
  const useBtn = $("bj-use-cards"), bestBtn = $("bj-choose-best");
  if (useBtn) useBtn.disabled = valid.length < 2;
  if (bestBtn) bestBtn.disabled = valid.length < 1;
}

function renderBjDetected() {
  const box = $("bj-detected");
  if (!box) return;
  box.innerHTML = "";
  if (!bjScanned.length) {
    const empty = document.createElement("div");
    empty.className = "bj-detected-empty";
    empty.textContent = t("bj_no_cards");
    box.appendChild(empty);
    updateBjButtons();
    return;
  }
  bjScanned.forEach((card, idx) => {
    const row = document.createElement("div");
    row.className = "bj-detected-row";
    const preview = document.createElement("span");
    preview.appendChild(bjCardEl({ rank: card.rank || null, suit: card.suit || "", hidden: !card.rank }, true));
    row.appendChild(preview);
    const rankSel = document.createElement("select");
    rankSel.className = "select";
    rankSel.setAttribute("aria-label", lang === "es" ? "Rango de la carta" : "Card rank");
    for (const r of BJ_RANKS) {
      const opt = document.createElement("option");
      opt.value = r;
      opt.textContent = r || "?";
      rankSel.appendChild(opt);
    }
    rankSel.value = card.rank || "";
    rankSel.addEventListener("change", () => {
      card.rank = rankSel.value;
      preview.innerHTML = "";
      preview.appendChild(bjCardEl({ rank: card.rank || null, suit: card.suit || "", hidden: !card.rank }, true));
      updateBjButtons();
    });
    const suitSel = document.createElement("select");
    suitSel.className = "select";
    suitSel.setAttribute("aria-label", lang === "es" ? "Palo de la carta" : "Card suit");
    for (const [val, sym] of BJ_SUITS) {
      const opt = document.createElement("option");
      opt.value = val;
      opt.textContent = sym;
      suitSel.appendChild(opt);
    }
    suitSel.value = card.suit || "";
    suitSel.addEventListener("change", () => {
      card.suit = suitSel.value;
      preview.innerHTML = "";
      preview.appendChild(bjCardEl({ rank: card.rank || null, suit: card.suit || "", hidden: !card.rank }, true));
    });
    const rm = document.createElement("button");
    rm.className = "btn btn-small btn-ghost bj-remove";
    rm.type = "button";
    rm.title = lang === "es" ? "Quitar carta" : "Remove card";
    rm.textContent = "✕";
    rm.addEventListener("click", () => {
      bjScanned.splice(idx, 1);
      renderBjDetected();
    });
    row.append(rankSel, suitSel, rm);
    box.appendChild(row);
  });
  updateBjButtons();
}

function openBlackjack() {
  const ov = $("blackjack-overlay");
  if (!ov || bjOpen) return;
  bjOpen = true;
  bjFocusReturn = document.activeElement;
  closeHelp();
  ov.classList.add("active");
  ov.setAttribute("aria-hidden", "false");
  document.body.classList.add("bj-open");
  renderBlackjack(state.blackjack || null);
  renderBjDetected();
  const first = $("bj-new") || $("bj-close");
  if (first) first.focus();
}

function closeBlackjack() {
  const ov = $("blackjack-overlay");
  if (!ov || !bjOpen) return;
  bjOpen = false;
  ov.classList.remove("active");
  ov.setAttribute("aria-hidden", "true");
  document.body.classList.remove("bj-open");
  if (bjFocusReturn && typeof bjFocusReturn.focus === "function") {
    try { bjFocusReturn.focus(); } catch (e) { /* ignore */ }
  }
  bjFocusReturn = null;
}

/* ---------------- Settings dialog (header gear) ---------------- */
let settingsOpen = false;
let settingsFocusReturn = null;

function openSettings() {
  const ov = $("settings-overlay");
  if (!ov || settingsOpen) return;
  settingsOpen = true;
  settingsFocusReturn = document.activeElement;
  closeHelp();
  ov.classList.add("active");
  ov.setAttribute("aria-hidden", "false");
  document.body.classList.add("settings-open");
  const first = $("btn-settings-close") || ov.querySelector("button, select, input");
  if (first) first.focus();
}

function closeSettings() {
  const ov = $("settings-overlay");
  if (!ov || !settingsOpen) return;
  settingsOpen = false;
  ov.classList.remove("active");
  ov.setAttribute("aria-hidden", "true");
  document.body.classList.remove("settings-open");
  if (settingsFocusReturn && typeof settingsFocusReturn.focus === "function") {
    try { settingsFocusReturn.focus(); } catch (e) { /* ignore */ }
  }
  settingsFocusReturn = null;
}

function sendBlackjack(cmd, extra = {}) {
  send({ action: "blackjack", cmd, ...extra });
}

function handleBlackjackScan(msg) {
  bjScanBusy = false;
  const scanBtn = $("bj-scan");
  if (scanBtn) scanBtn.disabled = false;
  const status = $("bj-scan-status");
  const img = $("bj-scan-image");
  if (img) {
    if (msg.image) { img.src = msg.image; img.style.display = "block"; }
    else { img.style.display = "none"; }
  }
  const cards = Array.isArray(msg.cards) ? msg.cards : [];
  if (cards.length) {
    bjScanned = cards.map(c => ({ rank: c.rank || "", suit: c.suit || "" }));
    renderBjDetected();
    if (status) status.textContent = t("bj_scan_done");
  } else {
    if (status) {
      const err = msg.error || "no_cards";
      status.textContent = err === "no_robot" ? t("bj_scan_no_robot")
        : err === "no_frame" ? t("bj_scan_no_frame")
        : err === "vision_failed" ? t("bj_scan_error")
        : t("bj_scan_no_cards");
    }
    renderBjDetected();
  }
}

/* ---------------- Log ---------------- */
function log(message, level = "info") {
  const box = $("log");
  const div = document.createElement("div");
  div.className = "log-line " + level;
  const time = new Date().toLocaleTimeString();
  div.innerHTML = `<span class="log-time">${time}</span>`;
  div.appendChild(document.createTextNode(message));
  box.appendChild(div);
  while (box.children.length > 150) box.removeChild(box.firstChild);
  box.scrollTop = box.scrollHeight;
}

/* ---------------- Drive (hold-to-move) ---------------- */
const DRIVE_KEYS = {
  ArrowUp: [100, 100], w: [100, 100], W: [100, 100],
  ArrowDown: [-100, -100], s: [-100, -100], S: [-100, -100],
  ArrowLeft: [-100, 100], a: [-100, 100], A: [-100, 100],
  ArrowRight: [100, -100], d: [100, -100], D: [100, -100],
};
let driveInterval = null;

function startDrive(left, right, el) {
  stopDrive();
  if (el) el.classList.add("active");
  const pulse = () => send({ action: "drive", left, right, duration: 0.35 });
  pulse();
  driveInterval = setInterval(pulse, 300);
  driveInterval._el = el;
}

function stopDrive() {
  if (driveInterval) {
    clearInterval(driveInterval);
    driveInterval = null;
    send({ action: "stop" });
  }
  // Always clear every pressed visual, even if state got desynced.
  document.querySelectorAll(".dpad-btn.active").forEach((b) => b.classList.remove("active"));
}

document.querySelectorAll(".dpad-btn[data-drive]").forEach((btn) => {
  const [_, left, right] = btn.dataset.drive.split(",").map(Number);
  btn.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    try { btn.setPointerCapture(e.pointerId); } catch (err) { /* older browsers */ }
    startDrive(left, right, btn);
  });
  btn.addEventListener("pointerup", () => { stopDrive(); btn.blur(); });
  btn.addEventListener("pointercancel", () => { stopDrive(); btn.blur(); });
  btn.addEventListener("pointerleave", (e) => { if (e.buttons === 0) stopDrive(); });
});
window.addEventListener("pointerup", stopDrive);
window.addEventListener("blur", stopDrive);

document.addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
  const speeds = DRIVE_KEYS[e.key];
  if (speeds && !driveInterval) {
    e.preventDefault();
    startDrive(speeds[0], speeds[1], null);
  } else if (e.key === " ") {
    e.preventDefault();
    send({ action: "dance" });
  }
});
document.addEventListener("keyup", (e) => {
  if (DRIVE_KEYS[e.key]) stopDrive();
});


/* ---------------- Xbox controller (browser Gamepad API) ---------------- */
const GAMEPAD_DEADZONE = 0.18;
const GAMEPAD_POLL_MS = 100;
let gamepadIndex = null;
let gamepadPrevButtons = [];
let gamepadWasDriving = false;
let gamepadWasActive = false;
let gamepadStatusText = "";

function setGamepadStatus(text) {
  if (text === gamepadStatusText) return;
  gamepadStatusText = text;
  const el = $("gamepad-status");
  if (el) el.textContent = text;
}

function gamepadAxis(value) {
  const number = Number(value || 0);
  const magnitude = Math.abs(number);
  if (magnitude <= GAMEPAD_DEADZONE) return 0;
  return Math.sign(number) * Math.min(
    1, (magnitude - GAMEPAD_DEADZONE) / (1 - GAMEPAD_DEADZONE)
  );
}

function currentGamepad() {
  if (!navigator.getGamepads) return null;
  const pads = Array.from(navigator.getGamepads()).filter(Boolean);
  if (!pads.length) return null;
  return pads.find((pad) => pad.index === gamepadIndex)
    || pads.find((pad) => /xbox|microsoft/i.test(pad.id || ""))
    || pads[0];
}

function stopGamepadDriving() {
  if ((gamepadWasDriving || gamepadWasActive) && state.connected) {
    send({ action: "stop" });
  }
  gamepadWasDriving = false;
  gamepadWasActive = false;
}

function pollGamepad() {
  if (!navigator.getGamepads) {
    setGamepadStatus(t("gamepad_unsupported"));
    return;
  }
  const pad = currentGamepad();
  if (!pad) {
    stopGamepadDriving();
    gamepadIndex = null;
    gamepadPrevButtons = [];
    setGamepadStatus(t("gamepad_none"));
    return;
  }
  gamepadIndex = pad.index;

  const buttons = pad.buttons || [];
  const pressed = (index) => !!(buttons[index] && buttons[index].pressed);
  const buttonValue = (index) => Number((buttons[index] && buttons[index].value) || 0);
  const edge = (index) => pressed(index) && !gamepadPrevButtons[index];
  const deadman = pressed(4); // LB: required hold-to-drive safety switch
  const focused = document.hasFocus() && !document.hidden;

  if (!focused) {
    stopGamepadDriving();
    gamepadPrevButtons = buttons.map((button) => !!button.pressed);
    setGamepadStatus(t("gamepad_ready"));
    return;
  }

  // B is the one action allowed without LB.
  if (edge(1) && state.connected) {
    send({ action: "stop" });
    gamepadWasDriving = false;
  }

  if (!deadman || !state.connected) {
    stopGamepadDriving();
    gamepadPrevButtons = buttons.map((button) => !!button.pressed);
    setGamepadStatus(t("gamepad_ready"));
    return;
  }

  setGamepadStatus(t("gamepad_active"));

  if (edge(0)) send({ action: "dance" });              // A
  if (edge(2)) send({ action: "cube_play" });          // X
  if (edge(3)) send({ action: "camera", enabled: !cameraOn }); // Y
  if (edge(8)) send({ action: "photo" });              // View

  const forward = -gamepadAxis(pad.axes[1]);
  const turn = gamepadAxis(pad.axes[0]);
  let head = -gamepadAxis(pad.axes[3]);
  let lift = buttonValue(7) - buttonValue(6); // RT raises, LT lowers
  if (pressed(12)) head += 0.8;  // D-pad up
  if (pressed(13)) head -= 0.8;  // D-pad down
  if (pressed(14)) lift -= 0.8;  // D-pad left
  if (pressed(15)) lift += 0.8;  // D-pad right
  head = Math.max(-1, Math.min(1, head));
  lift = Math.max(-1, Math.min(1, lift));
  const boost = pressed(5); // RB
  const driving = Math.abs(forward) > 0.01 || Math.abs(turn) > 0.01;
  const active = driving || Math.abs(head) > 0.01 || Math.abs(lift) > 0.01;

  if (active || gamepadWasActive) {
    if (!driving && gamepadWasDriving) send({ action: "stop" });
    send({
      action: "gamepad",
      deadman: true,
      forward,
      turn,
      head,
      lift,
      boost,
    });
  }
  gamepadWasDriving = driving;
  gamepadWasActive = active;
  gamepadPrevButtons = buttons.map((button) => !!button.pressed);
}

window.addEventListener("gamepadconnected", (event) => {
  gamepadIndex = event.gamepad.index;
  gamepadPrevButtons = [];
  setGamepadStatus(t("gamepad_ready"));
  log(`🎮 ${event.gamepad.id}`, "ok");
});
window.addEventListener("gamepaddisconnected", () => {
  stopGamepadDriving();
  gamepadIndex = null;
  gamepadPrevButtons = [];
  setGamepadStatus(t("gamepad_none"));
});
window.addEventListener("blur", stopGamepadDriving);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stopGamepadDriving();
});
setInterval(pollGamepad, GAMEPAD_POLL_MS);
pollGamepad();

/* ---------------- UI events ---------------- */
$("btn-connect").addEventListener("click", () => {
  if (state.connected) {
    $("conn-dot").className = "dot busy";
    $("conn-text").textContent = t("robot_offline");
    setRobotState("busy");
    send({ action: "disconnect" });
  } else {
    $("conn-dot").className = "dot busy";
    $("conn-text").textContent = t("robot_connecting");
    setRobotState("busy");
    send({ action: "connect" });
  }
});

$("btn-lang").addEventListener("click", () => {
  setWizardLanguage(lang === "es" ? "en" : "es");
});

$("btn-camera").addEventListener("click", () => {
  send({ action: "camera", enabled: !cameraOn });
  if (cameraOn) {
    $("cam").style.display = "none"; $("cam-placeholder").style.display = "";
    clearTimeout(objectsClearTimer);
    $("cam-overlay").style.display = "none";
    $("objects-line").style.display = "none";
  }
});

$("btn-photo").addEventListener("click", () => send({ action: "photo" }));
$("btn-record").addEventListener("click", () => send({ action: "record", enabled: !state.recording }));
$("btn-faces").addEventListener("click", () => send({ action: "faces", enabled: !state.faces_enabled }));
$("btn-objects").addEventListener("click", () => send({ action: "detect_objects" }));
$("btn-mark-pose").addEventListener("click", () => send({ action: "mark_pose" }));
$("btn-go-to-pose").addEventListener("click", () => {
  const x = parseFloat($("pose-x").value), y = parseFloat($("pose-y").value);
  if (Number.isNaN(x) || Number.isNaN(y)) {
    log(lang === "es"
      ? "🧭 Escribe X e Y en mm (la pose actual se ve en el chip 📍 de telemetría)."
      : "🧭 Enter X and Y in mm (current pose is in the 📍 telemetry chip).", "warn");
    return;
  }
  const a = parseFloat($("pose-angle").value);
  send({ action: "go_to_pose", x, y, angle: Number.isNaN(a) ? null : a });
});
$("btn-go-home").addEventListener("click", () => send({ action: "go_home" }));
$("btn-learn-face").addEventListener("click", () => {
  const name = prompt(lang === "es" ? "¿Cómo te llamas? (para aprender tu cara)" : "What's your name? (to learn your face)");
  if (name && name.trim()) send({ action: "learn_face", name: name.trim() });
});
$("known-face-select").addEventListener("change", () => {
  $("btn-forget-face").disabled = !$("known-face-select").value;
});
$("btn-forget-face").addEventListener("click", () => {
  const id = $("known-face-select").value;
  if (id && confirm(lang === "es" ? "¿Olvidar esa cara y su memoria?" : "Forget that face and its memory?"))
    send({ action: "face_forget", id });
});
$("btn-wake").addEventListener("click", () => send({ action: "wake", enabled: !state.wake_mode }));
$("btn-dance").addEventListener("click", () => send({ action: "dance" }));
$("btn-sing").addEventListener("click", () => send({ action: "sing" }));
$("btn-cube-search").addEventListener("click", () => send({ action: "cube_search" }));
$("btn-cube-approach").addEventListener("click", () => send({ action: "cube_approach" }));
$("btn-cube-push").addEventListener("click", () => send({ action: "cube_push" }));
$("btn-cube-pickup").addEventListener("click", () => send({ action: "cube_pickup" }));
$("btn-cube-play").addEventListener("click", () => send({ action: "cube_play" }));
$("btn-cube-line").addEventListener("click", () => send({ action: "cube_line" }));
$("btn-cube-bring").addEventListener("click", () => send({ action: "cube_bring" }));
$("btn-cube-stack").addEventListener("click", () => send({ action: "cube_stack" }));
$("btn-cube-nolights").addEventListener("click", () =>
  send({ action: "cube_no_lights", enabled: !state.cube_no_lights }));
$("btn-cube-game").addEventListener("click", () => send({ action: "cube_game" }));
$("btn-look").addEventListener("click", () => send({ action: "look" }));
$("btn-stop").addEventListener("click", () => send({ action: "stop" }));

function throttle(fn, ms) {
  let last = 0;
  return (...args) => {
    const now = Date.now();
    if (now - last >= ms) { last = now; fn(...args); }
  };
}
const sliderDrag = { lift: false, head: false };
["lift", "head"].forEach((key) => {
  const el = $(`slider-${key}`);
  el.addEventListener("pointerdown", () => { sliderDrag[key] = true; });
  window.addEventListener("pointerup", () => { sliderDrag[key] = false; });
});
$("slider-lift").addEventListener("input", throttle((e) =>
  send({ action: "lift", value: e.target.value / 100 }), 100));
$("slider-head").addEventListener("input", throttle((e) =>
  send({ action: "head", value: e.target.value / 100 }), 100));

/* Animations */
$("btn-anim-play").addEventListener("click", () => {
  const name = $("anim-select").value;
  if (name) send({ action: "anim", name });
});
$("btn-anim-refresh").addEventListener("click", () => {
  animRequested = false;
  requestAnimList();
});

/* Lights */
const swatchesBox = $("swatches");
SWATCH_COLORS.forEach((name) => {
  const s = document.createElement("div");
  s.className = "swatch disabled";
  s.style.background = SWATCH_RGB[name];
  s.title = name;
  s.addEventListener("click", () => send({ action: "lights", color: name }));
  swatchesBox.appendChild(s);
});
$("color-picker").addEventListener("change", (e) =>
  send({ action: "lights", color: e.target.value }));

/* Emotions (labeled buttons, rebuilt on language change) */
/* Twin 3D avatar + OLED face preview: exact 128x32 bitmaps from /api/face/<expr>.png.
 * The Three.js module (twin3d.js) receives the state snapshot; the inline SVG
 * below stays as an immediate/2D fallback if WebGL or the GLB cannot load. */
function renderSimAvatar(s, faceUrl, faceLabel) {
  const tel = s.telemetry || {};
  const clamp01 = (v) => Math.max(0, Math.min(1, Number.isFinite(v) ? v : 0.5));
  const lift = clamp01(tel.lift === undefined ? 0.5 : Number(tel.lift));
  const headDeg = tel.head_deg === undefined ? 9.75 : Number(tel.head_deg);
  const headNorm = clamp01((headDeg + 25) / 69.5);
  const arms = $("sim-avatar-arms");
  if (arms) arms.setAttribute("transform", `translate(0 ${((0.5 - lift) * 34).toFixed(1)})`);
  const head = $("sim-avatar-head");
  if (head) {
    head.setAttribute(
      "transform",
      `rotate(${((headNorm - 0.5) * 12).toFixed(1)} 160 122) translate(0 ${((0.5 - headNorm) * 5).toFixed(1)})`,
    );
  }
  const cube = $("sim-avatar-cube");
  if (cube) cube.style.opacity = s.cube && s.cube.seen ? "1" : "0";
  const rgb = Array.isArray(s.sim_lights)
    ? s.sim_lights
    : (Array.isArray(s.emotion && s.emotion.color) ? s.emotion.color : [46, 204, 113]);
  const color = `rgb(${rgb.slice(0, 3).map((v) => Math.round(Number(v) || 0)).join(",")})`;
  document.querySelectorAll(".sim-avatar-light").forEach((el) => {
    el.style.fill = color;
    el.style.filter = `drop-shadow(0 0 5px ${color})`;
  });
  const stage = $("sim-avatar-stage");
  if (stage) {
    stage.classList.toggle("picked-up", !!tel.picked_up);
    stage.classList.toggle("cliff", !!tel.cliff);
    stage.classList.toggle("speaking", !!s.speaking);
  }
  const poseEl = $("sim-avatar-pose");
  if (poseEl) {
    const pose = tel.pose || {};
    poseEl.textContent = pose.x !== undefined
      ? `📍 ${Math.round(pose.x)}, ${Math.round(pose.y)} · ${Math.round(pose.angle_deg)}°`
      : "";
  }
  const pose = tel.pose || {};
  const payload = {
    lift,
    headDeg,
    angleDeg: Number.isFinite(Number(pose.angle_deg)) ? Number(pose.angle_deg) : 0,
    posX: Number.isFinite(Number(pose.x)) ? Number(pose.x) : 0,
    posY: Number.isFinite(Number(pose.y)) ? Number(pose.y) : 0,
    lights: rgb,
    cube: !!(s.cube && s.cube.seen),
    carrying: !!tel.carrying_block,
    onCharger: !!tel.on_charger,
    charging: !!tel.charging,
    pickedUp: !!tel.picked_up,
    cliff: !!tel.cliff,
    moving: !!tel.moving,
    speaking: !!s.speaking,
    faceUrl: faceUrl || "",
    faceLabel: faceLabel || "",
  };
  window.__cozmoTwin3DState = payload;
  const twin3d = window.CozmoTwin3D;
  if (twin3d && typeof twin3d.setState === "function") twin3d.setState(payload);
}

function renderSimFace(s) {
  if (!s.face_expressions) return;
  const exprs = s.face_expressions;
  const raw = s.face || "auto";
  const shown = s.face_shown || (raw !== "auto" && raw !== "custom" ? raw : "neutral");
  const customLabel = s.face_text || (lang === "es" ? "Texto" : "Text");
  const label = shown === "custom" ? customLabel : (exprs[shown] || shown);
  const nameEl = $("sim-face-name");
  if (nameEl) nameEl.textContent = label;
  const base = `/api/face/${encodeURIComponent(shown)}.png`;
  const url = shown === "custom" ? `${base}?v=${encodeURIComponent(customLabel)}` : base;
  const img = $("sim-face-img");
  if (img && img.dataset.src !== url) {
    img.dataset.src = url;
    const isSvgImage = img.namespaceURI === "http://www.w3.org/2000/svg" || img.tagName.toLowerCase() === "image";
    if (isSvgImage) {
      img.setAttribute("href", url);
      img.setAttributeNS("http://www.w3.org/1999/xlink", "xlink:href", url);
    } else {
      img.src = url;
    }
  }
  const svg = $("sim-avatar-svg");
  if (svg) svg.setAttribute("aria-label", `${t("sim_avatar_alt")}: ${label}`);
  const canvas3d = $("sim-avatar-3d");
  if (canvas3d) canvas3d.setAttribute("aria-label", `${t("sim_avatar_alt")}: ${label}`);
  renderSimAvatar(s, url, label);
  const gallery = $("sim-face-gallery");
  if (!gallery) return;
  if (gallery.dataset.lang !== lang) {
    gallery.innerHTML = "";
    for (const [key, faceLabel] of Object.entries(exprs)) {
      if (key === "auto") continue;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "sim-face-btn";
      btn.dataset.face = key;
      btn.title = faceLabel;
      const thumb = document.createElement("img");
      thumb.className = "sim-face-thumb";
      thumb.src = `/api/face/${encodeURIComponent(key)}.png`;
      thumb.alt = "";
      thumb.width = 64;
      thumb.height = 16;
      const text = document.createElement("span");
      text.textContent = faceLabel;
      btn.appendChild(thumb);
      btn.appendChild(text);
      btn.addEventListener("click", () => send({ action: "face", expression: key }));
      gallery.appendChild(btn);
    }
    gallery.dataset.lang = lang;
  }
  gallery.querySelectorAll(".sim-face-btn").forEach((b) => {
    const on = b.dataset.face === shown;
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", on ? "true" : "false");
  });
}

function renderEmotionButtons() {
  const emoBox = $("emotion-buttons");
  emoBox.innerHTML = "";
  Object.entries(EMOTION_EMOJIS).forEach(([name, emoji]) => {
    const b = document.createElement("button");
    b.className = "btn emotion-btn";
    b.dataset.emotion = name;
    b.title = (EMOTION_LABELS[lang] || EMOTION_LABELS.en)[name] || name;
    const face = document.createElement("span");
    face.className = "emotion-face";
    face.textContent = emoji;
    const label = document.createElement("small");
    label.textContent = (EMOTION_LABELS[lang] || EMOTION_LABELS.en)[name] || name;
    b.appendChild(face);
    b.appendChild(label);
    b.addEventListener("click", () => send({ action: "emotion", name }));
    emoBox.appendChild(b);
  });
  // Re-apply the current active highlight with the rebuilt buttons.
  if (state.emotion) {
    document.querySelectorAll(".emotion-btn").forEach((b) =>
      b.classList.toggle("active", b.dataset.emotion === state.emotion.name));
  }
}
renderEmotionButtons();

/* Best-friend card quick actions */
$("btn-friend-news").addEventListener("click", () =>
  send({ action: "command", text: lang === "es" ? "léeme las noticias de tecnología" : "read me the tech news" }));
$("btn-friend-reminders").addEventListener("click", () =>
  send({ action: "command", text: lang === "es" ? "¿qué recordatorios tengo?" : "what reminders do I have?" }));

/* Personality previews: the SAME joke answered by every personality */
let _personalityPreviewSig = "";

function renderPersonalitySamples(container, selectedKey, selectable = true) {
  if (!container) return;
  const personalities = state.personalities || {};
  const samples = state.personality_samples || {};
  const prompt = state.personality_sample_prompt || (lang === "es" ? "Cuéntame un chiste" : "Tell me a joke");
  container.innerHTML = "";
  const title = document.createElement("div");
  title.className = "personality-preview-title";
  title.textContent = lang === "es"
    ? `Mismo chiste («${prompt}») en cada personalidad — toca una tarjeta para elegir la que más te encaje:`
    : `Same joke ("${prompt}") in every personality — tap a card to pick the one that fits you best:`;
  container.appendChild(title);
  const grid = document.createElement("div");
  grid.className = "personality-samples-grid";
  let rendered = 0;
  for (const [key, label] of Object.entries(personalities)) {
    const reply = samples[key];
    if (!reply) continue;
    rendered++;
    const card = document.createElement("button");
    card.type = "button";
    card.className = "personality-sample" + (key === selectedKey ? " sel" : "");
    card.dataset.personality = key;
    const nameEl = document.createElement("b");
    nameEl.textContent = label;
    const promptEl = document.createElement("span");
    promptEl.className = "ps-prompt";
    promptEl.textContent = `«${prompt}»`;
    const replyEl = document.createElement("span");
    replyEl.className = "ps-reply";
    replyEl.textContent = `«${reply}»`;
    card.append(nameEl, promptEl, replyEl);
    if (selectable) card.addEventListener("click", () => choosePersonality(key));
    grid.appendChild(card);
  }
  if (rendered) container.appendChild(grid);
  else container.innerHTML = "";
}

function updatePersonalityPreviews(selectedKey, force = false) {
  const key = selectedKey || state.personality || "";
  const sig = `${lang}|${key}|${Object.keys(state.personality_samples || {}).length}|${state.personality_sample_prompt || ""}`;
  if (!force && sig === _personalityPreviewSig) return;
  _personalityPreviewSig = sig;
  const mainSel = $("personality");
  if (mainSel && document.activeElement !== mainSel) mainSel.value = key;
  renderPersonalitySamples($("personality-preview"), key, true);
  renderPersonalitySamples($("wz-personality-samples"), key, true);
}

function choosePersonality(key) {
  const mainSel = $("personality");
  if (mainSel) mainSel.value = key;
  const wzSel = $("wz-personality");
  if (wzSel) wzSel.value = key;
  _personalityPreviewSig = "";
  send({ action: "personality", name: key });
  updatePersonalityPreviews(key, true);
}

/* Personality */
$("personality").addEventListener("change", (e) => choosePersonality(e.target.value));

/* AI model */
$("model-select").addEventListener("change", (e) => {
  localStorage.setItem("cozmo_model", e.target.value);
  send({ action: "model", name: e.target.value });
});
$("btn-model-refresh").addEventListener("click", () => send({ action: "models" }));

/* Chat */
function sendChat() {
  const input = $("chat-input");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  send({ action: "chat", text });
}
$("btn-chat-send").addEventListener("click", sendChat);
$("chat-input").addEventListener("keydown", (e) => { if (e.key === "Enter") sendChat(); });

/* Typed command */
function sendCommand() {
  const input = $("cmd-input");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  send({ action: "command", text });
}
$("btn-cmd-send").addEventListener("click", sendCommand);
$("cmd-input").addEventListener("keydown", (e) => { if (e.key === "Enter") sendCommand(); });

/* Command palette: tap a chip to fill the command box (editable before sending) */
const CMD_GROUPS = [
  {
    group: { es: "Movimiento", en: "Movement" },
    items: [
      { label: { es: "🚀 Avanza 2", en: "🚀 Forward 2" }, cmd: { es: "cozmo avanza 2", en: "cozmo forward 2" } },
      { label: { es: "⬅️ Gira izquierda", en: "⬅️ Turn left" }, cmd: { es: "cozmo izquierda 90", en: "cozmo left 90" } },
      { label: { es: "➡️ Gira derecha", en: "➡️ Turn right" }, cmd: { es: "cozmo derecha 90", en: "cozmo right 90" } },
      { label: { es: "🕺 Baila", en: "🕺 Dance" }, cmd: { es: "cozmo baila", en: "cozmo dance" } },
      { label: { es: "👀 Explora", en: "👀 Look around" }, cmd: { es: "cozmo explora", en: "cozmo explore" } },
    ],
  },
  {
    group: { es: "Caras y fotos", en: "Faces & photos" },
    items: [
      { label: { es: "👤 Busca caras", en: "👤 Find faces" }, cmd: { es: "cozmo busca caras", en: "cozmo find people" } },
      { label: { es: "🎓 Aprende mi cara", en: "🎓 Learn my face" }, cmd: { es: "aprende mi cara como Alejandro", en: "learn my face as Alejandro" } },
      { label: { es: "📸 Foto", en: "📸 Photo" }, cmd: { es: "cozmo foto", en: "cozmo photo" } },
    ],
  },
  {
    group: { es: "Cuerpo y luces", en: "Body & lights" },
    items: [
      { label: { es: "💪 Sube el brazo", en: "💪 Raise lift" }, cmd: { es: "cozmo sube brazo", en: "cozmo lift up" } },
      { label: { es: "🗿 Baja la cabeza", en: "🗿 Head down" }, cmd: { es: "cozmo baja cabeza", en: "cozmo head down" } },
      { label: { es: "🚦 Luces rojas", en: "🚦 Red lights" }, cmd: { es: "cozmo luces rojas", en: "cozmo red lights" } },
    ],
  },
  {
    group: { es: "Social y estado", en: "Social & status" },
    items: [
      { label: { es: "👋 Saluda", en: "👋 Greet" }, cmd: { es: "cozmo saluda", en: "cozmo greet people" } },
      { label: { es: "🎤 Canta algo grosero", en: "🎤 Sing something rude" }, cmd: { es: "canta una canción", en: "sing a song" } },
      { label: { es: "🧌 Chiste del enano", en: "🧌 Hairy dwarf joke" }, cmd: { es: "cuenta el chiste del enano", en: "tell the hairy dwarf joke" } },
      { label: { es: "🎛️ Modo conversación", en: "🎛️ Conversation mode" }, cmd: { es: "modo conversación", en: "conversation mode" } },
      { label: { es: "🐾 Modo mascota", en: "🐾 Pet mode" }, cmd: { es: "modo mascota", en: "pet mode" } },
      { label: { es: "🎮 Modo juego", en: "🎮 Game mode" }, cmd: { es: "modo juego", en: "game mode" } },
      { label: { es: "🔍 Modo búsqueda", en: "🔍 Search mode" }, cmd: { es: "modo búsqueda", en: "search mode" } },
      { label: { es: "🕵️ Busca una taza", en: "🕵️ Find a cup" }, cmd: { es: "busca una taza", en: "find a cup" } },
      { label: { es: "🛑 Para de buscar", en: "🛑 Stop searching" }, cmd: { es: "para de buscar", en: "stop searching" } },
      { label: { es: "🗣️ Wake «Cozmo»", en: "🗣️ Wake \"Cozmo\"" }, cmd: { es: "modo wake", en: "wake mode" } },
      { label: { es: "🔌 Sal del cargador", en: "🔌 Leave charger" }, cmd: { es: "cozmo sal del cargador", en: "cozmo leave the charger" } },
      { label: { es: "💬 ¿Cómo estás?", en: "💬 How are you?" }, cmd: { es: "cozmo cómo estás", en: "cozmo how are you" } },
      { label: { es: "🔍 Googlea algo", en: "🔍 Google something" }, cmd: { es: "googlea la capital de Francia", en: "google the capital of France" } },
    ],
  },
  {
    group: { es: "Amigo y noticias", en: "Friend & news" },
    items: [
      { label: { es: "🧠 ¿Qué sabes de mí?", en: "🧠 What do you know about me?" }, cmd: { es: "¿qué sabes de mí?", en: "what do you know about me?" } },
      { label: { es: "📰 Noticias IT", en: "📰 IT news" }, cmd: { es: "léeme las noticias de tecnología", en: "read me the tech news" } },
      { label: { es: "⏰ Recuérdame algo", en: "⏰ Remind me" }, cmd: { es: "recuérdame llamar a mamá en 10 minutos", en: "remind me to call mom in 10 minutes" } },
      { label: { es: "📋 Mis recordatorios", en: "📋 My reminders" }, cmd: { es: "¿qué recordatorios tengo?", en: "what reminders do I have?" } },
      { label: { es: "🃏 Blackjack", en: "🃏 Blackjack" }, cmd: { es: "jugar al blackjack", en: "play blackjack" } },
    ],
  },
];

function renderCommandChips() {
  const box = $("cmd-chips");
  if (!box) return;
  box.innerHTML = "";
  for (const group of CMD_GROUPS) {
    const isSimple = group.group.en === "Friend & news";
    const label = document.createElement("div");
    label.className = "cmd-group" + (isSimple ? " cmd-group-simple" : "");
    label.textContent = group.group[lang] || group.group.en;
    box.appendChild(label);
    for (const item of group.items) {
      const chip = document.createElement("button");
      chip.className = "cmd-chip" + (isSimple ? " cmd-chip-simple" : "");
      chip.textContent = item.label[lang] || item.label.en;
      chip.addEventListener("click", () => {
        const input = $("cmd-input");
        input.value = item.cmd[lang] || item.cmd.en;
        input.focus();
        input.select();
      });
      box.appendChild(chip);
    }
  }
}
renderCommandChips();

/* Mic + Talk button (with a pleasant chime so you know it's your turn) */
function playTalkChime() {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    const ctx = window._talkCtx || (window._talkCtx = new Ctx());
    if (ctx.state === "suspended") ctx.resume();
    const notes = [880, 1174.66, 1567.98];
    const t0 = ctx.currentTime;
    notes.forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      const at = t0 + i * 0.09;
      gain.gain.setValueAtTime(0.0001, at);
      gain.gain.exponentialRampToValueAtTime(0.15, at + 0.03);
      gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.28);
      osc.connect(gain).connect(ctx.destination);
      osc.start(at);
      osc.stop(at + 0.3);
    });
  } catch (e) { /* audio cue is best-effort */ }
}

function useBrowserMic() {
  // Touch devices (phones/tablets) speak through the browser mic of THIS
  // page; desktops keep using the server-side PC mic (existing STT).
  return !!(
    navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder &&
    (window.matchMedia("(pointer: coarse)").matches || "ontouchstart" in window)
  );
}

function toggleListen() {
  if (useBrowserMic()) {
    if (phoneRecorder) phoneRecorder.stop();
    else startBrowserMic();
    return;
  }
  listening = !listening;
  if (listening) {
    enterVoiceOverlay();
    playTalkChime();
  }
  send({ action: "stt", enabled: listening });
  updateTalkHint();
  updateVoiceOverlay();
}
$("btn-talk").addEventListener("click", toggleListen);
$("btn-voice-mode").addEventListener("click", () => {
  const b = $("btn-voice-mode");
  if (b) b.focus();
  enterVoiceOverlay();
});
$("voice-exit").addEventListener("click", exitVoiceOverlay);
$("voice-mic").addEventListener("click", toggleListen);
$("voice-stop-speaking").addEventListener("click", () => {
  voiceLocalSpeakingUntil = 0;
  send({ action: "stop_speaking" });
});
$("btn-blackjack").addEventListener("click", openBlackjack);
$("bj-close").addEventListener("click", closeBlackjack);
$("bj-new").addEventListener("click", () => sendBlackjack("new"));
$("bj-hit").addEventListener("click", () => sendBlackjack("hit"));
$("bj-stand").addEventListener("click", () => sendBlackjack("stand"));
$("bj-reset").addEventListener("click", () => {
  if (confirm(lang === "es" ? "¿Reiniciar fichas y retos de blackjack?" : "Reset blackjack chips and challenges?")) {
    sendBlackjack("reset");
  }
});
$("bj-scan").addEventListener("click", () => {
  if (bjScanBusy) return;
  bjScanBusy = true;
  const btn = $("bj-scan");
  if (btn) btn.disabled = true;
  const status = $("bj-scan-status");
  if (status) status.textContent = t("bj_scanning");
  sendBlackjack("scan");
});
$("bj-add-card").addEventListener("click", () => {
  bjScanned.push({ rank: "A", suit: "S" });
  renderBjDetected();
});
$("bj-use-cards").addEventListener("click", () => {
  const cards = bjScanned.filter(c => c.rank).map(c => ({ rank: c.rank, suit: c.suit || "" }));
  if (cards.length < 2) {
    const status = $("bj-scan-status");
    if (status) status.textContent = t("bj_need_cards");
    return;
  }
  sendBlackjack("use_cards", { cards });
});
$("bj-choose-best").addEventListener("click", () => {
  const cards = bjScanned.filter(c => c.rank).map(c => ({ rank: c.rank, suit: c.suit || "" }));
  if (!cards.length) {
    const status = $("bj-scan-status");
    if (status) status.textContent = t("bj_need_cards");
    return;
  }
  sendBlackjack("choose_best", { cards });
});
function trapModalFocus(ev) {
  if (ev.key !== "Tab") return;
  const bj = $("blackjack-overlay");
  const voice = $("voice-overlay");
  const settings = $("settings-overlay");
  const wiz = $("wizard");
  let active = null;
  if (bj && bj.classList.contains("active")) active = bj;
  else if (voice && voice.classList.contains("active")) active = voice;
  else if (settings && settings.classList.contains("active")) active = settings;
  else if (wiz && wiz.style.display !== "none") active = wiz;
  if (!active) return;
  const focusables = [...active.querySelectorAll(
    'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
  )].filter(el => el.offsetParent !== null);
  if (!focusables.length) return;
  const first = focusables[0], last = focusables[focusables.length - 1];
  const current = document.activeElement;
  if (ev.shiftKey && (current === first || !active.contains(current))) {
    ev.preventDefault(); last.focus();
  } else if (!ev.shiftKey && (current === last || !active.contains(current))) {
    ev.preventDefault(); first.focus();
  }
}
document.addEventListener("keydown", trapModalFocus);
document.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape") {
    if (voiceOverlayOpen) {
      ev.preventDefault();
      exitVoiceOverlay();
    } else if (bjOpen) {
      ev.preventDefault();
      closeBlackjack();
    } else if (settingsOpen) {
      ev.preventDefault();
      closeSettings();
    }
  }
});
$("btn-stop-speaking").addEventListener("click", () => {
  voiceLocalSpeakingUntil = 0;
  send({ action: "stop_speaking" });
});
$("btn-simple-mode").addEventListener("click", () => {
  uiSimple = !uiSimple;
  localStorage.setItem("cozmo_simple_mode", uiSimple ? "1" : "0");
  applySimpleMode();
});

/* Browser microphone (phone/touch): record -> decode/resample to 16 kHz PCM in-browser -> server Vosk */
let phoneRecorder = null;
let phoneChunks = [];
let phoneStream = null;

function setTalkRecordingUI(recording) {
  const btn = $("btn-talk");
  if (btn) {
    btn.classList.toggle("recording", recording);
    btn.classList.toggle("active", recording);
  }
  listening = recording;
  updateTalkHint();
  updateVoiceOverlay();
}

async function sendPhoneAudio() {
  try {
    const blob = new Blob(phoneChunks, { type: (phoneRecorder && phoneRecorder.mimeType) || "audio/webm" });
    const buf = await blob.arrayBuffer();
    const Ctx = window.AudioContext || window.webkitAudioContext;
    const ctx = new Ctx();
    const decoded = await ctx.decodeAudioData(buf.slice(0));
    const off = new OfflineAudioContext(1, Math.ceil(decoded.duration * 16000), 16000);
    const src = off.createBufferSource();
    src.buffer = decoded;
    src.connect(off.destination);
    src.start();
    const rendered = await off.startRendering();
    const data = rendered.getChannelData(0);
    const pcm = new Int16Array(data.length);
    for (let i = 0; i < data.length; i++) {
      const s = Math.max(-1, Math.min(1, data[i]));
      pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    const bytes = new Uint8Array(pcm.buffer);
    let bin = "";
    const CHUNK = 0x8000;
    for (let i = 0; i < bytes.length; i += CHUNK) {
      bin += String.fromCharCode.apply(null, bytes.subarray(i, i + CHUNK));
    }
    send({ action: "phone_audio", pcm_b64: btoa(bin) });
    log(t("phone_mic_sent"), "ok");
  } catch (e) {
    log(t("phone_mic_error") + " " + e.message, "error");
  }
}

async function startBrowserMic() {
  enterVoiceOverlay();
  try {
    phoneStream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (e) {
    log(t("phone_mic_error"), "error");
    voiceMicErrorUntil = Date.now() + 3000;
    updateVoiceOverlay();
    setTimeout(updateVoiceOverlay, 3100);
    return;
  }
  phoneChunks = [];
  phoneRecorder = new MediaRecorder(phoneStream);
  phoneRecorder.ondataavailable = (e) => { if (e.data && e.data.size) phoneChunks.push(e.data); };
  phoneRecorder.onstop = async () => {
    phoneStream.getTracks().forEach((tr) => tr.stop());
    phoneStream = null;
    phoneRecorder = null;
    setTalkRecordingUI(false);
    await sendPhoneAudio();
  };
  phoneRecorder.start();
  playTalkChime();
  setTalkRecordingUI(true);
}

/* Conversation mode: segmented buttons in the Talk subsection */
function sendConvMode(mode) {
  send({
    action: "conv_mode",
    mode,
    pause: parseFloat($("conv-pause-select").value),
  });
}
$("conv-mode-button").addEventListener("click", () => sendConvMode("button"));
$("conv-mode-free").addEventListener("click", () => sendConvMode("free"));
$("conv-mode-keyword")?.addEventListener("click", () => sendConvMode("keyword"));
$("conv-pause-select").addEventListener("change", (e) => {
  localStorage.setItem("cozmo_conv_pause", e.target.value);
  sendConvMode(state.conv_mode || "button");
});

/* Pet mode */
$("btn-pet").addEventListener("click", () =>
  send({ action: "pet", enabled: !state.pet_mode }));

/* Narration */
$("btn-narrate").addEventListener("click", () =>
  send({ action: "narrate", enabled: !state.narrate }));

/* Voice (TTS) */
function sendTts() {
  send({
    action: "tts",
    voice: $("voice-select").value,
    preset: $("voice-preset").value,
  });
}
$("voice-select").addEventListener("change", sendTts);
$("voice-preset").addEventListener("change", sendTts);
$("btn-voice-test").addEventListener("click", () => send({ action: "tts_test" }));

/* Eye expression */
$("face-select").addEventListener("change", () =>
  send({ action: "face", expression: $("face-select").value }));

/* Memory clear */
$("btn-mem-clear").addEventListener("click", () => {
  if (confirm(lang === "es" ? "¿Borrar toda la memoria de Cozmo?" : "Clear all of Cozmo's memory?"))
    send({ action: "memory_clear" });
});

/* Log clear */
$("btn-clear-log").addEventListener("click", () => { $("log").innerHTML = ""; });

/* ---------------- Setup wizard (first-run) ---------------- */
const WZ = {
  es: {
    skip: "Omitir y usar perfil recomendado ✕", prev: "← Anterior", next: "Siguiente →", finish: "Terminar 🎉",
    stepOf: (a, b) => `Paso ${a} de ${b}`,
    welcomeEmoji: "🤖",
    welcomeTitle: "¡Bienvenido a Cozmo Companion!",
    welcomeText: "Te configuro Cozmo módulo a módulo en un par de minutos: idioma, voz y personalidad, modelo de IA, primera conexión, cámara y sentidos (foto, caras, YOLO), pruebas de cuerpo y emociones, todos los modos (conversación, wake, mascota con sus opciones, búsqueda y juego/cubos), prueba de cubos y un tour por cada tarjeta del panel. También puedes omitir el asistente y aplicar el perfil recomendado que ya trae Cozmo completo. 🏦",
    welcomeNote: "Tus modos y ajustes quedan guardados en el PC (data/settings.json) y se aplican cada vez que prendes Cozmo; puedes repetir el asistente desde el engranaje ⚙️ de la cabecera.",
    useDefaultProfile: "🚀 Omitir asistente y usar perfil recomendado (Cozmo completo)",
    useDefaultProfileNote: "Aplica ya un perfil listo: conversación por botón, personalidad ácida, modo mascota con narración/voz/búsqueda/memoria/cubos, búsqueda y juego activados, y el mejor modelo local instalado.",
    languageLabel: "🌐 Idioma de la interfaz:",
    langEsDesc: "Toda la interfaz y lo que dice Cozmo, en español.",
    langEnDesc: "Toda la interfaz y lo que dice Cozmo, en inglés.",
    voiceTitle: "🎙️ Voz y personalidad",
    talkTitle: "💬 ¿Cómo quieres hablarle a Cozmo?",
    talkButton: "🎤 Por botón",
    talkButtonDesc: "Pulsas Hablar, suena la campanita 🔔 y hablas. Control total, sin sorpresas.",
    talkFree: "🆓 Libre (manos libres)",
    talkFreeDesc: "Cozmo escucha solo cuando termina de hablar. Ideal para conversar sin tocar nada.",
    talkKeyword: "🔑 Por palabra clave (di «cambio»)",
    talkKeywordDesc: "Hablas de corrido y cierras cada turno con «cambio»; Cozmo responde solo cuando le toca.",
    pauseLabel: "⏱ Pausa tras hablar (modo libre):",
    modesTitle: "🧩 Modos del robot",
    modesIntro: "Elige con qué modos arranca Cozmo y qué puede hacer solo. Todo queda guardado en este PC (data/settings.json) y se aplica cada vez que lo prendes.",
    modesConvLabel: "💬 Modo de conversación por defecto:",
    wakeLabel: "🗣️ Wake word «Cozmo»",
    wakeDesc: "Escucha siempre esperando «Cozmo…» y luego tu orden. Si lo activas, la conversación Libre/Por palabra se pone en Por botón.",
    modesPetLabel: "🐾 Modo mascota al arrancar",
    modesPetDesc: "Cozmo actúa solo cuando estás inactivo: explora, narra lo que ve, te sigue, juega y vuelve a su base.",
    petNarrateLabel: "👀 Narrar lo que ve",
    petNarrateDesc: "Detecta objetos con la cámara (silla, portátil, taza…) y los comenta en voz alta mientras explora.",
    petPlayfulLabel: "🎤 Chistes, canciones y sorpresas",
    petPlayfulDesc: "De vez en cuando cuenta un chiste, canta una canción grosera o hace una fiesta de luces.",
    petCubesLabel: "🧱 Jugar con cubos",
    petCubesDesc: "Si ve un cubo reciente, va a buscarlo, empujarlo o jugar con él.",
    petVoiceLabel: "🗣️ Escucharte mientras es mascota",
    petVoiceDesc: "Si dices «Cozmo…» durante el modo mascota, te responde sin pulsar Hablar (necesita micrófono/Vosk).",
    petRoutinesLabel: "🕰️ Rutinas por hora y batería",
    petRoutinesDesc: "Duerme de noche, juega de día, descansa en el cargador y vuelve a su base si la batería baja.",
    petMemoryLabel: "🧠 Memoria de lugares",
    petMemoryDesc: "Recuerda dónde vio cada objeto o persona y lo usa al buscar o comentar.",
    searchLabel: "🔍 Modo búsqueda",
    searchDesc: "Di «modo búsqueda» o «googlea…»: Cozmo se burla, pregunta qué buscar y responde con tu modelo de IA local.",
    cubesModeLabel: "🎮 Modo juego y cubos",
    cubesModeDesc: "Habilita el juego con cubos (buscar, empujar, rutinas, Quick Tap y modo juego). Si lo desactivas, la tarjeta de cubos se oculta.",
    modesSavedNote: "Se guarda en el servidor (data/settings.json), no solo en este navegador: Cozmo recuerda tus modos al reiniciar.",
    cubeDisabledNote: "El modo juego/cubos está desactivado: actívalo en el paso «Modos del robot».",
    voiceLabel: "🔊 Voz del PC (así hablará Cozmo):",
    presetLabel: "🎭 Tipo de voz:",
    listenBtn: "🔊 Escuchar",
    voiceNote: "La voz suena en los altavoces del PC. «Automática» elige según el idioma.",
    personalityLabel: "🎭 Personalidad de Cozmo:",
    narrateLabel: "🗣️ Narración",
    narrateDesc: "Cozmo dice en voz alta lo que va a hacer (subir el brazo, buscar el cubo…).",
    testTitle: "🔧 Probar a Cozmo",
    testDesc: "Toca cada botón y mira qué hace: emociones y luces, baile, foto y tu micrófono (habla y mira la transcripción abajo, en el idioma que elegiste).",
    testHappy: "😊 Feliz",
    testAngry: "😠 Enojado",
    testSad: "😢 Triste",
    testDance: "💃 Bailar",
    testLook: "🧭 Explorar",
    testPhoto: "📸 Foto",
    testSing: "🎤 Cantar (mascota)",
    testMicOn: "🎤 Probar mi micrófono",
    testMicOff: "⏹ Detener micrófono",
    testPetLabel: "🐾 Modo mascota",
    testPetDesc: "Cozmo actúa solo cada tanto: te ve llegar, narra lo que ve, cuenta chistes y juega con cubos. No es el modo de conversación libre.",
    testNoRobot: "Si Cozmo no está conectado, los botones no harán nada este paso; la configuración igual queda guardada como tu default.",
    camTitle: "📷 Cámara y sentidos",
    camDesc: "Prueba cómo ve Cozmo: activa la cámara y mira la vista en vivo, haz una foto, detecta objetos con YOLO y activa las caras en vivo. La cámara se apaga sola cuando nadie mira el panel para ahorrar batería.",
    camOn: "🎥 Activar cámara",
    camOff: "⏹ Apagar cámara",
    testObjects: "🔎 Detectar objetos (YOLO)",
    facesLiveLabel: "👤 Caras en vivo al arrancar",
    facesLiveDesc: "Detecta caras y sonrisas sobre el vídeo y Cozmo te saluda por tu nombre si te reconoce.",
    learnFaceBtn: "🎓 Aprender mi cara",
    camNote: "Si aún no has conectado el robot, estos botones avisarán; puedes seguir configurando igual.",
    iaTitle: "🧠 Modelo de IA — corre en tu PC, no en Cozmo",
    iaNote: "⚠️ `pip install -r requirements.txt` NO descarga modelos de IA: va aparte con Ollama (`ollama pull qwen3.5:0.8B` o crea `qwen-acido` con la guía). Recomendado en este PC: `qwen-acido` / `qwen3.5:0.8B` (⭐, el más rápido y con más carácter en CPU); `lfm2-1.2b` queda como alternativa. Aquí eliges entre los que ya tienes instalados:",
    iaTestLabel: "💬 Prueba de concepto — dile algo a Cozmo:",
    iaTestPh: "Ej.: Cuéntame un chiste",
    iaSend: "Enviar a Cozmo",
    askMe: "🧠 ¿Qué sabes de mí?",
    memoryTip: "Prueba también «recuerda que me gusta el café» y luego «¿qué sabes de mí?»: Cozmo guarda hechos y los usa en la charla.",
    connTitle: "📶 Primera conexión con Cozmo",
    connSteps: [
      "Enciende a Cozmo (déjalo en su cargador con batería; si duerme, levanta/baja su brazo).",
      "Conecta este PC a su WiFi «Cozmo_XXXXXX» (es oculto: añádelo a mano si hace falta; la contraseña la muestra el robot moviendo el brazo).",
      "Pulsa «Conectar» aquí abajo y mira el latido: 🟢 verde = enlace real por WiFi.",
    ],
    connBtn: "🔵 Conectar ahora",
    connNote: "¿Sin robot a mano? Salta este paso y conecta luego desde arriba a la derecha.",
    cubeTitle: "🧱 ¿Quieres jugar con cubos?",
    cubeOn: "Sí, me encanta jugar con cubos",
    cubeText: "Cozmo buscará el cubo con su cámara, se acercará, lo empujará o intentará levantarlo… y celebrará con una animación. Con 🐾 Mascota activado también juega solo a veces.",
    cubeTest: "🎉 Probar ahora: ¡a jugar!",
    cubeNoRobot: "Conecta a Cozmo primero (paso anterior) para probarlo.",
    quizTitle: "🤝 Cozmo quiere conocerte",
    quizIntro: "Responde estas preguntas (o cuéntale algo de ti) para que sepa cómo es tu personalidad y cómo debe comportarse contigo. Su casa empieza vacía, igual que su personalidad: la irá forjando él solo con lo que hablemos.",
    quizQ1: "¿Cómo te gusta que te hable?",
    quizStyles: { sarcastic: "😏 Burlón y sin filtro", gentle: "🙂 Cercano y cariñoso", chaotic: "🤪 Caótico y bromista", direct: "🧊 Directo y seco" },
    quizQ2: "¿Qué te mola más?",
    quizInterests: { gaming: "🎮 Videojuegos y tecnología", sport: "🏋️ Deporte y acción", humor: "😂 Chistes y memes", music: "🎵 Música y series", tech: "🛠️ Trastear y construir" },
    quizQ3: "Cuando te vacilan, ¿qué prefieres?",
    quizBanter: { banter: "🔥 Que te responda con más mala leche", laugh: "😂 Que se ría contigo", care: "🤗 Que te cuide y baje el tono", ignore: "😐 Que pase del tema" },
    quizNoteLabel: "Cuéntale algo de ti a Cozmo (opcional)",
    quizNotePh: "Me gustan los videojuegos, el café y las bromas…",
    quizPreview: "Así se comportará Cozmo contigo: {text}",
    quizPreviewEmpty: "Elige tus respuestas y Cozmo adaptará su forma de hablarte.",
    tour: [
      ["📷 Cámara y caras", "Aquí ves en vivo lo que Cozmo ve. Botones: cámara, foto 📸 (con click), grabar ⏺️, caras en vivo 👤 y 🎓 aprender tu cara. La franja 🟢/🔴 de abajo confirma que el latido WiFi está vivo."],
      ["🕹️ Movimiento", "Cruceta o WASD/flechas para conducir (mantén pulsado), sliders de brazo y cabeza (posición real), 993 animaciones, ojos, luces traseras, bailar/explorar y 🐾 Mascota autónoma (distinto del modo de conversación Libre)."],
      ["💬 Conversación", "Bloques separados, una cosa cada uno: 🎤 Hablar (arriba eliges ¿Cómo te escucha? — Por botón, Libre sin tocar nada o Por palabra con «cambio» — y el botón grande hace lo que dice; al hablar se abre el modo conversación inmersivo a pantalla completa con ondas de sonido), ✍️ Escribirle, ⌨️ Órdenes con sus chips (incluye modo mascota, juego y búsqueda). La voz, la IA, la personalidad y repetir asistente están en el engranaje ⚙️ de la cabecera. Mientras Cozmo habla el micrófono se ignora — excepto tu risa, que responde al terminar riéndose y bailando."],
      ["😊 Emociones", "El ánimo actual de Cozmo (define luces, ojos y tono). La barra es su aburrimiento si nadie le hace caso. Toca una cara para obligarlo a ponerse así… 😠 incluido."],
      ["🤝 Cozmo y tú", "Vuestra amistad en cifras: días juntos, charlas, cosas que recuerda, lugares, último tema y recordatorios pendientes. Con los botones 📰 Noticias IT, ⏰ Recordatorios y 🃏 Blackjack lo tienes a un clic; para crear un recordatorio dile «recuérdame ...» o usa el chip ⏰. Si estás triste o agobiado, Cozmo deja las burlas y te apoya."],
      ["🔋 Batería", "Voltaje y porcentaje en vivo más gráfica cada 30 s: verás que la cámara gasta como el doble que estar quieto. El LLM no gasta su batería: corre en tu PC."],
      ["🧱 Cubos", "Buscar, acercarse, empujar, levantar, rutinas y Quick Tap con el cubo. La etiqueta dice si lo vio hace poco o lo lleva en pinzas."],
      ["🐾 Actividad de la mascota", "Historial en vivo de lo que Cozmo ve y hace solo: narraciones, búsquedas, rutinas, paseos… y el indicador 🕵️ si está buscando un objeto o persona."],
      ["🧠 Memoria RAG", "Aquí ves qué información ha captado Cozmo para el RAG: charlas (tú y él), datos que le pediste recordar («recuerda que ...») y lugares donde vio objetos o personas. Filtra por tipo o busca semánticamente; el backend indica si usa Ollama (bge-m3/nomic-embed-text) o el hash local sin descargas."],
      ["📸 Fotos de Cozmo", "Todo lo que captura queda aquí en miniatura: fotos 📸, escaneos y descubrimientos. Clic en una para verla en grande."],
      ["📖 Diario y memoria", "Cozmo recuerda conversaciones, personas, lugares donde vio objetos y datos que le pidas («recuerda que ...»). Pregúntale «¿qué sabes de mí?». Borrar memoria limpia todo."],
      ["🧹 Ajustes y Log", "El engranaje ⚙️ de la cabecera abre Ajustes: voz, modelo IA, personalidad, repetir asistente y el Log de esta sesión (✕ solo limpia la vista). En 🏠 Casa → 🧠 Recuerdos están fotos, diario, memoria RAG y actividad de la mascota. Arriba quedan Conectar, batería, ayuda (?) e idioma."],
    ],
    finalTitle: "🎉 ¡Todo listo!",
    finalText: "Tus modos quedaron guardados en el PC (data/settings.json): idioma (con su modelo de voz reconocido), conversación (botón/libre/palabra clave), wake word, modo mascota con narración/voz/rutinas/memoria/cubos, búsqueda, juego/cubos, caras en vivo, voz, personalidad, modelo de IA y narración. Si omitiste el asistente, se aplicó el perfil recomendado. Cozmo arranca con todo cada vez que lo prendés y podés cambiarlo desde el panel o repitiendo el asistente. ¡A jugar con Cozmo! 🤖",
    restartBtn: "🧙 Repetir asistente",
  },
  en: {
    skip: "Skip & use recommended profile ✕", prev: "← Back", next: "Next →", finish: "Finish 🎉",
    stepOf: (a, b) => `Step ${a} of ${b}`,
    welcomeEmoji: "🤖",
    welcomeTitle: "Welcome to Cozmo Companion!",
    welcomeText: "I'll set Cozmo up module by module in a couple of minutes: language, voice and personality, AI model, first connection, camera and senses (photo, faces, YOLO), body and emotion tests, all modes (conversation, wake, pet with its options, search and game/cubes), cube test and a tour of every panel card. You can also skip the wizard and apply the built-in recommended profile that enables all of Cozmo's features. 🏦",
    welcomeNote: "Your modes and settings are saved on the PC (data/settings.json) and applied every time you turn Cozmo on; replay the wizard from the ⚙️ gear dialog in the header.",
    useDefaultProfile: "🚀 Skip wizard and use the recommended profile (complete Cozmo)",
    useDefaultProfileNote: "Applies a ready profile right now: push-to-talk conversation, acid personality, pet mode with narration/voice/search/memory/cubes, search and game enabled, and the best local model installed.",
    languageLabel: "🌐 Interface language:",
    langEsDesc: "The whole interface and what Cozmo says, in Spanish.",
    langEnDesc: "The whole interface and what Cozmo says, in English.",
    voiceTitle: "🎙️ Voice & personality",
    talkTitle: "💬 How do you want to talk to Cozmo?",
    talkButton: "🎤 Push-to-talk",
    talkButtonDesc: "You press Talk, a chime rings 🔔 and you speak. Total control, no surprises.",
    talkFree: "🆓 Hands-free",
    talkFreeDesc: "Cozmo listens on his own when he finishes speaking. Perfect for chatting hands-free.",
    talkKeyword: "🔑 Keyword turn (say 'over')",
    talkKeywordDesc: "Talk in flow and end each turn with 'over'; Cozmo replies only when it's his turn.",
    pauseLabel: "⏱ Pause after speaking (free mode):",
    modesTitle: "🧩 Robot modes",
    modesIntro: "Choose which modes Cozmo starts with and what he may do on his own. Everything is saved on this PC (data/settings.json) and applied every time you turn him on.",
    modesConvLabel: "💬 Default conversation mode:",
    wakeLabel: "🗣️ Wake word \"Cozmo\"",
    wakeDesc: "Always listens for \"Cozmo…\" and then your command. If enabled, Hands-free/keyword conversation switches to Push-to-talk.",
    modesPetLabel: "🐾 Pet mode on startup",
    modesPetDesc: "Cozmo acts on his own when you're idle: explores, narrates what he sees, follows you, plays and returns to his base.",
    petNarrateLabel: "👀 Narrate what he sees",
    petNarrateDesc: "Detects objects with the camera (chair, laptop, cup…) and comments on them out loud while exploring.",
    petPlayfulLabel: "🎤 Jokes, songs & surprises",
    petPlayfulDesc: "Every now and then he tells a joke, sings a rude song or throws a light party.",
    petCubesLabel: "🧱 Play with cubes",
    petCubesDesc: "If he saw a cube recently, he goes to find it, push it or play with it.",
    petVoiceLabel: "🗣️ Listen to you while in pet mode",
    petVoiceDesc: "If you say \"Cozmo…\" during pet mode, he answers without pressing Talk (needs mic/Vosk).",
    petRoutinesLabel: "🕰️ Time-of-day & battery routines",
    petRoutinesDesc: "Sleeps at night, plays by day, rests on the charger and heads home when battery is low.",
    petMemoryLabel: "🧠 Place memory",
    petMemoryDesc: "Remembers where it saw each object or person and uses it when searching or chatting.",
    searchLabel: "🔍 Search mode",
    searchDesc: "Say \"search mode\" or \"google…\": Cozmo mocks it, asks what to look up and answers with your local AI model.",
    cubesModeLabel: "🎮 Game & cubes mode",
    cubesModeDesc: "Enables cube play (find, push, routines, Quick Tap and game mode). If disabled, the cube card is hidden.",
    modesSavedNote: "Saved on the server (data/settings.json), not just this browser: Cozmo remembers your modes after a restart.",
    cubeDisabledNote: "Game/cube mode is disabled: enable it in the \"Robot modes\" step.",
    voiceLabel: "🔊 PC voice (how Cozmo will sound):",
    presetLabel: "🎭 Voice type:",
    listenBtn: "🔊 Listen",
    voiceNote: "The preview plays on this PC's speakers. \"Auto\" picks by language.",
    personalityLabel: "🎭 Cozmo's personality:",
    narrateLabel: "🗣️ Narration",
    narrateDesc: "Cozmo says out loud what he is about to do (raise his lift, find the cube…).",
    testTitle: "🔧 Test Cozmo",
    testDesc: "Tap each button and see what he does: emotions and lights, dance, photo and your microphone (speak and watch the transcript below, in the language you picked).",
    testHappy: "😊 Happy",
    testAngry: "😠 Angry",
    testSad: "😢 Sad",
    testDance: "💃 Dance",
    testLook: "🧭 Explore",
    testPhoto: "📸 Photo",
    testSing: "🎤 Sing (pet mode)",
    testMicOn: "🎤 Test my microphone",
    testMicOff: "⏹ Stop microphone",
    testPetLabel: "🐾 Pet mode",
    testPetDesc: "Cozmo acts on his own every so often: spots you arriving, narrates what he sees, tells jokes and plays with cubes. This is not hands-free conversation mode.",
    testNoRobot: "If Cozmo isn't connected, the buttons do nothing on this step; your choices are still saved as defaults.",
    camTitle: "📷 Camera & senses",
    camDesc: "Test how Cozmo sees: turn the camera on and watch the live view, take a photo, detect objects with YOLO and turn on live face detection. The camera turns itself off when nobody is watching the panel to save battery.",
    camOn: "🎥 Turn camera on",
    camOff: "⏹ Turn camera off",
    testObjects: "🔎 Detect objects (YOLO)",
    facesLiveLabel: "👤 Live faces on startup",
    facesLiveDesc: "Detects faces and smiles over the video and greets you by name if he recognizes you.",
    learnFaceBtn: "🎓 Learn my face",
    camNote: "If the robot isn't connected yet, these buttons will warn you; you can keep configuring anyway.",
    iaTitle: "🧠 AI model — runs on your PC, not on Cozmo",
    iaNote: "⚠️ `pip install -r requirements.txt` does NOT download AI models: Ollama is separate (`ollama pull qwen3.5:0.8B` or build `qwen-acido` with the guide). Recommended on this PC: `qwen-acido` / `qwen3.5:0.8B` (⭐, fastest and most attitude on CPU); `lfm2-1.2b` stays as an alternative. Pick from the ones already installed:",
    iaTestLabel: "💬 Proof of concept — say something to Cozmo:",
    iaTestPh: "E.g.: Tell me a joke",
    iaSend: "Send to Cozmo",
    askMe: "🧠 What do you know about me?",
    memoryTip: "Also try \"remember that I like coffee\" and then \"what do you know about me?\": Cozmo stores facts and uses them in the chat.",
    connTitle: "📶 First connection to Cozmo",
    connSteps: [
      "Turn Cozmo on (leave it on its charger with battery; if asleep, raise/lower its lift).",
      "Connect this PC to its WiFi \"Cozmo_XXXXXX\" (hidden: add it manually if needed; the robot shows the password by moving its lift).",
      "Press \"Connect\" below and watch the heartbeat: 🟢 green = real WiFi link.",
    ],
    connBtn: "🔵 Connect now",
    connNote: "No robot handy? Skip this step and connect later from the top right.",
    cubeTitle: "🧱 Do you want to play with cubes?",
    cubeOn: "Yes, I love playing with cubes",
    cubeText: "Cozmo will find the cube with its camera, approach it, push it or try to pick it up… and celebrate with an animation. With 🐾 Pet on he also plays on his own sometimes.",
    cubeTest: "🎉 Try now: let's play!",
    cubeNoRobot: "Connect Cozmo first (previous step) to try it.",
    quizTitle: "🤝 Cozmo wants to meet you",
    quizIntro: "Answer these questions (or tell him something about yourself) so he knows what your personality is like and how he should behave with you. His house starts empty, just like his personality: he'll forge it on his own from your chats.",
    quizQ1: "How do you like him to talk to you?",
    quizStyles: { sarcastic: "😏 Teasing and unfiltered", gentle: "🙂 Warm and caring", chaotic: "🤪 Chaotic and playful", direct: "🧊 Direct and blunt" },
    quizQ2: "What are you into?",
    quizInterests: { gaming: "🎮 Gaming and technology", sport: "🏋️ Sports and action", humor: "😂 Jokes and memes", music: "🎵 Music and shows", tech: "🛠️ Tinkering and building" },
    quizQ3: "When he teases you, what do you prefer?",
    quizBanter: { banter: "🔥 That he gives it back even harder", laugh: "😂 That he laughs along", care: "🤗 That he's caring and dials it down", ignore: "😐 That he lets it slide" },
    quizNoteLabel: "Tell Cozmo something about yourself (optional)",
    quizNotePh: "I love gaming, coffee and jokes…",
    quizPreview: "Cozmo will behave like this with you: {text}",
    quizPreviewEmpty: "Pick your answers and Cozmo will adapt how he talks to you.",
    tour: [
      ["📷 Camera & faces", "Live view of what Cozmo sees. Buttons: camera, photo 📸 (with click), record ⏺️, live faces 👤 and 🎓 learn your face. The strip below confirms the WiFi heartbeat is alive."],
      ["🕹️ Movement", "D-pad or WASD/arrows to drive (hold), real lift/head sliders, 993 animations, eyes, backpack lights, dance/look and 🐾 autonomous Pet (different from the Hands-free conversation mode)."],
      ["💬 Conversation", "Separate blocks, one job each: 🎤 Talk (pick How does he listen? up top — Push-to-talk, Hands-free no-touch or Keyword with 'over' — and the big button says what it will do; talking automatically opens the immersive full-screen conversation mode with sound waves), ✍️ Type, ⌨️ Commands with their chips (including pet, game and search modes). Voice, AI, personality and wizard replay live in the ⚙️ gear dialog in the header. While Cozmo speaks the mic is ignored — except your laughter, which he answers by laughing and dancing right after."],
      ["😊 Emotions", "Cozmo's current mood (drives lights, eyes and tone). The bar is his boredom when nobody pays attention. Tap a face to force that mood… 😠 included."],
      ["🤝 Cozmo & you", "Your friendship in numbers: days together, chats, things he remembers, places, last topic and pending reminders. The 📰 IT news, ⏰ Reminders and 🃏 Blackjack buttons put them one click away; to create a reminder say \"remind me ...\" or use the ⏰ chip. If you're sad or stressed, Cozmo drops the teasing and supports you."],
      ["🔋 Battery", "Live voltage and percentage plus a chart every 30 s: you'll see the camera drain about twice the idle. The LLM doesn't drain his battery: it runs on your PC."],
      ["🧱 Cubes", "Find, approach, push, pick up, routines and Quick Tap with the cube. The label tells if he saw it recently or is carrying it."],
      ["🐾 Pet activity", "Live history of what Cozmo sees and does on his own: narrations, searches, routines, walks… and the 🕵️ badge when he's searching for an object or person."],
      ["🧠 RAG memory", "See what information Cozmo has captured for the RAG: chats (you and him), facts you asked him to remember (\"remember that ...\") and places where he saw objects or people. Filter by type or search semantically; the backend badge shows whether it uses Ollama (bge-m3/nomic-embed-text) or the local hash with no downloads."],
      ["📸 Cozmo's photos", "Everything he captures lands here as thumbnails: 📸 photos, scans and discoveries. Click one to see it full-size."],
      ["📖 Diary & memory", "Cozmo remembers conversations, people, places where he saw objects and anything you ask him to keep (\"remember that ...\"). Ask \"what do you know about me?\". Clear memory wipes it all."],
      ["🧹 Settings & Log", "The ⚙️ gear in the header opens Settings: voice, AI model, personality, wizard replay and this session's Log (✕ only clears the view). In 🏠 House → 🧠 Memories you'll find photos, diary, RAG memory and pet activity. On top stay Connect, battery, help (?) and language."],
    ],
    finalTitle: "🎉 All set!",
    finalText: "Your modes are saved on the PC (data/settings.json): language (with its speech-recognition model), conversation (push-to-talk/hands-free/keyword), wake word, pet mode with narration/voice/routines/memory/cubes, search, game/cubes, live faces, voice, personality, AI model and narration. If you skipped the wizard, the recommended profile was applied. Cozmo starts with all of it every time you turn him on and you can change it from the panel or by replaying the wizard. Go play with Cozmo! 🤖",
    restartBtn: "🧙 Replay setup wizard",
  },
};
const WZ_SETUP_STEPS = 9;
const WZ_TOTAL = WZ_SETUP_STEPS + WZ.es.tour.length + 1;
let wzStep = 0;
let wzMicOn = false;
let wzVoicesCache = [];
let wzModelsCache = [];
let wzTourSavedTab = null;
let wzTourDetails = null;

function wzText() { return WZ[lang] || WZ.en; }

function wzClearHighlights() {
  document.querySelectorAll(".tour-highlight").forEach((el) => el.classList.remove("tour-highlight"));
}

function closeWizard(markDone = true) {
  if (wzMicOn) { wzMicOn = false; send({ action: "stt", enabled: false }); }
  wzClearHighlights();
  $("wizard").style.display = "none";
  $("wizard-panel").classList.remove("tour-mode");
  if (wzTourSavedTab) {
    const prevTab = wzTourSavedTab;
    wzTourSavedTab = null;
    activateWorkspaceTab(prevTab, { store: false, hash: false });
  }
  if (wzTourDetails) {
    try { wzTourDetails.open = false; } catch (_) { /* ignore */ }
    wzTourDetails = null;
  }
  if (markDone) localStorage.setItem("cozmo_setup_done", "1");
  applySimpleMode();
  if (wizardFocusReturn && typeof wizardFocusReturn.focus === "function") {
    try { wizardFocusReturn.focus(); } catch (e) { /* ignore */ }
  }
  wizardFocusReturn = null;
}

function openWizard(step = 0) {
  wzStep = step;
  wzTourSavedTab = null;
  wzTourDetails = null;
  wizardFocusReturn = document.activeElement;
  document.body.classList.remove("simple-mode");
  $("wizard").style.display = "flex";
  renderWizardStep();
  const panel = $("wizard-panel");
  if (panel) {
    panel.setAttribute("tabindex", "-1");
    try { panel.focus(); } catch (e) { /* ignore */ }
  }
}

function useRecommendedProfileAndClose() {
  // Skip the wizard and apply the built-in recommended profile on Cozmo.
  send({ action: "apply_profile", name: "default" });
  closeWizard(true);
}

function appendWizardChat(msg) {
  const log = $("wz-chatlog");
  if (!log || $("wizard").style.display === "none") return;
  const div = document.createElement("div");
  div.className = msg.role === "cozmo" ? "wz-cozmo" : "wz-user";
  div.textContent = (msg.role === "cozmo" ? "🤖 Cozmo: " : "🧑 Tú: ") + msg.text;
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
}

function setWizardLanguage(newLang) {
  if (newLang !== "es" && newLang !== "en") return;
  lang = newLang;
  localStorage.setItem("cozmo_lang", newLang);
  send({ action: "lang", lang: newLang });
  applyI18n();
  renderWizardStep();
}

function renderWizardStep() {
  const W = wzText();
  const body = $("wizard-body");
  const langSel = $("wz-lang-select");
  if (langSel && !langSel.matches(":focus")) langSel.value = lang;
  const panel = $("wizard-panel");
  const isTour = wzStep >= WZ_SETUP_STEPS && wzStep < WZ_SETUP_STEPS + W.tour.length;
  panel.classList.toggle("tour-mode", isTour);
  $("wizard-skip").textContent = W.skip;
  $("wizard-prev").textContent = W.prev;
  $("wizard-prev").style.visibility = wzStep === 0 ? "hidden" : "visible";
  $("wizard-next").textContent = wzStep === WZ_TOTAL - 1 ? W.finish : W.next;
  $("wizard-step-label").textContent = W.stepOf(wzStep + 1, WZ_TOTAL);
  $("wizard-progress").innerHTML = `<div class="wizard-progress-fill" style="width:${((wzStep + 1) / WZ_TOTAL) * 100}%"></div>`;
  wzClearHighlights();
  if (wzMicOn) { wzMicOn = false; send({ action: "stt", enabled: false }); }

  if (wzStep === 0) {
    body.innerHTML = `<div class="wizard-bigemoji">${W.welcomeEmoji}</div><h3>${W.welcomeTitle}</h3><p>${W.welcomeText}</p>
      <label class="wizard-fieldlabel">${W.languageLabel}</label>
      <div class="wizard-cards">
        <label class="wizard-card ${lang === "es" ? "sel" : ""}"><b><input type="radio" name="wz-lang" value="es" ${lang === "es" ? "checked" : ""}> 🇪🇸 Español</b><span>${W.langEsDesc}</span></label>
        <label class="wizard-card ${lang === "en" ? "sel" : ""}"><b><input type="radio" name="wz-lang" value="en" ${lang === "en" ? "checked" : ""}> 🇬🇧 English</b><span>${W.langEnDesc}</span></label>
      </div>
      <div class="wizard-row" style="margin-top:12px">
        <button class="btn btn-primary" id="wz-use-default">${W.useDefaultProfile}</button>
      </div>
      <div class="wizard-note">${W.useDefaultProfileNote}</div>
      <div class="wizard-note">${W.welcomeNote}</div>`;
    body.querySelectorAll('input[name="wz-lang"]').forEach((radio) => {
      radio.addEventListener("change", () => setWizardLanguage(radio.value));
    });
    $("wz-use-default").addEventListener("click", useRecommendedProfileAndClose);
  } else if (wzStep === 1) {
    body.innerHTML = `
      <h3>${W.voiceTitle}</h3>
      <label class="wizard-fieldlabel">${W.voiceLabel}</label>
      <div class="wizard-row">
        <select id="wz-voice" class="select" data-help="voice_select"></select>
        <button class="btn" id="wz-listen" data-help="voice_test">🔊</button>
      </div>
      <label class="wizard-fieldlabel">${W.presetLabel}</label>
      <select id="wz-preset" class="select" data-help="voice_preset"></select>
      <label class="wizard-fieldlabel">${W.personalityLabel}</label>
      <select id="wz-personality" class="select" data-help="personality"></select>
      <div class="personality-preview" id="wz-personality-samples"></div>
      <label class="wizard-card ${state.narrate !== false ? "sel" : ""}"><b><input type="checkbox" id="wz-narrate" ${state.narrate !== false ? "checked" : ""}> ${W.narrateLabel}</b><span>${W.narrateDesc}</span></label>
      <div class="wizard-note">${W.voiceNote}</div>`;
    fillWizardVoiceControls();
    fillWizardPersonality();
    updatePersonalityPreviews(state.personality || $("wz-personality").value, true);
    $("wz-personality").addEventListener("change", (e) => choosePersonality(e.target.value));
    $("wz-narrate").addEventListener("change", (e) => {
      e.target.closest(".wizard-card").classList.toggle("sel", e.target.checked);
      send({ action: "narrate", enabled: e.target.checked });
    });
    $("wz-listen").textContent = W.listenBtn;
    $("wz-listen").addEventListener("click", () => {
      playTalkChime();
      send({ action: "tts_preview", voice: $("wz-voice").value, preset: $("wz-preset").value });
    });
    $("wz-voice").addEventListener("change", () =>
      send({ action: "tts", voice: $("wz-voice").value, preset: $("wz-preset").value }));
    $("wz-preset").addEventListener("change", () =>
      send({ action: "tts", voice: $("wz-voice").value, preset: $("wz-preset").value }));
  } else if (wzStep === 2) {
    body.innerHTML = `
      <h3>${W.iaTitle}</h3>
      <div class="wizard-note">${W.iaNote}</div>
      <label class="wizard-fieldlabel">🤖 LLM:</label>
      <select id="wz-model" class="select" data-help="model_select"></select>
      <label class="wizard-fieldlabel">${W.iaTestLabel}</label>
      <div class="wizard-row">
        <input type="text" id="wz-chat-input" class="select" placeholder="${W.iaTestPh}">
        <button class="btn btn-primary" id="wz-chat-send" data-help="chat_send">${W.iaSend}</button>
        <button class="btn" id="wz-ask-me">${W.askMe}</button>
      </div>
      <div class="wizard-note">${W.memoryTip}</div>
      <div class="wizard-chatlog" id="wz-chatlog"></div>`;
    fillWizardModelSelect();
    const sendWzChat = () => {
      const input = $("wz-chat-input");
      const text = input.value.trim();
      if (!text) return;
      input.value = "";
      send({ action: "chat", text });
    };
    $("wz-model").addEventListener("change", (e) => {
      localStorage.setItem("cozmo_model", e.target.value);
      send({ action: "model", name: e.target.value });
    });
    $("wz-chat-send").addEventListener("click", sendWzChat);
    $("wz-chat-input").addEventListener("keydown", (e) => { if (e.key === "Enter") sendWzChat(); });
    $("wz-ask-me").addEventListener("click", () => send({
      action: "chat",
      text: lang === "es" ? "¿Qué sabes de mí?" : "What do you know about me?",
    }));
  } else if (wzStep === 3) {
    body.innerHTML = `
      <h3>${W.connTitle}</h3>
      <ul>${W.connSteps.map((s) => `<li>${s}</li>`).join("")}</ul>
      <div class="wizard-conn off" id="wz-conn"><span class="robot-dot"></span><span id="wz-conn-text">${t("robot_offline")}</span></div>
      <button class="btn btn-primary" id="wz-connect" data-help="connect">${W.connBtn}</button>
      <div class="wizard-note">${W.connNote}</div>`;
    updateWizardConn();
    $("wz-connect").addEventListener("click", () => {
      if (state.robot_on || state.connected) send({ action: "disconnect" });
      else send({ action: "connect" });
    });
  } else if (wzStep === 4) {
    const facesOn = !!(state.settings ? state.settings.faces_live : state.faces_enabled) && !!state.faces_available;
    body.innerHTML = `
      <h3>${W.camTitle}</h3>
      <p>${W.camDesc}</p>
      <div class="wizard-row">
        <button class="btn btn-primary" id="wz-cam-toggle">${state.camera ? W.camOff : W.camOn}</button>
        <button class="btn" id="wz-cam-photo">${W.testPhoto}</button>
        <button class="btn" id="wz-cam-objects">${W.testObjects}</button>
      </div>
      <label class="wizard-card ${facesOn ? "sel" : ""}"><b><input type="checkbox" id="wz-faces-live" ${facesOn ? "checked" : ""}> ${W.facesLiveLabel}</b><span>${W.facesLiveDesc}</span></label>
      <div class="wizard-row">
        <button class="btn" id="wz-learn-face">${W.learnFaceBtn}</button>
      </div>
      <div class="wizard-note">${W.camNote}</div>
      <div class="wizard-chatlog" id="wz-chatlog"></div>`;
    $("wz-cam-toggle").addEventListener("click", () => {
      const next = !state.camera;
      state.camera = next;
      $("wz-cam-toggle").textContent = next ? W.camOff : W.camOn;
      send({ action: "camera", enabled: next });
    });
    $("wz-cam-photo").addEventListener("click", () => send({ action: "photo" }));
    $("wz-cam-objects").addEventListener("click", () => send({ action: "detect_objects" }));
    $("wz-learn-face").addEventListener("click", () => send({ action: "learn_face", name: "" }));
    $("wz-faces-live").addEventListener("change", (e) => {
      e.target.closest(".wizard-card").classList.toggle("sel", e.target.checked);
      state.settings = { ...(state.settings || {}), faces_live: e.target.checked };
      send({ action: "faces", enabled: e.target.checked });
    });
  } else if (wzStep === 5) {
    body.innerHTML = `
      <h3>${W.testTitle}</h3>
      <p>${W.testDesc}</p>
      <div class="wizard-row">
        <button class="btn" data-wztest="happy">${W.testHappy}</button>
        <button class="btn" data-wztest="angry">${W.testAngry}</button>
        <button class="btn" data-wztest="sad">${W.testSad}</button>
      </div>
      <div class="wizard-row">
        <button class="btn" data-wztest="dance">${W.testDance}</button>
        <button class="btn" data-wztest="look">${W.testLook}</button>
        <button class="btn" data-wztest="photo">${W.testPhoto}</button>
        <button class="btn" data-wztest="sing">${W.testSing}</button>
      </div>
      <div class="wizard-row">
        <button class="btn btn-primary" id="wz-mic-test">${W.testMicOn}</button>
      </div>
      <label class="wizard-card ${state.pet_mode ? "sel" : ""}"><b><input type="checkbox" id="wz-pet-on" ${state.pet_mode ? "checked" : ""}> ${W.testPetLabel}</b><span>${W.testPetDesc}</span></label>
      <div class="wizard-note">${W.testNoRobot}</div>
      <div class="wizard-chatlog" id="wz-chatlog"></div>`;
    body.querySelectorAll("[data-wztest]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const what = btn.dataset.wztest;
        if (what === "dance") send({ action: "dance" });
        else if (what === "look") send({ action: "look" });
        else if (what === "photo") send({ action: "photo" });
        else if (what === "sing") send({ action: "pet_sing_test" });
        else send({ action: "emotion", name: what });
      });
    });
    $("wz-mic-test").addEventListener("click", () => {
      wzMicOn = !wzMicOn;
      $("wz-mic-test").textContent = wzMicOn ? W.testMicOff : W.testMicOn;
      send({ action: "stt", enabled: wzMicOn });
    });
    $("wz-pet-on").addEventListener("change", (e) => {
      e.target.closest(".wizard-card").classList.toggle("sel", e.target.checked);
      send({ action: "pet", enabled: e.target.checked });
    });
  } else if (wzStep === 6) {
    const S = state.settings || {};
    const pick = (k, fallback) => (S[k] === undefined || S[k] === null ? fallback : S[k]);
    const mode = state.conv_mode || S.conv_mode || "button";
    const pause = String(state.conv_pause ?? S.conv_pause ?? localStorage.getItem("cozmo_conv_pause") ?? "1.5");
    const wakeOn = !!pick("wake_mode", state.wake_mode);
    const petOn = !!pick("pet_enabled", state.pet_mode);
    const petNarrate = pick("pet_narrate", true) !== false;
    const petPlayful = pick("pet_playful", true) !== false;
    const petCubes = pick("pet_cubes", true) !== false;
    const petVoice = pick("pet_voice", true) !== false;
    const petRoutines = pick("pet_routines", true) !== false;
    const petMemory = pick("pet_memory", true) !== false;
    const searchOn = pick("search_enabled", true) !== false;
    const cubesOn = pick("cubes_enabled", true) !== false;
    const card = (id, checked, label, desc) =>
      `<label class="wizard-card ${checked ? "sel" : ""}"><b><input type="checkbox" id="${id}" ${checked ? "checked" : ""}> ${label}</b><span>${desc}</span></label>`;
    body.innerHTML = `
      <h3>${W.modesTitle}</h3>
      <p>${W.modesIntro}</p>
      <label class="wizard-fieldlabel">${W.modesConvLabel}</label>
      <div class="wizard-cards" data-help="conv_mode">
        <label class="wizard-card ${mode === "button" ? "sel" : ""}"><b><input type="radio" name="wz-conv" value="button" ${mode === "button" ? "checked" : ""}> ${W.talkButton}</b><span>${W.talkButtonDesc}</span></label>
        <label class="wizard-card ${mode === "free" ? "sel" : ""}"><b><input type="radio" name="wz-conv" value="free" ${mode === "free" ? "checked" : ""}> ${W.talkFree}</b><span>${W.talkFreeDesc}</span></label>
        <label class="wizard-card ${mode === "keyword" ? "sel" : ""}"><b><input type="radio" name="wz-conv" value="keyword" ${mode === "keyword" ? "checked" : ""}> ${W.talkKeyword}</b><span>${W.talkKeywordDesc}</span></label>
      </div>
      <label class="wizard-fieldlabel">${W.pauseLabel}</label>
      <select id="wz-pause" class="select" data-help="conv_pause">
        ${[0.5, 1, 1.5, 2, 3, 5].map((v) => `<option value="${v}" ${String(v) === pause ? "selected" : ""}>⏱ ${v} s</option>`).join("")}
      </select>
      ${card("wz-wake", wakeOn, W.wakeLabel, W.wakeDesc)}
      ${card("wz-mode-pet", petOn, W.modesPetLabel, W.modesPetDesc)}
      ${card("wz-pet-narrate", petNarrate, W.petNarrateLabel, W.petNarrateDesc)}
      ${card("wz-pet-playful", petPlayful, W.petPlayfulLabel, W.petPlayfulDesc)}
      ${card("wz-pet-cubes", petCubes, W.petCubesLabel, W.petCubesDesc)}
      ${card("wz-pet-voice", petVoice, W.petVoiceLabel, W.petVoiceDesc)}
      ${card("wz-pet-routines", petRoutines, W.petRoutinesLabel, W.petRoutinesDesc)}
      ${card("wz-pet-memory", petMemory, W.petMemoryLabel, W.petMemoryDesc)}
      ${card("wz-mode-search", searchOn, W.searchLabel, W.searchDesc)}
      ${card("wz-mode-cubes", cubesOn, W.cubesModeLabel, W.cubesModeDesc)}
      <div class="wizard-note">${W.modesSavedNote}</div>`;
    const bindCheck = (id, apply) => {
      const el = $(id);
      if (!el) return;
      el.addEventListener("change", () => {
        el.closest(".wizard-card").classList.toggle("sel", el.checked);
        apply(el.checked);
      });
    };
    const sendSettings = (key, value) => {
      state.settings = { ...(state.settings || {}), [key]: value };
      send({ action: "settings", settings: { [key]: value } });
    };
    body.querySelectorAll('input[name="wz-conv"]').forEach((radio) => {
      radio.addEventListener("change", () => {
        body.querySelectorAll('input[name="wz-conv"]').forEach((r) =>
          r.closest(".wizard-card").classList.toggle("sel", r.checked));
        if (radio.value !== "button") {
          const wakeEl = $("wz-wake");
          if (wakeEl && wakeEl.checked) {
            wakeEl.checked = false;
            wakeEl.closest(".wizard-card").classList.remove("sel");
            state.settings = { ...(state.settings || {}), wake_mode: false };
          }
        }
        send({ action: "conv_mode", mode: radio.value, pause: parseFloat($("wz-pause").value) });
      });
    });
    $("wz-pause").addEventListener("change", (e) => {
      localStorage.setItem("cozmo_conv_pause", e.target.value);
      const m = body.querySelector('input[name="wz-conv"]:checked');
      send({ action: "conv_mode", mode: m ? m.value : "button", pause: parseFloat(e.target.value) });
    });
    bindCheck("wz-wake", (on) => {
      if (on) {
        const m = body.querySelector('input[name="wz-conv"]:checked');
        if (m && m.value !== "button") {
          const btn = body.querySelector('input[name="wz-conv"][value="button"]');
          if (btn) {
            btn.checked = true;
            body.querySelectorAll('input[name="wz-conv"]').forEach((r) =>
              r.closest(".wizard-card").classList.toggle("sel", r.checked));
          }
          send({ action: "conv_mode", mode: "button", pause: parseFloat($("wz-pause").value) });
        }
      }
      state.settings = { ...(state.settings || {}), wake_mode: on };
      send({ action: "wake", enabled: on });
    });
    bindCheck("wz-mode-pet", (on) => {
      state.settings = { ...(state.settings || {}), pet_enabled: on };
      send({ action: "pet", enabled: on });
    });
    bindCheck("wz-pet-narrate", (on) => sendSettings("pet_narrate", on));
    bindCheck("wz-pet-playful", (on) => sendSettings("pet_playful", on));
    bindCheck("wz-pet-cubes", (on) => sendSettings("pet_cubes", on));
    bindCheck("wz-pet-voice", (on) => sendSettings("pet_voice", on));
    bindCheck("wz-pet-routines", (on) => sendSettings("pet_routines", on));
    bindCheck("wz-pet-memory", (on) => sendSettings("pet_memory", on));
    bindCheck("wz-mode-search", (on) => sendSettings("search_enabled", on));
    bindCheck("wz-mode-cubes", (on) => sendSettings("cubes_enabled", on));
  } else if (wzStep === 7) {
    body.innerHTML = `
      <h3>${W.cubeTitle}</h3>
      <p>${W.cubeText}</p>
      <div class="wizard-row"><button class="btn btn-primary" id="wz-cube-test" data-help="cube_play_h">${W.cubeTest}</button></div>
      <div class="wizard-note" id="wz-cube-note" style="display:none">${W.cubeNoRobot}</div>
      <div class="wizard-chatlog" id="wz-chatlog"></div>`;
    $("wz-cube-test").addEventListener("click", () => {
      const note = $("wz-cube-note");
      if (state.settings && state.settings.cubes_enabled === false) {
        note.textContent = W.cubeDisabledNote;
        note.style.display = "";
        return;
      }
      if (!state.robot_on && !state.connected) {
        note.textContent = W.cubeNoRobot;
        note.style.display = "";
        return;
      }
      note.style.display = "none";
      send({ action: "cube_play" });
    });
  } else if (wzStep === 8) {
    const savedProfile = (state.settings && state.settings.user_personality) || state.user_personality || {};
    const pickVal = (k) => (savedProfile && savedProfile[k]) || "";
    const radioCards = (name, options, current) => Object.entries(options).map(([val, label]) =>
      `<label class="wizard-card ${current === val ? "sel" : ""}"><b><input type="radio" name="${name}" value="${val}" ${current === val ? "checked" : ""}> ${label}</b></label>`
    ).join("");
    body.innerHTML = `
      <h3>${W.quizTitle}</h3>
      <p>${W.quizIntro}</p>
      <label class="wizard-fieldlabel">${W.quizQ1}</label>
      <div class="wizard-cards">${radioCards("wz-style", W.quizStyles, pickVal("style"))}</div>
      <label class="wizard-fieldlabel">${W.quizQ2}</label>
      <div class="wizard-cards">${radioCards("wz-interest", W.quizInterests, pickVal("interest"))}</div>
      <label class="wizard-fieldlabel">${W.quizQ3}</label>
      <div class="wizard-cards">${radioCards("wz-banter", W.quizBanter, pickVal("banter"))}</div>
      <label class="wizard-fieldlabel">${W.quizNoteLabel}</label>
      <input type="text" id="wz-user-note" class="select" maxlength="160" placeholder="${W.quizNotePh}" value="${String(pickVal("note") || "").replace(/"/g, "&quot;")}">
      <div class="wizard-note" id="wz-personality-preview"></div>`;
    const readProfileAnswers = () => {
      const val = (name) => {
        const el = body.querySelector(`input[name="${name}"]:checked`);
        return el ? el.value : null;
      };
      return {
        style: val("wz-style"),
        interest: val("wz-interest"),
        banter: val("wz-banter"),
        note: ($("wz-user-note") && $("wz-user-note").value ? $("wz-user-note").value.trim() : ""),
        quiz_done: true,
      };
    };
    const updateQuizPreview = () => {
      const a = readProfileAnswers();
      const bits = [];
      if (a.style && W.quizStyles[a.style]) bits.push(W.quizStyles[a.style]);
      if (a.interest && W.quizInterests[a.interest]) bits.push(W.quizInterests[a.interest]);
      if (a.banter && W.quizBanter[a.banter]) bits.push(W.quizBanter[a.banter]);
      const prev = $("wz-personality-preview");
      if (prev) prev.textContent = bits.length ? W.quizPreview.replace("{text}", bits.join(" · ")) : W.quizPreviewEmpty;
    };
    let quizTimer = null;
    const saveQuiz = () => {
      const answers = readProfileAnswers();
      state.settings = { ...(state.settings || {}), user_personality: { ...(state.settings?.user_personality || {}), ...answers } };
      state.user_personality = { ...(state.user_personality || {}), ...answers };
      send({ action: "settings", settings: { user_personality: answers } });
    };
    body.querySelectorAll('input[name^="wz-"]').forEach((radio) => {
      radio.addEventListener("change", () => {
        body.querySelectorAll(`input[name="${radio.name}"]`).forEach((r) =>
          r.closest(".wizard-card").classList.toggle("sel", r.checked));
        updateQuizPreview();
        saveQuiz();
      });
    });
    const noteEl = $("wz-user-note");
    if (noteEl) {
      noteEl.addEventListener("input", () => {
        updateQuizPreview();
        clearTimeout(quizTimer);
        quizTimer = setTimeout(saveQuiz, 600);
      });
      noteEl.addEventListener("change", () => { clearTimeout(quizTimer); saveQuiz(); });
    }
    updateQuizPreview();
  } else if (isTour) {
    const [title, text] = W.tour[wzStep - WZ_SETUP_STEPS];
    body.innerHTML = `<h3>${title}</h3><p>${text}</p>`;
    const selectors = [
      ".camera-card", "#card-movement", ".chat-card", "#card-emotions",
      ".battery-card", ".cube-card", "#card-pet-activity", "#card-rag-memory",
      ".photo-card", ".diary-card", "#btn-settings",
    ];
    const target = document.querySelector(selectors[wzStep - WZ_SETUP_STEPS]);
    if (target) {
      // Memory cards live inside a closed <details> in Casa; open it for the
      // tour and restore it when the wizard closes.
      const details = target.closest("details");
      if (details && !details.open) {
        if (wzTourDetails === null) wzTourDetails = details;
        details.open = true;
      }
      // Bring the target's workspace tab forward (without saving it) and
      // restore the user's tab when the wizard closes.
      const panel = target.closest(".tab-panel");
      const panelTab = panel && panel.dataset ? panel.dataset.panel : "";
      if (panelTab && panelTab !== activeWorkspaceTab) {
        if (wzTourSavedTab === null) wzTourSavedTab = activeWorkspaceTab;
        activateWorkspaceTab(panelTab, { store: false, hash: false });
      }
      target.scrollIntoView({ block: "center" });
      target.classList.add("tour-highlight");
    }
  } else {
    body.innerHTML = `<div class="wizard-bigemoji">🎉</div><h3>${W.finalTitle}</h3><p>${W.finalText}</p>`;
  }
  decorateHelp(body);
}

function fillWizardVoiceControls() {
  const vsel = $("wz-voice");
  const psel = $("wz-preset");
  if (vsel) {
    const current = state.tts_voice || "";
    vsel.innerHTML = "";
    vsel.appendChild(new Option(t("voice_auto"), ""));
    for (const voice of wzVoicesCache) {
      const label = voice.culture ? `${voice.name} (${voice.culture})` : voice.name;
      vsel.appendChild(new Option(label, voice.name));
    }
    vsel.value = current;
  }
  if (psel && state.tts_presets) {
    psel.innerHTML = "";
    for (const [key, label] of Object.entries(state.tts_presets)) {
      psel.appendChild(new Option(label, key));
    }
    if (state.tts_preset) psel.value = state.tts_preset;
  }
}

function fillWizardPersonality() {
  const psel = $("wz-personality");
  if (!psel) return;
  const current = state.personality || "";
  psel.innerHTML = "";
  for (const [key, label] of Object.entries(state.personalities || {})) {
    psel.appendChild(new Option(label, key));
  }
  if (current) psel.value = current;
}

function fillWizardModelSelect() {
  const msel = $("wz-model");
  if (!msel) return;
  const models = wzModelsCache.length ? wzModelsCache : (state.llm_model ? [state.llm_model] : []);
  const current = state.llm_model || "";
  const isPreferred = (name) => /qwen-acido|qwen3\.5:0\.8b/i.test(name);
  msel.innerHTML = "";
  for (const name of models) {
    const label = isPreferred(name) ? `${name} ⭐` : name;
    msel.appendChild(new Option(label, name));
  }
  if (current && !models.includes(current)) {
    const label = isPreferred(current) ? `${current} ⭐` : current;
    msel.appendChild(new Option(label, current));
  }
  msel.value = current;
}

function updateWizardConn() {
  const el = $("wz-conn");
  if (!el) return;
  const on = !!state.robot_on;
  el.className = "wizard-conn " + (on ? "on" : "off");
  const txt = $("wz-conn-text");
  if (txt) {
    txt.textContent = on
      ? t("robot_connected")
      : (state.connected && state.heartbeat_age_s != null
          ? `${t("robot_no_heartbeat")} ${Math.round(state.heartbeat_age_s)}s`
          : t("robot_offline"));
  }
}

$("wizard-next").addEventListener("click", () => {
  if (wzStep >= WZ_TOTAL - 1) { closeWizard(true); return; }
  wzStep += 1;
  renderWizardStep();
});
$("wizard-prev").addEventListener("click", () => {
  if (wzStep > 0) { wzStep -= 1; renderWizardStep(); }
});
$("wizard-skip").addEventListener("click", useRecommendedProfileAndClose);
$("wz-lang-select").addEventListener("change", (e) => setWizardLanguage(e.target.value));

/* ---------------- Init ---------------- */
$("btn-settings").addEventListener("click", openSettings);
$("btn-settings-close").addEventListener("click", closeSettings);
$("settings-overlay").addEventListener("click", (ev) => {
  if (ev.target === $("settings-overlay")) closeSettings();
});
$("btn-help-mode").addEventListener("click", () => {
  helpModeOn = !helpModeOn;
  applyHelpMode();
});
const uiParams = new URLSearchParams(location.search);
if (uiParams.has("simple")) {
  localStorage.setItem("cozmo_simple_mode", uiParams.get("simple") === "0" ? "0" : "1");
}
uiSimple = localStorage.getItem("cozmo_simple_mode") !== "0";
applyI18n();
decorateHelp();
initTabs();
initHouse();
initSandbox();
loadPhotos();
loadDiary();
setInterval(loadDiary, 30000);
loadPetActivity();
setInterval(loadPetActivity, 30000);
loadRagMemory();
setInterval(loadRagMemory, 30000);
connectWS();
const wzParams = new URLSearchParams(location.search);
if (!wzParams.has("nowizard") && (wzParams.has("setup") || !localStorage.getItem("cozmo_setup_done"))) {
  setTimeout(() => openWizard(0), 700);
}
$("btn-setup-restart").addEventListener("click", () => {
  localStorage.removeItem("cozmo_setup_done");
  openWizard(0);
});
setInterval(() => send({ action: "ping" }), 25000);
