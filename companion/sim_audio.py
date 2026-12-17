"""Animation sound effects for the logical twin.

Cozmo's pycozmo asset bundle ships the Wwise sound bank (Cozmo.bnk), the
streamed WEM files (numeric file ids in ``sound/`` and
``sound/English(US)/``) and ``SoundbanksInfo.xml``.  The twin reads the bank
directly to resolve animation audio event ids -> random/sequence containers
-> SFX objects -> WEM files, converts a selected variant to PCM WAV with the
bundled vgmstream CLI and serves it to the browser, where Web Audio mixes it
in sync with the 3D animation.

If the sound assets or vgmstream are missing, everything degrades silently
(the animation still plays without sound effects).
"""
from __future__ import annotations

import logging
import os
import random
import shutil
import struct
import subprocess
import sys
import threading
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional

from .config import PROJECT_ROOT

log = logging.getLogger("companion.sim_audio")

_CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_LOCK = threading.RLock()
_BANK: Optional[dict] = None
_BANK_FAILED = False
_EVENT_NAMES: Dict[int, str] = {}
_NAMES_LOADED = False
_CACHE_DIR_OVERRIDE: Optional[Path] = None


def _sound_dir() -> Optional[Path]:
    env = os.environ.get("COZMO_SOUND_DIR")
    if env:
        p = Path(env)
        return p if p.is_dir() else None
    try:
        import pycozmo.util as util

        anim_dir = Path(util.get_cozmo_anim_dir())
        # assets/cozmo_resources/assets/animations -> cozmo_resources/sound
        for cand in (
            anim_dir.parents[1] / "sound",
            anim_dir.parents[2] / "cozmo_resources" / "sound",
            anim_dir.parent / "sound",
        ):
            if (cand / "English(US)" / "Cozmo.bnk").is_file():
                return cand
    except Exception:  # noqa: BLE001
        pass
    return None


def _vgmstream_exe() -> Optional[Path]:
    env = os.environ.get("COZMO_VGMSTREAM")
    candidates: List[Path] = []
    if env:
        candidates.append(Path(env))
    base = PROJECT_ROOT / "tools" / "bin" / "vgmstream"
    candidates += [base / "vgmstream-cli.exe", base / "vgmstream-cli"]
    which = shutil.which("vgmstream-cli")
    if which:
        candidates.append(Path(which))
    for p in candidates:
        if p.is_file():
            return p
    return None


def _cache_dir() -> Path:
    if _CACHE_DIR_OVERRIDE is not None:
        return _CACHE_DIR_OVERRIDE
    env = os.environ.get("COZMO_ANIM_AUDIO_CACHE")
    if env:
        return Path(env)
    return PROJECT_ROOT / "data" / "sim_audio_cache"


def set_cache_dir(path: Optional[Path]) -> None:
    """Testing hook to redirect converted WAV files."""
    global _CACHE_DIR_OVERRIDE
    _CACHE_DIR_OVERRIDE = Path(path) if path is not None else None


def available() -> bool:
    """True when animation audio assets and the decoder are usable."""
    return bool(_sound_dir()) and _vgmstream_exe() is not None and _load_bank() is not None


def _load_event_names(sound: Path) -> Dict[int, str]:
    global _NAMES_LOADED, _EVENT_NAMES
    if _NAMES_LOADED:
        return _EVENT_NAMES
    names: Dict[int, str] = {}
    try:
        tree = ET.parse(sound / "SoundbanksInfo.xml")
        for el in tree.getroot().findall(".//IncludedEvents/Event"):
            try:
                names[int(el.attrib["Id"])] = el.attrib.get("Name", "")
            except (KeyError, ValueError):
                continue
    except Exception as e:  # noqa: BLE001
        log.debug("Could not read SoundbanksInfo.xml names: %s", e)
    _EVENT_NAMES = names
    _NAMES_LOADED = True
    return names


def _parse_type5(data: bytes, objs: Dict[int, tuple]):
    """Parse a Wwise Random/Sequence container's child list (best effort)."""
    length = len(data)
    for n in range(1, 2000):
        start = length - 2 - 12 * n
        if start < 0:
            break
        try:
            if struct.unpack_from("<H", data, length - 2 - 8 * n)[0] != n:
                continue
            ids = struct.unpack_from(f"<{n}L", data, start)
        except struct.error:
            continue
        if ids and all(c in objs for c in ids):
            return list(ids)
    return None


