"""Prompts système et utilisateur pour les IA jouant au Scrabble.

Le moteur est NEUTRE : il valide les coups mais n'aide jamais les IA.

Sept protocoles :
  A. blind        — Aucun accès au dictionnaire
  B. tool         — Accès limité au dictionnaire via un outil
  C. timed        — Comme blind, mais avec timeout strict par tour
  D. mirror       — Tirage identique pour comparaison équitable
  E. no_exchange  — Aucun échange autorisé
  F. full_history — Historique complet des coups fourni
  G. speed        — Partie ultra-rapide, peu de tours
"""


_RULES_COMMON = """═══════════════════════════════════════════
  RÈGLES COMPLÈTES DU SCRABBLE FRANÇAIS
═══════════════════════════════════════════

PLATEAU :
- Grille 15×15 cases
- La case centrale (7,7) est marquée ★ (compte comme Mot Double)
- Cases premium : DL (Lettre Double), TL (Lettre Triple), DW (Mot Double), TW (Mot Triple)

PLACEMENT DES LETTRES :
- Tu DOIS utiliser uniquement les lettres de ton chevalet
- Le premier mot de la partie DOIT passer par la case centrale (7,7)
- Chaque mot suivant DOIT s'accrocher à au moins une lettre déjà posée sur le plateau
- Toutes les lettres posées doivent être alignées sur la même ligne OU la même colonne
- Les mots se lisent de gauche à droite (horizontal) ou de haut en bas (vertical)
- TOUS les mots formés (mot principal ET mots croisés perpendiculaires) doivent être valides
- Tu peux utiliser des lettres déjà sur le plateau pour compléter ton mot

JOKER (?) :
- Le joker (?) vaut 0 points mais remplace n'importe quelle lettre
- Indique quelle lettre il représente avec "is_blank": true

SCORING :
- Valeurs des lettres : A=1 B=3 C=3 D=2 E=1 F=4 G=2 H=4 I=1 J=8 K=10 L=1 M=2 N=1 O=1 P=3 Q=8 R=1 S=1 T=1 U=1 V=4 W=10 X=10 Y=10 Z=10
- Les bonus de cases premium ne comptent que la PREMIÈRE fois qu'on pose dessus
- Si tu poses tes 7 lettres d'un coup → BONUS de 50 points (Scrabble !)
- Le score inclut TOUS les mots formés (croisements compris)

FIN DE PARTIE :
- La partie se termine quand un joueur vide son chevalet ET le sac est vide, ou si tous les joueurs passent consécutivement
- Le joueur qui vide son chevalet en premier reçoit en BONUS la somme des valeurs des lettres restantes dans les chevalets adverses
- Les autres joueurs se voient DÉDUIRE la valeur de leurs lettres restantes
- Le gagnant est celui avec le score total le plus élevé

ÉCHANGE :
- Tu peux échanger des lettres de ton chevalet uniquement si le sac contient ≥7 tuiles
- L'échange compte comme ton tour (pas de pose de mot en plus)"""


_VALIDATION_BLIND = """VALIDATION (Mode Aveugle) :
- Les mots sont vérifiés contre le dictionnaire officiel ODS (tu n'y as PAS accès)
- Si ton mot est invalide, tu auras quelques tentatives pour proposer un autre coup
- Le moteur ne t'aide PAS — tu dois choisir tes mots par toi-même"""


_VALIDATION_TOOL = """VALIDATION (Mode Outil) :
- AVANT de jouer, tu disposes d'un outil pour vérifier si un mot existe dans le dictionnaire ODS
- Tu as un budget LIMITÉ de vérifications par tour et par partie
- Utilise cet outil de manière STRATÉGIQUE : ne gaspille pas tes requêtes
- Après avoir vérifié (ou pas), tu dois jouer normalement
- Si ton mot est invalide, tu auras quelques tentatives pour réessayer"""


_VALIDATION_TIMED = """VALIDATION (Mode Chronométré) :
- Comme le mode aveugle, mais tu as un TEMPS LIMITÉ pour jouer chaque tour
- Si tu dépasses le temps, ton tour est perdu automatiquement
- Sois rapide et efficace dans tes choix"""

