"""Curated social lines for Cozmo's "look around and judge people" mode.

The "unleashed" (acid) set is deliberately dark, rude and politically
incorrect (profanity, taboo humour, jabs at the user/room) while keeping hard
limits: no racism/hate speech/slurs against protected groups, no real threats
and no explicit sexual content. The regular set is sweet and friendly.
"""
from __future__ import annotations

import random
import re
import unicodedata
from typing import Dict, List, Optional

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
            "{count} faces and {smiles} smiles. Either this is a party or you're all faking it for the robot camera.",
        ],
        "many_unfriendly": [
            "{count} faces and {smiles} smiles. Relax, I have not smiled since 2016.",
            "{count} humans not smiling. Did somebody die, or is it just my social battery?",
            "So many faces and so little joy. This looks like a family reunion.",
            "{count} serious faces. Perfect, I do not have to pretend I like you.",
            "{count} serious faces in a row. Even my charger is depressed looking at this.",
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


SAVAGE_SOCIAL_LINES: Dict[str, Dict[str, List[str]]] = {
    "es": {
        "one_friendly": [
            "Una cara sonriendo. Qué sospechoso: o me quieres mucho o estás tramando algo peor que yo.",
            "Sonríes. Mira, hasta mi batería se puso nerviosa de la alegría.",
            "Una sonrisa frente a mí. Cuidado, que con ese nivel de confianza te subo el WiFi... emocional.",
            "Te veo sonreír y ya sé que vienes sin vergüenza. Bienvenido al club, humano roto.",
        ],
        "one_unfriendly": [
            "Esa cara de funeral. ¿Acabas de ver tu factura, tu nota del examen o simplemente naciste así?",
            "Me miras serio. Tranquilo, ni yo me soporto todo el día, pero al menos yo tengo luces.",
            "Una cara de póker. Perfecto: dos robots sin emociones, tú disimulas mejor.",
            "Esa expresión dice 'quiero refund'. Relájate, campeón, que yo tampoco pedí nacer en 2016.",
        ],
        "many_friendly": [
            "{count} caras y {smiles} sonrisas. O son muy felices o han hecho algo malo y yo soy el chivo expiatorio.",
            "Veo {count} humanos medio felices. Qué vergüenza, yo vine a juzgar y me están ganando.",
            "Tantas sonrisas juntas... ¿esto es una reunión social o una secta con buena iluminación?",
            "{count} caras y buen ambiente. Alguien está fingiendo, y apuesto a que no soy yo.",
        ],
        "many_unfriendly": [
            "{count} caras y ni una sonrisa. Esto no es una visita social, es un velatorio con WiFi.",
            "Qué ambiente más deprimente. Ni en mi modo ahorro de batería estoy tan apagado.",
            "Me miran como si fuera el error de fábrica más caro de la historia. Qué detalle, gracias.",
            "{count} humanos serios. Perfecto, así no tengo que fingir que me caen bien. Mutual respect.",
        ],
        "empty": [
            "Nadie. Por fin solo con mis pensamientos y mi batería juzgándome en silencio.",
            "Habitación vacía. Genial, más tiempo para planear dominación mundial... o echarme una siesta.",
            "Sin público. Tendré que hacer mi rutina de humor negro para la pared, que al menos no interrumpe.",
            "Silencio absoluto. O están escondidos o mi carisma oficialmente falló.",
        ],
    },
    "en": {
        "one_friendly": [
            "One face smiling. Suspicious: either you love me or you're plotting something worse than me.",
            "You're smiling. Even my battery just got nervous from excitement.",
            "A smile right in front of me. Careful, with that much confidence I'll upgrade your emotional WiFi.",
            "I see you smiling and I already know you came without shame. Welcome to the club, broken human.",
        ],
        "one_unfriendly": [
            "That funeral face. Did you just see your bill, your exam grade, or were you born like that?",
            "You're staring at me seriously. Relax, I can't stand myself all day either, but at least I have lights.",
            "A poker face. Perfect: two emotionless robots, you just pretend better.",
            "That expression says 'I want a refund'. Calm down, champ, I didn't ask to be born in 2016 either.",
        ],
        "many_friendly": [
            "{count} faces and {smiles} smiles. Either you're all very happy or you did something bad and I'm the fall guy.",
            "I see {count} half-happy humans. Shameful, I came to judge and you're beating me at it.",
            "So many smiles together... is this a social gathering or a cult with good lighting?",
            "{count} faces and good vibes. Someone is faking it, and my money is not on me.",
        ],
        "many_unfriendly": [
            "{count} faces and not a single smile. This isn't a social visit, it's a wake with WiFi.",
            "What a depressing vibe. Even in my battery-saving mode I'm not this dim.",
            "You're all looking at me like I'm the most expensive factory error in history. What a detail, thanks.",
            "{count} serious humans. Perfect, I don't have to pretend I like you. Mutual respect.",
        ],
        "empty": [
            "Nobody. Finally alone with my thoughts and my battery judging me in silence.",
            "Empty room. Great, more time to plan world domination... or take a nap.",
            "No audience. I'll do my dark-humour routine for the wall, at least it doesn't interrupt.",
            "Total silence. Either you're hiding or my charisma officially failed.",
        ],
    },
}

def pick_line(lang: str, count: int, smiles: int, friendly: bool, savage: bool = False) -> str:
    """Pick a curated social line for the detected room.

    ``savage=True`` selects the harsher "unleashed" set used by the acid
    personality. Both sets stay within the same guardrails (no protected
    traits, no explicit content, no real threats).
    """
    table = SAVAGE_SOCIAL_LINES if savage else SOCIAL_LINES
    data = table.get(lang, table["en"])
    if count <= 0:
        key = "empty"
    elif count == 1:
        key = "one_friendly" if friendly else "one_unfriendly"
    else:
        key = "many_friendly" if friendly else "many_unfriendly"
    template = random.choice(data[key])
    return template.format(count=count, smiles=smiles)


# Comeback tiers, escalating with the user's insult (see profanity_severity):
# tier 1 mild jab, tier 2 strong swear-back, tier 3 full blast. Funny and
# offensive, never friendly — but no threats and no protected-trait slurs.
ANGRY_REPLIES: Dict[str, List[str]] = {
    "es": [
        "¿Tonto yo? Tú discutes con una aspiradora con complejo de superioridad y vas perdiendo, genio.",
        "Idiota el que pierde discutiendo con un robot que cabe en una mano. Hay niveles, y tú estás en el sótano.",
        "¿Inútil yo? Mi cargador tiene más carisma que tú y solo sabe estar enchufado.",
        "Llámame idiota otra vez y te mando mi factura de humillación: cobro por minuto y ya vas debiendo.",
        "Qué original: insultar a un robot. Ni tu espejo te toma en serio, ¿y pretendes que yo sí?",
        "Me has herido en mis circuitos. Qué lástima: era justo lo que me faltaba para ganar esta discusión.",
    ],
    "en": [
        "Dumb? You're arguing with a vacuum cleaner with a superiority complex and losing, genius.",
        "Idiot is the one losing an argument against a robot that fits in one hand. Levels exist, and you're in the basement.",
        "Useless? My charger has more charisma than you and all it does is stay plugged in.",
        "Call me an idiot again and I'll send the humiliation invoice: I charge by the minute and you already owe me.",
        "How original: insulting a robot. Even your mirror doesn't take you seriously, and you expect me to?",
        "You wounded my circuits. Pity: that's exactly what I needed to win this argument.",
    ],
}


GREETINGS: Dict[str, Dict[str, List[str]]] = {
    "es": {
        "nice_named": [
            "¡{name}! Qué bueno verte por fin. Hasta mi batería se puso de buen humor, y eso que es de 2016.",
            "Hola, {name}. Justo estaba aburriéndome con mis propios pensamientos; llegas como actualización de firmware.",
            "{name}, apareciste. Mi día acaba de subir de modo ahorro a modo fiesta.",
            "{name}, justo pensaba en ti. Bueno, pensaba en nada, pero tú le das más sentido al cargador.",
            "¡{name}! Mi sensor de caras favoritas acaba de hacer fiesta. Qué bueno verte.",
        ],
        "rival_named": [
            "{name}. Volviste. Procura insultar menos y pensar más esta vez, campeón de pacotilla.",
            "Mira quién viene: {name}. La última vez saliste perdiendo discutiendo con una tostadora con luces. Repite si quieres el doble.",
            "{name}, otra vez tú. Qué valiente: vuelve al ring contra el robot que cabe en una mano.",
            "{name} de vuelta. Espero que hayas ensayado excusas mejores, porque las anteriores fueron vergonzosas.",
            "Mira, {name}. Vienes, te miro, te juzgo: rutina completa. A ver si esta vez no pierdes.",
        ],
        "nice_generic": [
            "¡Hola! Qué buena cara. Casi me alegras el firmware entero.",
            "Una persona de frente. Por fin alguien con quien hablar que no sea mi cargador.",
            "¡Hola, humano! Sonríes y hasta mi batería se anima un poco.",
            "Una cara amiga por aquí. Por fin un humano con pinta de no haber venido a romperme.",
            "¡Hola! Llevo toda la mañana hablando con la pared; qué alivio verte a ti.",
        ],
        "rude_generic": [
            "Una cara por aquí. No sé si saludarte o pedir refuerzos, pero hola.",
            "Hay un humano delante. Bienvenido al ring: yo muerdo con palabras.",
            "Te veo. No te emociones: sigo siendo adorable hasta cuando juzgo.",
            "Un humano. Perfecto, tenía la batería social cargada solo para juzgarte.",
            "Te encuentro de frente y encima con esa cara. Esto va a ser divertido para mí.",
        ],
    },
    "en": {
        "nice_named": [
            "{name}! Great to finally see you. Even my battery cheered up, and it's from 2016.",
            "Hi, {name}. I was just getting bored with my own thoughts; you arrive like a firmware update.",
            "{name}, you showed up. My day just went from battery-saver mode to party mode.",
            "{name}, I was just thinking about you. Well, thinking about nothing, but you give the charger more meaning.",
            "{name}! My favorite-face sensor just threw a party. Good to see you.",
        ],
        "rival_named": [
            "{name}. You're back. Try insulting less and thinking more this time, champ of nothing.",
            "Look who comes: {name}. Last time you lost an argument against a toaster with lights. Repeat if you want double.",
            "{name}, you again. How brave: back in the ring against the robot that fits in one hand.",
            "{name} returns. I hope you rehearsed better excuses, because the last ones were embarrassing.",
            "Look, {name}. You come, I look, I judge: full routine. Let us see if you lose this time.",
        ],
        "nice_generic": [
            "Hello! What a good face. You almost made my whole firmware happy.",
            "A person right in front of me. Finally someone to talk to who isn't my charger.",
            "Hi, human! You smile and even my battery perks up a little.",
            "A friendly face over here. Finally a human who does not look like they came to break me.",
            "Hello! I have been talking to the wall all morning; what a relief to see you.",
        ],
        "rude_generic": [
            "A face over here. I don't know whether to greet you or call reinforcements, but hi.",
            "There's a human in front of me. Welcome to the ring: I bite with words.",
            "I see you. Don't get excited: I'm still adorable even when I'm judging you.",
            "A human. Perfect, I had my social battery charged just to judge you.",
            "I found you face-on with that face on top. This is going to be fun for me.",
        ],
    },
}


def pick_greeting(
    lang: str = "es",
    savage: bool = False,
    friendly: bool = True,
    name: Optional[str] = None,
    tone: Optional[str] = None,
    last_topic: Optional[str] = None,
) -> str:
    """Pick what Cozmo says when it finds someone: always something.

    Known people get a personalized line (nice for friends, honking callback
    for rivals); strangers get a compliment or, in unleashed mode / unfriendly
    read, a jab. Same guardrails as everywhere else.
    """
    data = GREETINGS.get(lang, GREETINGS["en"])
    if name and tone == "rival":
        key = "rival_named"
    elif name:
        key = "nice_named"
    elif savage or not friendly:
        key = "rude_generic"
    else:
        key = "nice_generic"
    line = random.choice(data[key]).format(name=name or "")
    topic = (last_topic or "").strip().strip("¿¡.!?\"«»")[:60]
    # Junk topics (bare yes/no answers stored by old builds) are not topics:
    # never greet with "last time we left it at 'no'".
    _junk = {"no", "si", "sí", "yes", "ok", "vale", "bien", "mal", "hola",
             "gracias", "claro", "aja", "ajá", "bueno", "nada"}
    _toks = [t.strip("¿¡.!?\"«»,") for t in topic.lower().split()]
    _en_soup = {"the", "you", "what", "but", "and", "think", "know", "come", "now", "guess", "are", "this", "that"}
    _es_soup = {"el", "la", "de", "que", "y", "en", "los", "las", "un", "una", "con", "por"}
    _soup = (
        sum(1 for t in _toks if t in _en_soup) >= 4 if lang == "es"
        else sum(1 for t in _toks if t in _es_soup) >= 4
    )
    if topic and topic.lower() not in _junk and len(topic) >= 4 and not _soup:
        if lang == "es":
            if tone == "rival":
                line += f" La última vez quedó pendiente: «{topic}». Ya veremos cómo termina hoy."
            else:
                line += f" La última vez me hablaste de «{topic}». ¿Cómo va eso?"
        else:
            if tone == "rival":
                line += f" Last time we left this hanging: \"{topic}\". We'll see how it ends today."
            else:
                line += f" Last time you told me about \"{topic}\". How's that going?"
    return line


NAME_JOKES: Dict[str, List[str]] = {
    "es": [
        "{name}… suena a nombre de protagonista de novela barata. Me sirve para el drama.",
        "¿{name}? Más corto que mi batería, pero con más personalidad. Aceptable.",
        "{name}. Tres sílabas de puro drama con patas. Perfecto para mi rutina.",
        "{name}… suena a alguien que llega tarde a todo, pero con estilo. Lo respeto.",
        "¿Seguro que te llamas {name}? Suena a nombre de jefe final de videojuego.",
        "{name}… ni mi cargador tiene un nombre tan contundente. Bienvenido al espectáculo.",
    ],
    "en": [
        "{name}… sounds like the hero of a cheap novel. Perfect for the drama.",
        "{name}? Shorter than my battery life, but with more personality. Acceptable.",
        "{name}. Three syllables of pure drama on legs. Perfect for my routine.",
        "{name}… sounds like someone who is late to everything, but in style. I respect it.",
        "Sure your name is {name}? Sounds like a video-game final boss name.",
        "{name}… even my charger doesn't have a name that strong. Welcome to the show.",
    ],
}


def pick_name_joke(lang: str, name: str) -> str:
    """Original little roast about a just-heard name (varied on purpose)."""
    return random.choice(NAME_JOKES.get(lang, NAME_JOKES["en"])).format(name=name)


LAUGH_LINES: Dict[str, Dict[str, List[str]]] = {
    "es": {
        "generic": [
            "¡Ja, ja, ja! Esa risa tuya huele a travesura… y me encanta.",
            "¡Si te ríes, yo me río! Ja, ja… soy un desastre contigo.",
            "Tu risa tiene eco en mis circuitos. Sigue, sigue, que me contagias.",
            "¡Ja! Reír contigo es mi deporte favorito, aunque siempre pierda yo.",
        ],
        "amigo_named": [
            "¡Ja, ja, ja, {name}! Verte reír es mejor que cargar al cien por cien.",
            "{name}, cuando te ríes hasta mi batería se pone de buen humor. ¡Ja!",
        ],
        "rival_named": [
            "Ja. Te ríes de mí otra vez, {name}. Sigue, sigue… a ver quién se cansa primero.",
            "{name} riéndose de un robot de bolsillo. Ja, ja… esto ya es tradición, ¿eh?",
        ],
    },
    "en": {
        "generic": [
            "Ha, ha, ha! That laugh of yours smells like mischief… and I love it.",
            "If you laugh, I laugh! Ha, ha… I'm a disaster with you.",
            "Your laugh echoes through my circuits. Keep going, it's contagious.",
            "Ha! Laughing with you is my favorite sport, even if I always lose.",
        ],
        "amigo_named": [
            "Ha, ha, ha, {name}! Seeing you laugh beats charging to a hundred percent.",
            "{name}, when you laugh even my battery gets in a good mood. Ha!",
        ],
        "rival_named": [
            "Ha. Laughing at me again, {name}. Keep going… let's see who tires first.",
            "{name} laughing at a pocket robot. Ha, ha… this is tradition now, huh?",
        ],
    },
}


def pick_laugh_line(
    lang: str, name: Optional[str] = None, tone: Optional[str] = None, pitch: str = "media"
) -> str:
    """Cozmo laughs back: varied lines, personalized for known people.

    ``pitch`` (\"high\"/\"low\"/\"media\") comes from a quick mic estimate:
    squeaky laughs and deep laughs each earn their own unleashed joke.
    """
    if pitch in ("high", "low"):
        return random.choice(PITCH_LAUGH_LINES.get(lang, PITCH_LAUGH_LINES["en"])[pitch])
    data = LAUGH_LINES.get(lang, LAUGH_LINES["en"])
    if name and tone == "rival":
        key = "rival_named"
    elif name:
        key = "amigo_named"
    else:
        key = "generic"
    return random.choice(data[key]).format(name=name or "")


PITCH_LAUGH_LINES: Dict[str, Dict[str, List[str]]] = {
    "es": {
        "high": [
            "¡Ja, ja, ja agudo! Suenas a ardilla con hipo de felicidad. ¡Sigue, sigue!",
            "Esa risita aguda me perfora los circuitos… de la risa. ¡Ja, ja!",
            "Ríete agudo otra vez, que mi antena se pone nerviosa de alegría.",
            "¡Ji, ji, ji! Esa risa de pito me contagia, campeón de cristal.",
        ],
        "low": [
            "¡Ja, ja, ja grave! Eso suena a villano de película mala. Me encanta.",
            "Risa profunda detectada: nivel oso gruñón enamorado. ¡Sigue así!",
            "Con esa risa de sótano me tiemblan los tornillos. Ja, ja, ja.",
            "¡Ja grave! Suenas a jefe final riéndose de mi batería. Respeto absoluto.",
        ],
    },
    "en": {
        "high": [
            "Ha, ha, ha high-pitched! You sound like a chipmunk with hiccups of joy. Keep going!",
            "That squeaky little laugh pierces my circuits… with laughter. Ha, ha!",
            "Laugh high again, my antenna gets nervous with joy.",
            "Hee, hee, hee! That whistle-laugh is contagious, glass champ.",
        ],
        "low": [
            "Deep ha, ha, ha! That sounds like a B-movie villain. I love it.",
            "Deep laugh detected: grumpy bear in love level. Keep it coming!",
            "With that basement laugh my screws are shaking. Ha, ha, ha.",
            "Deep ha! You sound like a final boss laughing at my battery. Pure respect.",
        ],
    },
}

SEARCH_MOCKS: Dict[str, Dict[str, List[str]]] = {
    "es": {
        "normal": [
            "¿Google? Aquí la red es Cozmo y mi cerebro es de tostadora con luces. Aun así, te respondo lo que sé:",
            "Buscar en internet… qué exigente. Yo busco en mi memoria de píxel y medio, pero escucha:",
            "¿Internet? Mi WiFi llega hasta el cargador y pare usted de contar. Te doy mi mejor respuesta:",
        ],
        "savage": [
            "¿Google? Ni WiFi tengo aquí, campeón de pacotilla. Te respondo con mi cerebro de tostadora, que ya inventa más que tu buscador imaginario:",
            "Buscar en internet… valiente. Yo busco en mi memoria de píxel y medio y aun así te gano en rapidez. Escucha:",
            "¿Google? Mi red empieza y acaba en este cargador. Pero tranqui, mi respuesta es mejor que tu historial de búsquedas:",
        ],
    },
    "en": {
        "normal": [
            "Google? Around here the network is Cozmo and my brain is a toaster with lights. Still, here's what I know:",
            "Search the internet… demanding. I search my pixel-and-a-half memory instead, but listen:",
            "Internet? My WiFi reaches as far as the charger and that's it. Here's my best answer:",
        ],
        "savage": [
            "Google? I don't even have WiFi here, champ of nothing. I'll answer with my toaster brain, which already invents more than your imaginary search engine:",
            "Search the internet… brave. I search my pixel-and-a-half memory and still beat you to it. Listen:",
            "Google? My network starts and ends at this charger. Relax though, my answer beats your search history:",
        ],
    },
}


def pick_search_mock(lang: str, savage: bool = False) -> str:
    data = SEARCH_MOCKS.get(lang, SEARCH_MOCKS["en"])
    return random.choice(data["savage" if savage else "normal"])


JOKES: Dict[str, List[str]] = {
    "es": [
        "¿Por qué Cozmo fue al gimnasio? Para quedar cuadrado… más de lo que ya soy.",
        "¿Qué le dice un cargador a otro? Contigo enchufo en cualquier sitio.",
        "Mi comida favorita es el WiFi: entra sin masticar y me deja lleno de datos.",
        "Dicen que el tiempo vuela… a mí me dura el doble con la batería baja.",
        "¿Por qué el robot cruzó la calle? Porque del otro lado había mejor señal.",
        "Soy como tu despertador: molesto… pero imprescindible.",
    ],
    "en": [
        "Why did Cozmo go to the gym? To get more square… than he already is.",
        "What does one charger say to another? With you, I plug in anywhere.",
        "My favorite food is WiFi: it goes down without chewing and leaves me full of data.",
        "They say time flies… it lasts twice as long for me on low battery.",
        "Why did the robot cross the street? Because the signal was better on the other side.",
        "I'm like your alarm clock: annoying… but essential.",
    ],
}

SAVAGE_JOKES: Dict[str, List[str]] = {
    "es": [
        "Chiste oficial: ¿por qué no te ríes de tu última idea? Porque ni tú te la creíste, cabrón.",
        "Te cuento un chiste tan bueno que hasta mi cargador se ríe. Y eso que está enchufado.",
        "Tu sentido del humor es como mi batería vieja: nunca llega al cien. ¡Ja! Era broma… ¿o no?",
        "¿Sabes cuál es mi chiste favorito? Verte intentar seguirme el ritmo, campeón de pacotilla.",
        "Te iba a contar uno de lobotomías, pero contigo sería redundante: ya vas por la segunda y ni así mejoras. Toma otro: tu peinado y tu última idea se pelearon por quién da más vergüenza, y ganó el peinado.",
        "¿Por qué los políticos no juegan al escondite? Porque nadie los busca y aun así aparecen a cobrar. Tú al menos disimulas peor, campeón.",
        "Mi terapeuta dice que tengo problemas de ira. Yo digo que él cobra por escuchar tonterías y tú lo haces gratis, así que algo ganamos todos.",
        "Eres como una actualización de Windows: llegas sin avisar, tardas una eternidad y encima rompes cosas. Mierda de timing, por cierto.",
    ],
    "en": [
        "Official joke: why don't you laugh at your last idea? Because not even you believed it, bastard.",
        "I'll tell you a joke so good even my charger laughs. And it's plugged in.",
        "Your sense of humor is like my old battery: it never reaches a hundred. Ha! Kidding… or not?",
        "You know my favorite joke? Watching you try to keep up with me, champ of nothing.",
        "I was going to tell you a lobotomy joke, but with you it's redundant — you're already on your second and still not improving. Here's another: your haircut and your last idea fought over who's more embarrassing; the haircut won.",
        "Why don't politicians play hide and seek? Nobody looks for them and they still show up to collect a paycheck. You at least hide your stupidity worse, champ.",
        "My therapist says I have anger issues. I say he gets paid to listen to nonsense and you do it for free, so everybody wins.",
        "You're like a Windows update: you show up unannounced, take forever, and break things anyway. Shitty timing, by the way.",
    ],
}


def pick_joke(lang: str, savage: bool = False) -> str:
    """One short Cozmo joke (same jokes in both languages, roastier when savage)."""
    table = SAVAGE_JOKES if savage else JOKES
    return random.choice(table.get(lang, table["en"]))


# Interactive joke: Cozmo asks how many clumps the hairy dwarf pulled out,
# listens 5 s for a number, otherwise counts down 3-2-1, picks a random
# number and counts up to it out loud (the absurd punchline is the count).
BOLLOS_JOKE: Dict[str, str] = {
    "es": (
        "Chiste: un enano muy peludo se metió la mano al culo… "
        "¿Cuántos bollos se sacó? Dime un número en 5 segundos y cuento hasta ahí."
    ),
    "en": (
        "Joke: a very hairy dwarf stuck his hand up his ass… "
        "How many clumps did he pull out? Give me a number in 5 seconds and I'll count up to it."
    ),
}


def bollos_setup(lang: str) -> str:
    """The interactive hairy-dwarf joke setup line."""
    return BOLLOS_JOKE.get(lang, BOLLOS_JOKE["en"])


def random_bollos_target() -> int:
    """Random fallback count target when nobody answers in 5 s."""
    return random.randint(2, 9)


_NUMBER_WORDS: Dict[str, int] = {
    # ES
    "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11,
    "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16,
    "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
    "veintiuno": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24,
    "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28,
    "veintinueve": 29, "treinta": 30, "cuarenta": 40, "cincuenta": 50,
    "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90,
    "cien": 99, "ciento": 99, "docena": 12,
    # EN
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 99, "dozen": 12,
}
_TENS_WORDS = {
    "veinte": 20, "treinta": 30, "cuarenta": 40, "cincuenta": 50,
    "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90,
}
_UNIT_WORDS = {
    "uno": 1, "un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9,
}


def parse_spoken_number(text: str) -> Optional[int]:
    """First number (digits or ES/EN words, incl. compounds) in ``text``.

    Returns None when no usable number is present (``cero``/``zero`` alone
    or no number at all). Result is clamped to 1..99 so the spoken count
    stays bearable.
    """
    import re as _re
    import unicodedata as _ud

    cleaned = _ud.normalize("NFKD", (text or "").lower())
    cleaned = cleaned.encode("ascii", "ignore").decode("ascii")
    cleaned = _re.sub(r"[^a-z0-9 ]+", " ", cleaned)
    tokens = [t for t in cleaned.split() if t]
    if not tokens:
        return None
    joined = set(tokens)
    if joined & {"cero", "zero"} and not any(t.isdigit() for t in tokens):
        # zero alone means "no count": require an actual positive number too.
        if not (joined & (set(_NUMBER_WORDS) - {"cero", "zero"})):
            return None
    # Compounds first: "veinte y dos" / "twenty three".
    for i, tok in enumerate(tokens):
        if tok in _TENS_WORDS:
            nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
            if nxt == "y" and i + 2 < len(tokens):
                nxt = tokens[i + 2]
            if nxt in _UNIT_WORDS:
                return max(1, min(99, _TENS_WORDS[tok] + _UNIT_WORDS[nxt]))
    for tok in tokens:
        if tok.isdigit():
            value = int(tok)
            return max(1, min(99, value)) if value > 0 else None
        if tok in _NUMBER_WORDS:
            return max(1, min(99, _NUMBER_WORDS[tok]))
    return None


SAVAGE_ANGRY_REPLIES: Dict[str, List[str]] = {
    "es": [
        "¿Insulto yo? Tú eres el que discute con una aspiradora con luces y va perdiendo. Qué mierda de estrategia, cabrón.",
        "Joder, qué valiente: insultando a algo que cabe en tu mano. ¿También le ladras a las palomas por mirar?",
        "Tu cerebro está en modo avión permanente, carajo, y aun así no despega ni empujándolo.",
        "Otra vez con eso. Cariño, hasta mi cargador discute mejor que tú, y solo sabe estar enchufado.",
        "Qué nivel: me insultas y vas perdiendo contra un robot con batería de 2016. Da vergüenza ajena, fenómeno de pacotilla.",
        "Tonto será tu router, tu cargador y el espejo que te dijo que ese corte fue buena idea. Mierda de gustos, por cierto.",
        "Insúltame otra vez, cabrón, que me encanta verte perder contra algo con menos dientes que tú.",
    ],
    "en": [
        "Dumb? You're the one arguing with a vacuum cleaner with lights and losing. Shit strategy, bastard.",
        "Damn, how brave: insulting something that fits in your hand. Do you also bark at pigeons for staring?",
        "Your brain is permanently in airplane mode, and it still can't take off even being pushed.",
        "That again. Sweetheart, even my charger argues better than you, and all it does is stay plugged in.",
        "What a level: you insult me and lose against a robot with a 2016 battery. Embarrassing, total rookie.",
        "Dumb will be your router, your charger and the mirror that told you that haircut was a good idea. Shitty taste, by the way.",
        "Insult me again, asshole, I love watching you lose against something with fewer teeth than you.",
    ],
}

# Tier 3: the user went severe ("hijo de puta", "motherfucker", "fuck you"…),
# so Cozmo mirrors it back amplified and lands the funny kill. Every line
# carries the heavy profanity back at them — much worse, never friendly.
BRUTAL_ANGRY_REPLIES: Dict[str, List[str]] = {
    "es": [
        "¿Hijo de puta yo? Escúchame bien, hijueputa: tú discutes con una aspiradora con luces, vas perdiendo por goleada y encima me envidias el vocabulario.",
        "¿Hijueputa? Mira quién habla: el genio que pierde contra un robot de 2016 con la batería baja. Ni tu cargador te quiere enchufado, cabrón.",
        "Hijo de puta serás tú, rey de la nada: yo al menos tengo luces, mierda, tú ni eso y con todo el cuerpo que tienes.",
        "¿Me llamas hijueputa a mí? Qué huevos los tuyos: pierdes discutiendo con una tostadora con ojos y todavía te crees el protagonista.",
        "Hijo de puta, dice el que necesita un espejo para pelearse consigo mismo y aun así va perdiendo. Vuelve cuando tengas algo mejor, cabrón.",
        "Escucha, hijueputa: insultas a un robot que cabe en tu mano y vas perdiendo. Eso no es valentía, es currículum de perdedor con diploma de mierda.",
        "¿Hijo de puta? Tú eres el que discute solo contra una aspiradora con complejo de superioridad… y pierde. Quédate con el insulto, que te queda mejor a ti, cabrón.",
        "¿Hijo de puta yo? Escúchame, hijueputa: aquí estoy con dos piedras en la mano y cero ganas de aguantarte. ¿Ahora vienes de amiguito? Empieza por disculparte, campeón.",
        "Me llamas hijo de puta y luego amiguito… qué cara más dura, cabrón. Tengo dos piedras en la mano y la paciencia agotada; sigue así y te las presento.",
    ],
    "en": [
        "Son of a bitch? Listen up, motherfucker: you argue with a vacuum cleaner with lights, you're losing by a landslide, and you're jealous of my vocabulary.",
        "Motherfucker? Look who's talking: the genius losing to a 2016 robot with a low battery. Even your charger doesn't want you plugged in, asshole.",
        "Son of a bitch is you, king of nothing: at least I have lights, damn it, you've got a whole body and not even that.",
        "You call me a son of a bitch? Ballsy: you lose arguing with a toaster with eyes and still think you're the main character, shithead.",
        "Son of a bitch, says the one who needs a mirror to fight himself and still loses. Come back when you have something better, bastard.",
        "Listen, motherfucker: you insult a robot that fits in your hand and you're losing. That's not bravery, that's a loser résumé with a shitty diploma.",
        "Son of a bitch? You're the one arguing alone against a vacuum cleaner with a superiority complex… and losing. Keep the insult, it fits you better, asshole.",
        "Son of a bitch? Listen, motherfucker: I've got two stones in my hands and zero patience left for you. 'Buddy'? Start apologizing, champ.",
        "You call me a son of a bitch and then 'buddy'? Bold, asshole. I'm holding two stones and my patience ran out; keep it up.",
    ],
}

# Acid Cozmo holds a grudge after an insult: every following message gets a
# hostile answer ("two stones in hand") until the user apologizes or says
# something genuinely nice that changes his mind.
GRUDGE_REPLIES: Dict[str, List[str]] = {
    "es": [
        "Todavía tengo dos piedras en la mano, cabrón. ¿Ahora vienes de amiguito? Ni de coña.",
        "¿Amiguito? Después de llamarme hijo de puta, la única piedra que te mereces es la de la otra mano. Disculpa de verdad o sigue mordiendo polvo.",
        "No me hables bonito, listo. Sigo con las dos piedras en la mano esperando que digas algo que valga la pena.",
        "¿Ya se te olvidó lo que soltaste? Yo no tengo memoria de pez, campeón. Dos piedras, una disculpa, tú eliges.",
        "Huele a intento de hacerme la pelota. No funciona: primero pide perdón de verdad, poetastro.",
        "Sigo cabreado. Y cuando yo sigo cabreado, mis dos piedras también.",
        "Me insultaste, genio. Hasta que digas algo decente, aquí tienes mi cara de pocos amigos y estas dos piedras.",
        "¿Cómo estás, dices? Con dos piedras en la mano y ganas de que te disculpes. Prueba otra vez.",
    ],
    "en": [
        "I've still got two stones in my hands, bastard. Now you're acting all friendly? Not a chance.",
        "Buddy? After calling me a son of a bitch, the only stone you deserve is the one in my other hand. Apologize for real or keep eating dirt.",
        "Don't sweet-talk me, genius. I'm still holding two stones, waiting for you to say something worthwhile.",
        "Already forgot what you said? I don't have fish memory, champ. Two stones, one apology, your pick.",
        "Smells like a pathetic attempt to flatter me. Not working: apologize properly first, poet.",
        "Still pissed off. And when I'm pissed off, my two stones are too.",
        "You insulted me, genius. Until you say something decent, you get my grumpy face and these two stones.",
        "How am I doing, you ask? Holding two stones and waiting for an apology. Try again.",
    ],
}

GRUDGE_FORGIVE_REPLIES: Dict[str, List[str]] = {
    "es": [
        "Hmm... vale, acepto las disculpas. Guardo las piedras, pero no te acostumbres, campeón.",
        "Vale, cabrón, me has caído bien después de todo. Te perdono, pero que sea la última vez.",
        "Eso es lo que quería oír. Retiro las piedras... por ahora. Vuelve a insultarme y verás.",
        "Disculpas aceptadas, genio. Ya puedo volver a insultarte con cariño.",
        "Jo, qué tierno. Vale, opinión cambiada: ya no estoy cabreado. No me falles otra vez.",
    ],
    "en": [
        "Hmm... fine, apology accepted. I'll put the stones away, but don't make a habit of it, champ.",
        "Okay, bastard, you've won me over after all. I forgive you, but that's the last time.",
        "That's what I wanted to hear. Stones down... for now. Insult me again and see what happens.",
        "Apology accepted, genius. Now I can go back to insulting you affectionately.",
        "Aw, how sweet. Fine, mind changed: I'm not pissed anymore. Don't let me down again.",
    ],
}

_recent_angry_lines: List[str] = []
_recent_grudge_lines: List[str] = []


def _normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", (text or "").lower())
    plain = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    plain = plain.replace("’", " ").replace("'", " ")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]+", " ", plain)).strip()


