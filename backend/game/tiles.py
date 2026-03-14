"""Gestion des tuiles (lettres) du Scrabble français."""
import random
from typing import Optional


# Distribution des lettres au Scrabble français
# (lettre, valeur, quantité)
FRENCH_TILES: list[tuple[str, int, int]] = [
    ("A", 1, 9),
    ("B", 3, 2),
    ("C", 3, 2),
    ("D", 2, 3),
    ("E", 1, 15),
    ("F", 4, 2),
    ("G", 2, 2),
    ("H", 4, 2),
    ("I", 1, 8),
    ("J", 8, 1),
    ("K", 10, 1),
    ("L", 1, 5),
    ("M", 2, 3),
    ("N", 1, 6),
    ("O", 1, 6),
    ("P", 3, 2),
    ("Q", 8, 1),
    ("R", 1, 6),
    ("S", 1, 6),
    ("T", 1, 6),
    ("U", 1, 6),
    ("V", 4, 2),
    ("W", 10, 1),
    ("X", 10, 1),
    ("Y", 10, 1),
    ("Z", 10, 1),
    ("?", 0, 2),  # Jokers (blanks)
]

# Valeurs par lettre
LETTER_VALUES: dict[str, int] = {letter: value for letter, value, _ in FRENCH_TILES}

RACK_SIZE = 7


class TileBag:
    """Sac de tuiles."""

    def __init__(self, seed: Optional[int] = None):
        self.tiles: list[str] = []
        self.rng = random.Random(seed)
        self._fill()

    def _fill(self):
        """Remplit le sac avec la distribution standard."""
        for letter, _, count in FRENCH_TILES:
            self.tiles.extend([letter] * count)
        self.rng.shuffle(self.tiles)

    def draw(self, count: int = 1) -> list[str]:
        """Pioche des tuiles."""
        drawn = []
        for _ in range(min(count, len(self.tiles))):
            drawn.append(self.tiles.pop())
        return drawn

    def remaining(self) -> int:
        return len(self.tiles)

    def return_tiles(self, tiles: list[str]):
        """Retourne des tuiles dans le sac (échange)."""
        self.tiles.extend(tiles)
        self.rng.shuffle(self.tiles)

    def is_empty(self) -> bool:
        return len(self.tiles) == 0


class Rack:
    """Chevalet d'un joueur (max 7 tuiles)."""

    def __init__(self):
        self.tiles: list[str] = []

    def add(self, tiles: list[str]):
        self.tiles.extend(tiles)

    def remove(self, tiles: list[str]) -> bool:
        """Retire des tuiles du rack. Retourne False si impossible."""
        temp = self.tiles.copy()
        for t in tiles:
            if t in temp:
                temp.remove(t)
            elif "?" in temp:
                # Joker peut remplacer n'importe quelle lettre
                temp.remove("?")
            else:
                return False
        self.tiles = temp
        return True

    def has_tiles(self, tiles: list[str]) -> bool:
        """Vérifie si le rack contient ces tuiles."""
        temp = self.tiles.copy()
        for t in tiles:
            if t in temp:
                temp.remove(t)
            elif "?" in temp:
                temp.remove("?")
            else:
                return False
        return True

    def count(self) -> int:
        return len(self.tiles)

    def to_list(self) -> list[str]:
        return self.tiles.copy()

    def to_display(self) -> str:
        """Pour affichage dans les prompts."""
        return " ".join(f"{t}({LETTER_VALUES.get(t, 0)})" for t in sorted(self.tiles))
