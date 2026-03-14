#!/usr/bin/env python3
"""Script d'installation du dictionnaire ODS.

Exécuter UNE SEULE FOIS avant de lancer le serveur :
    python setup_dictionary.py

Télécharge et fusionne deux listes de mots français libres pour
constituer un dictionnaire de ~375 000 mots (proche de l'ODS complet).
Le fichier résultant est sauvegardé dans data/dictionnaire_ods.txt.

Après l'installation, le moteur de jeu utilise UNIQUEMENT ce fichier local.
Aucun appel réseau n'est fait pendant les parties.
"""
import re
import sys
import urllib.request
from pathlib import Path

DICT_DIR = Path(__file__).parent / "data"
DICT_FILE = DICT_DIR / "dictionnaire_ods.txt"

SOURCES = [
    {
        "name": "hbenbel/French-Dictionary",
        "url": "https://raw.githubusercontent.com/hbenbel/French-Dictionary/master/dictionary/dictionary.csv",
        "csv_col": 0,
    },
    {
        "name": "Gutenberg/openlexicon",
        "url": (
            "https://raw.githubusercontent.com/chrplr/openlexicon/master/datasets-info/"
            "Liste-de-mots-francais-Gutenberg/liste.de.mots.francais.frgut.txt"
        ),
        "csv_col": None,
    },
]

ACCENT_TABLE = str.maketrans(
    "àâäáãåæçèéêëìíîïðñòóôõöùúûüýÿœ",
    "aaaaaaeceeeeiiiidnooooouuuuyyo",
)


def strip_accents(word: str) -> str:
    return word.translate(ACCENT_TABLE)


def download_and_merge() -> set[str]:
    all_words: set[str] = set()

    for source in SOURCES:
        name = source["name"]
        url = source["url"]
        csv_col = source["csv_col"]

        print(f"  Téléchargement : {name}...")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ScrabbleAI-Setup/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")

            count = 0
            for line in raw.splitlines():
                if csv_col is not None:
                    parts = line.split(",")
                    w = parts[csv_col].strip() if len(parts) > csv_col else ""
                else:
                    w = line.strip()

                w = strip_accents(w).upper()
                if w and 2 <= len(w) <= 15 and re.match(r'^[A-Z]+$', w):
                    all_words.add(w)
                    count += 1

            print(f"    → {count} mots extraits")

        except Exception as e:
            print(f"    ✗ Erreur : {e}")

    return all_words


def main():
    print("=" * 50)
    print("  INSTALLATION DU DICTIONNAIRE ODS")
    print("=" * 50)
    print()

    if DICT_FILE.exists():
        # Compter les mots existants
        with open(DICT_FILE, "r", encoding="utf-8") as f:
            existing = sum(1 for line in f if line.strip())
        if existing >= 100_000:
            print(f"Le dictionnaire existe déjà : {existing} mots")
            resp = input("Re-télécharger ? (o/N) : ").strip().lower()
            if resp != "o":
                print("Installation annulée.")
                return
        else:
            print(f"Fichier existant incomplet ({existing} mots), re-téléchargement...")

    DICT_DIR.mkdir(parents=True, exist_ok=True)

    print("\nTéléchargement des sources...")
    words = download_and_merge()

    if len(words) < 100_000:
        print(f"\n✗ Seulement {len(words)} mots récupérés.")
        print("  Vérifiez votre connexion internet et réessayez.")
        sys.exit(1)

    # Sauvegarder
    with open(DICT_FILE, "w", encoding="utf-8") as f:
        for w in sorted(words):
            f.write(w + "\n")

    # Stats
    by_length: dict[int, int] = {}
    for w in words:
        by_length[len(w)] = by_length.get(len(w), 0) + 1

    print(f"\n✓ Dictionnaire sauvegardé : {len(words)} mots")
    print(f"  Fichier : {DICT_FILE}")
    print(f"\n  Répartition :")
    for length in sorted(by_length)[:12]:
        print(f"    {length:2d} lettres : {by_length[length]:>6d} mots")
    print(f"\n  Le serveur est prêt à être lancé !")


if __name__ == "__main__":
    main()