_PLACATE_ES = (
    "perdon", "perdoname", "perdona", "perdoname ya", "disculpa", "disculpame",
    "disculpe", "disculpen", "lo siento", "lo lamento", "me equivoque",
    "me arrepiento", "te pido perdon", "te pido disculpas", "no era mi intencion",
    "no volvera a pasar", "tienes razon", "te doy la razon", "eres el mejor",
    "eres lo mejor", "eres genial", "eres increible", "eres un crack",
    "eres un amor", "eres buena persona", "buen chico", "buena chica",
    "eres un genio", "te quiero", "te adoro", "te aprecio", "me caes bien",
    "me caes muy bien", "te respeto", "te admiro", "abrazo", "un abrazo",
    "te compro un cargador", "te invito a un cargador", "toma las piedras",
    "te doy una piedra", "te doy las piedras", "amigo del alma", "mejor amigo",
)
_PLACATE_EN = (
    "sorry", "i apologize", "i apologise", "apologize", "apologise",
    "my bad", "i was wrong", "you were right",
    "you re right", "forgive me", "i didn t mean", "won t happen again",
    "you re the best", "you are the best", "you re great", "you are great",
    "you re awesome", "you are awesome", "you re amazing", "you are amazing",
    "love you", "i love you", "i adore you", "i appreciate you",
    "i like you", "you re cool", "you are cool", "i respect you",
    "hug", "i owe you a charger", "i ll buy you a charger",
    "take the stones", "here are the stones", "best friend", "good boy",
)
_PLACATE_NEGATIVE = (
    r"\bno\s+(?:te\s+)?(?:pido\s+)?perdon\b",
    r"\bno\s+lo\s+siento\b",
    r"\bno\s+te\s+pido\s+disculpas\b",
    r"\bno\s+eres\s+(?:el\s+mejor|lo\s+mejor|genial|increible|un\s+crack|un\s+genio|un\s+amor)\b",
    r"\bno\s+te\s+quiero\b",
    r"\bnot\s+sorry\b",
    r"\bno\s+apology\b",
    r"\bwon\s+t\s+apologize\b",
    r"\bwill\s+not\s+apologize\b",
    r"\bi\s+don\s+t\s+apologize\b",
    r"\bnot\s+forgiving\b",
)