def _load_bank() -> Optional[dict]:
    global _BANK, _BANK_FAILED
    if _BANK is not None:
        return _BANK
    if _BANK_FAILED:
        return None
    with _LOCK:
        if _BANK is not None:
            return _BANK
        if _BANK_FAILED:
            return None
        try:
            sound = _sound_dir()
            if sound is None:
                _BANK_FAILED = True
                return None
            bnk = sound / "English(US)" / "Cozmo.bnk"
            if not bnk.is_file():
                bnk = sound / "Cozmo.bnk"
            if not bnk.is_file():
                _BANK_FAILED = True
                return None
            raw = bnk.read_bytes()
            chunks: Dict[bytes, tuple] = {}
            pos = 0
            while pos + 8 <= len(raw):
                tag = raw[pos:pos + 4]
                size = struct.unpack_from("<I", raw, pos + 4)[0]
                chunks[tag] = (pos + 8, size)
                pos += 8 + size + (size & 1)

            embedded: Dict[int, tuple] = {}
            if b"DIDX" in chunks:
                dpos, dsz = chunks[b"DIDX"]
                for off in range(dpos, dpos + dsz, 12):
                    if off + 12 > len(raw):
                        break
                    fid, o, ln = struct.unpack_from("<LLL", raw, off)
                    embedded[fid] = (o, ln)
            data_off = chunks.get(b"DATA", (0, 0))[0]

            hirc_off, hirc_size = chunks[b"HIRC"]
            num = struct.unpack_from("<I", raw, hirc_off)[0]
            pos = hirc_off + 4
            objs: Dict[int, tuple] = {}
            for _ in range(num):
                if pos + 9 > len(raw):
                    break
                typ = raw[pos]
                ln, oid = struct.unpack_from("<II", raw, pos + 1)
                pos += 9
                if ln < 4 or pos + ln - 4 > len(raw):
                    break
                data = raw[pos:pos + ln - 4]
                pos += ln - 4
                objs[oid] = (typ, data)

            sfx: Dict[int, dict] = {}
            actions: Dict[int, tuple] = {}
            events: Dict[int, List[int]] = {}
            containers: Dict[int, List[int]] = {}
            for oid, (typ, data) in objs.items():
                if typ == 2 and len(data) >= 17:
                    try:
                        _, location, file_id, length, sfx_type = struct.unpack_from(
                            "<LBLLL", data, 0
                        )
                        sfx[oid] = {
                            "location": int(location),
                            "file_id": int(file_id),
                            "length": int(length),
                            "type": int(sfx_type),
                        }
                    except struct.error:
                        pass
                elif typ == 3 and len(data) >= 7:
                    try:
                        scope, act_type, ref, _zero = struct.unpack_from("<BBLB", data, 0)
                        actions[oid] = (int(scope), int(act_type), int(ref))
                    except struct.error:
                        pass
                elif typ == 4 and len(data) >= 4:
                    try:
                        n = struct.unpack_from("<L", data, 0)[0]
                        if 0 <= n <= 512 and 4 + 4 * n <= len(data):
                            events[oid] = list(struct.unpack_from(f"<{n}L", data, 4))
                    except struct.error:
                        pass
                elif typ == 5:
                    ids = _parse_type5(data, objs)
                    if ids:
                        containers[oid] = ids

            names = _load_event_names(sound)
            memo: Dict[int, set] = {}

            def collect_sfx(ref: int, seen: Optional[set] = None) -> set:
                if ref in memo:
                    return memo[ref]
                if seen is None:
                    seen = set()
                if ref in seen:
                    return set()
                seen.add(ref)
                if ref in sfx:
                    return {ref}
                out: set = set()
                if ref in containers:
                    for child in containers[ref]:
                        out |= collect_sfx(child, seen)
                memo[ref] = out
                return out

            resolved_events: Dict[int, dict] = {}
            for eid, action_ids in events.items():
                sfx_ids: set = set()
                stop = False
                for aid in action_ids:
                    act = actions.get(aid)
                    if not act:
                        continue
                    _scope, act_type, ref = act
                    if act_type == 1:
                        stop = True
                    elif act_type == 4:
                        sfx_ids |= collect_sfx(ref)
                resolved_events[eid] = {
                    "event_id": eid,
                    "name": names.get(eid, ""),
                    "stop": bool(stop),
                    "sfx": sorted(sfx_ids),
                }

            file_index: Dict[int, dict] = {}
            for sid, info in sfx.items():
                file_index.setdefault(info["file_id"], info)

            _BANK = {
                "sound": sound,
                "bnk": bnk,
                "raw": raw,
                "data_off": data_off,
                "embedded": embedded,
                "sfx": sfx,
                "file_index": file_index,
                "events": resolved_events,
            }
            return _BANK
        except Exception as e:  # noqa: BLE001
            log.warning("Could not parse Cozmo sound bank: %s", e)
            _BANK_FAILED = True
            return None


def resolve_event(event_id: int) -> Optional[dict]:
    bank = _load_bank()
    if bank is None:
        return None
    return bank["events"].get(int(event_id))


