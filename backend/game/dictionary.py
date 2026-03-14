"""Dictionnaire ODS (Officiel du Scrabble) pour le Scrabble français.

Le fichier dictionnaire (data/dictionnaire_ods.txt) doit être généré
AVANT le premier lancement via : python setup_dictionary.py

Aucun appel réseau n'est fait ici. Le moteur est 100% local.
Le dictionnaire est chargé en mémoire dans un set (lookup O(1))
et dans un Trie (recherche par préfixe rapide pour le mode outil).

Les IA n'ont PAS accès direct au dictionnaire. En mode outil (Protocole B),
elles peuvent interroger un mot via un budget limité par tour et par partie.
"""
import re
from pathlib import Path

DICT_DIR = Path(__file__).parent.parent / "data"
DICT_FILE = DICT_DIR / "dictionnaire_ods.txt"

MIN_WORDS_EXPECTED = 100_000

# ── Normalisation ───────────────────────────────────────

_ACCENT_TABLE = str.maketrans(
    "àâäáãåæçèéêëìíîïðñòóôõöùúûüýÿœ",
    "aaaaaaeceeeeiiiidnooooouuuuyyo",
)


def _normalize(word: str) -> str:
    """Normalise un mot : retrait accents → majuscule."""
    return word.translate(_ACCENT_TABLE).upper().strip()


# ── Trie pour recherche rapide par préfixe ──────────────

class TrieNode:
    __slots__ = ("children", "is_word")

    def __init__(self):
        self.children: dict[str, "TrieNode"] = {}
        self.is_word: bool = False


class Trie:
    """Trie optimisé pour la recherche de mots Scrabble.
    
    - has_word(w) : O(len(w)) — le mot existe-t-il ?
    - has_prefix(p) : O(len(p)) — existe-t-il des mots commençant par p ?
    - count_with_prefix(p) : nombre de mots avec ce préfixe
    """

    def __init__(self):
        self._root = TrieNode()
        self._size = 0

    def insert(self, word: str) -> None:
        node = self._root
        for ch in word:
            if ch not in node.children:
                node.children[ch] = TrieNode()
            node = node.children[ch]
        if not node.is_word:
            node.is_word = True
            self._size += 1

    def has_word(self, word: str) -> bool:
        node = self._find_node(word)
        return node is not None and node.is_word

    def has_prefix(self, prefix: str) -> bool:
        return self._find_node(prefix) is not None

    def count_with_prefix(self, prefix: str) -> int:
        node = self._find_node(prefix)
        if node is None:
            return 0
        return self._count_words(node)

    def _find_node(self, s: str) -> TrieNode | None:
        node = self._root
        for ch in s:
            if ch not in node.children:
                return None
            node = node.children[ch]
        return node

    def _count_words(self, node: TrieNode) -> int:
        count = 1 if node.is_word else 0
        for child in node.children.values():
            count += self._count_words(child)
        return count

    @property
    def size(self) -> int:
        return self._size


# ── Chargement et cache ─────────────────────────────────

_word_set: set[str] | None = None
_trie: Trie | None = None


def _load_dictionary() -> tuple[set[str], Trie]:
    """Charge le dictionnaire depuis le fichier local. Aucun réseau."""
    global _word_set, _trie
    if _word_set is not None and _trie is not None:
        return _word_set, _trie

    if not DICT_FILE.exists():
        raise FileNotFoundError(
            f"[ODS] Dictionnaire introuvable : {DICT_FILE}\n"
            "       Exécutez d'abord : python setup_dictionary.py"
        )

    words = set()
    trie = Trie()

    with open(DICT_FILE, "r", encoding="utf-8") as f:
        for line in f:
            w = line.strip()
            if w and 2 <= len(w) <= 15 and re.match(r'^[A-Z]+$', w):
                words.add(w)
                trie.insert(w)

    if len(words) < MIN_WORDS_EXPECTED:
        raise RuntimeError(
            f"[ODS] Dictionnaire incomplet : {len(words)} mots (minimum: {MIN_WORDS_EXPECTED})\n"
            "       Relancez : python setup_dictionary.py"
        )

    _word_set = words
    _trie = trie
    print(f"[ODS] Dictionnaire chargé : {len(words)} mots (Trie: {trie.size} nœuds-mots)")
    return _word_set, _trie


# ── API publique ────────────────────────────────────────

def get_dictionary() -> set[str]:
    """Retourne l'ensemble des mots valides ODS."""
    words, _ = _load_dictionary()
    return words


def get_trie() -> Trie:
    """Retourne le Trie pour les recherches par préfixe."""
    _, trie = _load_dictionary()
    return trie


def is_valid_word(word: str) -> bool:
    """Vérifie si un mot est dans le dictionnaire ODS.
    
    Validation NEUTRE : le moteur ne fournit aucune aide.
    """
    words, _ = _load_dictionary()
    return _normalize(word) in words


def check_word(word: str) -> dict:
    """Vérifie un mot et retourne un résultat structuré.
    
    Utilisé par le mode outil (Protocole B) quand l'IA interroge le dictionnaire.
    Ne retourne QUE 'exists: bool' — aucune suggestion, aucune aide.
    """
    normalized = _normalize(word)
    words, _ = _load_dictionary()
    return {
        "word": normalized,
        "exists": normalized in words,
    }


def get_dictionary_size() -> int:
    """Retourne le nombre de mots dans le dictionnaire."""
    words, _ = _load_dictionary()
    return len(words)


def get_dictionary_info() -> dict:
    """Retourne des infos détaillées sur le dictionnaire."""
    words, trie = _load_dictionary()
    by_length: dict[int, int] = {}
    for w in words:
        by_length[len(w)] = by_length.get(len(w), 0) + 1
    return {
        "total_words": len(words),
        "trie_size": trie.size,
        "source": "ODS local (data/dictionnaire_ods.txt)",
        "file": str(DICT_FILE),
        "by_length": dict(sorted(by_length.items())),
    }


# Rétrocompat : download_dictionary appelé depuis main.py au startup
def download_dictionary() -> bool:
    """Legacy — le téléchargement est maintenant dans setup_dictionary.py.
    
    Si le fichier local n'existe pas, lance setup_dictionary automatiquement.
    """
    if DICT_FILE.exists():
        return True

    print("[ODS] Dictionnaire manquant — téléchargement automatique...")
    import subprocess
    import sys
    setup_script = Path(__file__).parent.parent / "setup_dictionary.py"
    if setup_script.exists():
        result = subprocess.run(
            [sys.executable, str(setup_script)],
            input="o\n",
            capture_output=True, text=True,
        )
        print(result.stdout)
        if result.returncode != 0:
            print(result.stderr)
            return False
        # Recharger
        global _word_set, _trie
        _word_set = None
        _trie = None
        return DICT_FILE.exists()
    else:
        print("[ODS] setup_dictionary.py introuvable. Exécutez-le manuellement.")
        return False