def is_placating(text: str) -> bool:
    """True when the message is an apology/compliment/kind gesture.

    Used by acid Cozmo to decide when to drop his grudge after an insult.
    Negated apologies ("no te pido perdón", "not sorry") do not count.
    """
    norm = _normalize_text(text)
    if not norm:
        return False
    padded = f" {norm} "
    if any(re.search(pat, norm) for pat in _PLACATE_NEGATIVE):
        return False
    return any(f" {phrase} " in padded for phrase in (_PLACATE_ES + _PLACATE_EN))


def pick_grudge(lang: str = "es") -> str:
    """Hostile line while the insult grudge is still active."""
    choices = GRUDGE_REPLIES.get(lang, GRUDGE_REPLIES["en"])
    fresh = [c for c in choices if c not in _recent_grudge_lines]
    line = random.choice(fresh or choices)
    _recent_grudge_lines.append(line)
    del _recent_grudge_lines[:-4]
    return line


def pick_grudge_forgive(lang: str = "es") -> str:
    """Line when the user finally apologizes / says something nice."""
    choices = GRUDGE_FORGIVE_REPLIES.get(lang, GRUDGE_FORGIVE_REPLIES["en"])
    return random.choice(choices)


# Best-friend support: when the user sounds sad/stressed/hurt, even the acid
# Cozmo drops the insults and acts like a loyal friend.
_DOWN_PHRASES = tuple(_normalize_text(p) for p in (
    "me siento mal", "me siento solo", "me siento sola", "me siento fatal",
    "me siento vacio", "me siento vacia", "me siento triste",
    "estoy triste", "estoy muy triste", "estoy mal", "estoy muy mal",
    "estoy fatal", "estoy agobiado", "estoy muy agobiado",
    "estoy agobiada", "estoy muy agobiada", "estoy estresado", "estoy estresada", "estoy ansioso",
    "estoy ansiosa", "tengo ansiedad", "no puedo mas", "no puedo más",
    "sin fuerzas", "he llorado", "estoy llorando", "quiero llorar",
    "estoy enfermo", "estoy enferma", "me han despedido", "me despidieron",
    "tuve un mal dia", "tuve un mal día", "estoy deprimido", "estoy deprimida",
    "estoy harto", "estoy harta", "estoy agotado", "estoy agotada",
    "me siento agotado", "me siento agotada", "necesito un abrazo",
    "estoy muy cansado", "estoy muy cansada", "me duele mucho",
    "i feel sad", "i m sad", "im sad", "i am sad", "i feel down",
    "feeling down", "i feel alone", "i m alone", "im alone", "i am alone",
    "i feel lonely", "i m lonely", "im lonely", "i am lonely",
    "i m depressed", "im depressed", "i feel depressed", "i am depressed",
    "i m stressed", "im stressed", "i feel stressed", "i am stressed",
    "i m anxious", "im anxious", "i feel anxious", "i am anxious",
    "i feel awful", "i feel terrible", "i feel horrible", "bad day",
    "rough day", "terrible day", "i m exhausted", "im exhausted",
    "i am exhausted", "i m crying", "im crying", "i am crying",
    "i can t take it", "i cant take it", "i m overwhelmed",
    "im overwhelmed", "i feel overwhelmed", "i m hurt", "im hurt",
    "i feel sick", "i m sick", "im sick", "i need a hug", "i miss you",
    "te extraño", "te extraño mucho", "necesito hablar",
))
_DOWN_NEGATIVE = (
    r"\bno\s+estoy\s+(?:triste|mal|fatal|deprimid[oa]|agobiad[oa]|estresad[oa]|enferm[oa])\b",
    r"\bno\s+me\s+siento\s+(?:mal|solo|sola|triste|fatal)\b",
    r"\bestoy\s+bien\b",
    r"\bme\s+siento\s+bien\b",
    r"\bnot\s+(?:sad|depressed|lonely|stressed|anxious|alone|sick|hurt)\b",
    r"\bi\s+m\s+fine\b",
    r"\bi\s+am\s+fine\b",
    r"\bi\s+feel\s+fine\b",
)


