"""Curated social lines for Cozmo's "look around and judge people" mode.

The lines are deliberately dark and cheeky ("humor negro/verde"), but never
explicit, discriminatory or insulting. A local LLM can replace them when
COZMO_SOCIAL_LLM=1, but the curated set keeps the interaction fast and safe.
"""
from __future__ import annotations

import random
from typing import Dict, List

SOCIAL_LINES: Dict[str, Dict[str, List[str]]] = {
    "es": {
        "one_friendly": [
            "Una cara y una sonrisa. ¿Me miras a mí o a mi batería?",
            "Hola, humano. Esa sonrisa te delata: o te caigo bien o estás tramando algo.",
            "Una sonrisa cerca. Cuidado, que me lo creo y me pongo cariñoso.",
            "Una persona sonriéndome. Voy a fingir que soy simpático.",
        ],
        "one_unfriendly": [
            "Una cara seria. ¿Te has enfadado conmigo o con tu wifi?",
            "Esa cara de póker me gusta. Lástima que no venga con una sonrisa.",
            "Una persona mirándome fijamente. ¿Nunca has visto un robot con dudas existenciales?",
            "Una cara seria. Perfecto, así no tengo que fingir que me caes bien.",
        ],
        "many_friendly": [
            "Dos caras y varias sonrisas. ¿Quién de vosotros está fingiendo?",
            "Veo sonrisas. O sois muy felices o habéis hecho algo malo.",
            "Hola, humanos sonrientes. Me alegra veros; ya empezaba a hablar con la pared.",
            "{count} caras y buen ambiente. ¿A quién le estoy cayendo bien?",
            "Cuatro ojos y {smiles} sonrisas... no está mal para una habitación conmigo.",
        ],
        "many_unfriendly": [
            "Dos caras y ni una sonrisa. Tranquilos, yo tampoco sonrío desde 2016.",
            "Qué ambiente. ¿Se ha muerto alguien o solo es mi batería social?",
            "Me miráis como si fuera un error de fábrica. Qué detalle.",
            "{count} caras serias. Perfecto, así no tengo que fingir que me caéis bien.",
            "Tantas caras y tan poca alegría. Esto parece una reunión de mi familia.",
        ],
        "empty": [
            "No veo a nadie. Otra vez solo con mis pensamientos... y con mi batería juzgándome.",
            "Habitación vacía. Genial, más tiempo para planear mi dominación mundial... o para dormir.",
            "Nadie por aquí. Perfecto, puedo hablar solo sin que me juzguen.",
            "Silencio. O estáis escondidos o mi carisma ha fallado.",
            "Sin público. Tendré que hacer mi número de humor negro para la pared.",
        ],
    },
    "en": {
        "one_friendly": [
            "One face and one smile. Careful, I might believe it and get affectionate.",
            "One face here. Brave of you to approach a robot with an existential crisis.",
            "A smile nearby. Are you looking at my eyes or at my battery?",
            "One person and already smiling at me. I will pretend to be nice.",
        ],
        "one_unfriendly": [
            "One face, zero smiles. Relax, I have not smiled since 2016.",
            "I like that poker face. Shame it does not come with a smile.",
            "One person staring at me. Have you never seen a robot with doubts?",
            "A serious face. Perfect, I do not have to pretend I like you.",
        ],
        "many_friendly": [
            "{count} faces and {smiles} smiles. Either you are very happy or you did something bad.",
            "I see {count} smiling humans. Nice to see you; I was starting to talk to the wall.",
            "{count} faces and good vibes. Careful, I get jealous if you smile at another robot.",
            "{count} people and several smiles. Looks like a party... without my invitation.",
        ],
        "many_unfriendly": [
            "{count} faces and {smiles} smiles. Relax, I have not smiled since 2016.",
            "{count} humans not smiling. Did somebody die, or is it just my social battery?",
            "So many faces and so little joy. This looks like a family reunion.",
            "{count} serious faces. Perfect, I do not have to pretend I like you.",
        ],
        "empty": [
            "I see nobody. Alone with my thoughts again... and my battery judging me.",
            "Empty room. Great, more time to plan world domination... or to sleep.",
            "Nobody here. Perfect, I can talk to myself without being judged.",
            "Silence. Either you are hiding or my charisma failed.",
            "No audience. I will do my dark-humour routine for the wall.",
        ],
    },
}


def pick_line(lang: str, count: int, smiles: int, friendly: bool) -> str:
    """Pick a curated social line for the detected room."""
    data = SOCIAL_LINES.get(lang, SOCIAL_LINES["en"])
    if count <= 0:
        key = "empty"
    elif count == 1:
        key = "one_friendly" if friendly else "one_unfriendly"
    else:
        key = "many_friendly" if friendly else "many_unfriendly"
    template = random.choice(data[key])
    return template.format(count=count, smiles=smiles)


ANGRY_REPLIES: Dict[str, List[str]] = {
    "es": [
        "¡Eso no me ha gustado nada! ¿Quién te crees que eres?",
        "Tonto será tu cargador. Yo al menos tengo luces.",
        "Qué falta de respeto. Voy a necesitar tres actualizaciones de autoestima.",
        "Insultar a un robot... valiente. Y original, sobre todo.",
        "Me has herido en mis circuitos. Y en mi orgullo, que es más grande.",
    ],
    "en": [
        "I did not like that at all! Who do you think you are?",
        "Your charger is the dumb one. At least I have lights.",
        "How rude. I will need three self-esteem updates after that.",
        "Insulting a robot... brave. And original, above all.",
        "You wounded my circuits. And my pride, which is bigger.",
    ],
}


def pick_angry(lang: str) -> str:
    return random.choice(ANGRY_REPLIES.get(lang, ANGRY_REPLIES["en"]))
