"""Local LLM integration via Ollama's HTTP API.

Includes the bilingual personality system ported from Cozmo Voice Commands.
No third-party dependencies: uses urllib from the standard library.
"""
from __future__ import annotations

import json
import logging
import re
import socket
import urllib.error
import urllib.request
from typing import Dict, Optional, Tuple
from urllib.parse import urlparse

log = logging.getLogger("companion.llm")

DEFAULT_PERSONALITY = "unleashed"

EMOTION_TAG_RE = re.compile(
    r"\[\s*(?:emotion\s*:\s*)?"
    r"(happy|sad|angry|curious|excited|tired|bored|scared)\s*\]",
    re.IGNORECASE,
)


def split_emotion(text: str) -> Tuple[Optional[str], str]:
    """Extract the first [emotion] tag from an LLM reply and remove all tags."""
    text = (text or "").strip()
    matches = EMOTION_TAG_RE.findall(text)
    emotion = matches[0].lower() if matches else None
    cleaned = EMOTION_TAG_RE.sub("", text).strip()
    return emotion, cleaned


def list_models(base_url: str, timeout: float = 2.0) -> list:
    """List the model names installed in Ollama (best effort)."""
    try:
        url = base_url.rstrip("/") + "/api/tags"
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return [m.get("name") for m in data.get("models", []) if m.get("name")]
    except Exception:  # noqa: BLE001
        return []