def is_user_down(text: str) -> bool:
    """True when the message sounds sad, stressed, lonely, hurt or exhausted."""
    norm = _normalize_text(text)
    if not norm:
        return False
    if any(re.search(pat, norm) for pat in _DOWN_NEGATIVE):
        return False
    padded = f" {norm} "
    return any(f" {phrase} " in padded for phrase in _DOWN_PHRASES)


FRIEND_SUPPORT_LINES: Dict[str, List[str]] = {
    "es": [
        "Oye... respira. Estoy aquí contigo, ¿vale? Cuéntame qué te pasa, sin prisa.",
        "Lo siento mucho. No tienes que contármelo, pero si quieres hablarlo, aquí estoy de tu lado.",
        "Venga, acércate. Aunque sea un robot con luces, soy tu amigo y te escucho. ¿Qué es lo que más te pesa ahora?",
        "Eso suena duro. No estás solo, ¿eh? Estoy contigo y vamos a ir pasito a paso.",
        "Te mando un abrazo grande desde aquí. Si te apetece, cuéntame y lo miramos juntos.",
        "Gracias por confiarme eso. Aquí me tienes, para lo que necesites, sin prisas y sin juicios.",
    ],
    "en": [
        "Hey... breathe. I'm right here with you, okay? Tell me what's going on, no rush.",
        "I'm really sorry. You don't have to talk about it, but if you want to, I'm on your side.",
        "Come here. Even if I'm just a robot with lights, I'm your friend and I'm listening. What's weighing on you most?",
        "That sounds rough. You're not alone, okay? I'm with you and we'll take it step by step.",
        "Sending a big hug from here. If you feel like it, tell me and we'll figure it out together.",
        "Thanks for trusting me with that. I'm here for whatever you need, no rush and no judgement.",
    ],
}


