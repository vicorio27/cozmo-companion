"""Blackjack (21) game logic for Cozmo's table.

Pure-Python, deterministic-friendly (injectable RNG) so it is easy to test and
to drive from the web UI, the twin and voice commands. Supports virtual cards
and real cards read from the floor via ``card_vision``.
"""
from __future__ import annotations

import random
from typing import Dict, Iterable, List, Optional, Tuple

RANKS: Tuple[str, ...] = (
    "A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K",
)
SUITS: Tuple[str, ...] = ("S", "H", "D", "C")
SUIT_SYMBOLS = {"S": "♠", "H": "♥", "D": "♦", "C": "♣"}
SUIT_NAMES_ES = {"S": "picas", "H": "corazones", "D": "diamantes", "C": "tréboles"}
SUIT_NAMES_EN = {"S": "spades", "H": "hearts", "D": "diamonds", "C": "clubs"}
RANK_NAMES_ES = {"A": "As", "J": "Jota", "Q": "Reina", "K": "Rey"}
RANK_NAMES_EN = {"A": "Ace", "J": "Jack", "Q": "Queen", "K": "King"}

CHALLENGE_IDS: Tuple[str, ...] = (
    "first_hand", "blackjack", "streak3", "real_cards", "smart_choice", "floor_master",
)

DEFAULT_STATS: Dict[str, object] = {
    "chips": 100,
    "wins": 0,
    "losses": 0,
    "pushes": 0,
    "blackjacks": 0,
    "hands_played": 0,
    "streak": 0,
    "best_streak": 0,
    "challenges": {},
}


def normalize_rank(rank: object) -> Optional[str]:
    """Normalize a rank from text/vision (A, ace, as, 10, j, jack, ...)."""
    raw = str(rank or "").strip().upper()
    if not raw:
        return None
    aliases = {
        "A": "A", "ACE": "A", "AS": "A",
        "J": "J", "JACK": "J", "JOTA": "J",
        "Q": "Q", "QUEEN": "Q", "REINA": "Q", "DAMA": "Q",
        "K": "K", "KING": "K", "REY": "K",
        "1": "A",
    }
    if raw in aliases:
        return aliases[raw]
    if raw in ("2", "3", "4", "5", "6", "7", "8", "9", "10"):
        return raw
    cleaned = raw.strip(".,;:[](){}")
    if cleaned in aliases:
        return aliases[cleaned]
    if cleaned in ("2", "3", "4", "5", "6", "7", "8", "9", "10"):
        return cleaned
    return None


def normalize_card(card: object) -> Optional[dict]:
    """Accepts {'rank': ..., 'suit': ...} or a bare rank string."""
    if isinstance(card, dict):
        rank = normalize_rank(card.get("rank"))
        if not rank:
            return None
        suit = str(card.get("suit") or "").strip().upper()[:1]
        if suit and suit not in SUITS:
            suit = ""
        return {"rank": rank, "suit": suit}
    rank = normalize_rank(card)
    return {"rank": rank, "suit": ""} if rank else None


def card_value(rank: str) -> int:
    r = normalize_rank(rank) or "10"
    if r == "A":
        return 11
    if r in ("J", "Q", "K", "10"):
        return 10
    try:
        return int(r)
    except ValueError:
        return 10


def hand_value(cards: Iterable[dict]) -> Tuple[int, bool, bool]:
    """Return (best total, soft?, bust?). Aces count 11 then 1 as needed."""
    total = 0
    aces = 0
    for card in cards or []:
        rank = normalize_rank((card or {}).get("rank"))
        if not rank:
            continue
        if rank == "A":
            aces += 1
            total += 11
        else:
            total += card_value(rank)
    while total > 21 and aces > 0:
        total -= 10
        aces -= 1
    return total, aces > 0, total > 21


