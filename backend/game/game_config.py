"""Configuration paramétrable d'une partie Scrabble.

Tous les réglages qui influencent le déroulement du jeu sont ici.
L'utilisateur peut les ajuster via l'API ou le frontend pour
comparer les modèles dans des conditions précises et reproductibles.

Sept protocoles :
  A. "blind"        — Aucun accès dictionnaire. Mesure la capacité lexicale brute.
  B. "tool"         — Accès limité au dictionnaire (budget strict).
  C. "timed"        — Comme blind mais avec timeout strict par tour.
  D. "mirror"       — Tirage identique (seed fixe). Comparaison équitable.
  E. "no_exchange"  — Aucun échange autorisé. Lexique pur.
  F. "full_history" — L'IA reçoit l'historique complet des coups.
  G. "speed"        — Partie ultra-rapide, peu de tours.
"""
from dataclasses import dataclass, field, asdict


@dataclass
class GameConfig:
    """Configuration complète d'une partie, paramétrable par l'utilisateur."""

    # ── Protocole de jeu ────────────────────────────────
    # "blind"        = Pas d'accès dictionnaire
    # "tool"         = Accès limité au dictionnaire
    # "timed"        = Blind + timeout strict par tour
    # "mirror"       = Tirage identique (seed auto si non fourni)
    # "no_exchange"  = Aucun échange autorisé
    # "full_history" = L'IA reçoit l'historique complet
    # "speed"        = Ultra-rapide, peu de tours
    protocol: str = "blind"

    # ── Limites par tour ────────────────────────────────
    # Nombre max de tentatives de placement invalide par tour
    max_retry_per_turn: int = 2

    # [Protocole "tool" uniquement] Nombre max d'interrogations dictionnaire par tour
    max_dict_queries_per_turn: int = 2

    # ── Limites par partie ──────────────────────────────
    # [Protocole "tool" uniquement] Budget total d'interrogations dictionnaire
    max_dict_queries_per_game: int = 40

    # Nombre max de tours dans une partie (0 = illimité)
    max_rounds: int = 50

    # ── Timing ──────────────────────────────────────────
    # Temps max par tour en secondes (0 = pas de limite)
    turn_timeout: int = 0

    # ── Échanges ────────────────────────────────────────
    # Autoriser les échanges de lettres (False pour "no_exchange")
    allow_exchange: bool = True

    # ── Communication IA ────────────────────────────────
    enable_ai_chat: bool = True
    chat_frequency: int = 3
    enable_ai_negotiation: bool = True

    # ── Historique ──────────────────────────────────────
    # Nombre de coups récents fournis à l'IA dans le prompt (0 = aucun)
    # En mode "full_history", fixé automatiquement à 9999
    history_length: int = 10

    # ── Anti-boucle / Garde-fous ────────────────────────
    # Nombre max de passes consécutives par joueur avant fin
    max_consecutive_passes: int = 3

    # Nombre max de passes consécutives GLOBALES avant fin de partie
    max_global_consecutive_passes_rounds: int = 2

    # ── Reproductibilité ────────────────────────────────
    # Seed pour le tirage des tuiles (None = aléatoire)
    seed: int | None = None

    # ── Scoring ─────────────────────────────────────────
    # Appliquer le bonus de 50 points pour 7 lettres posées
    bonus_all_tiles: int = 50

    # Appliquer la déduction de fin de partie
    endgame_deduction: bool = True

    def to_dict(self) -> dict:
        """Sérialise la config pour l'API/BDD."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "GameConfig":
        """Désérialise depuis un dict (API request)."""
        known_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered)

    def validate(self) -> list[str]:
        """Valide la configuration, retourne les erreurs."""
        errors = []
        valid_protocols = ("blind", "tool", "timed", "mirror", "no_exchange", "full_history", "speed")
        if self.protocol not in valid_protocols:
            errors.append(f"protocol doit être l'un de {valid_protocols}, reçu: '{self.protocol}'")
        if self.max_retry_per_turn < 0 or self.max_retry_per_turn > 10:
            errors.append(f"max_retry_per_turn doit être entre 0 et 10")
        if self.max_dict_queries_per_turn < 0 or self.max_dict_queries_per_turn > 10:
            errors.append(f"max_dict_queries_per_turn doit être entre 0 et 10")
        if self.max_dict_queries_per_game < 0:
            errors.append(f"max_dict_queries_per_game doit être >= 0")
        if self.max_rounds < 0:
            errors.append(f"max_rounds doit être >= 0")
        if self.chat_frequency < 1:
            errors.append(f"chat_frequency doit être >= 1")
        return errors

    def apply_protocol_defaults(self) -> "GameConfig":
        """Applique les valeurs par défaut spécifiques au protocole choisi.
        
        Retourne self pour chaining.
        """
        if self.protocol == "timed" and self.turn_timeout == 0:
            self.turn_timeout = 30
        elif self.protocol == "mirror" and self.seed is None:
            self.seed = 42
        elif self.protocol == "no_exchange":
            self.allow_exchange = False
        elif self.protocol == "full_history":
            self.history_length = 9999
        elif self.protocol == "speed":
            if self.max_rounds == 50:  # valeur par défaut
                self.max_rounds = 15
            self.enable_ai_chat = False
            self.enable_ai_negotiation = False
        return self

    @staticmethod
    def presets() -> dict[str, "GameConfig"]:
        """Configurations prédéfinies pour différents types de benchmark."""
        return {
            # ── Protocoles principaux ──
            # A. Capacité brute, pas de dictionnaire
            "benchmark_blind": GameConfig(
                protocol="blind",
                max_retry_per_turn=1,
                max_dict_queries_per_turn=0,
                max_dict_queries_per_game=0,
                max_rounds=50,
                enable_ai_chat=False,
                enable_ai_negotiation=False,
            ),
            # B. Usage intelligent d'outil
            "benchmark_tool": GameConfig(
                protocol="tool",
                max_retry_per_turn=2,
                max_dict_queries_per_turn=2,
                max_dict_queries_per_game=40,
                max_rounds=50,
                enable_ai_chat=False,
                enable_ai_negotiation=False,
            ),
            # C. Sous pression temporelle (30s par tour)
            "benchmark_timed": GameConfig(
                protocol="timed",
                max_retry_per_turn=1,
                turn_timeout=30,
                max_rounds=50,
                enable_ai_chat=False,
                enable_ai_negotiation=False,
            ),
            # D. Tirage identique, comparaison équitable
            "benchmark_mirror": GameConfig(
                protocol="mirror",
                max_retry_per_turn=2,
                seed=42,
                max_rounds=50,
                enable_ai_chat=False,
                enable_ai_negotiation=False,
            ),
            # E. Aucun échange, lexique pur
            "benchmark_no_exchange": GameConfig(
                protocol="no_exchange",
                max_retry_per_turn=2,
                allow_exchange=False,
                max_rounds=50,
                enable_ai_chat=False,
                enable_ai_negotiation=False,
            ),
            # F. Historique complet fourni à l'IA
            "benchmark_full_history": GameConfig(
                protocol="full_history",
                max_retry_per_turn=2,
                history_length=9999,
                max_rounds=50,
                enable_ai_chat=False,
                enable_ai_negotiation=False,
            ),
            # G. Ultra-rapide
            "speed": GameConfig(
                protocol="speed",
                max_retry_per_turn=1,
                max_rounds=15,
                enable_ai_chat=False,
                enable_ai_negotiation=False,
            ),
            # ── Modes spéciaux ──
            # Partie spectacle : chat + négociation activés
            "showcase": GameConfig(
                protocol="blind",
                max_retry_per_turn=2,
                max_rounds=50,
                enable_ai_chat=True,
                chat_frequency=2,
                enable_ai_negotiation=True,
            ),
            # Partie rapide pour tests
            "quick_test": GameConfig(
                protocol="blind",
                max_retry_per_turn=1,
                max_rounds=10,
                enable_ai_chat=False,
                enable_ai_negotiation=False,
            ),
            # Étude outil strict : 1 requête par tour
            "study_tool_strict": GameConfig(
                protocol="tool",
                max_retry_per_turn=1,
                max_dict_queries_per_turn=1,
                max_dict_queries_per_game=30,
                max_rounds=50,
                enable_ai_chat=False,
                enable_ai_negotiation=False,
            ),
        }
