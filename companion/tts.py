"""Offline text-to-speech for Cozmo's speaker.

pycozmo does not include a TTS engine: it only exposes ``play_audio(wav)``
(22 kHz or 48 kHz, 16-bit) plus ``set_volume``. This module synthesizes text
with the best engine available locally and caches the resulting WAV files:

- Windows: System.Speech (SAPI) through PowerShell.
- Linux: espeak / espeak-ng.
- macOS: ``say`` + ``afconvert``.
- Any platform: pyttsx3, if installed.

It also supports voice selection and character presets ("Cozmo", robot,
deep, chipmunk) implemented with pitch shifting and a light ring-modulation
effect. Everything stays offline; no cloud APIs.
"""
from __future__ import annotations

import base64
import hashlib
import logging
import math
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import wave
from array import array
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from .config import PROJECT_ROOT

log = logging.getLogger("companion.tts")

CACHE_DIR = PROJECT_ROOT / "data" / "tts"
SAMPLE_RATE = 22050
# Bump when the audio processing changes so stale cached WAVs are regenerated.
CACHE_VERSION = 5
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_TTS_WARNED = False

# Voice character presets. ``rate`` is SAPI's -10..10, ``pitch`` is a percent
# applied by resampling, and ``effect`` is a light robot processing.
PRESETS: Dict[str, dict] = {
    "normal": {
        "es": "Normal",
        "en": "Normal",
        "rate": 0,
        "pitch": 0,
        "effect": "",
    },
    "cozmo": {
        "es": "Cozmo (agudo y limpio)",
        "en": "Cozmo (bright and clean)",
        "rate": 0,
        "pitch": 12,
        "effect": "",
    },
    "robot": {
        "es": "Robot metálico",
        "en": "Metallic robot",
        "rate": 0,
        "pitch": 8,
        "effect": "robot",
    },
    "deep": {
        "es": "Grave y lento",
        "en": "Deep and slow",
        "rate": -1,
        "pitch": -22,
        "effect": "",
    },
    "chipmunk": {
        "es": "Ardilla",
        "en": "Chipmunk",
        "rate": 1,
        "pitch": 45,
        "effect": "",
    },
}
DEFAULT_PRESET = "cozmo"


def preset_list(lang: str = "es") -> Dict[str, str]:
    """Preset id -> localized label, for the UI."""
    return {key: item.get(lang, item["en"]) for key, item in PRESETS.items()}


def _which(*names: str) -> Optional[str]:
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    return None


@lru_cache(maxsize=1)
def tts_available() -> bool:
    """True if an offline speech engine looks available."""
    if _which("powershell", "pwsh") or _which("espeak-ng", "espeak"):
        return True
    if sys.platform == "darwin" and _which("say", "afconvert"):
        return True
    try:
        import pyttsx3  # noqa: F401

        return True
    except ImportError:
        return False


@lru_cache(maxsize=1)
def list_voices() -> List[dict]:
    """Installed voices as [{"name": ..., "culture": ...}]."""
    voices: List[dict] = []
    if platform.system() == "Windows":
        powershell = _which("powershell", "pwsh")
        if powershell:
            script = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$s.GetInstalledVoices() | Where-Object { $_.Enabled } | "
                "ForEach-Object { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture.Name }; "
                "$s.Dispose()"
            )
            try:
                res = subprocess.run(
                    [powershell, "-NoProfile", "-NonInteractive", "-Command", script],
                    capture_output=True,
                    text=True,
                    timeout=15,
                    creationflags=CREATE_NO_WINDOW,
                )
                for line in res.stdout.splitlines():
                    line = line.strip().lstrip("\ufeff")
                    if "|" in line:
                        name, culture = line.split("|", 1)
                        voices.append({"name": name.strip(), "culture": culture.strip()})
            except Exception as e:  # noqa: BLE001
                log.debug("Could not list SAPI voices: %s", e)
    if not voices:
        try:
            import pyttsx3

            engine = pyttsx3.init()
            for voice in engine.getProperty("voices") or []:
                cultures = ",".join(
                    (x.decode(errors="replace") if isinstance(x, bytes) else str(x))
                    for x in (getattr(voice, "languages", None) or [])
                )
                voices.append({"name": voice.name, "culture": cultures})
            engine.stop()
        except Exception as e:  # noqa: BLE001
            log.debug("Could not list pyttsx3 voices: %s", e)
    return voices


