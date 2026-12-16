/* Cozmo Companion — Developer / logical twin bench page */
"use strict";

const $ = (id) => document.getElementById(id);

const L = {
  es: {
    back_panel: "Panel", dev_title: "Desarrollo · Gemelo lógico",
    mode_title: "Modo de robot / banco de pruebas",
    mode_hint: "Prueba primero en el gemelo lógico: mueve, mira la cámara, habla con Cozmo y dispara eventos. Cuando estés de acuerdo, cambia a Cozmo hardware y conecta el robot físico. Los cambios de modos/ajustes son los mismos en ambos.",
    use_twin: "Probar en gemelo lógico", use_hardware: "Usar Cozmo hardware", apply_profile: "Aplicar perfil recomendado",
    remote_title: "🕹️ Control remoto", remote_hint: "Mantén pulsado o usa WASD / flechas. Suelta para parar.",
    lift: "Brazo", head: "Cabeza", action_dance: "Bailar", action_look: "Explorar", action_sing: "Cantar",
    action_pet: "Mascota on/off", action_lights: "Luces",
    camera_title: "📷 Cámara", cam_on: "Activar cámara", cam_off: "Apagar cámara", cam_off_hint: "Cámara apagada",
    talk_title: "💬 Hablarle a Cozmo", chat_ph2: "Dile algo a Cozmo…", cmd_ph2: "Orden: «baila», «busca una taza»…",
    quick_know: "¿Qué sabes de mí?", quick_hi: "Saluda", quick_dance: "Baila", quick_search: "Busca una taza",
    mic_toggle: "Micrófono del PC",
    twin_controls_title: "🧪 Controles del gemelo lógico",
    sim_on_charger: "En cargador", sim_off_charger: "Fuera del cargador", sim_pet: "Acariciar",
    sim_pickup: "Levantar", sim_putdown: "Apoyar", sim_cliff_on: "Borde", sim_cliff_off: "Quitar borde",
    sim_cube: "Cubo presente", sim_reset: "Reiniciar twin",
    log_title: "📜 Log de eventos",
    conn_connected: "Robot conectado", conn_offline: "Sin robot", conn_sim: "Gemelo conectado",
    mode_sim: "🧪 GEMELO LÓGICO", mode_hw: "🔌 HARDWARE", connect: "Conectar", disconnect: "Desconectar",
    telemetry: (p) => p,
    thinking: "🤔 Pensando…",
    status_twin: "estado twin",
  },
  en: {
    back_panel: "Panel", dev_title: "Developer · Logical twin",
    mode_title: "Robot mode / test bench",
    mode_hint: "Test in the logical twin first: move, watch the camera, talk to Cozmo and trigger events. When you agree, switch to Cozmo hardware and connect the physical robot. Modes/settings are shared by both.",
    use_twin: "Try logical twin", use_hardware: "Use Cozmo hardware", apply_profile: "Apply recommended profile",
    remote_title: "🕹️ Remote control", remote_hint: "Hold or use WASD / arrows. Release to stop.",
    lift: "Lift", head: "Head", action_dance: "Dance", action_look: "Explore", action_sing: "Sing",
    action_pet: "Pet on/off", action_lights: "Lights",
    camera_title: "📷 Camera", cam_on: "Turn camera on", cam_off: "Turn camera off", cam_off_hint: "Camera is off",
    talk_title: "💬 Talk to Cozmo", chat_ph2: "Say something to Cozmo…", cmd_ph2: "Command: \"dance\", \"find a cup\"…",
    quick_know: "What do you know about me?", quick_hi: "Say hi", quick_dance: "Dance", quick_search: "Find a cup",
    mic_toggle: "PC microphone",
    twin_controls_title: "🧪 Logical twin controls",
    sim_on_charger: "On charger", sim_off_charger: "Off charger", sim_pet: "Pet",
    sim_pickup: "Pick up", sim_putdown: "Put down", sim_cliff_on: "Cliff", sim_cliff_off: "Clear cliff",
    sim_cube: "Cube present", sim_reset: "Reset twin",
    log_title: "📜 Event log",
    conn_connected: "Robot connected", conn_offline: "No robot", conn_sim: "Twin connected",
    mode_sim: "🧪 LOGICAL TWIN", mode_hw: "🔌 HARDWARE", connect: "Connect", disconnect: "Disconnect",
    telemetry: (p) => p,
    thinking: "🤔 Thinking…",
    status_twin: "twin status",
  },
};

