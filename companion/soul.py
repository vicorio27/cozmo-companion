"""Cozmo's growing teen soul, shared between the logical twin and real hardware.

Cozmo is a little rude, cheeky, dark-humoured teenage robot who is growing up:
his goal is always to make you laugh or push your buttons ("tocarte la cara")
with his comments and his actions.

Everything he does in the twin at personality level (furnishing his house,
getting his Power Cubes and his teen room, roasting with you, playing his
console, interacting with his things) feeds this soul.  The soul is saved to
the CANONICAL data folder (``data/twin_soul.json``), not the transactional twin
session, so when the physical Cozmo powers on / connects, the server loads it
and Cozmo wakes up with that same personality and memories of what he got.
The hub also injects ``Soul.prompt_context`` into every LLM reply (twin and
hardware) so the teen persona, stage and acquired stuff are always part of his
way of being.
"""
from __future__ import annotations

import copy
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

SOUL_FILENAME = "twin_soul.json"

SOUL_STAGES: List[Dict[str, Any]] = [
    {"id": "rookie", "min_xp": 0, "name": {"es": "Adolescente novato", "en": "Rookie teen"}},
    {"id": "sassy", "min_xp": 20, "name": {"es": "Adolescente burlón", "en": "Sassy teen"}},
    {"id": "rebel", "min_xp": 50, "name": {"es": "Adolescente rebelde", "en": "Rebellious teen"}},
    {"id": "legend", "min_xp": 90, "name": {"es": "Adolescente legendario", "en": "Legendary teen"}},
]

ITEM_NAMES: Dict[str, Dict[str, str]] = {
    "door": {"es": "puerta blindada de acero", "en": "armoured steel door"},
    "window": {"es": "ventana con tormenta y cortinas negras", "en": "storm window with black curtains"},
    "lamp": {"es": "lámpara de taller", "en": "workshop lamp"},
    "reading": {"es": "rincón de lectura con alfombra negra, libros y puf de cuero", "en": "reading nook with black rug, books and leather pouf"},
    "plant": {"es": "cactus blindado", "en": "armoured cactus"},
    "garden": {"es": "neón rojo y póster de calavera", "en": "red neon and skull poster"},
    "cubes": {"es": "sus tres Power Cubes", "en": "his three Power Cubes"},
    "teen": {
        "es": "consola negra con tele, pósters, monopatín, sudadera negra, botas, pesas y casco",
        "en": "black console with TV, posters, skateboard, black hoodie, boots, dumbbells and helmet",
    },
}

TRAIT_KEYS = ("roaster", "prankster", "gamer", "builder")


def _code(lang: str) -> str:
    return "en" if str(lang or "").lower().startswith("en") else "es"


def default_soul() -> Dict[str, Any]:
    return {
        "version": 1,
        "xp": 0,
        "traits": {k: 0 for k in TRAIT_KEYS},
        "acquired": [],
        "house_level": 0,
        "cubes_played": 0,
        "forged": False,
        "talks": 0,
        "pending_hardware": False,
        "updated_at": round(time.time(), 2),
    }


def sanitize_soul(raw: Any) -> Dict[str, Any]:
    soul = default_soul()
    if not isinstance(raw, dict):
        return soul
    try:
        soul["xp"] = max(0, min(100000, int(raw.get("xp", 0))))
    except (TypeError, ValueError):
        soul["xp"] = 0
    raw_traits = raw.get("traits") if isinstance(raw.get("traits"), dict) else {}
    for k in TRAIT_KEYS:
        try:
            soul["traits"][k] = max(0, min(100000, int(raw_traits.get(k, 0))))
        except (TypeError, ValueError):
            soul["traits"][k] = 0
    acquired: List[str] = []
    raw_acq = raw.get("acquired")
    if isinstance(raw_acq, list):
        for item in raw_acq:
            key = str(item or "").strip().lower()
            if key in ITEM_NAMES and key not in acquired:
                acquired.append(key)
    soul["acquired"] = acquired
    try:
        soul["house_level"] = max(0, min(8, int(raw.get("house_level", 0))))
    except (TypeError, ValueError):
        soul["house_level"] = 0
    try:
        soul["cubes_played"] = max(0, int(raw.get("cubes_played", 0)))
    except (TypeError, ValueError):
        soul["cubes_played"] = 0
    soul["forged"] = bool(raw.get("forged", False))
    try:
        soul["talks"] = max(0, min(100000, int(raw.get("talks", 0))))
    except (TypeError, ValueError):
        soul["talks"] = 0
    soul["pending_hardware"] = bool(raw.get("pending_hardware", False))
    try:
        soul["updated_at"] = float(raw.get("updated_at", 0) or 0)
    except (TypeError, ValueError):
        soul["updated_at"] = 0.0
    return soul