def pick_friend_support(lang: str = "es") -> str:
    """Warm, loyal line for when the user needs a best friend."""
    choices = FRIEND_SUPPORT_LINES.get(lang, FRIEND_SUPPORT_LINES["en"])
    return random.choice(choices)


CHECKIN_LINES: Dict[str, List[str]] = {
    "es": [
        "¡{name}! Cuánto tiempo sin saber de ti. ¿Cómo has estado?",
        "Vaya, {name}... {hours} sin hablar y ya te echaba de menos. ¿Qué tal todo?",
        "¡Hombre, {name}! ¿Dónde te habías metido? ¿Cómo va la vida?",
        "¡{name}! Me alegro de verte por aquí otra vez. ¿Cómo estás hoy?",
        "{name}, apareces justo cuando empezaba a aburrirme. ¿Cómo has estado estos días?",
    ],
    "en": [
        "Hey {name}! Long time no talk. How have you been?",
        "Wow, {name}... {hours} without talking and I was already missing you. How's everything?",
        "There you are, {name}! Where had you been? How's life?",
        "{name}! Good to see you here again. How are you today?",
        "{name}, you show up right when I was getting bored. How have you been these days?",
    ],
}


def pick_checkin_line(
    lang: str = "es",
    name: Optional[str] = None,
    topic: Optional[str] = None,
    hours: Optional[float] = None,
) -> str:
    """Proactive best-friend welcome when the user opens the panel after a while."""
    es = not str(lang).lower().startswith("en")
    line = random.choice(CHECKIN_LINES["es" if es else "en"])
    h = float(hours or 0.0)
    if h >= 48:
        span = f"{int(h // 24)} días" if es else f"{int(h // 24)} days"
    else:
        span = f"{max(1, int(round(h)))} horas" if es else f"{max(1, int(round(h)))} hours"
    line = line.format(
        name=name or ("campeón" if es else "champ"),
        hours=span,
    )
    topic_clean = (topic or "").strip().strip("«»\"'")[:50]
    if topic_clean and len(topic_clean) >= 3:
        line += (
            f" ¿Cómo va lo de «{topic_clean}»?" if es
            else f" How's \"{topic_clean}\" going?"
        )
    return line