let lang = localStorage.getItem("cozmo_lang") || "es";
let state = {};
let ws = null;
let driveInterval = null;
let sliderDrag = { lift: false, head: false };

function t(key) {
  return (L[lang] && L[lang][key]) || L.en[key] || key;
}

function applyI18n() {
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
  $("dev-lang").textContent = lang === "es" ? "EN" : "ES";
  document.documentElement.lang = lang;
}

function logLine(text, cls) {
  const box = $("dev-log");
  const div = document.createElement("div");
  div.textContent = `${new Date().toLocaleTimeString()} · ${text}`;
  if (cls === "warn") div.style.color = "var(--warn)";
  else if (cls === "error") div.style.color = "var(--err)";
  else if (cls === "ok") div.style.color = "var(--ok)";
  box.appendChild(div);
  while (box.children.length > 150) box.removeChild(box.firstChild);
  box.scrollTop = box.scrollHeight;
}

function addChat(role, text) {
  const box = $("dev-chatlog");
  const div = document.createElement("div");
  div.className = role === "user" ? "me" : "cozmo";
  div.textContent = (role === "user" ? "🧑 " : "🤖 ") + text;
  box.appendChild(div);
  while (box.children.length > 80) box.removeChild(box.firstChild);
  box.scrollTop = box.scrollHeight;
}

function send(obj) {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(obj));
}

function connectWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.onopen = () => {
    logLine("WebSocket connected", "ok");
    send({ action: "get_status" });
  };
  ws.onclose = () => {
    logLine("WebSocket closed, reconnecting…", "warn");
    setTimeout(connectWS, 2000);
  };
  ws.onmessage = (ev) => {
    let msg;
    try { msg = JSON.parse(ev.data); } catch { return; }
    handleMessage(msg);
  };
}

function handleMessage(msg) {
  switch (msg.type) {
    case "status": onStatus(msg); break;
    case "camera": onCamera(msg); break;
    case "photo": onCamera({ image: msg.image }); break;
    case "chat": addChat(msg.role, msg.text); break;
    case "log": logLine(msg.message, msg.level); break;
    case "error": logLine(msg.message, "error"); break;
    case "stt":
      if (msg.text !== undefined) $("dev-stt-line").textContent = "🎤 " + msg.text;
      break;
  }
}

function onCamera(msg) {
  if (!msg.image) return;
  const img = $("dev-cam");
  img.src = "data:image/jpeg;base64," + msg.image;
  img.style.display = "";
  $("dev-cam-placeholder").style.display = "none";
}