def has_event_audio(event_id: int) -> bool:
    ev = resolve_event(event_id)
    return bool(ev and (ev["stop"] or ev["sfx"]))


def _external_wem(bank: dict, file_id: int) -> Optional[Path]:
    sound: Path = bank["sound"]
    for p in (sound / f"{file_id}.wem", sound / "English(US)" / f"{file_id}.wem"):
        if p.is_file():
            return p
    return None


def _write_embedded_wem(bank: dict, file_id: int, dst: Path) -> bool:
    info = bank["embedded"].get(int(file_id))
    if not info:
        return False
    offset, length = info
    start = bank["data_off"] + offset
    raw = bank["raw"]
    if start < 0 or start + length > len(raw) or length <= 0:
        return False
    blob = raw[start:start + length]
    if not blob.startswith(b"RIFF"):
        return False
    dst.write_bytes(blob)
    return True


def get_wav_path(file_id: int) -> Optional[Path]:
    """Convert the Wwise WEM for *file_id* to a cached PCM WAV path."""
    try:
        fid = int(file_id)
    except (TypeError, ValueError):
        return None
    cache = _cache_dir()
    out = cache / f"{fid}.wav"
    if out.is_file() and out.stat().st_size > 44:
        return out
    bank = _load_bank()
    exe = _vgmstream_exe()
    if bank is None or exe is None:
        return None
    with _LOCK:
        if out.is_file() and out.stat().st_size > 44:
            return out
        cache.mkdir(parents=True, exist_ok=True)
        src = _external_wem(bank, fid)
        temp_src: Optional[Path] = None
        if src is None:
            # Some SFX live embedded inside Cozmo.bnk (DIDX/DATA).
            temp_src = cache / f"{fid}.src.wem"
            if not _write_embedded_wem(bank, fid, temp_src):
                temp_src = None
                return None
            src = temp_src
        tmp_out = cache / f"{fid}.{os.getpid()}.{threading.get_ident()}.tmp.wav"
        try:
            res = subprocess.run(
                [str(exe), "-i", "-o", str(tmp_out), str(src)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=20,
                creationflags=_CREATE_NO_WINDOW,
            )
            if res.returncode != 0 or not tmp_out.is_file() or tmp_out.stat().st_size <= 44:
                return None
            head = tmp_out.read_bytes()[:12]
            if not head.startswith(b"RIFF"):
                return None
            tmp_out.replace(out)
            return out
        except Exception as e:  # noqa: BLE001
            log.debug("Could not convert animation audio %s: %s", fid, e)
            return None
        finally:
            try:
                if tmp_out.exists():
                    tmp_out.unlink()
            except OSError:
                pass
            if temp_src is not None:
                try:
                    temp_src.unlink()
                except OSError:
                    pass


def _is_loop_event(name: str) -> bool:
    low = (name or "").lower()
    if "stop" in low:
        return False
    return "loop_play" in low or low.endswith("_loop") or "_loop_" in low and "loop_stop" not in low


def enrich_clip(clip: dict, rng: Optional[random.Random] = None) -> dict:
    """Add resolved, playable audio events to a public animation clip dict.

    Each raw keyframe event (``{t, ids:[event_id], volume}``) is expanded into
    zero or more entries:
    - ``{"t": ms, "url": "/api/sim/audio/<file_id>.wav", "volume": 1.0,
         "loop": bool, "name": "..."}``
    - ``{"t": ms, "stop": True, "name": "..."}`` for Wwise stop actions.
    """
    out = dict(clip)
    events_out: List[dict] = []
    raw_events = clip.get("audio_events") or []
    if raw_events and available():
        chooser = rng or random
        for raw in raw_events:
            try:
                t = int(raw.get("t", 0) or 0)
                volume = float(raw.get("volume", 1.0) or 1.0)
            except (TypeError, ValueError):
                continue
            for event_id in raw.get("ids") or []:
                ev = resolve_event(int(event_id))
                if not ev:
                    continue
                if ev["stop"]:
                    events_out.append({
                        "t": t,
                        "stop": True,
                        "name": ev["name"],
                    })
                    continue
                sfx_ids = ev["sfx"]
                if not sfx_ids:
                    continue
                sid = chooser.choice(sfx_ids)
                sfx = (_load_bank() or {}).get("sfx", {}).get(sid)
                if not sfx:
                    continue
                fid = sfx["file_id"]
                if get_wav_path(fid) is None:
                    continue
                events_out.append({
                    "t": t,
                    "url": f"/api/sim/audio/{fid}.wav",
                    "volume": max(0.0, min(2.0, volume)),
                    "loop": _is_loop_event(ev["name"]),
                    "name": ev["name"],
                })
    events_out.sort(key=lambda e: e.get("t", 0))
    out["audio_events"] = events_out
    return out