def _cache_path(text: str, lang: str, voice: Optional[str], preset: str) -> Path:
    settings = PRESETS.get(preset, PRESETS[DEFAULT_PRESET])
    # Include the preset parameters so changing pitch/rate/effect does not
    # reuse stale cached audio generated with the previous settings.
    key = (
        f"v{CACHE_VERSION}|{lang}|{voice or ''}|{preset}|{settings['rate']}|"
        f"{settings['pitch']}|{settings['effect']}|{text}"
    )
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
    return CACHE_DIR / f"{digest}.wav"


def _run(cmd: list, **kwargs) -> bool:
    try:
        subprocess.run(
            cmd,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            **kwargs,
        )
        return True
    except Exception as e:  # noqa: BLE001
        log.debug("TTS command failed (%s): %s", cmd[0], e)
        return False


def _windows_sapi(
    text: str, lang: str, out: Path, voice: Optional[str], rate: int
) -> bool:
    powershell = _which("powershell", "pwsh")
    if not powershell:
        return False
    b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
    path = str(out).replace("'", "''")
    culture = "es*" if lang.startswith("es") else "en*"
    if voice:
        safe_voice = voice.replace("'", "''")
        select = (
            "$match = $synth.GetInstalledVoices() | Where-Object { "
            f"$_.Enabled -and $_.VoiceInfo.Name -eq '{safe_voice}' }} | Select-Object -First 1\n"
            "if ($match) { $synth.SelectVoice($match.VoiceInfo.Name) }"
        )
    else:
        select = (
            "$match = $synth.GetInstalledVoices() | Where-Object { "
            f"$_.Enabled -and $_.VoiceInfo.Culture.Name -like '{culture}' }} | Select-Object -First 1\n"
            "if ($match) { $synth.SelectVoice($match.VoiceInfo.Name) }"
        )
    script = f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$text = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64}'))
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
{select}
$synth.Rate = {max(-10, min(10, int(rate)))}
$synth.SetOutputToWaveFile('{path}', $fmt)
$synth.Speak($text)
$synth.Dispose()
"""
    return _run([powershell, "-NoProfile", "-NonInteractive", "-Command", script], timeout=30)


def _linux_espeak(
    text: str, lang: str, out: Path, voice: Optional[str], rate: int
) -> bool:
    exe = _which("espeak-ng", "espeak")
    if not exe:
        return False
    selected = voice or ("es" if lang.startswith("es") else "en")
    speed = max(80, min(300, int(175 + rate * 15)))
    return _run([exe, "-v", selected, "-s", str(speed), "-w", str(out), text], timeout=30)


def _macos_say(
    text: str, lang: str, out: Path, voice: Optional[str], rate: int
) -> bool:
    say = _which("say")
    afconvert = _which("afconvert")
    if not say or not afconvert:
        return False
    aiff = out.with_suffix(".aiff")
    cmd = [say]
    if voice:
        cmd += ["-v", voice]
    cmd += ["-r", str(max(90, min(350, int(175 + rate * 15)))), "-o", str(aiff), text]
    if not _run(cmd, timeout=30):
        return False
    ok = _run(
        [afconvert, "-f", "WAVE", "-d", "LEI16@22050", "-c", "1", str(aiff), str(out)],
        timeout=30,
    )
    aiff.unlink(missing_ok=True)
    return ok


def _pyttsx3(
    text: str, lang: str, out: Path, voice: Optional[str], rate: int
) -> bool:
    try:
        import pyttsx3
    except ImportError:
        return False
    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", max(80, min(300, int(150 + rate * 15))))
        selected = None
        for item in engine.getProperty("voices") or []:
            name = getattr(item, "name", "") or ""
            if voice and voice.lower() in name.lower():
                selected = item.id
                break
            if not voice and getattr(item, "languages", None) and lang in str(item.languages).lower():
                selected = item.id
                break
        if selected:
            engine.setProperty("voice", selected)
        engine.save_to_file(text, str(out))
        engine.runAndWait()
        return out.exists() and out.stat().st_size > 0
    except Exception as e:  # noqa: BLE001
        log.debug("pyttsx3 failed: %s", e)
        return False


def _is_playable(path: Path) -> bool:
    """pycozmo only accepts 16-bit WAV at 22050 or 48000 Hz."""
    try:
        with wave.open(str(path)) as w:
            return w.getsampwidth() == 2 and w.getframerate() in (22050, 48000) and w.getnframes() > 0
    except Exception:  # noqa: BLE001
        return False


def _read_mono(src: Path):
    """Read a WAV and return (samples, rate) as mono 16-bit."""
    try:
        with wave.open(str(src)) as w:
            params = w.getparams()
            frames = w.readframes(w.getnframes())
    except Exception:  # noqa: BLE001
        return None, 0

    width, channels, rate = params.sampwidth, params.nchannels, params.framerate
    if width == 1:  # unsigned 8-bit -> signed 16-bit
        samples = array("h", ((b - 128) << 8 for b in frames))
    elif width == 2:
        samples = array("h")
        samples.frombytes(frames)
    elif width == 3:  # 24-bit PCM -> 16-bit
        samples = array("h", (
            int.from_bytes(frames[i:i + 3], "little", signed=True) >> 8
            for i in range(0, len(frames) - 2, 3)
        ))
    elif width == 4:  # 32-bit PCM -> 16-bit
        raw = array("i")
        raw.frombytes(frames)
        samples = array("h", (max(-32768, min(32767, s >> 16)) for s in raw))
    else:
        return None, 0

    if channels > 1:
        samples = array("h", (samples[i] for i in range(0, len(samples), channels)))
    return samples, rate


def _resample(samples: array, ratio: float) -> array:
    if len(samples) < 2 or ratio <= 0:
        return samples
    last = len(samples) - 1
    count = max(1, int(len(samples) * ratio))
    return array("h", (samples[min(last, int(i / ratio))] for i in range(count)))


def _write_wav(dst: Path, samples: array) -> bool:
    try:
        with wave.open(str(dst), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SAMPLE_RATE)
            w.writeframes(samples.tobytes())
        return True
    except Exception:  # noqa: BLE001
        return False


def _normalize(src: Path, dst: Path) -> bool:
    """Convert a mono/stereo PCM WAV to 22050 Hz, 16-bit, mono."""
    samples, rate = _read_mono(src)
    if samples is None:
        return False
    if rate != SAMPLE_RATE and rate > 0:
        samples = _resample(samples, SAMPLE_RATE / float(rate))
    return _write_wav(dst, samples)


def _clean_audio(samples: array) -> array:
    """Remove DC, trim leading/trailing silence and add short fades."""
    if len(samples) < 10:
        return samples
    mean = sum(samples) / len(samples)
    if abs(mean) > 1:
        samples = array(
            "h", (max(-32768, min(32767, int(x - mean))) for x in samples)
        )
    threshold = 60
    first = 0
    while first < len(samples) and abs(samples[first]) <= threshold:
        first += 1
    last = len(samples) - 1
    while last > first and abs(samples[last]) <= threshold:
        last -= 1
    if first < last:
        # Keep a generous margin: quiet onsets ("¡Uf,", "¡Eh,") sit well
        # below the old 300 threshold and were getting trimmed away.
        margin = int(0.15 * SAMPLE_RATE)
        samples = samples[max(0, first - margin): min(len(samples), last + margin)]
    # Pad with silence: enabling the audio stream eats the first frames on
    # the firmware side, so the padding takes the hit instead of phonemes.
    pad_start = int(0.7 * SAMPLE_RATE)
    pad_end = int(0.15 * SAMPLE_RATE)
    samples = array("h", bytes(2 * pad_start)) + samples + array("h", bytes(2 * pad_end))
    fade = min(int(0.005 * SAMPLE_RATE), len(samples) // 2)
    for i in range(fade):
        samples[i] = int(samples[i] * i / fade)
        samples[-1 - i] = int(samples[-1 - i] * i / fade)
    return samples


def _apply_effect(src: Path, dst: Path, pitch: int = 0, effect: str = "") -> bool:
    """Apply pitch shift and/or robot coloring, writing a playable WAV."""
    samples, rate = _read_mono(src)
    if samples is None:
        return False
    if rate != SAMPLE_RATE and rate > 0:
        samples = _resample(samples, SAMPLE_RATE / float(rate))
    if pitch:
        # Simple resampling pitch shift (slightly changes duration).
        samples = _resample(samples, 1.0 / (1.0 + pitch / 100.0))
        # Tame resampling aliasing with a light 3-tap filter.
        if len(samples) > 3:
            smoothed = array("h", [samples[0]])
            for i in range(1, len(samples) - 1):
                smoothed.append((samples[i - 1] + 2 * samples[i] + samples[i + 1]) // 4)
            smoothed.append(samples[-1])
            samples = smoothed
    if effect in ("robot", "robot_light"):
        depth = 0.35 if effect == "robot" else 0.15
        freq = 45.0 if effect == "robot" else 35.0
        bits = 8 if effect == "robot" else 10
        quantum = max(1, 1 << (16 - bits))
        two_pi_f = 2.0 * math.pi * freq / SAMPLE_RATE
        for i in range(len(samples)):
            modulated = samples[i] * ((1.0 - depth) + depth * math.sin(two_pi_f * i))
            quantized = int(modulated / quantum) * quantum
            samples[i] = max(-32768, min(32767, quantized))
    return _write_wav(dst, _clean_audio(samples))


def synthesize(
    text: str,
    lang: str = "es",
    voice: Optional[str] = None,
    preset: Optional[str] = None,
) -> Optional[Path]:
    """Return a playable WAV path with the spoken text, or None."""
    global _TTS_WARNED
    text = (text or "").strip()
    # Emojis are fine in the chat log but TTS engines may read their names or
    # choke on them. Remove them before synthesis.
    text = re.sub(
        r"[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U00002190-\U000021FF"
        r"\U0000FE00-\U0000FE0F\U0001F1E6-\U0001F1FF]+",
        "",
        text,
    ).strip()
    if not text:
        return None
    preset = preset if preset in PRESETS else DEFAULT_PRESET
    settings = PRESETS[preset]
    out = _cache_path(text, lang, voice, preset)
    if _is_playable(out):
        return out
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    base = out.with_name(out.stem + ".base.wav")
    normalized = out.with_name(out.stem + ".norm.wav")
    system = platform.system()
    engines = []
    if system == "Windows":
        engines.append(_windows_sapi)
    elif system == "Linux":
        engines.append(_linux_espeak)
    elif system == "Darwin":
        engines.append(_macos_say)
    engines.append(_pyttsx3)

    rate = settings["rate"]
    for engine in engines:
        base.unlink(missing_ok=True)
        try:
            if not engine(text, lang, base, voice, rate):
                continue
        except Exception:  # noqa: BLE001
            continue
        if _apply_effect(base, out, settings["pitch"], settings["effect"]):
            base.unlink(missing_ok=True)
            if _is_playable(out):
                return out
        if _is_playable(base):
            base.replace(out)
            return out
        if _normalize(base, normalized):
            normalized.replace(out)
            if _is_playable(out):
                base.unlink(missing_ok=True)
                return out
        base.unlink(missing_ok=True)
        normalized.unlink(missing_ok=True)

    if not _TTS_WARNED:
        log.warning(
            "No offline TTS engine available: Cozmo cannot speak. "
            "Install pyttsx3 (pip install pyttsx3) or espeak."
        )
        _TTS_WARNED = True
    return None


def wav_duration(path: Path) -> float:
    """Duration in seconds of a WAV file (safe fallback 2 s)."""
    try:
        with wave.open(str(path)) as w:
            rate = w.getframerate() or SAMPLE_RATE
            return w.getnframes() / float(rate)
    except Exception:  # noqa: BLE001
        return 2.0


# ---------------------------------------------------------------------------
# PC speaker playback (used by the logical twin and the voice preview)
# ---------------------------------------------------------------------------

_PLAY_LOCK = threading.Lock()


def audio_output_backend() -> str:
    """Return the local PC playback backend name, or '' when none is available.

    - Windows: built-in ``winsound`` (no extra dependency).
    - macOS: ``afplay``.
    - Linux: ``paplay``, ``aplay``, ``ffplay`` or SoX ``play``.
    """
    if sys.platform == "win32":
        try:
            import winsound  # noqa: F401

            return "winsound"
        except Exception:  # noqa: BLE001
            return ""
    if sys.platform == "darwin":
        return "afplay" if _which("afplay") else ""
    for name in ("paplay", "aplay", "ffplay", "play"):
        if _which(name):
            return name
    return ""


def audio_output_available() -> bool:
    """True when a WAV can be played on this PC's speakers."""
    return bool(audio_output_backend())