function onStatus(s) {
  state = { ...state, ...s };
  if (s.lang && s.lang !== lang) {
    lang = s.lang;
    localStorage.setItem("cozmo_lang", lang);
    applyI18n();
  }
  const sim = !!s.sim_mode;
  const robotOn = s.robot_link_ok !== undefined ? !!s.robot_link_ok : !!s.connected;
  $("dev-mode-badge").textContent = sim ? t("mode_sim") : t("mode_hw");
  $("dev-mode-badge").style.display = "";
  $("dev-mode-name").textContent = sim ? t("mode_sim") : t("mode_hw");
  $("dev-use-sim").classList.toggle("dev-mode-active", sim);
  $("dev-use-hw").classList.toggle("dev-mode-active", !sim);

  $("dev-conn-dot").className = "dot" + (robotOn ? " on" : "");
  $("dev-conn-pill").classList.toggle("on", robotOn);
  $("dev-conn-text").textContent = robotOn
    ? (sim ? t("conn_sim") : t("conn_connected")) : t("conn_offline");
  $("dev-connect").textContent = s.connected ? t("disconnect") : t("connect");
  $("dev-connect").style.display = sim ? "none" : "";
  $("dev-battery").textContent = s.battery
    ? `${Number(s.battery).toFixed(2)}V${s.battery_pct != null ? " · " + s.battery_pct + "%" : ""}`
    : "—";

  // Controls enabled only when link is alive.
  document.querySelectorAll(".dpad-btn").forEach((b) => { b.disabled = !robotOn; });
  ["dev-lift", "dev-head", "dev-dance", "dev-look", "dev-sing", "dev-pet-toggle",
   "dev-lights", "dev-cam-toggle", "dev-photo", "dev-mic", "dev-chat-send",
   "dev-cmd-send"].forEach((id) => { if ($(id)) $(id).disabled = !robotOn; });

  const tel = s.telemetry || {};
  if (!sliderDrag.lift && tel.lift !== undefined) $("dev-lift").value = Math.round(tel.lift * 100);
  if (!sliderDrag.head && tel.head_deg !== undefined) {
    const pct = ((tel.head_deg + 25) / 69.5) * 100;
    $("dev-head").value = Math.max(0, Math.min(100, Math.round(pct)));
  }
  const bits = [];
  if (sim) bits.push(t("mode_sim"));
  else bits.push(t("mode_hw"));
  if (tel.pose && tel.pose.x !== undefined) {
    bits.push(`📍 ${Math.round(tel.pose.x)}, ${Math.round(tel.pose.y)} · ${Math.round(tel.pose.angle_deg)}°`);
  }
  bits.push(tel.on_charger ? "🔌 " + (lang === "es" ? "cargador" : "charger") : "🧲 " + (lang === "es" ? "suelo" : "floor"));
  if (tel.head_deg !== undefined) bits.push(`🗿 ${Math.round(tel.head_deg)}°`);
  if (tel.lift !== undefined) bits.push(`💪 ${Math.round(tel.lift * 100)}%`);
  if (tel.picked_up) bits.push("⬆️");
  if (tel.cliff) bits.push("⚠️");
  $("dev-telemetry").textContent = bits.join(" · ");

  $("dev-pet-toggle").classList.toggle("active", !!s.pet_mode);
  $("dev-mic").classList.toggle("active", !!s.stt_listening);
  $("dev-cam-toggle").textContent = s.camera ? t("cam_off") : t("cam_on");
  if (!s.camera) {
    const img = $("dev-cam");
    if (img) { img.style.display = "none"; img.removeAttribute("src"); }
    $("dev-cam-placeholder").style.display = "";
  }

  // Twin-only controls card.
  $("dev-twin-card").style.display = sim ? "" : "none";
  if (sim) {
    $("dev-twin-state").textContent = "SIM";
    const parts = [];
    if (tel.pose && tel.pose.x !== undefined) {
      parts.push(`📍 ${Math.round(tel.pose.x)}, ${Math.round(tel.pose.y)} · ${Math.round(tel.pose.angle_deg)}°`);
    }
    parts.push(tel.on_charger ? "🔌" : "🧲");
    parts.push(s.cube && s.cube.seen ? "🧱" : "🚫");
    if (s.battery_pct != null) parts.push(`🔋 ${s.battery_pct}%`);
    if (tel.picked_up) parts.push("⬆️");
    if (tel.cliff) parts.push("⚠️");
    $("dev-sim-status").textContent = parts.join(" · ");
    const cubeBox = $("sim-cube-on");
    if (cubeBox && !cubeBox.matches(":active")) cubeBox.checked = !!(s.cube && s.cube.seen);
  }
}

/* ---------------- Drive (hold-to-move) ---------------- */
const DRIVE_KEYS = {
  ArrowUp: [100, 100], w: [100, 100], W: [100, 100],
  ArrowDown: [-100, -100], s: [-100, -100], S: [-100, -100],
  ArrowLeft: [-100, 100], a: [-100, 100], A: [-100, 100],
  ArrowRight: [100, -100], d: [100, -100], D: [100, -100],
};
function startDrive(left, right, el) {
  stopDrive();
  if (el) el.classList.add("active");
  const pulse = () => send({ action: "drive", left, right, duration: 0.35 });
  pulse();
  driveInterval = setInterval(pulse, 300);
}
function stopDrive() {
  if (driveInterval) {
    clearInterval(driveInterval);
    driveInterval = null;
    send({ action: "stop" });
  }
  document.querySelectorAll(".dpad-btn.active").forEach((b) => b.classList.remove("active"));
}
document.querySelectorAll(".dpad-btn[data-drive]").forEach((btn) => {
  const parts = btn.dataset.drive.split(",").map(Number);
  const left = parts[1], right = parts[2];
  btn.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    try { btn.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
    startDrive(left, right, btn);
  });
  btn.addEventListener("pointerup", () => { stopDrive(); btn.blur(); });
  btn.addEventListener("pointercancel", () => { stopDrive(); btn.blur(); });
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
    send({ action: "stop" });
  }
});
document.addEventListener("keyup", (e) => {
  if (DRIVE_KEYS[e.key]) stopDrive();
});