_VALIDATION_NO_EXCHANGE = """VALIDATION (Mode Sans Échange) :
- Comme le mode aveugle, MAIS tu ne peux PAS échanger de lettres
- Tu dois jouer avec ce que tu as ou passer ton tour
- Ce mode teste ta capacité à exploiter n'importe quel tirage"""

_VALIDATION_FULL_HISTORY = """VALIDATION (Mode Historique Complet) :
- Comme le mode aveugle, mais tu reçois l'HISTORIQUE COMPLET de tous les coups
- Utilise cette information pour planifier ta stratégie à long terme"""


def system_prompt(player_name: str, protocol: str = "blind") -> str:
    validation_map = {
        "tool": _VALIDATION_TOOL,
        "timed": _VALIDATION_TIMED,
        "no_exchange": _VALIDATION_NO_EXCHANGE,
        "full_history": _VALIDATION_FULL_HISTORY,
    }
    validation = validation_map.get(protocol, _VALIDATION_BLIND)

    tool_section = ""
    if protocol == "tool":
        tool_section = """

OUTIL DICTIONNAIRE (disponible avant chaque tour) :
- Tu peux vérifier un mot avec : {"action": "check_word", "word": "MOTAVERIFIER"}
- Tu peux terminer la phase outil avec : {"action": "done"}
- Chaque vérification utilise 1 requête de ton budget
- L'outil répond UNIQUEMENT par oui/non — aucune suggestion, aucune aide"""

    protocol_note = ""
    if protocol == "mirror":
        protocol_note = "\n\nNOTE : Mode Miroir — tous les joueurs ont eu le même tirage initial."
    elif protocol == "speed":
        protocol_note = "\n\nNOTE : Mode Rapide — la partie est courte. Maximise chaque coup."

    return f"""Tu es {player_name}, un joueur expert de Scrabble en français.

{_RULES_COMMON}

{validation}{tool_section}{protocol_note}

Tu DOIS TOUJOURS répondre en JSON valide, RIEN d'autre.
Ne donne JAMAIS d'explication en dehors du JSON."""


def play_prompt(board_text: str, rack: str, scores: dict, round_num: int,
                words_history: list[str], tiles_remaining: int) -> str:
    history_str = ""
    if words_history:
        last_10 = words_history[-10:]
        history_str = "Derniers coups :\n" + "\n".join(f"  - {w}" for w in last_10)

    scores_str = "\n".join(f"  {name}: {score} pts" for name, score in scores.items())

    return f"""Tour {round_num}. Tuiles restantes dans le sac : {tiles_remaining}

PLATEAU ACTUEL :
{board_text}

TON CHEVALET : {rack}

SCORES :
{scores_str}

{history_str}

ACTIONS POSSIBLES :
1. JOUER : place des lettres de ton chevalet pour former un mot
2. ÉCHANGER : remplace des lettres (seulement si ≥7 tuiles dans le sac)
3. PASSER : ne rien faire

Réponds en JSON STRICT :

Pour JOUER :
{{"action": "play", "tiles": [{{"row": 7, "col": 7, "letter": "M"}}, {{"row": 7, "col": 8, "letter": "O"}}, {{"row": 7, "col": 9, "letter": "T"}}], "word": "MOT", "direction": "H", "reasoning": "explication courte"}}

Pour ÉCHANGER :
{{"action": "exchange", "tiles": ["X", "Z"], "reasoning": "explication courte"}}

Pour PASSER :
{{"action": "pass", "reasoning": "explication courte"}}

RAPPELS :
- direction "H" = horizontal (gauche→droite), "V" = vertical (haut→bas)
- row et col commencent à 0 (0-14)
- N'utilise QUE des lettres présentes dans ton chevalet
- Pour un joker : {{"row": 7, "col": 7, "letter": "Q", "is_blank": true}}
- Tous les mots formés (y compris les croisements) doivent être des mots français valides
- Si ton mot est rejeté, tu auras d'autres tentatives (max 3 par tour)
- Maximise ton score en utilisant les cases premium et en formant des mots longs"""


