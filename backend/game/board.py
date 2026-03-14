"""Plateau de Scrabble 15x15 avec cases premium et logique de placement.

Cases premium standard du Scrabble français :
- TW (Triple Word) : mot compte triple
- DW (Double Word) : mot compte double
- TL (Triple Letter) : lettre compte triple
- DL (Double Letter) : lettre compte double
- ST (Star/Centre) : case départ, compte comme DW
"""
import copy
from typing import Optional

# Taille du plateau
BOARD_SIZE = 15

# Disposition des cases premium (quart supérieur-gauche, symétrie 4 axes)
# Format: (row, col) -> type
PREMIUM_MAP: dict[tuple[int, int], str] = {}

# Triple Word (rouge)
_TW = [(0, 0), (0, 7), (7, 0)]
# Double Word (rose)
_DW = [(1, 1), (2, 2), (3, 3), (4, 4), (7, 7)]
# Triple Letter (bleu foncé)
_TL = [(1, 5), (5, 1), (5, 5)]
# Double Letter (bleu clair)
_DL = [(0, 3), (2, 6), (3, 0), (3, 7), (6, 2), (6, 6)]

def _mirror_positions(positions: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Produit les 4 symétries d'une liste de positions."""
    result = set()
    for r, c in positions:
        result.add((r, c))
        result.add((r, 14 - c))
        result.add((14 - r, c))
        result.add((14 - r, 14 - c))
    return list(result)

for pos in _mirror_positions(_TW):
    PREMIUM_MAP[pos] = "TW"
for pos in _mirror_positions(_DW):
    if pos != (7, 7):
        PREMIUM_MAP[pos] = "DW"
for pos in _mirror_positions(_TL):
    PREMIUM_MAP[pos] = "TL"
for pos in _mirror_positions(_DL):
    PREMIUM_MAP[pos] = "DL"

# Case étoile au centre
PREMIUM_MAP[(7, 7)] = "ST"


class Cell:
    """Une case du plateau."""
    __slots__ = ("letter", "value", "premium", "is_blank", "just_placed")

    def __init__(self, premium: str = ""):
        self.letter: str = ""          # Lettre placée (A-Z)
        self.value: int = 0            # Valeur de la tuile
        self.premium: str = premium    # "", "DL", "TL", "DW", "TW", "ST"
        self.is_blank: bool = False    # Joker utilisé comme cette lettre
        self.just_placed: bool = False # Tuile vient d'être placée ce tour

    def is_empty(self) -> bool:
        return self.letter == ""

    def to_dict(self) -> dict:
        d = {"premium": self.premium}
        if self.letter:
            d["letter"] = self.letter
            d["value"] = self.value
            d["is_blank"] = self.is_blank
            d["just_placed"] = self.just_placed
        return d


class Board:
    """Plateau de Scrabble 15x15."""

    def __init__(self):
        self.grid: list[list[Cell]] = [
            [Cell(PREMIUM_MAP.get((r, c), "")) for c in range(BOARD_SIZE)]
            for r in range(BOARD_SIZE)
        ]
        self.is_first_move: bool = True

    def get_cell(self, row: int, col: int) -> Optional[Cell]:
        if 0 <= row < BOARD_SIZE and 0 <= col < BOARD_SIZE:
            return self.grid[row][col]
        return None

    def is_empty(self, row: int, col: int) -> bool:
        cell = self.get_cell(row, col)
        return cell is not None and cell.is_empty()

    def has_letter(self, row: int, col: int) -> bool:
        cell = self.get_cell(row, col)
        return cell is not None and not cell.is_empty()

    def place_tile(self, row: int, col: int, letter: str, value: int, is_blank: bool = False):
        cell = self.get_cell(row, col)
        if cell and cell.is_empty():
            cell.letter = letter.upper()
            cell.value = 0 if is_blank else value
            cell.is_blank = is_blank
            cell.just_placed = True

    def confirm_placement(self):
        """Confirme le placement : les tuiles ne sont plus 'just_placed'."""
        for row in self.grid:
            for cell in row:
                cell.just_placed = False
        self.is_first_move = False

    def clear_just_placed(self):
        """Retire les tuiles marquées just_placed (annulation)."""
        for row in self.grid:
            for cell in row:
                if cell.just_placed:
                    cell.letter = ""
                    cell.value = 0
                    cell.is_blank = False
                    cell.just_placed = False

    def get_word_at(self, row: int, col: int, direction: str) -> list[tuple[int, int, Cell]]:
        """Récupère le mot complet passant par (row, col) dans la direction donnée."""
        dr, dc = (0, 1) if direction == "H" else (1, 0)

        # Reculer au début du mot
        r, c = row, col
        while 0 <= r - dr < BOARD_SIZE and 0 <= c - dc < BOARD_SIZE:
            if self.grid[r - dr][c - dc].is_empty():
                break
            r -= dr
            c -= dc

        # Lire le mot
        cells = []
        while 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE:
            cell = self.grid[r][c]
            if cell.is_empty():
                break
            cells.append((r, c, cell))
            r += dr
            c += dc

        return cells

    def validate_placement(self, tiles: list[dict]) -> tuple[bool, str]:
        """Valide un placement de tuiles.
        
        tiles: [{"row": 7, "col": 7, "letter": "A", "value": 1, "is_blank": False}]
        Returns: (is_valid, error_message)
        """
        if not tiles:
            return False, "Aucune tuile placée"

        positions = [(t["row"], t["col"]) for t in tiles]

        # Vérifier que toutes les cases sont vides
        for r, c in positions:
            if not (0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE):
                return False, f"Position ({r},{c}) hors plateau"
            if not self.grid[r][c].is_empty():
                return False, f"Case ({r},{c}) déjà occupée"

        # Vérifier alignement
        rows = set(r for r, c in positions)
        cols = set(c for r, c in positions)

        if len(rows) == 1:
            direction = "H"
        elif len(cols) == 1:
            direction = "V"
        elif len(tiles) == 1:
            direction = "H"  # une seule tuile, direction arbitraire
        else:
            return False, "Les tuiles doivent être sur la même ligne ou colonne"

        # Vérifier que les tuiles sont contiguës (avec les tuiles déjà sur le plateau)
        if direction == "H":
            row = positions[0][0]
            all_cols = sorted(c for _, c in positions)
            for c in range(all_cols[0], all_cols[-1] + 1):
                if (row, c) not in positions and self.grid[row][c].is_empty():
                    return False, "Trou dans le placement horizontal"
        else:
            col = positions[0][1]
            all_rows = sorted(r for r, _ in positions)
            for r in range(all_rows[0], all_rows[-1] + 1):
                if (r, col) not in positions and self.grid[r][col].is_empty():
                    return False, "Trou dans le placement vertical"

        # Premier coup : doit passer par le centre (7,7)
        if self.is_first_move:
            if (7, 7) not in positions:
                # Vérifier si le mot passe par 7,7
                if direction == "H":
                    row = positions[0][0]
                    all_cols = sorted(c for _, c in positions)
                    if row != 7 or not (all_cols[0] <= 7 <= all_cols[-1]):
                        return False, "Le premier mot doit passer par le centre"
                else:
                    col = positions[0][1]
                    all_rows = sorted(r for r, _ in positions)
                    if col != 7 or not (all_rows[0] <= 7 <= all_rows[-1]):
                        return False, "Le premier mot doit passer par le centre"
            if len(tiles) < 2:
                return False, "Le premier mot doit contenir au moins 2 lettres"

        # Pas le premier coup : doit toucher au moins une tuile existante
        if not self.is_first_move:
            touches_existing = False
            for r, c in positions:
                for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE:
                        adj = self.grid[nr][nc]
                        if not adj.is_empty() and not adj.just_placed:
                            touches_existing = True
                            break
                if touches_existing:
                    break
            if not touches_existing:
                return False, "Le mot doit toucher au moins une tuile existante"

        return True, ""

    def calculate_score(self, tiles: list[dict]) -> tuple[int, list[dict]]:
        """Calcule le score d'un placement.
        
        Returns: (total_score, formed_words_list)
        """
        if not tiles:
            return 0, []

        positions = set((t["row"], t["col"]) for t in tiles)

        # Placer temporairement
        for t in tiles:
            self.place_tile(t["row"], t["col"], t["letter"], t["value"], t.get("is_blank", False))

        # Déterminer la direction principale
        rows = set(t["row"] for t in tiles)
        cols = set(t["col"] for t in tiles)
        if len(rows) == 1:
            main_dir = "H"
        elif len(cols) == 1:
            main_dir = "V"
        else:
            main_dir = "H"

        total_score = 0
        formed_words = []
        cross_dir = "V" if main_dir == "H" else "H"

        # Mot principal
        r0, c0 = tiles[0]["row"], tiles[0]["col"]
        main_word_cells = self.get_word_at(r0, c0, main_dir)
        if len(main_word_cells) >= 2:
            word_score = 0
            word_mult = 1
            for wr, wc, cell in main_word_cells:
                letter_score = cell.value
                if (wr, wc) in positions:
                    prem = cell.premium
                    if prem in ("DL",):
                        letter_score *= 2
                    elif prem in ("TL",):
                        letter_score *= 3
                    elif prem in ("DW", "ST"):
                        word_mult *= 2
                    elif prem == "TW":
                        word_mult *= 3
                word_score += letter_score
            word_score *= word_mult
            total_score += word_score
            word_str = "".join(cell.letter for _, _, cell in main_word_cells)
            formed_words.append({
                "word": word_str,
                "score": word_score,
                "start": (main_word_cells[0][0], main_word_cells[0][1]),
                "direction": main_dir,
            })

        # Mots croisés
        for t in tiles:
            cross_cells = self.get_word_at(t["row"], t["col"], cross_dir)
            if len(cross_cells) >= 2:
                word_score = 0
                word_mult = 1
                for wr, wc, cell in cross_cells:
                    letter_score = cell.value
                    if (wr, wc) in positions:
                        prem = cell.premium
                        if prem == "DL":
                            letter_score *= 2
                        elif prem == "TL":
                            letter_score *= 3
                        elif prem in ("DW", "ST"):
                            word_mult *= 2
                        elif prem == "TW":
                            word_mult *= 3
                    word_score += letter_score
                word_score *= word_mult
                total_score += word_score
                word_str = "".join(cell.letter for _, _, cell in cross_cells)
                formed_words.append({
                    "word": word_str,
                    "score": word_score,
                    "start": (cross_cells[0][0], cross_cells[0][1]),
                    "direction": cross_dir,
                })

        # Bonus scrabble (7 tuiles en un coup)
        if len(tiles) == 7:
            total_score += 50

        # Annuler le placement temporaire
        self.clear_just_placed()

        return total_score, formed_words

    def get_all_formed_words(self, tiles: list[dict]) -> list[str]:
        """Retourne les mots formés par un placement (pour validation dictionnaire)."""
        positions = set((t["row"], t["col"]) for t in tiles)

        for t in tiles:
            self.place_tile(t["row"], t["col"], t["letter"], t["value"], t.get("is_blank", False))

        rows = set(t["row"] for t in tiles)
        cols = set(t["col"] for t in tiles)
        main_dir = "H" if len(rows) == 1 else "V"
        cross_dir = "V" if main_dir == "H" else "H"

        words = []
        r0, c0 = tiles[0]["row"], tiles[0]["col"]
        main_cells = self.get_word_at(r0, c0, main_dir)
        if len(main_cells) >= 2:
            words.append("".join(cell.letter for _, _, cell in main_cells))

        for t in tiles:
            cross_cells = self.get_word_at(t["row"], t["col"], cross_dir)
            if len(cross_cells) >= 2:
                words.append("".join(cell.letter for _, _, cell in cross_cells))

        self.clear_just_placed()
        return words

    def apply_placement(self, tiles: list[dict]) -> int:
        """Applique un placement et retourne le score."""
        score, _ = self.calculate_score(tiles)
        # Re-placer et confirmer
        for t in tiles:
            self.place_tile(t["row"], t["col"], t["letter"], t["value"], t.get("is_blank", False))
        self.confirm_placement()
        return score

    def to_dict(self) -> list[list[dict]]:
        """Sérialise le plateau."""
        return [[cell.to_dict() for cell in row] for row in self.grid]

    def to_text(self) -> str:
        """Représentation textuelle du plateau pour les prompts IA."""
        lines = ["   " + " ".join(f"{c:2d}" for c in range(15))]
        for r in range(15):
            row_str = f"{r:2d} "
            for c in range(15):
                cell = self.grid[r][c]
                if cell.letter:
                    row_str += f" {cell.letter} "
                elif cell.premium:
                    abbrev = {"TW": "3W", "DW": "2W", "TL": "3L", "DL": "2L", "ST": " * "}
                    row_str += abbrev.get(cell.premium, " . ")
                else:
                    row_str += " . "
            lines.append(row_str)
        return "\n".join(lines)

    def copy(self) -> "Board":
        """Copie profonde du plateau."""
        new_board = Board()
        new_board.is_first_move = self.is_first_move
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                src = self.grid[r][c]
                dst = new_board.grid[r][c]
                dst.letter = src.letter
                dst.value = src.value
                dst.is_blank = src.is_blank
                dst.just_placed = src.just_placed
        return new_board