/* ---------------- Controls ---------------- */
function throttle(fn, ms) {
  let last = 0;
  return (...args) => {
    const now = Date.now();
    if (now - last >= ms) { last = now; fn(...args); }
  };
}
["lift", "head"].forEach((key) => {
  const el = $(key === "lift" ? "dev-lift" : "dev-head");
  el.addEventListener("pointerdown", () => { sliderDrag[key] = true; });
  window.addEventListener("pointerup", () => { sliderDrag[key] = false; });
});
$("dev-lift").addEventListener("input", throttle((e) =>
  send({ action: "lift", value: e.target.value / 100 }), 100));
$("dev-head").addEventListener("input", throttle((e) =>
  send({ action: "head", value: e.target.value / 100 }), 100));
$("dev-stop").addEventListener("click", () => { stopDrive(); send({ action: "stop" }); });
$("dev-dance").addEventListener("click", () => send({ action: "dance" }));
$("dev-look").addEventListener("click", () => send({ action: "look" }));
$("dev-sing").addEventListener("click", () => send({ action: "sing" }));
$("dev-pet-toggle").addEventListener("click", () => send({ action: "pet", enabled: !state.pet_mode }));
const LIGHTS = ["green", "red", "blue", "yellow", "purple", "white", "off"];
let lightIdx = 0;
$("dev-lights").addEventListener("click", () => {
  send({ action: "lights", color: LIGHTS[lightIdx % LIGHTS.length] });
  lightIdx += 1;
});
$("dev-cam-toggle").addEventListener("click", () => send({ action: "camera", enabled: !state.camera }));
$("dev-photo").addEventListener("click", () => send({ action: "photo" }));
$("dev-mic").addEventListener("click", () => send({ action: "stt", enabled: !state.stt_listening }));

$("dev-use-sim").addEventListener("click", () => {
  send({ action: "dev_mode", mode: "sim" });
  logLine("→ logical twin", "ok");
});
$("dev-use-hw").addEventListener("click", () => {
  send({ action: "dev_mode", mode: "hardware" });
  logLine("→ Cozmo hardware", "ok");
});
$("dev-apply-profile").addEventListener("click", () => {
  send({ action: "apply_profile", name: "default" });
  logLine("→ recommended profile", "ok");
});
$("dev-connect").addEventListener("click", () => {
  send({ action: state.connected ? "disconnect" : "connect" });
});

/* ---------------- Chat / commands ---------------- */
function sendChat() {
  const input = $("dev-chat-input");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  addChat("user", text);
  send({ action: "chat", text });
}
function sendCmd() {
  const input = $("dev-cmd-input");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  logLine("⌨️ " + text);
  send({ action: "command", text });
}
$("dev-chat-send").addEventListener("click", sendChat);
$("dev-chat-input").addEventListener("keydown", (e) => { if (e.key === "Enter") sendChat(); });
$("dev-cmd-send").addEventListener("click", sendCmd);
$("dev-cmd-input").addEventListener("keydown", (e) => { if (e.key === "Enter") sendCmd(); });
document.querySelectorAll("[data-dev-chat]").forEach((btn) => {
  btn.addEventListener("click", () => {
    $("dev-chat-input").value = btn.dataset.devChat;
    sendChat();
  });
});
document.querySelectorAll("[data-dev-cmd]").forEach((btn) => {
  btn.addEventListener("click", () => {
    $("dev-cmd-input").value = btn.dataset.devCmd;
    sendCmd();
  });
});

/* ---------------- Twin commands ---------------- */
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
$("dev-log-clear").addEventListener("click", () => { $("dev-log").innerHTML = ""; });
$("dev-lang").addEventListener("click", () => {
  lang = lang === "es" ? "en" : "es";
  localStorage.setItem("cozmo_lang", lang);
  applyI18n();
  send({ action: "lang", lang });
});

applyI18n();
connectWS();
setInterval(() => send({ action: "ping" }), 25000);