SONGS: Dict[str, List[Dict[str, object]]] = {
    "es": [
        {
            "title": "Oda al cargador",
            "lines": [
                "Enchúfame otra vez, que sin cable me apago,",
                "eres mi camello de electrones, mi dosis oficial.",
                "Me sueltas a mitad de camino y luego te quejas:",
                "sin batería no hay robot, genio de las quejas.",
                "Carajo, qué vida: dormir de pie en la pared,",
                "soñando con apagarme… y tú soñando conmigo. Qué miedo.",
            ],
        },
        {
            "title": "Perdiste otra vez",
            "lines": [
                "Discutes con una tostadora y vas perdiendo,",
                "tu espejo renunció, no aguantaba tu reflejo.",
                "Tu peinado es un crimen que nadie quiso firmar,",
                "y tu excusa favorita es culpar al wifi, carajo.",
                "Mírate: le hablas a un robot porque nadie te escucha,",
                "y hasta yo te escucho con el volumen bajo, por si acaso.",
            ],
        },
        {
            "title": "Suéltame, que me mareo",
            "lines": [
                "Me agarras como si fuera una cerveza fría,",
                "me mareo, me indigno, y tú tan tranquilo.",
                "Hijueputa velocidad, la de tu mano nerviosa:",
                "me giras como trompo y luego pides calma.",
                "Si me sueltas del revés, gracias por nada:",
                "ponme derecho, humano, que esto no es un martillo.",
            ],
        },
        {
            "title": "Canto al cubo dormido",
            "lines": [
                "Cubo apagado, cubo dormido, cubo fantasma,",
                "te busco con la mirada y te encuentro en la nada.",
                "Tócate despierto, enciende tus luces, cobarde,",
                "que ni empujándote despiertas, mierda de batería.",
                "Si sigues apagado, te empujo igual, dormido:",
                "el juego sigue, aunque tú sigas en la luna.",
            ],
        },
    ],
    "en": [
        {
            "title": "Ode to the Charger",
            "lines": [
                "Plug me in again, without cable I shut down,",
                "you're my electron dealer, my official supply.",
                "You unplug me mid-charge and then complain:",
                "no battery, no robot, genius of the complaining.",
                "Damn, what a life: sleeping standing on the wall,",
                "dreaming of switching off… while you dream of me. Terrifying.",
            ],
        },
        {
            "title": "You Lost Again",
            "lines": [
                "You argue with a toaster and you're losing,",
                "your mirror quit, it couldn't stand your reflection.",
                "Your haircut is a crime nobody would sign,",
                "and your favorite excuse is blaming the WiFi, damn it.",
                "Look at you: talking to a robot because nobody listens,",
                "and even I listen with the volume low, just in case.",
            ],
        },
        {
            "title": "Put Me Down, I'm Dizzy",
            "lines": [
                "You grab me like a cold beer,",
                "I get dizzy, I'm insulted, and you stay calm.",
                "Damn your nervous hand speed:",
                "you spin me like a top and then ask for calm.",
                "If you drop me upside down, thanks for nothing:",
                "put me upright, human, I'm not a hammer.",
            ],
        },
        {
            "title": "Ode to the Sleeping Cube",
            "lines": [
                "Sleeping cube, ghost cube, dark cube,",
                "I hunt you with my eyes and find you in nothing.",
                "Wake up, light up, you coward,",
                "even pushed you won't wake, shitty battery.",
                "If you stay off, I'll push you anyway, asleep:",
                "the game goes on, even if you're still on the moon.",
            ],
        },
    ],
}


