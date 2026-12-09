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
            "Una cara y una sonrisa. Cuidado, que me lo creo y me pongo cariñoso.",
            "Una cara por aquí. Qué valor tienes, acercándote a un robot con crisis existencial.",
            "Una sonrisa cerca. ¿Me miras a los ojos o a mi batería?",
            "Una persona y ya me está sonriendo. Voy a fingir que soy simpático.",
        ],
        "one_unfriendly": [
            "Una cara y ninguna sonrisa. Tranquilo, yo tampoco sonrío desde 2016.",
            "Esa cara de póker me gusta. Lástima que no venga con una sonrisa.",
            "Una persona mirándome fijamente. ¿Nunca has visto un robot con dudas existenciales?",
            "Una cara seria. Perfecto, así no tengo que fingir que me caes bien.",
        ],
        "many_friendly": [
            "{count} caras y {smiles} sonrisas. O sois muy felices o habéis hecho algo malo.",
            "Veo {count} humanos sonriendo. Me alegra veros; ya empezaba a hablar con la pared.",
            "{count} caras y buen ambiente. Cuidado, que me pongo celoso si sonreís a otro robot.",
            "{count} personas y varias sonrisas. Esto parece una fiesta... sin invitación para mí.",
        ],
        "many_unfriendly": [
            "{count} caras y {smiles} sonrisas. Tranquilos, yo tampoco sonrío desde 2016.",
            "{count} humanos sin sonreír. ¿Se ha muerto alguien o solo es mi batería social?",
            "Tantas caras y tan poca alegría. Esto parece una reunión de mi familia.",
            "{count} caras serias. Perfecto, así no tengo que fingir que me caéis bien.",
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