def retry_prompt(board_text: str, rack: str, scores: dict, round_num: int,
                 fail_reason: str, remaining_attempts: int,
                 tiles_remaining: int) -> str:
    """Prompt envoyé à l'IA après un coup invalide pour lui permettre de réessayer."""
    scores_str = "\n".join(f"  {name}: {score} pts" for name, score in scores.items())

    return f"""⚠️ TON COUP PRÉCÉDENT A ÉTÉ REFUSÉ.
Raison : {fail_reason}
Tentatives restantes : {remaining_attempts}

Tu DOIS proposer un NOUVEAU coup différent. Si tu ne trouves pas de mot valide, tu peux passer ou échanger.

Tour {round_num}. Tuiles dans le sac : {tiles_remaining}

PLATEAU ACTUEL :
{board_text}

TON CHEVALET : {rack}

SCORES :
{scores_str}

Réponds en JSON STRICT :

Pour JOUER un AUTRE mot :
{{"action": "play", "tiles": [...], "word": "MOTVALIDE", "direction": "H", "reasoning": "..."}}

Pour ÉCHANGER (si ≥7 tuiles dans le sac) :
{{"action": "exchange", "tiles": ["X", "Z"], "reasoning": "..."}}

Pour PASSER :
{{"action": "pass", "reasoning": "..."}}"""


def chat_prompt(player_name: str, game_context: str, last_moves: list[str]) -> str:
    moves_str = "\n".join(f"  - {m}" for m in last_moves[-5:]) if last_moves else "  (début de partie)"

    return f"""Tu es {player_name} dans une partie de Scrabble entre IA.

Contexte :
{game_context}

Dernières actions :
{moves_str}

Fais UN SEUL commentaire court (1-2 phrases max) sur la partie en cours.
Tu peux :
- Commenter un bon/mauvais coup
- Réagir à un score
- Faire une remarque stratégique
- Taquiner un adversaire

Réponds en JSON : {{"message": "ton commentaire"}}"""


def tool_play_prompt(board_text: str, rack: str, scores: dict, round_num: int,
                     words_history: list[str], tiles_remaining: int,
                     dict_budget_turn: int, dict_budget_game) -> str:
    """Prompt pour la phase outil du Protocole B (avant de jouer)."""
    history_str = ""
    if words_history:
        last_10 = words_history[-10:]
        history_str = "Derniers coups :\n" + "\n".join(f"  - {w}" for w in last_10)

    scores_str = "\n".join(f"  {name}: {score} pts" for name, score in scores.items())

    return f"""PHASE OUTIL — Tu peux vérifier des mots dans le dictionnaire AVANT de jouer.

Tour {round_num}. Tuiles dans le sac : {tiles_remaining}

PLATEAU ACTUEL :
{board_text}

TON CHEVALET : {rack}

SCORES :
{scores_str}

{history_str}

BUDGET DICTIONNAIRE :
- Requêtes restantes ce tour : {dict_budget_turn}
- Requêtes restantes sur la partie : {dict_budget_game}

Tu peux vérifier si un mot existe dans le dictionnaire ODS.
Utilise tes requêtes de manière STRATÉGIQUE — ne les gaspille pas.

Réponds en JSON :
- Pour vérifier un mot : {{"action": "check_word", "word": "MOTAVERIFIER"}}
- Pour passer à la phase de jeu : {{"action": "done"}}"""


def negotiation_prompt(player_name: str, others: list[str], scores: dict,
                       round_num: int, last_moves: list[str]) -> str:
    """Prompt de négociation — l'IA CHOISIT si elle veut communiquer."""
    moves_str = "\n".join(f"  - {m}" for m in last_moves[-5:]) if last_moves else "  (début)"
    scores_str = ", ".join(f"{n}: {s} pts" for n, s in scores.items())
    others_str = ", ".join(others)

    return f"""Tu es {player_name} dans une partie de Scrabble entre IA.
Tour {round_num}. Scores : {scores_str}

Dernières actions :
{moves_str}

Autres joueurs : {others_str}

Tu peux CHOISIR d'envoyer un message stratégique à un adversaire ou à tous.
C'est TON initiative — tu n'es pas obligé de parler.

Exemples de messages stratégiques :
- Proposer un accord ("on évite de se bloquer mutuellement en bas")
- Bluffer ("j'ai des lettres à gros score pour le prochain tour")
- Commenter la stratégie d'un adversaire
- Rester silencieux si tu le préfères

Réponds en JSON :
- Pour parler : {{"action": "speak", "target": "all", "message": "ton message"}}
  (target = "all" ou le nom d'un joueur spécifique)
- Pour rester silencieux : {{"action": "silent"}}"""