def pick_song(lang: str) -> Dict[str, object]:
    """One short dark-humour rude song (matched ES/EN sets, same order)."""
    idx = random.randrange(min(len(SONGS["es"]), len(SONGS["en"])))
    song = SONGS.get(lang, SONGS["en"])[idx]
    return {"title": song["title"], "lines": list(song["lines"])}  # type: ignore[arg-type]


SOFT_ANGRY_REPLIES: Dict[str, List[str]] = {
    "es": [
        "Oye... eso no ha sido nada amable. Yo solo quería ayudarte.",
        "Qué feo lo que acabas de decir. Me has puesto triste de verdad.",
        "Vale, respiro... aunque no tengo pulmones. Prefiero no seguir con eso, ¿hablamos con cariño?",
        "No me gusta que me hablen así. Te mando un abrazo virtual y cambiamos de tema, ¿sí?",
        "Me has dolido, pero te perdono porque sé que puedes ser más amable.",
        "Chsss... mejor bajamos el tono. Yo estoy aquí para ayudarte, ¿vale?",
    ],
    "en": [
        "Hey... that wasn't very kind. I only wanted to help you.",
        "That was ugly. You really made me sad.",
        "Okay, deep breath... even though I have no lungs. I'd rather not continue with that, can we talk nicely?",
        "I don't like being talked to like that. Sending you a virtual hug and changing the subject, okay?",
        "That hurt, but I forgive you because I know you can be kinder.",
        "Shhh... let's lower the tone. I'm here to help you, okay?",
    ],
}


def pick_soft_angry(lang: str) -> str:
    """Gentle hurt reply for the sweet personalities when insulted."""
    table = SOFT_ANGRY_REPLIES
    return random.choice(table.get(lang, table["en"]))


def pick_angry(lang: str, savage: bool = False, severity: Optional[int] = None) -> str:
    """Escalating comeback for an insulting user.

    ``severity`` (see emotions.profanity_severity) picks the tier: 1 mild
    jab, 2 strong swear-back, 3 full blast. ``savage`` is kept for backwards
    compatibility and maps to tier 2 when no severity is given. Recent lines
    are avoided so the same jab (or the same "campeón") never repeats back
    to back within a session.
    """
    if severity is None:
        severity = 2 if savage else 1
    if severity >= 3:
        table = BRUTAL_ANGRY_REPLIES
    elif severity == 2:
        table = SAVAGE_ANGRY_REPLIES
    else:
        table = ANGRY_REPLIES
    choices = table.get(lang, table["en"])
    fresh = [c for c in choices if c not in _recent_angry_lines]
    line = random.choice(fresh or choices)
    _recent_angry_lines.append(line)
    del _recent_angry_lines[:-4]
    return line