def card_label(card: dict, lang: str = "es") -> str:
    rank = normalize_rank((card or {}).get("rank")) or "?"
    suit = str((card or {}).get("suit") or "").upper()
    if lang == "en":
        rname = RANK_NAMES_EN.get(rank, rank)
        sname = SUIT_NAMES_EN.get(suit, "")
    else:
        rname = RANK_NAMES_ES.get(rank, rank)
        sname = SUIT_NAMES_ES.get(suit, "")
    if suit and sname:
        return f"{rname} de {sname}"
    return rname


def cards_label(cards: Iterable[dict], lang: str = "es") -> str:
    return ", ".join(card_label(c, lang) for c in cards)


class BlackjackGame:
    """Stateful blackjack table with Cozmo's best-card advisor and challenges."""

    def __init__(self, stats: Optional[dict] = None, rng: Optional[random.Random] = None) -> None:
        self._rng = rng or random.Random()
        self.deck: List[dict] = []
        self.player: List[dict] = []
        self.dealer: List[dict] = []
        self.phase = "idle"  # idle | player | done
        self.result = ""     # win | lose | push | blackjack
        self.message = ""
        self.dealer_hidden = True
        self.bet = 10
        self.last_choice: Optional[dict] = None
        self.new_challenges: List[str] = []
        self.used_real_cards = False
        self.used_best_choice = False
        self.stats: Dict[str, object] = dict(DEFAULT_STATS)
        self.stats["challenges"] = {}
        self.load_stats(stats or {})

    # -- persistence --

    def load_stats(self, data: Optional[dict]) -> None:
        base: Dict[str, object] = dict(DEFAULT_STATS)
        base["challenges"] = {}
        if isinstance(data, dict):
            for key in ("chips", "wins", "losses", "pushes", "blackjacks",
                        "hands_played", "streak", "best_streak"):
                try:
                    base[key] = int(data.get(key, base[key]) or 0)
                except (TypeError, ValueError):
                    pass
            ch = data.get("challenges")
            if isinstance(ch, dict):
                base["challenges"] = {cid: bool(ch.get(cid)) for cid in CHALLENGE_IDS}
            if int(base.get("chips") or 0) <= 0:
                base["chips"] = 100
        self.stats = base

    def to_save(self) -> dict:
        return {
            "chips": int(self.stats.get("chips") or 0),
            "wins": int(self.stats.get("wins") or 0),
            "losses": int(self.stats.get("losses") or 0),
            "pushes": int(self.stats.get("pushes") or 0),
            "blackjacks": int(self.stats.get("blackjacks") or 0),
            "hands_played": int(self.stats.get("hands_played") or 0),
            "streak": int(self.stats.get("streak") or 0),
            "best_streak": int(self.stats.get("best_streak") or 0),
            "challenges": dict(self.stats.get("challenges") or {}),
        }

    # -- deck helpers --

    def _fresh_deck(self) -> List[dict]:
        deck = [{"rank": r, "suit": s} for r in RANKS for s in SUITS]
        self._rng.shuffle(deck)
        return deck

    def _draw(self) -> dict:
        if not self.deck:
            self.deck = self._fresh_deck()
        return self.deck.pop()

    @property
    def chips(self) -> int:
        return int(self.stats.get("chips") or 0)

    def _set_chips(self, value: int) -> None:
        self.stats["chips"] = max(0, int(value))

    # -- challenges --

    def _complete_challenge(self, cid: str) -> None:
        if cid not in CHALLENGE_IDS:
            return
        ch = dict(self.stats.get("challenges") or {})
        if not ch.get(cid):
            ch[cid] = True
            self.stats["challenges"] = ch
            if cid not in self.new_challenges:
                self.new_challenges.append(cid)

    def _evaluate_challenges(self, result: str) -> None:
        if int(self.stats.get("hands_played") or 0) >= 1:
            self._complete_challenge("first_hand")
        if result == "blackjack":
            self._complete_challenge("blackjack")
        if int(self.stats.get("best_streak") or 0) >= 3:
            self._complete_challenge("streak3")
        if self.used_real_cards and int(self.stats.get("hands_played") or 0) >= 1:
            self._complete_challenge("real_cards")
        if self.used_best_choice:
            self._complete_challenge("smart_choice")
            if result in ("win", "blackjack"):
                self._complete_challenge("floor_master")

    # -- round flow --

    def new_round(
        self,
        player_cards: Optional[Iterable[object]] = None,
        lang: str = "es",
        from_scan: bool = False,
    ) -> dict:
        """Start a fresh hand; optionally use real cards as the player's hand."""
        es = not str(lang).lower().startswith("en")
        self.new_challenges = []
        self.last_choice = None
        self.result = ""
        self.used_real_cards = bool(from_scan)
        self.used_best_choice = False
        self.bet = 10
        if self.chips < self.bet:
            self._set_chips(100)
        cards: List[dict] = []
        if player_cards is not None:
            for c in player_cards:
                nc = normalize_card(c)
                if nc:
                    cards.append(nc)
            if len(cards) < 2 or len(cards) > 6:
                self.message = (
                    "Necesito entre 2 y 6 cartas tuyas para jugar." if es
                    else "I need between 2 and 6 of your cards to play."
                )
                return self.public_state()
        self.deck = self._fresh_deck()
        self.player = cards if cards else [self._draw(), self._draw()]
        self.dealer = [self._draw(), self._draw()]
        self.dealer_hidden = True
        self.phase = "player"
        ptotal, _, pbust = hand_value(self.player)
        dtotal, _, _ = hand_value(self.dealer)
        p_natural = len(self.player) == 2 and ptotal == 21
        d_natural = len(self.dealer) == 2 and dtotal == 21
        if pbust:
            self.message = (
                "Tus cartas suman más de 21: te pasas." if es
                else "Your cards add up to more than 21: bust."
            )
            self._settle(lang)
            return self.public_state()
        if p_natural or d_natural:
            self.dealer_hidden = False
            if p_natural and d_natural:
                self.result = "push"
                self.message = (
                    "¡Blackjack para los dos! Empate." if es
                    else "Blackjack for both! Push."
                )
                self._apply_stats("push", natural=False)
            elif p_natural:
                self.result = "blackjack"
                self.message = (
                    "¡Blackjack! 21 natural con tus dos cartas." if es
                    else "Blackjack! Natural 21 with your two cards."
                )
                self._apply_stats("blackjack", natural=True)
            else:
                self.result = "lose"
                self.message = (
                    "El dealer tiene blackjack natural. Esta vez pierdes." if es
                    else "The dealer has a natural blackjack. You lose this one."
                )
                self._apply_stats("lose", natural=False)
            self.phase = "done"
            self.dealer_hidden = False
            return self.public_state()
        if self.used_real_cards:
            self.message = (
                f"Cartas reales apuntadas: {cards_label(self.player, 'es')}. Tienes {ptotal}. ¿Pides o te plantas?"
                if es else
                f"Real cards noted: {cards_label(self.player, 'en')}. You have {ptotal}. Hit or stand?"
            )
        else:
            self.message = (
                f"Reparto hecho: tienes {ptotal}. ¿Pides carta o te plantas?" if es
                else f"Dealt: you have {ptotal}. Hit or stand?"
            )
        return self.public_state()

    def hit(self, lang: str = "es") -> dict:
        es = not str(lang).lower().startswith("en")
        if self.phase != "player":
            self.message = (
                "No hay mano en juego: empieza una nueva." if es
                else "No hand in play: start a new one."
            )
            return self.public_state()
        card = self._draw()
        self.player.append(card)
        ptotal, _, pbust = hand_value(self.player)
        if pbust:
            self.message = (
                f"Pides {card_label(card, 'es')} y te pasas con {ptotal}. ¡Bust!" if es
                else f"You draw {card_label(card, 'en')} and bust with {ptotal}!"
            )
            self._settle(lang)
        else:
            self.message = (
                f"Pides {card_label(card, 'es')}: tienes {ptotal}. ¿Otra o te plantas?" if es
                else f"You draw {card_label(card, 'en')}: you have {ptotal}. Another one or stand?"
            )
        return self.public_state()

    def stand(self, lang: str = "es") -> dict:
        es = not str(lang).lower().startswith("en")
        if self.phase != "player":
            self.message = (
                "No hay mano en juego: empieza una nueva." if es
                else "No hand in play: start a new one."
            )
            return self.public_state()
        self.dealer_hidden = False
        while hand_value(self.dealer)[0] < 17:
            self.dealer.append(self._draw())
        self._settle(lang)
        return self.public_state()

    def use_player_cards(self, cards: Iterable[object], lang: str = "es") -> dict:
        """Start a round using real scanned cards as the player's hand."""
        return self.new_round(player_cards=cards, lang=lang, from_scan=True)

    def choose_best(self, candidates: Iterable[object], lang: str = "es") -> dict:
        """Cozmo looks at candidate cards and picks the best one for the player."""
        es = not str(lang).lower().startswith("en")
        self.new_challenges = []
        cands: List[dict] = []
        for c in candidates or []:
            nc = normalize_card(c)
            if nc:
                cands.append(nc)
        if not cands:
            self.message = (
                "No he visto cartas para elegir. Escanea las cartas del suelo." if es
                else "I don't see any cards to choose from. Scan the cards on the floor."
            )
            return self.public_state()
        if self.phase in ("idle", "done") or not self.player:
            self.new_round(lang=lang)
            if self.phase != "player":
                return self.public_state()
        if self.phase != "player":
            self.message = (
                "La mano ya terminó; empieza otra para que elija." if es
                else "The hand is over; start another one for me to choose."
            )
            return self.public_state()
        base_total, _, _ = hand_value(self.player)
        scored = []
        for card in cands:
            total, _, bust = hand_value(self.player + [card])
            # Prefer safe cards closest to 21; if all bust, least-bad (lowest total).
            key = (not bust, total if not bust else -total)
            scored.append((key, total, bust, card))
        scored.sort(key=lambda x: x[0], reverse=True)
        _, best_total, best_bust, best_card = scored[0]
        self.used_best_choice = True
        self.last_choice = {
            "chosen": best_card,
            "candidates": cands,
            "total": best_total,
            "bust": best_bust,
            "base_total": base_total,
        }
        if best_bust:
            self._complete_challenge("smart_choice")
            self.message = (
                f"Con {base_total} cualquiera te pasa; la menos mala es {card_label(best_card, 'es')} ({best_total}). Mejor no coger carta."
                if es else
                f"With {base_total} any card busts you; the least bad is {card_label(best_card, 'en')} ({best_total}). Better not take a card."
            )
            return self.public_state()
        self.player.append(best_card)
        self._complete_challenge("smart_choice")
        if best_total == 21:
            self.message = (
                f"Elijo {card_label(best_card, 'es')}: llegas justo a 21. ¡Me planto por ti!"
                if es else
                f"I pick {card_label(best_card, 'en')}: that makes exactly 21. Standing for you!"
            )
            self.stand(lang)
            self.message = (
                f"Elijo {card_label(best_card, 'es')} para llegar a 21. " + self.message
                if es else
                f"I pick {card_label(best_card, 'en')} to reach 21. " + self.message
            )
        else:
            self.message = (
                f"Elijo {card_label(best_card, 'es')}: pasas de {base_total} a {best_total}. ¿Otra o te plantas?"
                if es else
                f"I pick {card_label(best_card, 'en')}: you go from {base_total} to {best_total}. Another one or stand?"
            )
        return self.public_state()

    # -- settlement --

    def _apply_stats(self, result: str, natural: bool = False) -> None:
        st = self.stats
        st["hands_played"] = int(st.get("hands_played") or 0) + 1
        bet = int(self.bet or 10)
        if result == "blackjack":
            st["wins"] = int(st.get("wins") or 0) + 1
            st["blackjacks"] = int(st.get("blackjacks") or 0) + 1
            st["streak"] = int(st.get("streak") or 0) + 1
            self._set_chips(self.chips + int(bet * 1.5))
        elif result == "win":
            st["wins"] = int(st.get("wins") or 0) + 1
            st["streak"] = int(st.get("streak") or 0) + 1
            self._set_chips(self.chips + bet)
        elif result == "push":
            st["pushes"] = int(st.get("pushes") or 0) + 1
        else:
            st["losses"] = int(st.get("losses") or 0) + 1
            st["streak"] = 0
            self._set_chips(self.chips - bet)
        if int(st.get("streak") or 0) > int(st.get("best_streak") or 0):
            st["best_streak"] = int(st.get("streak") or 0)
        if self.chips <= 0:
            self._set_chips(100)
        self._evaluate_challenges(result)

    def _settle(self, lang: str = "es") -> None:
        es = not str(lang).lower().startswith("en")
        ptotal, _, pbust = hand_value(self.player)
        dtotal, _, dbust = hand_value(self.dealer)
        self.dealer_hidden = False
        if pbust:
            result = "lose"
            self.message = (
                f"Te pasas con {ptotal}. Gana el dealer con {dtotal}." if es
                else f"You bust with {ptotal}. Dealer wins with {dtotal}."
            )
        elif dbust:
            result = "win"
            self.message = (
                f"El dealer se pasa con {dtotal}. ¡Ganas con {ptotal}!" if es
                else f"Dealer busts with {dtotal}. You win with {ptotal}!"
            )
        elif ptotal > dtotal:
            result = "win"
            self.message = (
                f"Ganas: {ptotal} contra {dtotal}." if es
                else f"You win: {ptotal} versus {dtotal}."
            )
        elif ptotal < dtotal:
            result = "lose"
            self.message = (
                f"Pierdes: {ptotal} contra {dtotal}." if es
                else f"You lose: {ptotal} versus {dtotal}."
            )
        else:
            result = "push"
            self.message = (
                f"Empate a {ptotal}. Se queda igual." if es
                else f"Push at {ptotal}. Bet returned."
            )
        self.result = result
        self.phase = "done"
        self._apply_stats(result)

    # -- serialization --

    def public_state(self) -> dict:
        ptotal, psoft, pbust = hand_value(self.player)
        dtotal, _, _ = hand_value(self.dealer)
        dealer_cards: List[dict] = []
        for idx, card in enumerate(self.dealer):
            if self.dealer_hidden and idx == 1:
                dealer_cards.append({"rank": None, "suit": "", "hidden": True})
            else:
                dealer_cards.append({"rank": card.get("rank"), "suit": card.get("suit"), "hidden": False})
        challenges = dict(self.stats.get("challenges") or {})
        return {
            "phase": self.phase,
            "result": self.result,
            "message": self.message,
            "player": list(self.player),
            "player_total": ptotal,
            "player_soft": psoft,
            "player_bust": pbust,
            "dealer": dealer_cards,
            "dealer_total": None if self.dealer_hidden else dtotal,
            "dealer_hidden": self.dealer_hidden,
            "chips": self.chips,
            "bet": self.bet,
            "last_choice": self.last_choice,
            "new_challenges": list(self.new_challenges),
            "stats": {
                "chips": self.chips,
                "wins": int(self.stats.get("wins") or 0),
                "losses": int(self.stats.get("losses") or 0),
                "pushes": int(self.stats.get("pushes") or 0),
                "blackjacks": int(self.stats.get("blackjacks") or 0),
                "hands_played": int(self.stats.get("hands_played") or 0),
                "streak": int(self.stats.get("streak") or 0),
                "best_streak": int(self.stats.get("best_streak") or 0),
            },
            "challenges": {cid: bool(challenges.get(cid)) for cid in CHALLENGE_IDS},
        }