def _play_wav_process(
    path: Path, backend: str, cancel_event: Optional[threading.Event], duration: float
) -> bool:
    if backend == "afplay":
        cmd = ["afplay", str(path)]
    elif backend == "paplay":
        cmd = ["paplay", str(path)]
    elif backend == "aplay":
        cmd = ["aplay", "-q", str(path)]
    elif backend == "ffplay":
        cmd = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(path)]
    elif backend == "play":
        cmd = ["play", "-q", str(path)]
    else:
        return False
    try:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
    except Exception as e:  # noqa: BLE001
        log.debug("Audio player %s failed to start: %s", backend, e)
        return False
    deadline = time.monotonic() + max(0.1, duration) + 2.0
    canceled = False
    while proc.poll() is None:
        if time.monotonic() >= deadline:
            break
        if cancel_event is not None:
            if cancel_event.wait(0.05):
                canceled = True
                break
        else:
            time.sleep(0.05)
    if proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=0.8)
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass
    return (not canceled) and proc.returncode == 0


def _play_wav_windows(
    path: Path, cancel_event: Optional[threading.Event], duration: float
) -> bool:
    import winsound

    flags = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
    try:
        winsound.PlaySound(str(path), flags)
    except Exception as e:  # noqa: BLE001
        log.debug("winsound playback failed: %s", e)
        return False
    deadline = time.monotonic() + max(0.05, duration)
    canceled = False
    while True:
        if cancel_event is not None:
            if cancel_event.wait(0.05):
                canceled = True
                break
        else:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(0.05, remaining))
        if time.monotonic() >= deadline:
            break
    if canceled:
        try:
            winsound.PlaySound(None, 0)
        except Exception:  # noqa: BLE001
            pass
    return not canceled


def play_wav(
    path: Path,
    cancel_event: Optional[threading.Event] = None,
    duration: Optional[float] = None,
) -> bool:
    """Play a WAV file on the PC speakers, blocking until done or canceled.

    Returns True when playback completed (or was still healthy at the end of
    its nominal duration), False when it was canceled or the backend failed.
    """
    path = Path(path)
    if not path.is_file():
        return False
    if cancel_event is not None and cancel_event.is_set():
        return False
    backend = audio_output_backend()
    if not backend:
        return False
    if duration is None:
        duration = wav_duration(path)
    with _PLAY_LOCK:
        if cancel_event is not None and cancel_event.is_set():
            return False
        if backend == "winsound":
            return _play_wav_windows(path, cancel_event, duration)
        return _play_wav_process(path, backend, cancel_event, duration)