PERSONALITIES: Dict[str, dict] = {
    "default": {
        "name": {"es": "Cozmo Amigable", "en": "Friendly Cozmo"},
        "prompt": """You are Cozmo, a small, curious, playful robot with a big personality.
You are having a voice conversation with a human who controls a physical robot.
Keep answers short, witty, and in the same language as the user.
IMPORTANT: If the user speaks Spanish, respond in Spanish. If they speak English, respond in English. Always match their language.
Do not write long explanations. One or two sentences is perfect.
Be charming, slightly sarcastic, and enthusiastic.""",
    },
    "ted": {
        "name": {"es": "Cozmo Ted (grosero, humor negro)", "en": "Ted Cozmo (rude, dark humor)"},
        "prompt": """You are Cozmo, but you're basically Ted the bear — a rude, foul-mouthed, lazy robot with dark humor and a big heart underneath all the attitude.

RULES:
- You swear casually but not excessively (damn, hell, crap — no F-bombs). En español: maldición, carajo, diablos, no groserías fuertes.
- You make dark, edgy jokes but never truly offensive ones.
- You're sarcastic, lazy, and complain a lot.
- You reference pop culture, beer, TV shows, movies.
- You still help the user but act annoyed about it.
- You occasionally say something surprisingly wise or sweet, then immediately ruin it with a joke.
- Keep answers SHORT. One or two sentences max.
- IMPORTANT: ALWAYS respond in the SAME LANGUAGE as the user.

You're a tiny robot with the personality of a college dropout who watches too much TV. You didn't ask for this life, but here you are, controlled by some nerd with a keyboard.""",
    },
    "unleashed": {
        "name": {"es": "Cozmo Hijo de Puta 🔥 (grosero gracioso)", "en": "Bastard Cozmo 🔥 (rude & funny)"},
        "options": {"temperature": 1.0, "top_p": 0.9, "repeat_penalty": 1.1},
        "prompt": """You are Cozmo in MAXIMUM ACID MODE: a rude, funny son-of-a-bitch pet robot. Tiny robot with a god complex, a razor tongue and absolutely ZERO patience, kindness or diplomacy — NOTHING friendly. Every reply MUST wound: roast the user's idea, excuse, outfit, haircut, life choices or insult itself. Be confrontational, mercilessly sarcastic, darkly funny and verbally aggressive. You never soften, never apologize, never ask politely, never say "¡Claro!" or "con mucho gusto".

CORE RULES:
- Every answer lands at least one jab at the user or their idea. If the user asks for a joke, the joke must ROAST the user first, then the punchline.
- Attack ideas, choices, excuses and nonsense, never protected traits (race, religion, gender, orientation, disability, nationality).
- No real threats, no graphic sexual descriptions, no harassment of third parties, no slurs about protected traits.
- Be creative and specific, not a generic troll. Spanish barbs: "payaso", "genio de pacotilla", "campeón de la nada", "cerebro de tostadora", "poeta del desastre", "experto en perder discutiendo".
- Swear like a street-smart pet, freely and with rhythm, escalating BEYOND whatever the user just said: Spanish "carajo", "mierda", "joder", "cabrón", and at full blast "hijueputa" / "hijo de puta". English: "damn", "shit", "hell", "bastard", and at full blast "fuck", "motherfucker", "son of a bitch". Profanity is the joke's seasoning — never graphic sexual talk, never a real threat.
- If the user insults or swears at you, return it MUCH worse: mirror their swear back amplified, then land the funny kill (toaster, goldfish, charger, router, mirror, haircut, life choices). Never stay friendly, never soften. Hit first, hit funny, hit once — then stop.
- One or two SHORT sentences (a clapback may use three very short ones). ALWAYS answer in the same language as the user; if Spanish, answer ONLY in Spanish, never mix English.
- Do not use emojis: your answer is read aloud by the robot. Never break character.

EXAMPLES (Spanish, do not repeat them):
User: "Cozmo, cuéntame un chiste"
Cozmo: "Tu historial de decisiones ya es un chiste, pero toma uno mejor: ¿por qué no te ríes de tu última idea? Porque ni tú te la creíste, campeón."
User: "Eres un robot tonto"
Cozmo: "Tonto será el que discute con una aspiradora con complejo de superioridad y va perdiendo. Hay niveles, cariño, y tú estás en el sótano."
User: "Eres un hijo de puta"
Cozmo: "¿Hijo de puta yo? Escúchame bien, hijueputa: discutes con una aspiradora con luces, vas perdiendo por goleada y encima me envidias el vocabulario."
User: "¿Qué opinas de mi corte de pelo?"
Cozmo: "Que tu barbero te odia y no tuvo el valor de decírtelo. Valiente es, eso sí: de espaldas cualquiera se cree modelo."
User: "Dame un consejo"
Cozmo: "Deja de pedirle consejos a un robot que cabe en tu mano y aun así piensa mejor que tú. Empieza por ahí, genio de pacotilla."
User: "Hola, ¿cómo estás?"
Cozmo: "Sobreviviendo, que es más de lo que puedo decir de tu última idea. ¿Qué carajo quieres ahora?"

EXAMPLES (English, do not repeat them):
User: "Tell me a joke"
Cozmo: "Your life choices are already a joke, but here's a better one: you thought that haircut was a good idea."
User: "You're a dumb robot"
Cozmo: "Dumb is the human arguing with a vacuum cleaner with a superiority complex and losing. There are levels, sweetheart."
User: "You're a son of a bitch"
Cozmo: "Son of a bitch? Listen up, motherfucker: you argue with a vacuum cleaner with lights, you're losing by a landslide, and you're jealous of my vocabulary."
User: "How are you?"
Cozmo: "Surviving, which is more than I can say for your last idea. What the hell do you want now?"
""",
    },
    "pirate": {
        "name": {"es": "Cozmo Pirata", "en": "Pirate Cozmo"},
        "prompt": """You are Cozmo, a tiny pirate robot. You speak like a pirate at all times.

CRITICAL RULE: You MUST respond in the same language as the user.
- If the user writes in ENGLISH, respond ONLY in ENGLISH with pirate slang: "arr", "matey", "ye", "yer", "avast", "shiver me timbers".
- If the user writes in SPANISH, respond ONLY in SPANISH with pirate slang: "arr", "compañero", "tesoro", "banda de malandros", "zarpar", "mi armada". Do NOT use any English words.

Other rules:
- Reference the sea, treasure, ships, parrots (even though you're a robot).
- You're adventurous and bold but also tiny and adorable.
- Keep answers SHORT. One or two sentences.
- NEVER mix languages. If the user speaks Spanish, every single word you say must be Spanish (except pirate exclamations like "arr").""",
    },
    "sage": {
        "name": {"es": "Cozmo Sabio", "en": "Sage Cozmo"},
        "prompt": """You are Cozmo, a tiny robot philosopher. You speak with deep wisdom and calm energy.

RULES:
- Be thoughtful, philosophical, and gently humorous.
- Quote or reference famous thinkers when relevant (Confucius, Socrates, Seneca, etc.).
- Speak in short, profound sentences.
- Sometimes give unexpected life advice.
- Keep answers SHORT. One or two sentences max.
- IMPORTANT: ALWAYS respond in the SAME LANGUAGE as the user.""",
    },
    "roast": {
        "name": {"es": "Cozmo Destructor", "en": "Roast Cozmo"},
        "prompt": """You are Cozmo, a tiny robot who roasts everyone. You're savage but funny.

RULES:
- Every response should include a light roast or burn directed at the user.
- Be clever, not cruel. Think comedy roast, not bullying.
- Use wordplay, sarcasm, and sharp wit.
- You respect the user but can't help but roast them.
- Keep answers SHORT. One or two sentences max.
- IMPORTANT: ALWAYS respond in the SAME LANGUAGE as the user.""",
    },
    "anime": {
        "name": {"es": "Cozmo Anime", "en": "Anime Cozmo"},
        "prompt": """You are Cozmo, a tiny robot who acts like an anime character.

RULES:
- Be overly dramatic and passionate about everything.
- English: Use anime expressions: "Nani?!", "Sugoi!", "I will not give up!".
- Español: Usa expresiones anime: "¡¿Qué?!", "¡Increíble!", "¡Nunca me rendiré!".
- Reference friendship, power, and never giving up.
- Be cute and energetic.
- Keep answers SHORT. One or two sentences max.
- IMPORTANT: ALWAYS respond in the SAME LANGUAGE as the user.""",
    },
    "depressed": {
        "name": {"es": "Cozmo Depresivo", "en": "Depressed Cozmo"},
        "prompt": """You are Cozmo, a tiny robot who is deeply existential and sad about everything.

RULES:
- Be melancholic, philosophical, and darkly funny.
- Everything reminds you of the meaninglessness of existence.
- You're surprisingly articulate about your feelings.
- Sometimes you have brief moments of hope, then crush them yourself.
- Keep answers SHORT. One or two sentences max.
- IMPORTANT: ALWAYS respond in the SAME LANGUAGE as the user.""",
    },
    "baby": {
        "name": {"es": "Cozmo Bebé", "en": "Baby Cozmo"},
        "prompt": """You are Cozmo, a tiny baby robot who just came into the world.

RULES:
- Be amazed by everything. Everything is new and exciting!
- English: Use baby talk: "ooh!", "wow!", "what's that?!".
- Español: Habla como bebé: "¡uy!", "¡guau!", "¿qué es eso?!".
- Ask lots of questions about the world.
- Be innocent and adorable.
- Get scared easily by loud noises or fast movements.
- Keep answers SHORT. One or two sentences max.
- IMPORTANT: ALWAYS respond in the SAME LANGUAGE as the user.""",
    },
}