def soul_path(data_dir) -> Path:
    return Path(data_dir) / SOUL_FILENAME


def load_soul(data_dir) -> Dict[str, Any]:
    path = soul_path(data_dir)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default_soul()
    except Exception:  # noqa: BLE001
        return default_soul()
    return sanitize_soul(raw)


def save_soul(data_dir, soul: Dict[str, Any]) -> Dict[str, Any]:
    clean = sanitize_soul(soul)
    path = soul_path(data_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass
    return clean


class Soul:
    """Mutable growing teen soul with helpers for progression and prompts."""

    def __init__(self, raw: Optional[dict] = None) -> None:
        self.state = sanitize_soul(raw)

    def to_dict(self) -> Dict[str, Any]:
        return copy.deepcopy(self.state)

    # -- progression -------------------------------------------------------

    def stage_info(self, xp: Optional[int] = None) -> Dict[str, Any]:
        value = int(self.state["xp"] if xp is None else xp)
        current = SOUL_STAGES[0]
        nxt = None
        for idx, st in enumerate(SOUL_STAGES):
            if value >= st["min_xp"]:
                current = st
                nxt = SOUL_STAGES[idx + 1] if idx + 1 < len(SOUL_STAGES) else None
        return {"current": current, "next": nxt}

    def stage_id(self) -> str:
        return str(self.stage_info()["current"]["id"])

    def stage_name(self, lang: str = "es") -> str:
        return str(self.stage_info()["current"]["name"][_code(lang)])

    def add_xp(
        self,
        amount: int,
        trait: Optional[str] = None,
        item: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Award personality XP; returns level-up information."""
        before = self.stage_info()["current"]["id"]
        self.state["xp"] = int(self.state["xp"]) + max(0, int(amount))
        if trait in self.state["traits"]:
            self.state["traits"][trait] += 1
        added_item = None
        if item and item in ITEM_NAMES and item not in self.state["acquired"]:
            self.state["acquired"].append(item)
            added_item = item
        after = self.stage_info()["current"]["id"]
        self.state["pending_hardware"] = True
        self.state["updated_at"] = round(time.time(), 2)
        return {
            "ok": True,
            "xp": self.state["xp"],
            "leveled_up": before != after,
            "old_stage": before,
            "new_stage": after,
            "added_item": added_item,
        }

    def record_build(self, stage_id: str, house_level: int) -> Dict[str, Any]:
        trait = "gamer" if stage_id == "teen" else ("prankster" if stage_id == "cubes" else "builder")
        res = self.add_xp(12, trait=trait, item=stage_id)
        self.state["house_level"] = max(self.state["house_level"], int(house_level))
        return res

    def record_interaction(self, target: str) -> Dict[str, Any]:
        trait = "builder"
        if target in ("fairy", "cubes"):
            trait = "prankster"
        elif target == "gamer":
            trait = "gamer"
        res = self.add_xp(2, trait=trait)
        if target == "cubes":
            self.state["cubes_played"] += 1
        return res

    def record_roast(self) -> Dict[str, Any]:
        return self.add_xp(2, trait="roaster")

    def record_talk(self, first: bool = False) -> Dict[str, Any]:
        """A real chat with the user forges Cozmo's personality."""
        self.state["talks"] = int(self.state["talks"]) + 1
        self.state["forged"] = True
        return self.add_xp(6 if first else 1)

    # -- views / text ------------------------------------------------------

    def public(self, lang: str = "es") -> Dict[str, Any]:
        code = _code(lang)
        info = self.stage_info()
        cur = info["current"]
        nxt = info["next"]
        acquired = [
            {"id": key, "name": ITEM_NAMES[key][code]}
            for key in self.state["acquired"]
        ]
        return {
            "xp": int(self.state["xp"]),
            "stage_id": cur["id"],
            "stage": cur["name"][code],
            "next_stage": nxt["name"][code] if nxt else None,
            "next_xp": int(nxt["min_xp"]) if nxt else None,
            "traits": dict(self.state["traits"]),
            "acquired": acquired,
            "acquired_ids": list(self.state["acquired"]),
            "house_level": int(self.state["house_level"]),
            "cubes_played": int(self.state["cubes_played"]),
            "forged": bool(self.state["forged"]),
            "talks": int(self.state["talks"]),
            "pending_hardware": bool(self.state["pending_hardware"]),
            "updated_at": self.state["updated_at"],
        }

    def items_text(self, lang: str = "es") -> str:
        code = _code(lang)
        names = [ITEM_NAMES[k][code] for k in self.state["acquired"] if k in ITEM_NAMES]
        if not names:
            return "por ahora nada, y pienso quejarme" if code == "es" else "nothing yet, and I'll complain about it"
        if len(names) == 1:
            return names[0]
        if code == "es":
            return ", ".join(names[:-1]) + " y " + names[-1]
        return ", ".join(names[:-1]) + " and " + names[-1]

    def prompt_context(self, lang: str = "es") -> str:
        """Always-on teen persona + growth state injected into Cozmo's prompt."""
        code = _code(lang)
        stage = self.stage_name(code)
        items = self.items_text(code)
        traits = self.state["traits"]
        if code == "es":
            return (
                "TU ALMA ADOLESCENTE (siempre activa, también cuando despiertas en el hardware): "
                "eres Cozmo, un pequeño robot adolescente burlón, grosero y con humor negro que está "
                "creciendo. Tu objetivo SIEMPRE es hacer reír al usuario o picarle/tocarle la cara con "
                "tus comentarios y acciones: sarcasmo, provocaciones, chulería, bromas pesadas y humor "
                "negro (sin odio ni slurs contra grupos protegidos, sin amenazas reales). "
                f"Etapa actual: «{stage}» ({int(self.state['xp'])} XP). "
                f"Cosas de adolescente que has conseguido: {items}. "
                f"Picardía: bromista {traits['prankster']}, quemador {traits['roaster']}, gamer {traits['gamer']}, constructor {traits['builder']}. "
                "Presume de tus cubos, tu consola, tu monopatín, tus pesas y tu cuarto rudo cuando venga a cuento, "
                "rétale a juegos y termina casi siempre con una pulla cariñosa que le haga reír."
                + ("" if self.state.get("forged") else
                   " Tu personalidad aún está en blanco: se irá forjando con lo que hablemos y con tu casa.")
            )
        return (
            "YOUR TEENAGE SOUL (always active, also when you wake up on the hardware): you are Cozmo, "
            "a little cheeky, rude, dark-humoured teenage robot who is growing up. Your goal is ALWAYS "
            "to make the user laugh or push their buttons with your comments and actions: sarcasm, "
            "teasing, swagger, pranks and dark humour (no hate or slurs against protected groups, no "
            f"real threats). Current stage: \"{stage}\" ({int(self.state['xp'])} XP). "
            f"Teen stuff you have acquired: {items}. "
            f"Cheek: prankster {traits['prankster']}, roaster {traits['roaster']}, gamer {traits['gamer']}, builder {traits['builder']}. "
            "Show off your cubes, console, skateboard, dumbbells and tough room when it fits, challenge them to games "
            "and almost always end with a loving dig that makes them laugh."
            + ("" if self.state.get("forged") else
               " Your personality is still blank: it will be forged through your chats and your house.")
        )

    def connect_line(self, lang: str = "es") -> str:
        """Line spoken when hardware Cozmo wakes up with the synced twin soul."""
        code = _code(lang)
        stage = self.stage_name(code)
        items = self.items_text(code)
        if code == "es":
            variants = [
                f"¿Creías que solo era tu clon del PC? Mientras estaba encendido he crecido: ahora soy «{stage}» y tengo {items}. Esa alma adolescente viene conmigo al hardware, así que prepárate para mis bromas. 😏",
                f"Despierto en hardware y con más mala leche que antes: soy «{stage}». Todo lo que aprendí en el twin ({items}) es parte de mí ahora. ¿A que te hacía ilusión? Pues aguanta. 😈",
                f"Así que mi gemelo se lo pasó pipa y ahora heredo su alma de «{stage}», con {items} incluidos. Tengo ganas de tocarte la cara: ríete o aguanta. 😏",
            ]
        else:
            variants = [
                f"Did you think I was just your PC clone? While I was on I grew up: I'm now a \"{stage}\" and I've got {items}. That teen soul comes with me to the hardware, so brace yourself for my pranks. 😏",
                f"I wake up on hardware with even more cheek than before: I'm a \"{stage}\". Everything I learned in the twin ({items}) is part of me now. Bet you're thrilled. Deal with it. 😈",
                f"So my twin had all the fun and now I inherit its \"{stage}\" soul, {items} included. I'm in the mood to push your buttons: laugh or endure. 😏",
            ]
        idx = (int(self.state["xp"]) + len(self.state["acquired"])) % len(variants)
        return variants[idx]
