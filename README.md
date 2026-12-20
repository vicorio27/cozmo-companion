# 🤖 Cozmo Companion

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-GPLv3-green)
![Status](https://img.shields.io/badge/hardware-verified%20%E2%9C%93-brightgreen)
![Made in Colombia](https://img.shields.io/badge/made%20in-Colombia%20%F0%9F%87%A8%F0%9F%87%B4-yellow)

[Español](README.es.md) · **English** · Made in Colombia 🇨🇴

![Cozmo Companion panel — live camera, movement, conversation, cubes and battery in one bilingual 3-tab web dashboard](docs/images/panel-en.png)

> 📸 **This is the panel you'll drive Cozmo from** — live camera, D-pad and real lift/head sliders, talk/type/commands in separate blocks, cube play and battery, entirely locally. Press the `?` button in the header to reveal per-control help.

**A modern replacement for the discontinued official Cozmo app.** Control your Cozmo **without the mobile app**: direct WiFi/UDP connection with [pycozmo](https://github.com/zayfod/pycozmo), a real-time web panel over WebSocket, local AI conversation and offline voice commands — all bilingual **ES/EN**.

A modern rewrite of [Cozmo Voice Commands](https://github.com/rizal72/Cozmo-Voice-Commands): the original was stuck on Python 3.6 because of Anki's SDK; this project uses **pycozmo on Python 3.10+**, FastAPI and a reactive architecture.

## ✅ Verified on real hardware

Tested against a physical Cozmo (firmware **DEV 2458**, serial 211834892):

- ✔️ WiFi/UDP connection (`172.31.1.x`), no mobile app and **no Npcap required**
- ✔️ Battery voltage and rough percentage
- ✔️ Backpack RGB lights
- ✔️ Head position: **44.4° up**, back to **9.9°**
- ✔️ Lift position: **32 mm → 92 mm** (0–100 %), with the firmware unit quirk handled
- ✔️ **993 animations** loaded from the pycozmo asset bundle
- ✔️ Offline TTS through Cozmo's speaker (WAV 22050 Hz/16-bit/mono → `play_audio`)
- ✔️ Camera: photos saved and **live frames over the web WebSocket**
- ✔️ Battery saver: animation stream turns **off after 3 s idle**, re-enables on speech, turns off again
- ✔️ Eye expressions and voice presets executed on the robot
- ✔️ Social scan: detected a real face and smile, then spoke a personalized line (`photos/social_scan_last.jpg`)
- ✔️ Voice conversation: PC mic → Spanish Vosk → LLM → emotion → speech, with barge-in and echo guard
- ✔️ Fast model benchmark: Qwen3.5-0.8B / `qwen-acido` best compromise on this CPU (~3–12 s warm), LFM2-1.2B alternative
- ✔️ Physical event reactions implemented (pick-up, fall, cliff, charger, orientation, cube, petting)

## ✨ Features

Each feature is followed by a real panel/twin screenshot or a **How it works** card when the behaviour is hardware or backend.

- **Real-time web panel** — pure WebSocket, no reloads or polling: live camera, status, battery, telemetry and log.

  ![Real-time web panel: header, tabs and live status](docs/images/features/f01-panel-en.png)
- **Full robot control** — hold-to-move D-pad + keyboard (WASD/arrows), lift and head **absolute position** sliders, RGB backpack lights, **animation picker with all 993 clips**, TTS, photos.

  ![Full robot control: D-pad, lift and head sliders, pose, animations, eyes, lights and modes](docs/images/features/f02-robot-control.png)
- **Go to pose 🧭** — firmware path following to a pose (X/Y in mm + optional heading) from pycozmo's streamed pose: 📍 marks the current pose as "home", 🏠 returns to it, with a live x/y/angle telemetry chip. Safety: max 800 mm per hop, cancelled on cliff/pick-up. Verified live: 300 mm out and back with 3 mm / 1 mm pose error. Marked **while on the charger** (📍), the pose becomes the *base*: 🏠 then drives to a staging point in front of the charger and reverses onto the contacts until `IS_ON_CHARGER` reads true — and at sustained low battery (≤3.55 V) it returns on its own, at most once per episode and only within the same pose origin (a pick-up/put-down invalidates it). Pycozmo has no charger-marker vision, so without a marked base Cozmo still asks to be placed on the charger. Disable the automatic part with `COZMO_AUTO_RETURN=0`.

  ![Go to pose: x/y/angle telemetry chips and pose buttons](docs/images/features/f03-go-to-pose.png)
- **Reacts to the physical world 🤖** — pick-up/drop reactions, **edge detection that stops and backs up**, charger detection (sleeps while charging, wakes when removed), upside-down complaints, cube carrying.

  ![Twin reactions to physical events: charger, pick-up, cliff, battery and cube](docs/images/features/f04-physical-reactions.png)
- **Petting 🐾** — the backpack touch sensor (hardware v1.5+) detects strokes: pink lights, a wiggle and a happy phrase.

  ![How petting works: touch sensor → pink lights and wiggle → phrase](docs/images/features/f05-petting.png)
- **Live telemetry** — head angle, lift height, battery, charging, in-the-air, cube and orientation shown as chips in the UI.

  ![Live telemetry in the Movement card: head, lift and pose](docs/images/features/f06-live-telemetry.png)
- **Voice narration 🗣️** — before moving, Cozmo says what it is about to do: *"I'm raising my lift"*, *"Going forward"*, *"Looking down"*. Toggle with the **Narrate** button or `COZMO_NARRATE=0`.

  ![How narration works: command → spoken phrase → action](docs/images/features/f07-narration.png)
- **Local AI conversation** — Ollama with **9 bilingual personalities**: **Unleashed** (default, **politically incorrect Ted-style**: rude, dark/taboo humour, zero filter, zero sweetness) and eight **sweet** ones (friendly, cuddly Ted, pirate, sage, playful, anime, melancholic, baby). Uses `/api/chat` with real message history. Model and personality are independent selectors: any model × any personality combination (for example `qwen3.5:4b` + **Unleashed**, or `lfm2-1.2b` + **Sweet**) can be parametrized from the panel, the CLI flag `--personality`, or `COZMO_PERSONALITY`. **Conversation memory:** the LLM prompt receives what Cozmo knows about you (recognized name/face, tone, times met, last topic, facts you ask him to keep with "remember that ...", places where he saw objects/people, recent pet activity); he can also chat about any topic using his local knowledge. Ask "what do you know about me?" and he answers with real stored facts instead of inventing them (works even with Ollama offline).

  ![All 9 bilingual personalities answering the same joke](docs/images/features/f08-personalities-en.png)
- **Voice conversation with emotion 🎤** — speak into the **PC microphone** (Vosk): Cozmo sends it to the LLM, reads an emotion tag from the reply and changes lights/eyes **before** speaking. An echo guard ignores its own voice. **Speech guardrail:** while Cozmo is talking the mic is ignored (the 🎤 Talk button opens listening right after he finishes, with a pleasant chime) — the only exception is **laughter**, which never interrupts: Cozmo laughs back and dances **as soon as he finishes speaking**. To cut long speeches (news briefings, rambling replies) a **⏹ Shush Cozmo** button appears while he speaks: it silences him instantly and cancels anything queued. A detected smile in the room also triggers a happy dance. **Conversation mode:** *Push-to-talk* (default) or **Hands-free** — the mic reopens automatically `pause` seconds after Cozmo finishes (⏱ selector, 0.5–5 s, also `COZMO_CONV_PAUSE_SECS`), with a beep each turn; the Talk button still works in both modes ("listen now"). **Insult or swear at him**: with the **Unleashed** personality (default) the detector distinguishes a mild insult (*dumb*), a strong swear (*shit*, *carajo*) and a severe phrase (*son of a bitch*, *hijo de puta*) and escalates the comeback instantly — no LLM round-trip — funny, offensive, never friendly. He also **holds a grudge with "two stones in his hands"**: following messages keep getting hostile answers even if you act friendly, until you say something that changes his mind (a real apology, "sorry", "you're the best", "love you", "take the stones"…); then he forgives you and goes back to normal. With the **sweet** personalities Cozmo gets sad and answers kindly, without insulting or holding grudges. The exact by-tier dictionary (the words and phrases that trigger each level) is visible in the panel via the 🤬 button in the Talk block — generated from the detector itself — and any swear not on the list is understood by the LLM by meaning, following its personality rule. The selector sits **visible in its own 🎤 Talk block** (above the big button), not buried in settings: *Push-to-talk* = you press every turn, *Hands-free* = touch nothing. And **every panel control carries a `help` button beside it** explaining what that exact button does (ES/EN). Switching the panel to English also switches speech recognition to the English Vosk model when installed (the installer downloads it with `--lang en`); and if you speak or write in the other language, Cozmo asks — *in that language* — whether to switch, and saying “yes” changes everything (panel, replies, TTS voice and recognition model). Caveat: while the Spanish model is active, spoken English may transcribe poorly, so the offer triggers most reliably on typed text or after switching the panel language yourself. During a listening window both Vosk models can also race on the same mic audio (`COZMO_DUAL_LISTEN=0` disables it) so cross-language speech transcribes correctly and triggers the offer by voice too — that costs only **PC CPU while the mic is open**; Cozmo's battery drain is unchanged (the mic and both models live on the PC; Cozmo only receives the winning transcript). The phone microphone follows the same rules: the uploaded audio is transcribed with both models server-side, so language offers and switching work identically from mobile.

  ![How voice conversation with emotion works: voice → LLM → emotion → lights → TTS](docs/images/features/f09-voice-emotion.png)
- **Immersive conversation mode 🎙️✨** — pressing **Talk to Cozmo** (or the phone microphone) automatically opens a full-screen ChatGPT-call-style layer: orb with Cozmo's current emotion and animated rings, **on-screen sound waves** that bounce while he speaks, listens or thinks, live captions (latest messages + partial transcript), big mic button, **⏹ Shush Cozmo** and exit with **✕ Back to panel** or **Esc**. It also opens from the **✨ Conversation mode** button; while open the panel is locked and the conversation keeps working the same (voice, chat, news, reminders). The wave uses the current mood color and animates in the twin too, so the whole experience can be tested without physical hardware.

  ![Immersive conversation mode with orb, sound waves and captions](docs/images/voice-mode.png)
- **Phone microphone 📱** — open the same panel on your phone and tap **🎤 Talk to Cozmo**: on touch devices that button uses *this device's* microphone (browser recording, resampled to 16 kHz PCM in-page, sent to the PC server where the same Vosk pipeline transcribes it — speech guardrail, laughter and semantic camera requests included); on PC it keeps using the PC mic. Browsers only allow mic access in secure contexts: on `localhost` it works directly; over LAN use HTTPS — generate a self-signed cert with openssl and run `python run.py --host 0.0.0.0 --tls-cert cert.pem --tls-key key.pem`, then accept the warning once. Camera by voice is semantic-only: *“cozmo, look at me”* / *“turn your camera on”* wakes it; random words never do.

  ![How the phone microphone works: browser → 16 kHz PCM → Vosk on the PC](docs/images/features/f11-phone-mic.png)
- **Social scan 👀** — say *"Cozmo, mira a la gente"* (or *"busca caras"*, *"saluda"*): Cozmo says *"Looking for you…"*, then searches **its current heading first** (several head heights, fresh frames, loose dark-light-tolerant detector). Only if nobody is in front **and** it is off the charger does it do a single 360° pass — otherwise spinning would just lose the person standing right there. It stops as soon as it finds a face. On the charger it **only moves its head** (no motor-heavy turns). If it finds someone it **always speaks** — a compliment, or a jab in unleashed mode — never silence; a fallback line covers even internal errors. If nobody appears it **repeats the whole search cycle up to 3 times**, and a face must show on **two fresh frames** before it counts as found (no assuming one-frame hits). `COZMO_SOCIAL_LLM=1` uses the LLM for more variety.

  ![How social scan works: look ahead, detect faces and only sweep 360° if needed](docs/images/features/f12-social-scan.png)
- **Face memory 🎓** — press 🎓 in the camera card (or say *"aprende mi cara como Alejo"*): Cozmo learns your face locally (OpenCV LBPH, samples in `data/faces/`, nothing leaves the PC) and remembers how your last conversation felt (`amigo` / `rival` tone + last topic in SQLite). Next time it sees you — in the scan or live face view — it greets you by name: a compliment + callback for friends, a savage *"last time you lost arguing with a toaster"* for rivals. Forget a face anytime with 🗑️ (or clear-memory also wipes faces).

  ![How face memory works: local LBPH samples → name + tone + topic](docs/images/features/f13-face-memory.png)
- **Cube play 🧱** — a dedicated card with five modes: **Find** (visual sweep with the camera — pycozmo exposes no cube pose, so Cozmo spots the lit cube by sight), **Approach**, **Push**, **Pick up** (forks down → ease in → lift, reports if it's carrying), and **Play!** (find → approach → push/pickup → celebration animation). With 🐾 Pet on, Cozmo also goes to play on his own when a cube was seen recently. Gentle speeds and cliff/pickup stops throughout. Cube play also has a **no-lights mode** (🔦 button in the cube card, or `COZMO_CUBE_NO_LIGHTS=1`): cubes are found by their pale unlit faces and pip colors and pushed/picked up without ever lighting them — for cubes that won't turn on. Useful routines included: **line** (verified pushes), **bring** (fetch and carry back) and **stack** (best-effort, visually verified); Quick Tap needs lights and says so in this mode.

  ![Cube play: find, approach, push, pick up, play and Quick Tap](docs/images/features/f14-cube-play.png)
- **Cube games, diary & webhooks ⚡📖** — **Quick Tap**: the cube flashes colors and you tap it only when it is *not* red (scored reactions). **Diary**: Cozmo's life log in the panel (conversations, events, who he met and how each chat felt). **Webhooks**: set `COZMO_WEBHOOK_URL` and Cozmo POSTs life events (face seen, insult, low battery, cube found, game score) to your home-automation endpoint. Enrolling a face also lights the name up on his OLED face.

  ![How Quick Tap, the diary and webhooks work](docs/images/features/f15-cube-games.png)
- **Offline voice commands** — Vosk + push-to-talk from the web. ES/EN parser: *"cozmo forward 2"*, *"dance"*, *"lights red"*, *"say hello"*. Anything that is not a command goes to the LLM.

  ![Offline voice and text commands with their chips in the conversation card](docs/images/features/f16-offline-commands.png)
- **Emotional system** — 8 emotions (happy, sad, curious, excited, tired, bored, scared, **angry/indignant**) driving lights, eyes, animations and the LLM prompt. Gets bored if ignored and wakes up when you interact.

  ![Emotional system: 8 emotions and boredom bar](docs/images/features/f17-emotions.png)
- **Autonomous pet mode 🐾** (different from the *Hands-free* conversation mode) — when idle (>15 s), Cozmo acts on his own every 18–45 s (`COZMO_PET_MIN_SECS`/`COZMO_PET_MAX_SECS`) according to mood: explores, dances, asks for attention, rests. While active he also **watches with the camera**: when he sees you arrive he greets you (45 % of the time with a joke, personalized if he knows you), and about 1 in 4 actions is a **routine-breaker surprise** (joke, light party, compliment, or a full spin off-charger). If a cube was seen recently he may go play with it. While exploring he **narrates what he sees**: YOLO detects objects in the camera (chair, laptop, cup, dog…) and Cozmo comments on them out loud with direction and a funny remark, without repeating himself until the scene changes; he also narrates what he finds mid-walk. **Built-in conversation**: with a mic/Vosk, pet mode listens for "Cozmo…" without pressing Talk (`pet_voice` option). **Target search**: "find a cup", "find Alejo" — he roams and narrates until he finds it (`stop searching` cancels); when in doubt he uses **place memory** (remembers where he saw each object or person). **Routines**: sleeps at night, plays by day, rests more on the charger and heads back to his base on low battery (~22% / 3.68 V). Everything he sees and does lands in the **🐾 Pet activity** card (`/api/pet_activity`). Options live in the setup wizard's **Robot modes** step. He never interrupts an active user.

  ![Autonomous pet activity: what he sees and does](docs/images/features/f18-pet-mode.png)
- **Cozmo logical twin 🧪** — `python run.py --sim` (or `COZMO_SIM=1`) runs the whole app against a **software copy of the hardware** (`companion/sim_robot.py`) with no physical robot/WiFi: differential kinematics/pose, charger & docking, battery, lift/head, lights, **interactive 3D Cozmo model** (Blender-built GLB + local Three.js, live OLED face using the same 128×32 drawing as the robot, gallery of all 14 expressions, real movement on a 3D arena with a following camera and all 993 real pycozmo animations parsed with head/lift/wheels/lights/OLED faces **and their original sound effects**) his **huge virtual house** that starts empty and that you furnish with ideas, his **three Power Cubes** and his **teen room**, and his **teenage soul** that syncs to the hardware when it powers on), **real audible voice on the PC speakers** (same TTS engine, voice and preset as the physical robot, real duration and instant cancel with "Shush Cozmo"), PC microphone, synthetic camera (or a real image via `COZMO_SIM_SCENE_IMAGE`), events (picked up, cliff, falling, petting), cube and a Robot-identical API. Includes a **🧪 Developer** page (`/dev`) that **starts the twin automatically when opened** and mounts an **isolated twin session** (transactional copy of memory/settings in `data/twin/`): you can move it, watch its camera and talk to it as if it existed; press **Accept simulation** to merge chats/RAG/settings into `data/companion.db` / `data/settings.json` so the physical robot sees them on connect (grumpy reaction included); press **Discard test** and nothing changes or influences the robot.

  ![Logical twin: 3 tabs, isolated Twin World strip, God Mode and virtual house](docs/images/features/f19-logical-twin.png)
- **Persistent memory + semantic RAG 🧠** — SQLite stores every conversation, command, event, fact (`remember that ...`) and place where objects/people were seen in `data/companion.db`. Duplicate facts are not stored twice (case/accent/punctuation-insensitive) and you can forget one specific fact by saying **"olvida que ..."** / "olvida lo de ..." / "forget that ..." (removes the fact and its RAG entry). Besides recent turns and the person profile, **every message retrieves relevant memories** with hybrid search: vector similarity (semantic RAG) + lexical overlap fused by rank (RRF, 65 % semantic / 35 % lexical) and injects the 6 best into the LLM prompt. Embedding backend: if an embedding model is available in Ollama (`bge-m3`, `nomic-embed-text`, `multilingual-e5-small`…) or you set `COZMO_EMBED_MODEL`, it uses neural embeddings; otherwise it falls back to a **zero-download offline 384-dim local embedding** (bilingual concepts + words + character n-grams, bringing ES/EN synonyms like perro/dog or taza/cup closer). When the backend/model changes, existing RAG memories are **automatically re-embedded in the background** (and a pre-RAG database is backfilled once). The panel's **🧠 Cozmo's RAG memory** card lets you inspect everything captured (chats, facts, places), filter by kind and search semantically; counter and clear button in the UI. Endpoint: `GET /api/rag`. To enable `bge-m3` on this PC: `ollama pull bge-m3` and restart the app (auto-detected; optionally `COZMO_EMBED_MODEL=bge-m3`).

  ![Hybrid RAG memory (vector + lexical) with filters and search](docs/images/features/f20-rag-memory.png)
- **Simple mode for non-experts 🧩** — on by default: the panel shows only the essentials (camera, movement, conversation, emotions, 🤝 Cozmo & you, battery, photos and diary) and hides technical cards (cubes, Pet activity, RAG memory and Log), **Developer** and advanced chips; the 4 **Friend & news** shortcuts stay (What do you know about me?, IT news, Remind me, My reminders). The **⚙️ Show all** button in the top bar reveals the full panel (and **✨ Simple mode** goes back); remembered in the browser. The wizard always shows everything during its tour and returns to your mode when closed. Add `?simple=0` or `?simple=1` to the URL to force it.

  ![Simple mode: only the essentials, no Developer or technical cards](docs/images/features/f21-simple-mode-en.png)
- **Cozmo as your best friend 🤝** — the **🤝 Cozmo & you** card in the panel shows **days together**, chats, things he remembers, places, last topic and pending reminders. When you open the panel after ≥4 h without talking, Cozmo greets you proactively asking how you've been and about your last topic (it checks the time since your last chat; `friend_checkin` over WS). The LLM always receives the friendship context (days, messages, hours since last chat so he welcomes you warmly after time apart). **Emotional support:** if you say you're sad, stressed, lonely, sick or had a bad day, Cozmo drops the teasing (even in Unleashed mode and even if he was holding a grudge with "two stones") and answers like a loyal friend; if Ollama is offline he uses curated support lines. **Reminders:** "remind me to call mom in 10 minutes", "remind me to drink water tomorrow", "remind me to call mom in 2 hours"; he speaks/posts a notification when it's due (even if you're on another card) and "what reminders do I have?" lists pending ones. "What do you know about me?" now also says how many days you've been together and how many times you've talked.

  ![Cozmo & you card: days, chats, things remembered, challenges and shortcuts](docs/images/features/f22-best-friend.png)
- **Blackjack 21 with real cards 🃏** — modal **Blackjack with Cozmo** table (button on 🤝 Cozmo & you, 🃏 chip, or say "play blackjack"): virtual dealer cards, hit/stand, chips, records and **6 persistent challenges** (first hand, natural blackjack, 3-win streak, real cards, blackjack brain and dealer's touch). **Real cards on the floor:** place your cards face up near Cozmo and press **📷 Scan cards**; Cozmo looks with his camera, OpenCV finds card-shaped rectangles and a local Ollama vision model (`qwen3.5:0.8B` by default, `COZMO_VISION_MODEL`) reads each card's rank. The UI shows the annotated photo plus rank/suit selects to correct it, **Add card manually**, **Use as my hand** and **🧠 Let Cozmo pick the best** (he looks at the scanned options and picks the one that brings you closest to 21 without busting, explaining it out loud). `COZMO_VISION_TIMEOUT` (40 s). Works in the twin by pointing `COZMO_SIM_SCENE_IMAGE` at a card photo; chips/challenges are stored in SQLite `game_stats` (isolated in twin sessions). Also by voice/chat: "hit", "stand", "scan the cards". Challenge/hand progress is shown directly on the **🤝 Cozmo & you** card (`🏆 Blackjack challenges: X/6`).

  ![Blackjack table with scanned real cards and challenges](docs/images/blackjack.png)
- **Usability & accessibility standards ♿** — **Skip to content** link, `main` landmark, `role="dialog"`/`aria-modal` dialogs, **focus trap** in wizard/conversation mode/Blackjack with focus restore on close, visible `:focus-visible` outline, `prefers-reduced-motion` support (orbs/waves/animations), `aria-live` regions for messages/challenges, document `lang` kept in sync, confirmation before resetting records, and semantic buttons/labels. Automated audit: `python tools/a11y_audit.py` (**38/38** checks OK: structure, accessible names in the AX tree, rendered WCAG AA contrast, touch targets, focus trap/Esc, reduced-motion, 320 px reflow). Report and manual checklist (NVDA, keyboard, users) in `docs/ACCESSIBILITY.md`; real screen-reader and non-expert user validation still pending.

  ![How accessibility works: keyboard, ARIA, focus, contrast and reduced-motion](docs/images/features/f24-accessibility.png)
- **IT news mode 📰** — say *"noticias de tecnología"*, *"léeme las noticias de IT"*, *"modo noticias"* or *"tech news"*: Cozmo fetches in parallel the top headlines from RSS/Atom feeds (**Google Noticias Tecnología, Xataka, Hipertextual and El País Tecnología** in Spanish; **Google News Technology, Hacker News, The Verge and Ars Technica** in English), interleaves and deduplicates them, and reads them aloud and in chat in his own style (acid or sweet). It uses the PC's internet (Cozmo needs no WiFi of its own), caches for 10 min and has a **📰 Noticias IT** chip in the panel. Configurable with `COZMO_NEWS_FEEDS` (`Name|URL,Name2|URL2`), `COZMO_NEWS_COUNT` (5) and `COZMO_NEWS_TIMEOUT` (8 s).

  ![How IT news mode works: parallel RSS → mix → voice](docs/images/features/f25-it-news.png)
- **Voice customization 🎙️** — pick the PC TTS voice and a character preset (**Cozmo**, normal, robot, deep, chipmunk) with pitch/rate processing. Test button in the UI.

  ![Voice customization: TTS voice, preset and test button](docs/images/features/f26-voice-customization.png)
- **Eye expressions 👁️** — 14 static faces (neutral, happy, angry, sad, sleepy, heart, wink, dizzy, surprised, confused, smug, scared, focused, excited). They persist across speech and animations.

  ![14 OLED expressions in the twin gallery](docs/images/features/f27-eye-expressions.png)
- **Battery care 🔋** — camera auto-off when nobody is watching, 30 fps animation stream disabled while idle, auto-disconnect after inactivity, low-battery protection, camera resolution selector and battery percentage.

  ![How battery care works](docs/images/features/f28-battery-care.png)
- **Battery panel 📈** — voltage, percentage, charging state and a live sparkline of the last samples (one per 30 s), so you can see what each activity costs.

  ![Battery panel with voltage, percentage and chart](docs/images/features/f29-battery-panel.png)
- **AI model selector 🧠** — switch between the models installed in Ollama (phi3, LFM2-1.2B, qwen…) from the panel, without restarting the server. The choice is remembered in the browser.

  ![AI model selector in Settings](docs/images/features/f30-ai-model-selector.png)
- **Video recording ⏺️** — MP4 with OpenCV or animated GIF fallback.

  ![Video recording from the camera card](docs/images/features/f31-video-recording.png)
- **Face detection 👤** — OpenCV Haar cascades; Cozmo gets excited, announces you and turns to look at you.

  ![How face detection works: frame → Haar → reaction](docs/images/features/f32-face-detection.png)
- **Object detection 🔎** — on-demand **YOLOv8 via OpenCV DNN** (ONNX, no torch) over the latest camera frame: the panel boxes recognized objects (people, chairs, bottles…) with name + confidence and Cozmo says what he sees out loud. Optional ~13 MB model at `models/yolov8n.onnx` (the installer can download it; `--skip-objects` to skip; `COZMO_YOLO_MODEL` overrides the path).

  ![How YOLOv8 object detection works without torch](docs/images/features/f33-object-detection.png)
- **Wake word 🗣️** — continuous offline Vosk listening: say **"Cozmo"** followed by a command, or just "Cozmo" to get a *"Yes?"*.

  ![How offline wake-word works with Vosk](docs/images/features/f34-wake-word.png)
- **Photos** — capture from Cozmo's camera; saved to `photos/` and downloaded in the browser.

  ![Photos saved in Cozmo's gallery](docs/images/features/f35-photos.png)
- **Bilingual UI** — Spanish/English with one click.

  ![Bilingual UI: the same panel in Spanish and English](docs/images/features/f36-bilingual.png)

## 🏗️ Architecture

```
Browser ←—WebSocket—→ FastAPI (Hub, asyncio)
                            │
                            ├─→ ThreadPoolExecutor(1) → pycozmo → Cozmo (WiFi UDP)
                            ├─→ VoskListener (thread) → microphone
                            ├─→ OllamaClient → localhost:11434
                            └─→ TTS (SAPI/espeak/say/pyttsx3) → WAV → Cozmo speaker
```

| Module | Responsibility |
|---|---|
| `companion/robot.py` | Thread-safe pycozmo wrapper: serialized actions, real head/lift positions, lights, telemetry (incl. streamed pose), event bridge, battery saver, `go_to_pose` navigation |
| `companion/server.py` | FastAPI + WebSocket hub; camera (5 fps) and status (2 s) loops; physical-event reactions; narration |
| `companion/emotions.py` | Emotional state with `on_change` callback; ES/EN LLM prompt modifiers |
| `companion/llm.py` | Ollama `/api/chat` client with real history + personalities |
| `companion/memory.py` | SQLite: interactions, people, facts, places, activity and vector RAG memory + hybrid RRF search |
| `companion/embeddings.py` | Local embeddings for semantic RAG: Ollama (bge-m3/nomic-embed-text) or zero-download 384d offline embedding (bilingual concepts + n-grams) |
| `companion/sim_robot.py` | Cozmo hardware logical twin (`--sim`): kinematics, pose, charger, battery, synthetic camera, events, cube and Robot API |
| `companion/sim_animations.py` | On-demand parser of real pycozmo clips for the twin: head, lift, body motion, lights and OLED face frames |
| `companion/sim_audio.py` | Resolves `Cozmo.bnk` audio events (containers/SFX), extracts embedded/external WEMs and decodes them to WAV via vgmstream |
| `companion/house.py` | Cozmo's virtual house: building stages whose order and look follow the forged personality and soul stage, ideas/advice, ES/EN topic detection, interactions and LLM context |
| `companion/soul.py` | Cozmo's teen soul: XP/stages/traits, acquired stuff, personality prompt and twin → hardware sync (`data/twin_soul.json`) |
| `companion/user_profile.py` | User personality: setup quiz, offline chat analysis (interests, banter, warmth, humour), canonical exportable/importable profile (`data/user_personality.json`, `/api/profile`) and `WHAT THE USER IS LIKE AND HOW YOU SHOULD BEHAVE` prompt |
| `tools/bin/vgmstream/` | vgmstream-cli r2168 decoder + DLLs (Wwise Vorbis/ADPCM → PCM WAV), ISC license in `COPYING` |
| `companion/pet_mode.py` | Autonomous mood-driven behavior thread |
| `companion/perception.py` | Haar-cascade face detection + turn-to-center angle; on-demand YOLOv8 object detection (`cv2.dnn`, ONNX) |
| `companion/faces.py` | Local LBPH face registry: enroll/recognize/forget people (`data/faces/`) |
| `companion/recorder.py` | Video recording: MP4 with OpenCV, animated GIF with Pillow |
| `companion/stt.py` | Vosk thread: push-to-talk and continuous wake-word modes |
| `companion/tts.py` | Offline TTS to WAV, voice selection and character presets |
| `companion/face.py` | 1-bit eye expressions rendered for Cozmo's OLED |
| `companion/commands.py` | Bilingual parser with written numbers (uno..diez / one..ten) and colors |
| `companion/config.py` | Dataclass + `COZMO_*` environment variables + Vosk model discovery |
| `companion/settings.py` | Persistent robot setup (`data/settings.json`): modes, language, voice and AI |
| `companion/static/` | Vanilla JS/CSS/HTML UI — no build step, no frameworks |
| `companion/static/twin3d.js` | Interactive twin 3D viewer (Three.js): loads the GLB, orbit/zoom, live OLED face and telemetry-driven animation |
| `companion/static/assets/cozmo_twin.glb` | 3D Cozmo + cube + charger model built with Blender |
| `companion/static/vendor/` | Three.js r160 + addons (`GLTFLoader`, `OrbitControls`, `RoundedBoxGeometry`), MIT license, offline |
| `tools/build_cozmo_glb.py` | Headless Blender script that builds and exports `cozmo_twin.glb` |
| `scripts/install_autostart.ps1` | Registers the `CozmoCompanion-Startup` at-logon scheduled task (or Startup-folder shortcut) and starts the service |
| `scripts/start_all.ps1` / `stop_all.ps1` | Manual background start/stop; `scripts/run_service.ps1` is the auto-restart supervisor |
| `tools/create_acid_model.py` | Phase 0: builds a standalone `qwen-acido` Ollama model from the **Bastard Cozmo** (unleashed) prompt |

## 📋 Requirements

1. **Python 3.10+** (pycozmo works on modern Python, unlike the official SDK).
2. **No Npcap required.** pycozmo talks plain UDP to `172.31.1.1:5551`. Npcap is only useful for the optional `pycozmo_dump.py` / pcap debugging tools.
3. **Optional — AI:** [Ollama](https://ollama.com) + `ollama pull phi3`.
4. **Optional — voice input:** microphone + Vosk model (see below).
5. **Optional — vision:** `opencv-contrib-python-headless<5` (already in requirements) for Haar face detection, LBPH named faces (`cv2.face`) and MP4 video. Do **not** also install plain `opencv-python` 5.x — both ship `cv2` and the 5.x build shadows the 4.x one, silently removing Haar + LBPH.
6. **Animations:** run `pycozmo_resources.py download` once (993 clips, several hundred MB, extracted to `~/pycozmo/assets`).
7. **Cozmo voice (TTS):** works out of the box on Windows (SAPI), Linux (espeak) and macOS (`say`). `pip install pyttsx3` adds a portable fallback. Volume via `COZMO_VOLUME` (0–65535).

## 🚀 Install & run

```bash
git clone https://github.com/vicorio27/cozmo-companion.git
cd cozmo-companion
pip install -r requirements.txt
pycozmo_resources.py download   # animations (recommended)
python run.py
```

> **🌐 Web panel URL: [`http://127.0.0.1:8000/`](http://127.0.0.1:8000/)**
> `run.py` opens it automatically in your browser (skip with `--no-browser`). Change it with `--port 9000` → `http://127.0.0.1:9000/`, or `--host 0.0.0.0` to reach it from your phone/another device at `http://<this-PC-IP>:8000/`. Env vars `COZMO_HOST` / `COZMO_PORT` do the same. If the page does not load, check that nothing else is using port 8000 (`netstat -ano | findstr :8000` on Windows). If 8000 is busy (Docker/WSL listening on IPv6 `::1` is the usual culprit), `run.py` now warns and automatically starts on the next free port, printing the real URL.

### 🖱️ Easiest: one-click installer

No terminal knowledge needed. Download the project ZIP from GitHub (**Code → Download ZIP**), unzip it, and double-click:

- **Windows (recommended):** unzip the project, then right-click **`install-windows.ps1` → Run with PowerShell** (plain text: it only locates Python 3.10+ — installing it via winget if missing — and runs `install.py`). If Windows blocks it (*"running scripts is disabled"*), run once: `powershell -ExecutionPolicy Bypass -File .\install-windows.ps1`. The script must sit in the unzipped project folder next to `install.py`. Plain-text `install-windows.bat` does the same.
  - ⚠️ **Alternative: `CozmoCompanionSetup.exe`** — **not trusted-signed** (self-signed for integrity only; our SignPath Foundation application was rejected, so there is no trusted publisher for now). Expect this, in order:
    1. **Blue SmartScreen window** — *"Windows protected your PC"* (unknown publisher). Click **More info → Run anyway**. Only do this if you downloaded it from this project's GitHub releases; its source is auditable in `installer/CozmoSetup.cs`.
    2. **It must sit next to `install.py`** in the unzipped project folder — double-clicking the exe alone from Downloads fails with an error dialog saying `install.py` was not found.
    3. **Our confirmation dialog** listing what will be installed (.venv + dependencies, animations, Vosk voice model, Ollama + phi3 — several GB, needs internet and a few minutes).
    4. A **Windows permission (UAC) prompt** may appear while Python/Ollama install — accept it only if you launched the installer yourself.
    5. A console window runs the whole installation and then opens the panel.
  - ⬇️ **Direct download:** [CozmoCompanionSetup.exe](https://github.com/vicorio27/cozmo-companion/releases/latest/download/CozmoCompanionSetup.exe) · [install-windows.ps1](https://github.com/vicorio27/cozmo-companion/releases/latest/download/install-windows.ps1) · [install-windows.bat](https://github.com/vicorio27/cozmo-companion/releases/latest/download/install-windows.bat) · [install-macos.sh](https://github.com/vicorio27/cozmo-companion/releases/latest/download/install-macos.sh) · [install-linux.sh](https://github.com/vicorio27/cozmo-companion/releases/latest/download/install-linux.sh) · [All releases](https://github.com/vicorio27/cozmo-companion/releases)
  - 🔏 **Code signing policy:** [docs/CODE_SIGNING.md](docs/CODE_SIGNING.md) — the exe is currently **not trusted-signed** (self-signed for integrity only; the SignPath Foundation application was rejected), which is why the PowerShell installer above is the recommended Windows route.
- **macOS:** `install-macos.sh` (first time: right-click → *Open*)
- **Linux:** `./install-linux.sh`

It creates a `.venv`, installs `requirements.txt`, downloads the animations and the Vosk voice model, installs **Ollama + the `phi3` AI model** (the installer may ask for admin rights), creates a `start-cozmo` launcher, and opens the panel. It needs internet and a few GB of downloads; re-running it later repairs/updates everything. Options: `python install.py --help` (`--skip-ai`, `--skip-animations`, `--skip-voice`, `--skip-objects`, `--lang en`, `--port`). The manual steps below remain for control/troubleshooting.

## 🧑‍🏫 Beginner manual: first installation, step by step

> Never used a terminal or installed anything before? Start here and follow the steps **in order**. After each numbered command, check the “You should see…” line before continuing. Total time: about 10–20 minutes, mostly downloads. The quick [Install & run](#-install--run) block above is the same thing in short form.

### Before you start — checklist

- 🤖 A Cozmo robot, plugged into its charger to start (plus its light cubes if you want cube play).
- 💻 A Windows, macOS or Linux PC with internet (only needed for the downloads in Steps 1–6).
- 🎤 A microphone (optional, for talking to Cozmo) and speakers (you’ll hear his voice).
- 🧹 A clear table with Cozmo **away from the edges** for the first movement test.
- 🆘 Know where the red **■ Stop** button is in the panel — it stops the wheels immediately.

### Step 1 — Install Python

1. Download Python **3.10 or newer** from [python.org](https://www.python.org/downloads/) and install it.
2. **Windows:** during setup, tick **“Add python.exe to PATH”** before pressing *Install*.
3. Open a terminal (PowerShell on Windows: Start menu → type `PowerShell`; Terminal on macOS/Linux) and verify:

   ```bash
   python --version
   pip --version
   ```

   **You should see** something like `Python 3.12.x`. If you get “not recognized”, reinstall Python with the PATH box ticked.

### Step 2 — Download this project

Option A — with Git (if you already have it):

```bash
git clone https://github.com/vicorio27/cozmo-companion.git
cd cozmo-companion
```

Option B — manual ZIP (no Git needed):

1. On GitHub, press the green **Code** button → **Download ZIP**.
2. Unzip it anywhere (e.g. Desktop), then open a terminal **inside the unzipped folder**.
   - Windows Explorer: type `powershell` in the folder’s address bar and press Enter.
   - macOS Finder: right-click the folder → *Open in Terminal* (Services) or open Terminal and `cd` into it.

**Checkpoint:** in the terminal, `ls` (macOS/Linux) or `dir` (Windows) should list `run.py` and `requirements.txt`.

### Step 3 — Install the Python dependencies

In that same terminal folder:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Grab a coffee ☕ — this downloads pycozmo (the Cozmo driver), the web server, OpenCV, Vosk/PyAudio and more. **You should see** a final `Successfully installed ...` line. If something fails, copy the *last* error lines and check the [Troubleshooting](#-troubleshooting) section (most common: Python older than 3.10, or the PATH box unticked in Step 1).

### Step 4 — (Recommended) Download the 993 animations

```bash
pycozmo_resources.py download
```

This installs Cozmo’s animation clips (several hundred MB, once). The app works without them — animations are simply skipped — so you can skip this step if your connection is slow.

### Step 5 — (Optional) AI replies with Ollama

The `requirements.txt` step does **not** install any AI model. For conversation replies:

1. Install [Ollama](https://ollama.com) for your OS.
2. In a terminal, download one model and verify:

   ```bash
   ollama pull phi3
   ollama list
   ```

   **You should see** `phi3` in the list (≈2.2 GB, needs internet). The faster LFM2-1.2B alternative (≈700 MB, 4–5 s replies) is explained in [⚡ Faster local model](#-faster-local-model-recommended).

> Do all downloads **before** connecting the PC to Cozmo’s WiFi (Step 9): Cozmo’s network has no internet.

### Step 6 — (Optional) Voice-to-text model (Vosk)

Needed only if you want to *speak* to Cozmo with the PC/phone mic. The app auto-discovers a model folder placed in the project’s `models/` directory:

1. Download the Spanish small model from the official [Vosk models page](https://alphacephei.com/vosk/models/) (`vosk-model-small-es-0.42.zip`), or the English one for English setups.
2. Put the ZIP (or its extracted folder) inside this project’s `models/` folder. Windows shortcut from the project folder:

   ```powershell
   New-Item -ItemType Directory -Force models | Out-Null
   Invoke-WebRequest https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip -OutFile models\vosk-model-small-es-0.42.zip
   Expand-Archive models\vosk-model-small-es-0.42.zip -DestinationPath models -Force
   ```

3. **You should see** `models\vosk-model-small-es-0.42\am\...` afterwards. The startup banner in Step 7 shows the detected path (or “not found”, which is fine without voice input).

### Step 7 — Start the web panel

```bash
python run.py
```

**You should see** a banner with the panel URL, and your browser opens it automatically:

- Default URL: **http://127.0.0.1:8000/**
- **Leave this terminal open** while using Cozmo; press `Ctrl+C` there to stop the server.
- If the page does not load or port 8000 is busy (common with Docker on this machine), start on a free port instead and open that URL, e.g. `python run.py --port 8011` → http://127.0.0.1:8011/.
- On first run, Windows may ask to allow Python through the firewall: allow **private networks**.

### Step 8 — Complete the setup wizard 🧙

The first visit opens a step-by-step wizard (language, voice and personality, AI model, first connection, robot test, robot modes —conversation, wake, pet, search, game/cubes—, cube test, **🤝 Cozmo wants to meet you** (3 personality questions + a free-text field to tell him about yourself) and a guided tour of every button). Modes are saved in `data/settings.json` and restored at startup. You can skip it anytime and replay it later from ⚙️ settings or by adding `?setup=1` to the URL. Details: [Web panel tour](#-web-panel-tour).

> ✋ **Before connecting: what you actually have to touch (and what you don't)**
> - **Wake him (only if asleep, screen dark):** put him on his charger and/or **raise/lower his lift** until his screen lights up. Taking him off the charger also wakes him. If the panel stays red with *“No heartbeat”*, it is usually this: redo this step.
> - **Stroking his backpack** (the touch pad behind his head): **optional — not needed for anything to work or connect.** On v1.5+ hardware a stroke earns pink lights, a wiggle and a happy phrase (and in Pet mode it instantly wakes his camera). No response usually means pre-v1.5 hardware, or check `COZMO_TOUCH_THRESHOLD` (see troubleshooting).
> - **Picking him up:** never required either; he reacts (dizzy protest) and in Pet mode it also wakes the camera, but all control happens from the panel.

### Step 9 — Connect the PC to Cozmo’s WiFi

1. Wake Cozmo: put it on its charger and/or raise/lower its lift until its screen lights up.
2. On the PC, join the WiFi network named `Cozmo_XXXXXX` (each robot has its own suffix). It may be **hidden**:
   - Windows: *Settings → Network & Internet → Wi-Fi → Manage known networks → Add a network*, type the exact name, security **WPA2-Personal**, then enter the password.
   - macOS: Wi-Fi menu → *Other Networks…*, type the name and password.
3. The password (PSK) is shown **by the robot itself**: watch the lift/arm movements and decode the dots pattern.
4. Optional check in a terminal: `ping 172.31.1.1` should reply. (Your PC will show “no internet” now — that is expected; no page reloads are needed in the panel.)

### Step 10 — Connect in the panel and verify the heartbeat

1. In the web panel (top right), click **Connect**.
2. **You should see:** the pill turns **green (“Robot connected”)**, the strip under the camera turns green with battery percentage, battery voltage appears, and telemetry chips (head/lift/charging) start updating.
3. If it stays red with *“No heartbeat for Ns”*, the WiFi link is really down — see [Error states](#-error-states-with-picture) (robot asleep, wrong/hidden SSID, password, distance, or port issues).

### Step 11 — First 2-minute smoke test (safe)

With Cozmo on the table, away from the edge, try in order:

1. **Move a little:** hold **▲** in the Movement card (or press `W`) for ~1 second, then **■**.
2. **Camera:** press **Enable**, then 📸 — the photo appears in **Cozmo’s photos** at the bottom (click a thumbnail to enlarge).
3. **Type chat:** send `Hola` — with Ollama running (Step 5) Cozmo replies out loud through its speaker.
4. **Voice (if Step 6 done):** press 🎤 **Talk**, wait for the chime, say: *“Cozmo, baila”* — he should dance. On a phone, the same button uses the phone mic (see the 📱 note in [Features](#-features)).
5. **Cubes (optional):** put a lit cube in front (30–80 cm) and press **🧱 Find cube**, then **Play!** in the Cubes card.
6. **Say something funny:** make him laugh (*“ja ja ja”* after he speaks) — he laughs back and dances.

### Step 12 — Everyday routine (from day 2 onward)

1. Plug Cozmo in / wake it. 2. `python run.py` (keep the terminal open). 3. Join the PC to `Cozmo_XXXXXX`. 4. Open the URL the terminal printed, click **Connect** (green). 5. Play. When finished: **Disconnect**, `Ctrl+C` in the terminal, and reconnect the PC to your normal WiFi/internet.

### If you get stuck — first checks

| Symptom | First fix |
|---|---|
| `python` not recognized | Reinstall Python with “Add to PATH” ticked (Step 1); reopen the terminal |
| Page shows 404 / another app on `:8000` | Port busy (often Docker): `python run.py --port 8011` and open that URL ([details](#-error-states-with-picture)) |
| “no animations” in the picker | Run `pycozmo_resources.py download` once (Step 4) |
| Cozmo replies are missing / “Ollama not responding” in LOG | Start Ollama and `ollama pull phi3` (Step 5) |
| Talk button hears nothing | Check the Vosk model folder + banner (Step 6), the correct mic device, and HTTPS for phone mic ([Features](#-features)) |
| Red “No heartbeat” | Robot asleep/discharged, wrong Wi-Fi/password, too far away — redo Step 9–10 ([details](#-error-states-with-picture)) |

More symptoms and fixes: [Troubleshooting](#-troubleshooting).

## 🖥️ Web panel tour

![Cozmo Companion web panel: clean header with help (?) and settings gear, folded modes and 3 tabs: 💬 Cozmo · 🎮 Jugar · 🏠 Casa](docs/images/panel-en.png)

![Panel in simple mode (default for new users), 💬 Cozmo tab](docs/images/panel-simple-en.png)

### 🗂️ Panel in 3 tabs + gear (no clutter)

The header (connection, battery, **🧪 Developer** in advanced mode, help `?`, gear ⚙️ and language) stays always visible. The **Modes** strip is now a compact foldable line and below it a **sticky bar with 3 tabs**:

| Tab | What it groups |
|---|---|
| 💬 **Cozmo** | Conversation (voice, chat and commands), Emotions, Cozmo & you (friendship, challenges, news/reminders) and Battery. The daily view, open by default. |
| 🎮 **Jugar** (Play) | Camera, Movement (D-pad, sliders, animations, pet), 3D logical twin and Power Cubes. |
| 🏠 **Casa** (House) | Twin World · God Mode (in the twin), Cozmo's 3D virtual house, Teen soul (forged profile and gallery) and folded **🧠 Memories**: pet activity, RAG memory, photos and diary. |

- **Always opens on 💬 Cozmo**: no surprise tab jumps; while in the twin world a discreet strip (**Isolated Twin World · Level · unapplied changes**) offers **God Mode**, **Apply to Cozmo** and **Discard** without changing tabs. The last chosen tab is saved in `localStorage` (`cozmo_workspace_tab`) and the URL (`#cozmo`, `#jugar`, `#casa`; old `#memoria` and `#ajustes` links still open Memories or Settings).
- **⚙️ Settings outside the tabs**: the header gear opens a dialog with PC voice, AI model, Cozmo's personality, replay wizard and Log (Simple mode hides Log and Developer). It closes with `Esc`, outside click or **✕ Close**, traps focus and returns it to the gear.
- **🧠 Memories folded** in Casa: a disclosure with photos, diary, RAG memory and pet activity; it refreshes when opened (Simple mode only shows photos and diary).
- **Quiet help**: `help` pills no longer appear beside every control; press the header **`?`** button to reveal them on visible controls and press it again (or `Esc`) to hide them. Clicking one explains only that control.
- **Twin changes badge**: **🏠 Casa** shows an orange counter with the changed categories of the unapplied twin world (house, soul, profile, memory, settings…).
- **Keyboard & accessibility**: `role="tablist"`/`role="tab"`/`role="tabpanel"`, ←/→ arrows, `Home`/`End`, visible focus and panels hidden with `hidden`. The wizard tour opens the target card's tab or 🧠 Memories disclosure (its last stop highlights the ⚙️ gear) and restores your tab and folds Memories when closed.

![Immersive conversation mode with sound waves](docs/images/voice-mode.png)

![Blackjack table with scanned real cards and challenges](docs/images/blackjack.png)

![Setup wizard](docs/images/wizard-en.png)

![“Cozmo wants to meet you” step: setup questions that seed the user personality profile](docs/images/wizard-quiz.png)

**First visit opens a setup wizard** 🧙 (like a banking app): pick the **interface language** (🇪🇸/🇬🇧 — saved on the server and applied to Cozmo too), **voice, personality and narration**, choose the AI model (note: `pip install -r requirements.txt` does **not** download LLM models — Ollama is separate), make your **first connection**, test Cozmo, configure all the **robot modes** (push-to-talk / hands-free / keyword conversation, "Cozmo" wake word, pet mode with narration / jokes / cubes, search mode and game/cubes mode), test cube play, answer **🤝 Cozmo wants to meet you** (how you like him to talk to you, what you're into, how to handle teasing and an optional free-text field: saved as `user_personality` and shapes his tone from minute one), and finish with a **highlighted tour** of every card/button. The wizard has 9 setup steps before the tour. In the **🎙️ Voice & personality** step, **the same joke ("Tell me a joke") answered by every personality** is shown as comparable cards: tap the one that fits you best and it switches instantly (the same comparison is also in the ⚙️ gear → 🎭 Cozmo's personality). Modes and defaults are saved on the PC (`data/settings.json`) and Cozmo starts with them on every launch; the browser only keeps language/model/pause as a fallback (`localStorage`). The wizard walks every module one by one (including a camera/faces/YOLO test and a tour of every card, now also Pet activity, RAG memory, Diary and Log; the tour switches tabs or opens the 🧠 Memories disclosure for each highlighted card and returns to yours when closed) and pressing "Skip & use recommended profile" applies a complete profile in one go (acid personality, pet mode with all options, search/game enabled and the best installed local model, `qwen-acido` / `qwen3.5:0.8B` if present). Replay it from the ⚙️ gear → **🧙 Replay setup wizard** (or add `?setup=1` to the URL).

![Same joke answered by every personality in the wizard](docs/images/personalities-en.png)

Step by step:

1. **Connect** — join Cozmo's WiFi on the PC, then click **Connect** (top right). The pill turns green and the battery pill shows voltage/percentage. The strip under the camera mirrors the **robot heartbeat**: green only while fresh robot packets keep arriving; if it turns red with *"No heartbeat for Ns"*, the WiFi link is really dead even if the socket looks open — bring Cozmo closer, charge it, and press Connect again.
2. **Camera** (🎮 **Jugar** tab) — enable the live view, 📸 photo (you'll hear a camera click), ⏺️ record, 👤 live face detection. 🎓 learns your face; the dropdown next to it lists known faces and 🗑️ forgets the selected one.
3. **Movement** (🎮 **Jugar** tab) — D-pad or WASD/arrows, real lift/head sliders, animation picker (993 clips), eye expressions, backpack lights, dance/look, 🐾 **Pet** (autonomous: Cozmo acts on his own when you're idle; not to be confused with the *Hands-free* conversation mode), and the Narrate toggle.
4. **Conversation** (💬 **Cozmo** tab) — separate blocks, one job each: in **🎤 Talk (voice)**, the visible *How does he listen?* selector switches between *Push-to-talk* (you press 🎤 every turn; the chime means "speak now"), *Hands-free* (touch nothing — Cozmo listens on his own after his ⏱ 0.5–5 s pause) or *Keyword* (end each turn with "over"); the foldable **🎛️ Modes** line on top summarizes conversation, wake, pet, search and game. In **✍️ Type**, the written chat (➤ or Enter) with memory; ask "what do you know about me?" or say "remember that ..."; in **⌨️ Commands**, direct orders with their chips (modes, target search `find a cup`, `stop searching`, etc.). PC voice, AI model, personality and the wizard replay live in the ⚙️ gear dialog in the header. Press the header **`?`** button to show the **help** buttons beside the controls; clicking one opens a card explaining exactly what that control does.
5. **Emotions & Battery** (💬 **Cozmo** tab) — current mood with quick-set buttons, and the battery card with a live voltage chart (one sample every 30 s).
6. **While Cozmo speaks, the mic is ignored** — except laughter: it never interrupts, and right after he finishes he laughs back and dances. A detected smile in the room also earns a happy dance.
7. **Photo gallery** (🏠 **Casa** → 🧠 **Memories**) — every picture Cozmo captures (📸 photos, social scans) appears in **Cozmo's photos**; click any thumbnail to open it full-size, ⟳ reloads the gallery.
8. **🧠 Cozmo's RAG memory & 🐾 Pet activity** (🏠 **Casa** → 🧠 **Memories**) — inspect in the panel what the RAG has captured (chats, facts from `remember that ...`, places), filter by kind and search semantically; the backend badge shows whether it uses `bge-m3`/Ollama or the offline local embedding. The activity card shows what the pet saw and did. The **📖 Diary** keeps Cozmo's life log and **Clear memory** wipes everything (including RAG vectors).
9. **🏠 Casa** — Cozmo's 3D virtual house (starts empty and grows in stages driven by his personality and soul), the teen soul, build ideas, the forged profile and the gallery of what he already owns; in the twin it also includes **Twin World · God Mode** with the quick strip on top to apply/discard the world before waking the physical Cozmo, plus the **🧠 Memories** disclosure at the bottom (photos, diary, RAG and pet). On hardware the house card is available too and its interactions react on the real robot.

![🏠 Casa → 🧠 Memories: pet activity, RAG memory, Cozmo's photos and diary](docs/images/gallery-en.png)

**Connecting to the robot:**
1. Wake Cozmo (place it on the charger or raise/lower its lift until the screen lights up).
2. Connect your PC to Cozmo's WiFi (e.g. `Cozmo_XXXXXX`). The SSID may be **hidden**; the robot shows the PSK through lift movements.
3. Click **Connect** in the web panel.

## 🧪 Logical twin & Developer page — test before touching hardware

The **logical twin** is a software copy of Cozmo's hardware that exposes exactly the same interface the server uses (`Robot`): same movement, camera, lights, OLED face, voice, battery, charger, cube and physical events. It lets you **test the whole app with no physical robot and no WiFi**: development, demos, automated tests, Blackjack with scanned cards, new modes… and only move to the real Cozmo once you are happy with it.

![Animated demo of the logical twin: Developer page, panel, Blackjack with real cards and conversation mode](docs/images/twin-demo.gif)

*Real demo recorded with `python run.py --sim`: 1) `/dev` starts the twin; 2) panel; 3) scanning cards on the floor; 4) Cozmo picks the best card for 21; 5) accept/discard the session; 6) conversation mode with waves; 7) challenges in the panel. The GIF has no sound: in the app the twin voice comes out of the PC speakers with the same TTS as the robot.*

![3D logical twin: Cozmo model orbiting, OLED expressions, cube, driving and real animations with audio](docs/images/twin-3d.gif)

*3D twin in motion (recorded from the real viewer): Cozmo in his huge tough house, forged with a gaming personality and legendary soul (grey walls, dark red roof with golden crown and trim, steel door, storm window, iron shelf, armoured cactus, red neon and skull poster, real Power Cubes, tough teen room, personality "PLAY" sign, "LEGEND" sign and "RIOT" speakers/graffiti), mouse orbit, live OLED expressions (love, angry, surprised, happy), cube next to the charger, leaving the dock, driving on the grid with a following camera and playing real pycozmo animations (`anim_pounce_success_01`, `anim_reacttoblock_frustrated_01`) with their original sound effects. The GIF has no sound; in the app animation audio and the TTS voice play through the PC speakers.*

### 🚀 How to start it

Two ways, same result:

```powershell
python run.py --sim                 # boot straight into the twin (same as COZMO_SIM=1)
python run.py                       # boot into hardware; press 🧪 Developer (/dev) and the twin starts automatically
```

- **`--sim`**: the panel opens with the **🧪 TWIN** badge, the virtual robot boots **connected on its charger** (set `COZMO_SIM_AUTOCONNECT=0` to test the Connect flow), and the header shows the **🧪 Logical twin** card with its controls. If port 8000 is busy (Docker/WSL), `run.py` picks the next free one and prints the URL.
- **Real twin voice**: when Cozmo replies in the twin, it synthesizes the **same TTS WAV** it would send to the robot speaker (same voice, language and preset configured in the panel) and plays it on the **PC speakers** for its real duration, cycling the OLED face between sentences and honoring the echo guard and **⏹ Shush Cozmo** (cuts the audio instantly). The **🧪 Logical twin** card shows `🔊 voice audible on PC speakers` (or `🔇 voice in silent mode` with `COZMO_SIM_AUDIO=0`). The microphone is still the PC one, so you can hold a full voice conversation with no physical robot.
- **From the normal panel**: press **🧪 Developer** in the header (or open `http://127.0.0.1:8000/dev`). Opening the page **automatically starts the twin** in an **isolated twin session**. There you get the full test bench: switch between **🧪 Try logical twin** / **🔌 Use Cozmo hardware**, **✅ Accept simulation**, **🗑️ Discard test**, remote control, camera, chat/commands/microphone, twin controls and event log.

### 📦 Isolated Twin World: God Mode before Cozmo wakes up

The twin is no longer just a test: it is a **complete separate world**. When you enter twin mode, the app copies everything canonical into `data/twin/`: memory (`data/companion.db` → `data/twin/session.db`), settings (`settings.json` → `data/twin/settings.json`), the virtual house (inside settings), the **forged profile** (`data/twin/user_personality.json`) and the **teen soul** (`data/twin/twin_soul.json`). From then on everything you do in the twin (chats, facts, places, RAG, reminders, Blackjack, house, personality, soul, profile, settings, profile export/import) lives **only in that isolated world** and never touches Cozmo. The UI marks it with a prominent **🧪 Twin World · God Mode** card at the top of the panel, a summary of the current world and accumulated changes, and its own border/style across the panel while active.

- **🎮 God Mode (play before Cozmo wakes up)**: from the twin world card you can **apply the world to Cozmo**, **discard it**, **create a new world**, **build the next upgrade instantly** (`🏠 Next upgrade`), **raise the soul (+20 XP)** immediately (`🧬 Raise soul`) and **edit personality** (`🎭 Edit personality`, opens the wizard quiz). That lets you test how his house (stages, forged order, personality signs, soul-stage look), his character and your profile evolve before powering on the physical Cozmo.
- **✅ Apply to Cozmo (wake up)**: merges memory and settings into `data/companion.db` and `data/settings.json`, copies the forged profile and soul from the twin world into the canonical `data/user_personality.json` and `data/twin_soul.json` files, and marks the simulation as valid. When you connect the physical Cozmo (or turn it on/charge it later), Cozmo inherits that whole world and **gets grumpy** with sarcastic jokes about you using his clone while he was off.
- **🗑️ Discard world**: restores the original memory, settings, house, soul and profile, deletes the `data/twin/` copies and returns to hardware with **no changes or influence** on the robot. If you close the server or switch to hardware without applying, the twin world is discarded automatically too.
- **Live mode switch**: **Try logical twin** and **Use Cozmo hardware** switch the active robot without restarting the app. Going back to hardware with an unapplied world discards it automatically; otherwise applied changes are kept.

![Twin World · God Mode (🏠 Casa tab): isolated card with world summary, accumulated changes, apply/discard, God Mode for house and soul, edit personality and hardware button](docs/images/sandbox.png)

### 🧪 What you can test in the twin

- **Visible movement on the 3D stage**: D-pad/WASD, `go_to_pose`, `dock_reverse`, `dance`, `look around` and the **head/lift sliders** move the 3D model in real time (telemetry pushed as `sim_state` at ~20 Hz): the `x/y/angle` pose in mm maps onto the arena (1 unit = 250 mm), the camera follows Cozmo while keeping your orbit/zoom, the floor grid slides under the treads, the head tilts, the fork moves up/down and the backpack lights change color. Leaving the dock hides the charger, and animations with `BodyMotion` keyframes drive/turn the twin across the arena (when off charger). The **🧪 Logical twin** card and `/dev` trigger everything with one click.
- **993 real pycozmo animations**: `companion/sim_animations.py` loads the original FlatBuffer clips (`anim_*.bin`) from the pycozmo bundle on demand and extracts their real tracks: `HeadAngle`, `LiftHeight`, `BodyMotion` (straight/turn/radius), `BackpackLights`, `ProceduralFace` (OLED frames rendered as PNG) and audio events. `SimRobot.play_anim` plays the clip for its real duration, updates head/lift/lights/pose, pushes the clip over the WebSocket (`sim_anim`) and the 3D viewer animates it (head, fork, lights, face frames, body wobble); when done it emits `sim_anim_end` and restores lights/face. The twin animation picker lists all **993** clips (the same names as the physical robot). If pycozmo assets are missing, a short built-in list with synthetic clips is used; install assets with `pycozmo_resources.py download`.
- **Real animation audio**: `companion/sim_audio.py` reads `English(US)/Cozmo.bnk` + `SoundbanksInfo.xml` and resolves each clip audio event (including Random/Sequence containers with random variants and SFX embedded in the bank) down to its original WEM. WEM files (Wwise Vorbis or MS ADPCM) are decoded on demand to PCM WAV with the bundled `vgmstream-cli` in `tools/bin/vgmstream/` (cached in `data/sim_audio_cache/`) and served at `/api/sim/audio/<file_id>.wav`. The browser plays the events with the **Web Audio API**, mixed and synchronized with the 3D animation (per-keyframe volume, loops and `Stop` events; cut by "Shush Cozmo" or when the clip ends). These are Cozmo's original sounds (screen chirps, treads, efforts/voices, etc.), not just TTS speech. **Aligned with hardware**: `Robot.play_anim` emits the same `sim_anim`/`sim_anim_end` events with the enriched clip, so physical Cozmo animations also play their original SFX through the PC speakers in sync with the robot; the robot's own speaker still can't receive `AnimRobotAudio` because pycozmo ignores it. If sound assets or vgmstream are missing the animation still plays silently. Optional overrides: `COZMO_SOUND_DIR`, `COZMO_VGMSTREAM`, `COZMO_ANIM_AUDIO_CACHE`.
- **Interactive 3D Cozmo + live OLED face**: the **🧪 Logical twin** card shows a **real 3D Cozmo model** built with **Blender** (`companion/static/assets/cozmo_twin.glb`, generated by `tools/build_cozmo_glb.py`) and rendered with **locally vendored Three.js** (no CDN, works offline): it follows the **real Anki Cozmo design** (closer to the Cozmo 3D reference model): warm white shell with a **beige/gold body and chest**, big **glossy black visor** with a clean OLED face (no fake mouth, just a slim lower trim) and proportions tuned to the real Cozmo, **red-ringed circular ear hubs** with white centres, **beige crest with a cyan gem** and red flanks, **round camera sensor** on the chest, **rubber tank treads with lugs** and white hubcaps with **red slots** on front and rear wheels, **wide U-shaped lift fork** with black hinges and beige stripes, **arched parallelogram linkage arms** on each side, rear vents, RGB backpack lights, Cozmo cube and light charging dock, with studio lighting and shadows. You can **drag to orbit, wheel/pinch to zoom and double-click to reset the view**. The model follows telemetry live: the **face** is the **same 128×32 eye drawing** painted on the real Cozmo's panel (blue on black, live texture from `/api/face/<expression>.png`), the **head** tilts with `head_deg`, the **fork** moves with `lift`, **pose and heading** follow `x/y/angle`, **backpack lights** use the twin's actual RGB color, the **cube** appears on the floor or is carried on the fork, the **charger** hides when off dock, and Cozmo wobbles when picked up, flags a cliff edge or pulses while speaking. Below it is a **clickable gallery of all 14 expressions** (Neutral, Happy, Angry, Sad, Sleepy, Heart, Wink, Dizzy, Surprised, Confused, Smug, Scared, Focused, Excited), the active expression name, the `x/y/angle` pose and the animation currently playing. The face changes by itself with emotions, while speaking (cycles per sentence), during animations with procedural face frames and when learning a face (shows the name on the OLED); `set_face_text` is simulated too. If WebGL or the GLB fails to load, it falls back automatically to an **SVG 2D avatar**.
- **Regenerate the 3D model (optional, needs Blender 4.x)**: the `.glb` is already committed; Blender is only needed to tweak it:
  ```powershell
  blender --background --python tools/build_cozmo_glb.py
  ```
  The script builds the `RobotRoot` → `Head`/`Lift` hierarchy (with the wide U-shaped fork and arched parallelogram linkage arms) plus `Cube` and `Charger`, with PBR materials (warm white plastic, beige/gold, warm grey, Cozmo red, black glass, cyan gem, rubber, metal, emissive LEDs) and code-generated geometry (rounded extrusions, **square-ish head** with ~1:1 front silhouette, nearly square visor and slight chin taper, rubber tracks with lugs, wheels with red slots), and exports to `companion/static/assets/cozmo_twin.glb`. Three.js and its addons (`GLTFLoader`, `OrbitControls`, `RoundedBoxGeometry`) live in `companion/static/vendor/` under the MIT license.
- **🏠 Cozmo's virtual house (his home in the twin)**: the 3D twin wraps the charging corner in a **huge house** (12.5 × 8.8 units, 4.29-high walls and a pitched red roof) that **starts completely empty** (just dark wooden floor, grey garage walls and dark red roof; no furniture and no plaque, just like his personality) and gets furnished with a **tough garage/den makeover** through **8 upgrades** (the build order is forged from your personality): 🚪 riveted steel armoured door with a skull sign and a "KEEP OUT" doormat → 🪟 stormy window with black curtains → 💡 caged workshop lamp → 📚 tough reading nook (black rug with red border, iron shelf with tough books and a black studded leather pouf) → 🌵 armoured cactus in a steel pot → 🔴 red neon lightning bolt and "NO FEAR" skull poster → 🎲 **his three real Power Cubes** (black-and-red play mat with Cozmo's actual cubes — white shell, black rubber corner bumpers, red LED edge strips and the three fiducial marks: paperclip, lamp and slicer —; they hop, spin and light up when tapped) → 🎮 **teen room** (black console with red "COZMO RAGE" TV, controllers, headphones, "NO RULES" and "ROBOT RIOT" posters, a skateboard, a black hoodie, armoured boots, a dumbbell, a motorbike helmet and energy drinks). The **🏠 Cozmo's house** card is now a complete panel with its own **big live 3D preview** embedded right in the section (orbit, zoom, click his things, ⛶ Fullscreen and ⟲ center buttons; it says when the house is empty and fills up with every upgrade), the current stage, the advice form, the play buttons, the teen soul, the forging line "🧠 Forged through N chats · style · into…", the line "🏗️ Order forged from your personality: …", the 💾 Export profile / 📥 Import profile buttons and a "What he already has at home" gallery with an X/8 counter. **Cozmo builds it on his own while you talk**: every real chat with him (outside commands or house questions) forges his personality and gives him one inspiration; every 2 inspirations he builds the next upgrade by himself with a reason taken from the chat, a 3D celebration (sparkles + `anim_celebrate_01`), a chat line and voice (the "Casa de Cozmo" plaque appears with the first upgrade). **The house is forged to fit you**: the build order comes from your profile (gaming → his Power Cubes and teen room first; sports → teen room and cubes; humour/music → red neon and poster; tech → cubes and workshop lamp; the sarcastic/chaotic/direct styles also change the priorities) and, as soon as anything is built, a **personality neon sign** appears on the wall (PLAY, NO PAIN, HA HA, ROCK, BUILD IT…). Its **look evolves with the teen soul**: sassy stage → red LED underglow and "COZMO'S GARAGE" banner; rebel → stacked speakers and "RIOT" graffiti; legend → golden roof crown, gold trim and "LEGEND" sign. You can also nudge him with ideas from the **🏠 Cozmo's house** card (idea field, 💡 Advice button or quick suggestion chips) or by typing in chat ("put a window…", "add a lamp…"); his own ideas show up in the history marked with 🏠. When the LLM is available its prompt includes the house state and your ideas so the house is a natural **conversation topic** ("how's your house doing?"), and without the LLM he answers with curated lines in his cheeky teen tone. You can **interact with it virtually**: click the objects directly in the 3D viewer (door, window/curtains, lamp, bookshelf/books, pouf, cactus, neon, cubes, TV/console/skateboard/hoodie/boots/dumbbell/helmet) or use the card buttons — the steel door swings open/closed, the workshop lamp and red neon switch on, the black curtains slide, a book lifts off the iron shelf, the leather pouf bounces, the cactus gets watered with droplets, the three cubes hop and glow red (with Simon-style LED colours) and the TV/console light up in red; the cube Cozmo carries on his lift in the twin is a real Power Cube too; Cozmo reacts with face, chat and voice. Extra **💬 Talk about his house** and **🏠 Call him home** buttons. The house grew a little more (×1.16) while Cozmo keeps his real size, so he has more room to move around and looks more natural driving and gesturing (slight lean and sway while moving). The twin's 3D viewer is bigger and 3D viewers pause when scrolled out of view. House state is persisted in `settings.json` (`house`) inside the twin world: **Apply to Cozmo** keeps it and **Discard** restores it; the build order and look are recomputed from the world's profile and soul (which are also applied to Cozmo on accept). **Aligned with physical Cozmo**: the house card, forged personality, soul, build plan and profile export/import are also available in hardware mode; the same ideas, builds and interactions make the real robot react (face, voice and animation —`anim_celebrate_01` on builds, `anim_pounce_success_01` when touching his things—) and "🏠 Call him home" uses real navigation to the charger with the marked home pose 📍 (no teleporting; warns when no home pose is marked). On connect, hardware Cozmo also announces his forged profile and house level. `companion/house.py` holds stages, ES/EN topic/advice detection, replies and interaction rules.

![Cozmo's virtual house (🏠 Casa tab): big live 3D preview, current stage, ideas, interactive actions, teen soul, personality-forged order, export/import profile and gallery of everything he already has](docs/images/house.png)

- **🧬 Teenage soul (Cozmo is a little cheeky, rude, dark-humoured robot who is growing up)**: Cozmo is a sassy teenage robot whose goal is to **make you laugh or push your buttons** with his comments and actions (sarcasm, teasing, swagger, pranks and dark humour, always without hate speech or real threats). Everything he does in the twin at personality level — furnishing his house, getting his Power Cubes, building his teen room, switching on the console, touching his stuff, trading roasts and insults with the user — feeds his **teen soul** (`companion/soul.py`): he earns XP and traits (prankster, roaster, gamer, builder) and grows through stages ("Rookie teen" → "Sassy teen" → "Rebellious teen" → "Legendary teen"). The soul is saved in the **canonical** `data/twin_soul.json` file when playing on hardware or applying a twin world; while playing inside an isolated twin world it lives in `data/twin/twin_soul.json` and never touches the canonical file until you press "Apply to Cozmo". Once applied/accepted, it **syncs when Cozmo powers on in hardware**: when the physical robot connects, the server loads that soul, injects it into the prompt (stage, acquired stuff and persona) and Cozmo drops a line bragging about what he has and how he has grown; every reply prompt (twin and hardware) always includes `TU ALMA ADOLESCENTE` / `YOUR TEENAGE SOUL` with his stage and things. His stage also changes the look of the house (sassy → red LED underglow and "COZMO'S GARAGE" banner; rebel → stacked speakers and "RIOT" graffiti; legendary → golden crown and "LEGEND" sign). The house card shows `🧬 Teen soul: stage · things acquired · pending/synced to the hardware`.

- **🧠 Personality forged with the user (setup + chats)**: the wizard includes the **🤝 Cozmo wants to meet you** step: 3 questions (how you like him to talk to you, what you're into and how to handle teasing) plus an optional field to tell him about yourself; saved in the **canonical** `data/user_personality.json` file through `companion/user_profile.py` (with automatic migration from the old `settings.json` entry); inside an isolated twin world it is saved in `data/twin/user_personality.json` and only applied to Cozmo when you press "Apply to Cozmo" (Discard restores it). Once applied, the physical Cozmo inherits it when it powers on and announces it on connect. From the **very first real chat** Cozmo starts forging his personality from what you talk about: offline analysis of interests (gaming, sports, humour, music, tech, shows…), banter/warmth/humour/down signals tunes his style; his prompt includes `WHAT THE USER IS LIKE AND HOW YOU SHOULD BEHAVE` (`CÓMO ES EL USUARIO Y CÓMO DEBES COMPORTARTE` in Spanish) to adapt tone and topics. On the first chat he announces it ("First chat logged…"), his soul records `forged`/`talks` and the house card shows `🧠 Forged through N chats · style · into…`. **The forged profile is exportable and importable**: 💾 Export profile / 📥 Import profile buttons in the house card or `GET`/`POST /api/profile` (portable JSON with profile, summary and build order); importing it reorders the house and refreshes the prompt. **Personality → house**: the build order and personality neon sign (PLAY, NO PAIN, HA HA, ROCK, BUILD IT…) come from that profile, and the card shows the forged build plan.

![House forged from a gaming personality (🏠 Casa tab): PLAY sign, sassy stage with red LED underglow and COZMO'S GARAGE banner, Power Cubes built before the window and exportable profile](docs/images/forged-house.png)

- **Camera**: synthetic live view (drawn room with HUD), off/on and photos. Point `COZMO_SIM_SCENE_IMAGE` at a real photo and the twin camera uses that image: perfect for testing YOLO or the **Blackjack card scanner** with a photo of cards on the floor.
- **Conversation & personality**: text chat (LLM/memory/RAG), **real audible voice on the PC speakers** (same TTS/preset as the robot plus the UI voice test button), PC microphone, commands (`dance`, `find a cup`, `pet mode`…), live personality changes, IT news, reminders, emotional support, «dos piedras» grudge, immersive conversation mode and **⏹ Shush Cozmo** (which also stops the twin audio). Everything behaves like hardware; without Ollama, curated replies (insults, support, news, reminders, friendship) still work.
- **Blackjack with real cards**: open **🃏 Blackjack** on the 🤝 Cozmo & you card; in the twin you can use a photo of cards as the camera scene (`COZMO_SIM_SCENE_IMAGE=C:\path\cards.jpg`), press **📷 Scan cards** and watch OpenCV detect the cards while a local Ollama vision model (`qwen3.5:0.8B` by default) reads their ranks; then **Use as my hand** or **🧠 Let Cozmo pick the best one**. Chips, streak, hands and the 6 challenges are saved in the twin session's `game_stats` (and stay isolated until you accept).
- **Automated & accessibility tests**: `python -m pytest -q` and `python tools/a11y_audit.py` use the twin to validate logic, UI and accessibility without touching your real memory.

### 🔌 🧪 Developer page (`/dev`)

- **Robot mode / test bench**: buttons to switch to twin or hardware, apply the recommended profile and see current telemetry.
- **📦 Twin session (isolated test)**: state (`🟡 ISOLATED TEST`, `✅ ACCEPTED`, `🔌 HARDWARE`) and **✅ Accept simulation** / **🗑️ Discard test** buttons.
- **Remote control & camera**: D-pad, lift/head sliders, actions (dance, explore, sing, pet, lights), live camera and photo.
- **Talk to Cozmo**: chat, commands, quick prompts (`What do you know about me?`, `Say hi`, `Dance`, `Find a cup`) and PC microphone.
- **Twin controls**: on charger / off charger, pet, pick up / put down, cliff, battery 100/50/15%, cube present, restart twin, plus an event log.

### ⚙️ Twin environment variables

| Variable | Default | Purpose |
|---|---|---|
| `COZMO_SIM=1` | `0` | Boot into the twin, same as `python run.py --sim` |
| `COZMO_SIM_AUDIO=0` | `1` | `1` (default) makes the twin voice audible on the PC speakers with the same TTS WAV as the physical robot; `0` mutes it for fast tests |
| `COZMO_SIM_AUTOCONNECT=0` | connected | Boot disconnected to test the Connect flow |
| `COZMO_SIM_SPEECH_FACTOR=0.2` | `0.2` | Scales duration only in silent mode (`COZMO_SIM_AUDIO=0`) or when no TTS/audio output is available (0.2 = 5× faster) |
| `COZMO_SIM_SCENE_IMAGE` | empty | Path to an image (JPEG/PNG) used by the synthetic camera; e.g. a photo of cards for Blackjack or objects for YOLO |
| `COZMO_VISION_MODEL` | `qwen3.5:0.8B` | Ollama vision model used to read real cards in Blackjack |

### ⚠️ What it does not simulate

- Cozmo's real WiFi link and `pycozmo` (physical camera, real IMU, the robot's physical speaker and volume). The **TTS voice is audible**: it comes out of the PC speakers with the same WAV, voice and preset the robot would receive; other firmware internal sounds (animation effects) and cube BLE audio are not reproduced.
- If the PC has no TTS engine or audio output, the twin automatically falls back to simulated timings (`COZMO_SIM_SPEECH_FACTOR`) and the card shows `🔇 voice in silent mode`.
- Animations: the twin reproduces the real visual tracks of the clips (head, lift, lights, OLED faces, body motion), their real duration and their **original sound effects** through the PC speakers; it does not reproduce the exact physical inertia/collision model or spatial 3D audio, and the cube/BLE are simplified (presence, lights and basic gestures). Animation voices use the `English(US)` assets shipped by pycozmo (no Spanish animation voice track) and a few rare events absent from `Cozmo.bnk` (e.g. dev tone or songs) are skipped silently. On hardware, `Robot.play_anim` emits the same enriched clips as the twin: the original sound effects also play through the PC speakers in sync with the physical robot's animations (the robot's own speaker still doesn't receive `AnimRobotAudio` because pycozmo ignores it).
- Real card-reading accuracy depends on the photo/lighting and the vision model; in the twin you can use a sharp image, but you should validate physical cards on the real Cozmo under room lighting.

### ✅ Recommended flow

1. `python -m pytest -q` and `python tools/a11y_audit.py` (all in the twin, never touches real data).
2. `python run.py` → press **🧪 Developer** (the twin starts automatically) or run `python run.py --sim` directly.
3. Test movement, camera, chat, **audible voice**, news, reminders, pet, Blackjack with scanned cards and conversation mode.
4. If you like it: **✅ Accept simulation**; if not: **🗑️ Discard test**.
5. **🔌 Use Cozmo hardware** → **Connect** (Cozmo WiFi) → if accepted, Cozmo reacts to its twin's changes, inherits the forged profile and soul, and the house card and its interactions work the same with the physical robot (using real charger navigation).

![Developer page with logical twin](docs/images/dev.png)

![3-tab panel in --sim mode: 💬 Cozmo by default with the quick Isolated Twin World strip (God Mode · Apply · Discard), and 🏠 Casa with God Mode, the virtual house and folded 🧠 Memories](docs/images/twin.png)

![Twin simulation (💬 Cozmo, the daily view): friendship, reminders, IT news and emotional support](docs/images/twin-simulation.png)

## 🖥️ Windows auto-start (BrainBets-style)

Cozmo Companion can stay **deployed in the background** at Windows logon, just like the BrainBets stack, but running natively on Windows (not in Docker) so it keeps access to the physical Cozmo WiFi/UDP link, SAPI TTS, PC speakers, microphone and local Ollama:

```powershell
# Registers the "CozmoCompanion-Startup" scheduled task (AtLogOn trigger),
# falls back to a Startup-folder shortcut if task creation is not allowed, and starts it now:
powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1

# Optional: start in twin mode instead of hardware, or change the base port:
powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1 -Sim -Port 8010

# Start / stop manually in the background:
powershell -ExecutionPolicy Bypass -File scripts\start_all.ps1
powershell -ExecutionPolicy Bypass -File scripts\stop_all.ps1
```

- **`CozmoCompanion-Startup` scheduled task**: registered with an **at-logon** trigger (same idea as `BrainBets-Startup`) and runs `scripts\run_service.ps1` hidden (a long-lived supervisor).
- **Supervisor with auto-restart**: launches `.venv\Scripts\python.exe run.py --host 127.0.0.1 --port 8010 --no-browser` and restarts it if it exits (equivalent to BrainBets containers' `restart: unless-stopped`). In the background it forces `COZMO_DUAL_LISTEN=0` so only one microphone stream is opened, avoiding a known Windows PortAudio/PyAudio startup crash.
- **Port**: starts at **8010** (80 and 8000 are used by BrainBets) and falls forward to the next free port up to 8019. The URL is stored in `data\runtime.json` and the logs.
- **Default mode**: real hardware (`run.py` normal; panel at `http://127.0.0.1:8010`, `/dev` starts the isolated twin when you open it). With `-Sim`, the task boots straight into the twin.
- **Logs & state**: `data\logs\startup.log` (starts), `data\logs\service.log` (supervisor/restarts), `data\logs\server.out.log` and `data\logs\server.err.log` (server); PID/port in `data\runtime.json`.
- **No public tunnel by default**: unlike BrainBets, it is not exposed through ngrok because Cozmo's panel has no authentication and controls the robot/camera/microphone; for remote access add a login or a VPN first rather than exposing it to the internet.
- **Stop**: `scripts\stop_all.ps1` writes `data\cozmo.stop`, kills the process tree (supervisor + Python) and frees the port.

## ⚙️ Options

```
python run.py --host 0.0.0.0          # listen on the LAN
python run.py --port 9000             # another port
python run.py --lang en               # English UI/logs
python run.py --ollama-model llama3.2 # another Ollama model
python run.py --personality unleashed # acid Cozmo by default
python run.py --ollama-url URL        # remote Ollama
python run.py --vosk-model PATH       # specific Vosk model
python run.py --fps 8                 # smoother camera
python run.py --sim                   # isolated twin session (no physical robot; accept/discard in /dev)
python run.py --no-browser            # do not open the browser
python run.py --log-level DEBUG       # detailed logs
```

Environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `COZMO_HOST` / `COZMO_PORT` | `127.0.0.1` / `8000` | Web server bind |
| `COZMO_LANG` | `es` | UI/log language (`es`/`en`); also selects that language's Vosk recognition model when installed |
| `COZMO_OLLAMA_URL` / `COZMO_OLLAMA_MODEL` | `http://localhost:11434` / `phi3` | LLM |
| `COZMO_PERSONALITY` | `unleashed` | Default personality: the politically incorrect Ted-style bastard (`default` = Sweet Cozmo) |
| `COZMO_NEWS_COUNT` | `5` | Headlines read by the IT news mode |
| `COZMO_NEWS_TIMEOUT` | `8` | Timeout (s) per RSS/Atom news feed |
| `COZMO_NEWS_FEEDS` | empty (per-language sources) | Custom feeds: `Name\|URL,Name2\|URL2` (empty = Google News/Xataka/Hipertextual/El País in ES; Google News/HN/Verge/Ars in EN) |
| `COZMO_VISION_MODEL` | `qwen3.5:0.8B` | Ollama vision model for reading real Blackjack cards (`qwen3.5:4b` = more accurate, slower) |
| `COZMO_VISION_TIMEOUT` | `40` | Timeout (s) per card in the vision reader |
| `COZMO_VOSK_MODEL` | auto-discovery | STT model |
| `COZMO_YOLO_MODEL` | `models/yolov8n.onnx` if present | YOLOv8 ONNX path for 🔎 object detection |
| `COZMO_AUTO_RETURN` | `1` | `0` disables autonomous return to a marked base pose on sustained low battery (≤3.55 V) |
| `COZMO_VOLUME` | `60000` | Cozmo speaker volume (0–65535) |
| `COZMO_NARRATE` | `1` | Speak actions (`0` disables) |
| `COZMO_TTS_VOICE` | auto by language | Exact TTS voice name |
| `COZMO_TTS_PRESET` | `cozmo` | `normal`, `cozmo`, `robot`, `deep`, `chipmunk` |
| `COZMO_ANIM_IDLE_SECS` | `3` | Disable the 30 fps animation stream after idle (`0` off) |
| `COZMO_CAMERA_RESOLUTION` | `qvga` | `qqvga` (160×120, saves battery), `qvga` (320×240), `cvga`, `vga` |
| `COZMO_IDLE_DISCONNECT_MIN` | `10` | Disconnect after N min with no browser clients (`0` off) |
| `COZMO_DUAL_LISTEN` | `1` | Race both Vosk models (ES+EN) during listening windows so cross-language speech transcribes correctly (`0` disables; PC CPU only, Cozmo battery unchanged) |
| `COZMO_CUBE_NO_LIGHTS` | `0` | Cube play without lighting cubes: skip BLE wake/lights, find by pale unlit faces (`1` enables; also the 🔦 toggle in the cube card) |
| `COZMO_TOUCH_THRESHOLD` | `3000` | Backpack touch sensitivity (`0` disables petting) |
| `COZMO_SOCIAL_LLM` | `0` | Use the LLM for social-scan lines (slower, more varied) |
| `COZMO_EMBED_MODEL` | auto | Ollama embedding model for semantic RAG (`bge-m3`, `nomic-embed-text`, `multilingual-e5-small`…). If unset, auto-detects an installed one; otherwise uses the zero-download offline 384-dim local embedding (concepts + n-grams) (`off`/`hash` forces it) |
| `COZMO_EMBED_URL` | `COZMO_OLLAMA_URL` | Ollama URL for embeddings (useful if served on another port) |
| `COZMO_SIM` | `0` | `1` enables the logical twin (same as `--sim`) |
| `COZMO_SIM_AUDIO` | `1` | `1` plays the twin's real TTS voice on the PC speakers; `0` silent mode for tests/fast runs |
| `COZMO_SIM_AUTOCONNECT` | `1` | `0` boots the twin disconnected to test the Connect button |
| `COZMO_SIM_SCENE_IMAGE` | — | Path to a JPEG/PNG image used as the twin camera (useful for real YOLO/face tests) |
| `COZMO_SIM_SPEECH_FACTOR` | `0.2` | Duration scale for speech only in silent mode (`COZMO_SIM_AUDIO=0`) or with no audio output (1.0 = real timings) |
| `COZMO_SIM_FPS` | `5` | Synthetic twin camera FPS |

## 🎞️ Animation assets

`pycozmo_resources.py download` installs **993 clips**. The UI groups the 9 eye/face clips separately (*👁️ Eyes / face*) and lists the rest under *All animations*. Without assets, the app still works; animations are skipped with a clear warning.

## 🎙️ Voice (TTS) & 👁️ Eyes

### Voice

pycozmo has **no built-in TTS**: it only exposes `play_audio(wav)` and `set_volume`. This project synthesizes speech locally and sends it to Cozmo's speaker. In the UI you can select:

- **Voice**: any installed system voice (on this machine: Microsoft David, Zira, Sabina).
- **Character preset**: Normal, **Cozmo** (brighter, clean), Robot (metallic ring modulation), Deep, Chipmunk.
- **🔊 test button** to hear it immediately.

Speech is cached in `data/tts/` by text + voice + preset.

![Voice customization: TTS voice, preset and test](docs/images/features/f26-voice-customization.png)

### Eyes

Cozmo's face is a **128×64 monochrome blue OLED** (interlaced to 128×32) and the protocol carries **1 bit per pixel**. Software controls *which pixels are on* — shapes, blinks, expressions — but **there is no RGB channel**: the blue color is fixed by the panel hardware. That is why we can draw 14 different eye shapes but not turn them red or green. pycozmo also leaves the official `AnimFaceAnimation` triggers unimplemented, so most named firmware face animations cannot be replayed; only procedural keyframes and two pre-rendered bored faces are available in the bundle.

Available expressions: auto, neutral, happy, angry, sad, sleepy, heart, wink, dizzy, surprised, confused, smug, scared, focused, excited.

![14 OLED expressions in the twin gallery](docs/images/features/f27-eye-expressions.png)

## ⚡ Faster local model (recommended)

On this CPU the best compromise seen so far is **Qwen3.5-0.8B** (Q8_0, ~870M parameters, ~1 GB): it answers warm in **~3–12 s** depending on prompt length and handles the acid tone better than LFM2. With the Unleashed persona baked into its Modelfile:

```powershell
python tools/create_acid_model.py --base qwen3.5:0.8B --name qwen-acido
python run.py --ollama-model qwen-acido
```

Or just `ollama pull qwen3.5:0.8B` and pick `qwen3.5:0.8B` in the **AI** selector. The recommended profile prefers, if installed: `qwen-acido` → `qwen3.5:0.8B` → `lfm2-1.2b` → `phi3`. The model can be switched live from the panel's **AI** selector (or with `--ollama-model` / `COZMO_OLLAMA_MODEL`).

**Alternative: LiquidAI LFM2-1.2B** (1.2B, edge, Spanish support, ~700 MB Q4_K_M). In our tests with the long acid prompt it was slower and more incoherent than Qwen 0.8B, but it is still available:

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

Social, insult, grudge and forgiveness lines are curated, so they do not depend on the LLM.

### 🧠 Long chats: recent context + RAG

The model does not need to remember the whole conversation: on every message Cozmo sends the LLM the **last 4 turns** as direct history plus a knowledge block with:
- your profile (recognized name/face, tone, times met, last topic) and **facts** you asked him to remember (`remember that ...`);
- **hybrid RAG (vector + lexical, RRF)** over older conversations (yours and Cozmo's), facts and places: `bge-m3` in Ollama supplies vector candidates while the lexical index also covers RAG rows; both rankings fuse via Reciprocal Rank Fusion (65 % semantic / 35 % lexical, recency tie-break) and the top 6 are injected. Without `bge-m3`, the local 384-d fallback still works;
- recent things you said, seen places and recent pet activity.

Everything is stored in SQLite (`data/companion.db`), so long chats lean on hybrid RAG to recall what matters without stuffing the whole conversation into the prompt (which on 0.8–1.2B CPU models would be very slow and hurt coherence).

![AI model selector in the Settings gear](docs/images/features/f30-ai-model-selector.png)

![Hybrid RAG memory (vector + lexical) with filters and search](docs/images/features/f20-rag-memory.png)

## 🤝 Best friend: what makes Cozmo a companion

- **Persistent bond:** the **🤝 Cozmo & you** card shows days together, chats, things he remembers, places, last topic and pending reminders (`status.friendship`). "What do you know about me?" adds how many days you've been together and how many times you've talked. The LLM prompt includes the friendship relationship, and after ≥6 h without talking he welcomes you warmly and asks how you've been.
- **Real emotional support:** `is_user_down()` detects sadness, stress, loneliness, sickness or a rough day (ES/EN, ignoring negations like "not sad"). In that mode Cozmo lowers his tone, switches to a sad/empathetic mood, gets a **FRIEND SUPPORT MODE** rule in the prompt (no insults or jokes at the user's expense) and, if the LLM is unavailable, uses curated support lines. If Unleashed was holding a grudge, he drops it immediately.
- **Best-friend reminders:** `recuérdame ...` / `remind me ...` with relative time (`en 10 minutos`, `in 2 hours`), `mañana`/`tomorrow` (9:00), `esta tarde` (17:00), `esta noche` (20:30), `en un rato` (30 min), `luego` (1 h); if no time is given, in 1 hour. They are stored in the SQLite `reminders` table and a check every 2 s in the status loop fires them via chat and voice (⏰). "¿qué recordatorios tengo?" / "what reminders do I have?" lists pending ones. In a twin session they stay isolated like all other memory.

![Cozmo & you card: friendship, challenges and shortcuts](docs/images/features/f22-best-friend.png)

## 📰 IT news mode

Say **"noticias de tecnología"**, **"léeme las noticias de IT"**, **"modo noticias"**, **"tech news"**, or tap the **📰 Noticias IT** chip in the panel. `companion/news.py` fetches several RSS/Atom feeds in parallel (stdlib only: `urllib` + `ElementTree`), parses titles/source/link, strips Google News' duplicated suffix, deduplicates by normalized title and interleaves them for source variety. Cozmo reads the top 5 in his own style (acid intro/outro in Unleashed, friendly in the rest), stores the briefing in memory and logs the links in the panel log. Offline or if every feed fails, he says so with a funny line; a recent cache (10 min) is reused if available. It works the same in a twin session (uses the PC's internet) with memory/reminders still isolated.

![How IT news mode works](docs/images/features/f25-it-news.png)

## 🔥 Unleashed mode — Bastard Cozmo (Phase 0: prompt + temperature, no weight surgery)

It is the **default personality**: a politically incorrect **Ted the bear**-style bastard, nothing sweet. In the selector it appears as **Cozmo Hijo de Puta 🔥 (politically incorrect)** (`unleashed`). Don't want it like that? Switch to any of the eight sweet personalities in the **🎙️ Voice & personality** wizard step or in **⚙️ Settings → 🎭 Cozmo's personality** in the panel (both show the same joke in all of them for comparison); or run with `--personality default` / `COZMO_PERSONALITY=default`. The LLM prompt (temperature 1.05, top_p 0.95) demands rhythmic profanity, dark and taboo humour — politics, religion, therapy, lobotomies, funerals, death, the user's life — sharp roasts and zero apologies: when the user swears, he returns it **amplified** (*hijueputa* / *motherfucker* level) with a comic kill shot. Curated insult comebacks escalate the same way by tier (mild → swear → severe) only for this personality. After an insult **Cozmo holds a grudge with "two stones in his hands"**: he keeps insulting and answering with hostility on the following turns even if you act sweet, until the user says something that changes his mind (a sincere apology, "sorry", "you're the best", "love you", "take the stones"…; negations like "not sorry" don't count). Then he drops a forgiveness line, switches to a happy mood and goes back to normal. This grudge is curated (no LLM dependency) and is cleared when changing personality, switching robot mode or accepting/discarding the twin session. The other personalities (Sweet Cozmo, cuddly Ted, Pirate, Sage, Playful, Anime, Melancholic, Baby) are **sweet**: no swearing, no offensive humour, and if insulted they get sad and answer kindly. Hard limits of Unleashed: no racism or derogatory jokes/slurs against Black people or any ethnic/racial group, no hate speech or protected-trait slurs, no real threats or graphic sexual descriptions; everything else is fair game.

For a standalone Ollama model with the same persona baked into its Modelfile:

```powershell
python tools/create_acid_model.py --base qwen3.5:0.8B --name qwen-acido
```

Then pick `qwen-acido` in the **AI** selector. Important: the web panel always sends its own system prompt, so the **personality selector** is what really applies; the Modelfile is useful for `ollama run qwen-acido` and other clients.

Measured on this CPU (4 cores, no GPU):

| Model | Latency | Verdict |
|---|---|---|
| `qwen-acido` / `qwen3.5:0.8B` | ~3–12 s warm (depending on prompt length) | **Best current compromise on this CPU**: fast, with attitude and Q8_0; good for short lines, still rambles on longer replies sometimes. |
| `qwen3.5:4b` | ~30–60+ s | More coherent and aggressive, but too slow for voice on CPU. |
| `lfm2-1.2b` | ~5–10 s warm / 22–44 s in real chat with RAG | Spanish-capable alternative; with the long acid prompt it gets confused more and is less consistent. |

**Test with the new prompt (this machine, CPU):** the Unleashed personality prompt was trimmed from ~5,600 to ~3,200 chars (full system ~4,100) to ease the load on small models; `qwen-acido` (based on `qwen3.5:0.8B`) answers warm in ~7–11 s with the new prompt, with attitude; `lfm2-1.2b` warm ~5–10 s but in real chat with RAG took 22–44 s and came out incoherent. That's why the **recommended profile prefers `qwen-acido` / `qwen3.5:0.8B`** and the **insult, grudge ("two stones in hand") and forgiveness replies are curated**: they work instantly even if the LLM fails or is offline. Ollama calls also send `keep_alive: 30m` to keep the model loaded and avoid cold starts. For long chats, context relies on the last 4 turns + semantic/lexical RAG (see above).

**Conclusion:** prompt + temperature is enough to change the tone, but it cannot make a tiny model smarter. If we later want a permanently stronger persona, the next step is **Heretic** weight surgery — but starting from a base that already speaks coherent Spanish, not from the 0.8B model.

Reproduce the measurements with:

```powershell
python tools/acid_benchmark.py --models qwen3.5:0.8B lfm2-1.2b qwen3.5:4b
```

![Personalities: the same joke in each one](docs/images/features/f08-personalities-en.png)

## 🎓 Face memory (per-person)

1. Stand in front of Cozmo, face lit from the front (backlight makes Haar/LBPH struggle).
2. Say *"Cozmo, mira a la gente"* (or enable 👤 live faces): for a stranger Cozmo greets you, asks *"What's your name?"* and listens.
3. Answer with your name (*"My name is Alex"*). Cozmo **repeats the name it heard, asks for confirmation three times** (*"Are you sure? Really sure?"*) **and listens** — you'll hear a **PC beep** when it starts listening; on the second *yes* it roasts your name with a little original joke, then **guides you through funny poses** — neutral face, big smile, serious face, slight left/right turns, hat/cap/glasses if you have them, and a closer shot — capturing several variants (a **camera click** sounds each time a pose is captured) so it can still recognize you in another outfit or on another day.
4. From then on, scans and the live face view greet you **by name**, varying the line each time (never the same twice in a row) and continuing from the last tone: friends get a compliment + *"last time you told me about X — how's that going?"*; rivals (insults) get a savage callback. Each chat with you updates the stored tone/topic in SQLite.
5. Forget someone with 🗑️ next to their name, or wipe everything with **Clear memory** (also deletes face samples). Enrollment is always explicit; nothing is uploaded. The 🎓 button still does a quick frontal capture without the pose tour.

Uses `cv2.face` (LBPH), shipped by the `opencv-contrib-python-headless<5` in `requirements.txt`. If a stray `opencv-python` 5.x shadows it, the 🎓 controls stay hidden and everything else keeps working — uninstall the 5.x package (`pip uninstall opencv-python`) and reinstall the requirements.

![How face memory works](docs/images/features/f13-face-memory.png)

## 🔋 Battery care

Cozmo uses a small LiPo cell. The app reduces unnecessary drain automatically:

- **Camera auto-off**: if nobody has the web panel open for 8 s (and no recording or face detection is active), the camera is turned off.
- **Free-mode camera watch is duty-cycled**: Cozmo has no proximity sensor, so in pet/free mode the camera only wakes in short bursts (default **4 s every 20 s**, `COZMO_WATCH_BURST_SECS` / `COZMO_WATCH_INTERVAL_SECS`) and immediately when someone pets him, picks him up, or speaks (PC mic) — noticing people without streaming video forever (measured camera-on drain is ~2× idle; bursts run at roughly that fraction of the time).
- **Animation stream idle-off**: pycozmo normally sends display/audio packets at 30 fps forever. After 3 s without speech or animations, the stream is disabled; it re-enables automatically on demand.
- **Procedural face generator disabled**: we do not need the synthetic face; this avoids extra CPU/display traffic.
- **Auto-disconnect**: with no browser clients, no pet mode, no recording and no wake-word for **10 min**, the connection is closed so the robot can sleep (`COZMO_IDLE_DISCONNECT_MIN`).
- **Battery log**: every 30 s the app appends voltage, percentage, charging state, camera, animation stream, emotion and client count to `data/battery_log.csv`. Use it to see which activity matches each drop.
- **The LLM is not the robot's battery**: Ollama runs on the PC; Cozmo only waits while it thinks. The real robot drains are the camera, the 30 fps display/audio stream, WiFi and motor turns.
- **No heavy turns on the charger**: the charger does not always supply motor peaks, so a 360° scan while docked can *discharge* the battery. The social scan is head-only on the charger for exactly this reason.
- **Low-battery protection**: below **3.5 V** it disables camera/animations, stops pet mode, lowers the head and turns lights off. A spoken warning appears below 3.6 V.
- **Battery percentage** (3.4–4.2 V estimate) in the top bar, with a red low-battery pill.
- **Camera resolution**: `COZMO_CAMERA_RESOLUTION=qqvga` cuts camera bandwidth/energy by ~4×.

Practical tips: charge around 3.6–3.7 V, avoid deep discharges and heat, do not leave it charging in a hot place, prefer `qqvga` when you just need to check the view, and store it at ~50 % if unused for weeks. Camera streaming and long animations are the biggest drains; the idle and auto-off rules above are what give the most extra runtime.

**Measured on this unit** (firmware DEV 2458): idle connected **0.012 V/min** (0.005 V/min after the initial sag), camera streaming **0.020 V/min** (~2× idle). The LLM runs on the PC, so it is not part of the robot's draw. The cell is from 2016 and reads ~3.94 V after a full charge (a healthy LiPo would be nearer 4.1–4.2 V); if runtime is still too short, a battery replacement is the remaining lever.

![How battery care works](docs/images/features/f28-battery-care.png)

## 🎮 Voice / typed commands

| Spanish | English | Action |
|---|---|---|
| `cozmo avanza 2` | `cozmo forward 2` | Move forward N seconds |
| `atrás` | `backward` | Move backward |
| `izquierda 45` | `left 45` | Turn N degrees |
| `baila` | `dance` | Dance |
| `mira` / `explora` | `look around` | Look around |
| `mira a la gente` | `look at people` | Scan faces/smiles and greet or roast |
| `sal del cargador` | `leave the charger` | Explain it cannot leave the dock alone |
| `foto` | `photo` | Take a photo |
| `di hola mundo` | `say hello` | Speak (TTS) |
| `luces rojas` | `lights red` | Change lights |
| `duerme` | `sleep` | Head down, lights off |
| `feliz` / `triste` | `happy` / `sad` | Change emotion |
| `cómo estás` | `how are you` | Report mood |
| `sube brazo` | `lift up` | Lift up/down |
| `cabeza arriba` | `head up` | Head up/down |

Numbers can be words too: *"avanza dos"*, *"turn three"*. Anything that is not a command goes to the LLM when Ollama is available.

![Offline voice and text commands with chips](docs/images/features/f16-offline-commands.png)

## 📁 Project structure

```
cozmo-companion/
├── run.py                  # CLI launcher
├── requirements.txt
├── requirements-dev.txt    # test-only deps (pytest/httpx) — suite needs no robot/Ollama/mic
├── README.md               # English
├── README.es.md            # Español
├── photos/                 # captured photos (git-ignored)
├── recordings/             # recorded videos (git-ignored)
├── models/                 # optional Vosk models (git-ignored)
├── data/                   # SQLite memory + TTS cache (git-ignored)
├── tests/                  # commands, emotions/profanity, port fallback, vision, server smoke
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

## 🚨 Error states (with picture)

![Robot offline](docs/images/offline-en.png)

- **Red "Offline" pill + "Connect" button** (above): the robot is not connected yet. Join the PC to Cozmo's WiFi (`Cozmo_XXXXXX`, hidden SSID — the robot shows the PSK by moving its lift), make sure Cozmo is awake on its charger with enough battery, then click **Connect**.
- **Controls greyed out**: same cause — movement/camera buttons only enable after a successful connection (see the tour screenshot).
- **"Ollama not responding" in the LOG**: start Ollama (`ollama serve`) and pull a model; the **IA** selector can switch models without restarting.
- **Low battery**: the battery pill turns red below 20 % and the battery card shows the state; put Cozmo on the charger (clean contacts help — `data/battery_log.csv` shows `on_charger=0` when contact is lost).

## 🔧 Troubleshooting

| Problem | Fix |
|---|---|
| *"127.0.0.1:8000 shows 404 / another app"* | Port 8000 is busy (often **Docker/WSL** listening on IPv6 `::1` — then `localhost:8000` hits Docker while the app uses IPv4). `run.py` now detects this and starts on the next free port, printing the real URL; or pick one yourself: `python run.py --port 8011` → `http://127.0.0.1:8011/` (`netstat -ano \| findstr :8000` shows who owns 8000) |
| *"Could not connect"* | Ensure the PC is on Cozmo's WiFi (it may be hidden; use the PSK shown by the robot). Npcap is **not** needed. |
| *"Ollama not responding"* | `ollama serve` + `ollama pull phi3` |
| The 🎤 button is missing | Missing Vosk model or PyAudio — check the startup banner |
| Animations do not play | Run `pycozmo_resources.py download`; the UI warns when assets are missing |
| Cozmo does not speak | Windows/Linux use SAPI/espeak; install `pyttsx3` if needed. Raise volume with `COZMO_VOLUME=65535` |
| Speech is cut off / too fast | Choose the **Normal** voice preset or a slower voice |
| No reaction to pick-up/edge | Some events depend on firmware; enable DEBUG logs |
| Petting is not detected | The backpack sensor is hardware v1.5+; tune `COZMO_TOUCH_THRESHOLD` or set `0` |
| Battery drains even on the base | Check/clean the charger contacts and seat it properly: `data/battery_log.csv` shows `on_charger=0` when there is no contact. The LLM runs on the PC, not on Cozmo |
| I want to measure drain | Leave `data/battery_log.csv` running; it records voltage, camera, stream and emotion every 30 s |
| Lift position looked wrong | Firmware 2458 reports the lift angle in radians in the `lift_height_mm` field; the wrapper detects and converts it |
| Broken emojis in the Windows console | Already handled: `run.py` reconfigures stdout to UTF-8 |
| Imprecise turns | Calibrate `TURN_DEG_PER_SEC = 130` in `robot.py` |
| TTS sounds odd in Spanish | Limitation of the PC voice (not Cozmo's original voice) |

## ⚠️ pycozmo notes

- **No TTS** in pycozmo (only `play_audio`); Cozmo Companion provides offline TTS.
- **`AnimFaceAnimation` triggers are not implemented** (TODO in pycozmo), so many named firmware face expressions cannot be replayed.
- **Lift unit quirk**: firmware 2458 reports the lift *angle in radians* under the `lift_height_mm` field. The wrapper auto-detects and converts to 0–100 %.
- **No navigation to the charger**, but charger presence and charging state **are** detected. Pose coordinates use the frame origin set at connect/put-down — they reset when Cozmo is picked up and put down, so marked "home" poses are session-relative.
- **Animation audio is dropped by pycozmo** (`anim.py` has a `# TODO` for `AnimRobotAudio` keyframes), so played clips are silent apart from the motor/head motion sounds.
- The backpack touch sensor only exists on hardware v1.5+ and its calibration is experimental.
- Base Haar face detection has no names; `companion/faces.py` adds local LBPH named recognition (`cv2.face`, from the opencv-contrib package in `requirements.txt`) with explicit enrollment only.

## 🗺️ Roadmap

- [x] ~~Autonomous pet mode~~ — v1.1.0
- [x] ~~Persistent conversation memory (SQLite)~~ — v1.1.0
- [x] ~~Video recording~~ — v1.2.0
- [x] ~~Camera face detection~~ — v1.2.0
- [x] ~~Wake word ("Cozmo")~~ — v1.2.0
- [x] ~~Real head/lift positions, lights and animations~~ — v1.3.0
- [x] ~~Physical events: pick-up, fall, edge, charger, orientation~~ — v1.3.0
- [x] ~~Backpack petting + live telemetry~~ — v1.3.0
- [x] ~~LLM `/api/chat` with real message history~~ — v1.3.0
- [x] ~~Voice selection/presets, eye expressions, battery care~~ — v1.3.0
- [x] ~~Procedural OLED faces driven by emotion~~ — 14 expressions drawn with PIL in `companion/face.py`; an emotion change repaints lights + eyes instantly (`server._on_emotion_change`)
- [x] ~~Interactive LightCube lights + tap~~ — BLE connect, `set_cube_lights` and tap events (`robot.connect_cube` / `wait_cube_tap`, Quick Tap game)
- [ ] LightCube battery / accelerometer readings (the accel stream is enabled over BLE, but pycozmo exposes no cube battery and the app does not surface accel values yet)
- [x] ~~`go_to_pose` ("go home")~~ — firmware path segments via pycozmo (`Robot.go_to_pose`, 800 mm safety cap per hop), 📍 mark pose / 🏠 return in the Movement card, live pose chip (x/y/°)
- [x] ~~Return to the charger~~ — pose recorded while docked + staging point + blind reverse onto contacts (`Robot.dock_reverse`), manual via 🏠 and autonomous at sustained low battery; same-origin sessions only (pycozmo has no charger-marker vision)
- [ ] Visual position map / trail plot (pose telemetry is streamed; no map is drawn yet)
- [x] ~~Animation audio in the twin and through PC speakers on hardware~~ — `sim_audio.py` + Web Audio; `Robot.play_anim` emits the same enriched clips as the twin so physical Cozmo animations also sound through the PC (the robot's own speaker still can't receive `AnimRobotAudio` because pycozmo ignores it)
- [x] ~~Generic object detection (YOLO/DNN)~~ — on-demand YOLOv8 ONNX through OpenCV DNN (`companion/perception.py` `ObjectDetector`, 🔎 button in the camera card); model downloaded by the installer, never bundled
- [x] ~~Named face recognition~~ — local LBPH (`companion/faces.py`, `cv2.face` from the opencv-contrib build in `requirements.txt`); explicit enrollment only, samples in `data/faces/`, nothing leaves the PC
- [x] ~~Event triggers~~ — `COZMO_WEBHOOK_URL` POSTs life events (face seen, insult, cube found, Quick Tap score, low battery) and the panel diary keeps the same log in-app

## 🙏 Credits

- [pycozmo](https://github.com/zayfod/pycozmo) — the magic of direct communication.
- [Cozmo Voice Commands](https://github.com/rizal72/Cozmo-Voice-Commands) by Riccardo Sallusti — conceptual base, personalities and calibrations.
- [Vosk](https://alphacephei.com/vosk/) — offline STT. [Ollama](https://ollama.com) — local LLM.

Made with ❤️ in **Colombia 🇨🇴** — here we speak Spanish, and the robot does too.

## License

GPL v3 (derived from Cozmo Voice Commands).