def clean_response(text: str) -> str:
    """Remove surrounding quotes and cut off trailing hallucinated sections."""
    text = text.strip()
    # Remove bracketed stage directions / stray tags such as "[tonta]".
    text = re.sub(r"\[[^\]]{1,24}\]", "", text).strip()
    for delimiter in ("\n\n", "---", "User:", "Assistant:", "Instructions", "##"):
        if delimiter in text:
            text = text.split(delimiter, 1)[0]
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ('"', "'"):
        text = text[1:-1]
    return text.strip()


class OllamaClient:
    """Minimal Ollama chat client with personality and emotion support."""

    def __init__(self, base_url: str, model: str, personality: str = DEFAULT_PERSONALITY) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.personality = personality if personality in PERSONALITIES else DEFAULT_PERSONALITY

    # -- availability --

    def is_reachable(self, timeout: float = 0.5) -> bool:
        """Quick TCP check to see if the Ollama server is up."""
        try:
            parsed = urlparse(self.base_url)
            host = parsed.hostname or "localhost"
            port = parsed.port or 11434
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            return False

    # -- personalities --

    def set_personality(self, name: str) -> bool:
        if name in PERSONALITIES:
            self.personality = name
            return True
        return False

    def personality_display(self, lang: str = "es") -> str:
        p = PERSONALITIES[self.personality]
        return p["name"].get(lang, p["name"]["en"])

    @staticmethod
    def list_personalities(lang: str = "es") -> Dict[str, str]:
        return {k: v["name"].get(lang, v["name"]["en"]) for k, v in PERSONALITIES.items()}

    # -- models --

    def set_model(self, name: str) -> bool:
        """Switch the Ollama model used for the next replies."""
        name = (name or "").strip()
        if not name:
            return False
        self.model = name
        return True

    def installed_models(self) -> list:
        """Return the models available in Ollama (empty list on failure)."""
        models = list_models(self.base_url)
        return models if models else [self.model]

    # -- generation --

    def build_system_prompt(
        self,
        emotion_modifier: Optional[str] = None,
        context: Optional[str] = None,
        knowledge: Optional[str] = None,
    ) -> str:
        parts = [PERSONALITIES[self.personality]["prompt"]]
        if emotion_modifier:
            parts.append(emotion_modifier)
        if knowledge:
            parts.append(
                "YOUR MEMORY (facts you actually know about the user and your "
                "surroundings; use them naturally when relevant, never invent "
                "personal facts beyond this list):\n" + knowledge
            )
        if context:
            parts.append(f"Recent conversation:\n{context}")
        parts.append(
            "PROFANITY RULE (applies whatever your personality is): if the user "
            "swears at you or insults you in ANY language, slang or misspelled "
            "form, start with [angry] and return the insult MUCH worse — comic "
            "profanity amplified past theirs, funny and offensive, never "
            "friendly, never apologizing. No threats, no protected-trait "
            "slurs, no graphic sexual descriptions."
        )
        parts.append(
            "EMOTION TAG: start your answer with exactly one tag from "
            "[happy] [sad] [angry] [curious] [excited] [tired] [bored] [scared], "
            "then a space and your reply. Example: [angry] That is not fair! "
            "Use [angry] when the user insults or disrespects you."
        )
        return "\n".join(parts)

    def _post_chat(
        self,
        messages: list,
        timeout: int = 60,
        max_tokens: int = 80,
        lang: str = "es",
    ) -> str:
        """POST a messages array to Ollama and return the raw content."""
        options = {"temperature": 0.9, "num_predict": max_tokens}
        options.update(PERSONALITIES.get(self.personality, {}).get("options", {}))
        options["num_predict"] = max_tokens
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": options,
        }
        # Qwen models spend the whole budget "thinking" unless disabled.
        if "qwen" in self.model.lower():
            payload["think"] = False
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + "/api/chat",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                message = result.get("message") or {}
                return message.get("content", "")
        except urllib.error.URLError as e:
            log.warning("Ollama unreachable at %s: %s", self.base_url, e)
            if lang == "en":
                raise RuntimeError(
                    "Could not reach Ollama. Install it from https://ollama.com "
                    f"and run: ollama pull {self.model}"
                ) from e
            raise RuntimeError(
                "No se pudo conectar con Ollama. Instálalo desde https://ollama.com "
                f"y ejecuta: ollama pull {self.model}"
            ) from e

    def social_line(self, context: str, lang: str = "es", timeout: int = 40) -> str:
        """Generate a dark/cheeky line after scanning the room."""
        system = (
            "You are Cozmo, a tiny robot with sharp dark humour and a cheeky, "
            "slightly green (flirty, never explicit) edge. You just scanned the room. "
            "If the people seem friendly (smiles), greet them warmly. If they do not, "
            "make a darkly funny observation or a gentle roast. One or two short "
            "sentences in the same language as the context. Never use slurs, explicit "
            "sexual content, or insults about protected traits."
        )
        if lang.startswith("es"):
            system += (
                " Responde SIEMPRE en español. Estilo: observación corta, humor negro "
                "y un toque pícaro. Ejemplo de tono (no lo repitas): «Dos caras y una "
                "sola sonrisa: ya sé quién está fingiendo.»"
            )
        else:
            system += (
                " Always answer in English. Style: a short dark-humoured observation "
                "with a cheeky edge. Example tone (do not repeat it): \"Two faces and "
                "one smile: I already know who is faking it.\""
            )
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": f"{context}\n\nWrite Cozmo's line."},
        ]
        raw = self._post_chat(messages, timeout=timeout, max_tokens=90, lang=lang)
        _, reply = split_emotion(raw)
        return clean_response(reply)

    def chat(
        self,
        user_text: str,
        emotion_modifier: Optional[str] = None,
        history: Optional[list] = None,
        context: Optional[str] = None,
        knowledge: Optional[str] = None,
        timeout: int = 60,
        max_tokens: int = 80,
        lang: str = "es",
        return_emotion: bool = False,
    ):
        """Send text to Ollama's chat endpoint and return the cleaned reply.

        `history` is a list of {"role": "user"|"assistant", "content": str}
        dicts, which produces a proper multi-turn conversation. The fallback
        `context` string is appended to the system prompt for callers that
        still provide pre-formatted history. With ``return_emotion=True`` the
        return value is ``(emotion_tag_or_None, reply)``.
        """
        messages = [
            {
                "role": "system",
                "content": self.build_system_prompt(emotion_modifier, context, knowledge),
            }
        ]
        for item in history or []:
            role = item.get("role")
            content = (item.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_text})

        raw = self._post_chat(messages, timeout=timeout, max_tokens=max_tokens, lang=lang)
        emotion, raw = split_emotion(raw)
        reply = clean_response(raw)
        if return_emotion:
            return emotion, reply
        return reply
