"""Modèles de données SQLAlchemy pour Scrabble AI Arena."""
import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text, JSON,
    ForeignKey, create_engine,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class GameSession(Base):
    """Session de jeu (groupe de parties)."""
    __tablename__ = "game_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_name = Column(String(255), nullable=False)
    total_games = Column(Integer, default=0)
    completed_games = Column(Integer, default=0)
    player_count = Column(Integer, default=4)
    max_rounds = Column(Integer, default=0)
    time_limit = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    games = relationship("Game", back_populates="session", cascade="all, delete-orphan")


class Game(Base):
    """Une partie individuelle de Scrabble."""
    __tablename__ = "games"

    id = Column(Integer, primary_key=True, autoincrement=True)
    game_id = Column(String(20), unique=True, nullable=False)
    session_id = Column(Integer, ForeignKey("game_sessions.id"), nullable=True)
    protocol = Column(String(30), default="blind")
    config_snapshot = Column(JSON, default=dict)
    winner_model = Column(String(200))
    winner_name = Column(String(100))
    rounds_played = Column(Integer, default=0)
    duration_seconds = Column(Float, default=0.0)
    player_count = Column(Integer, default=0)
    total_words_played = Column(Integer, default=0)
    highest_word_score = Column(Integer, default=0)
    highest_word = Column(String(50))
    highest_word_player = Column(String(100))
    seed = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    session = relationship("GameSession", back_populates="games")
    players = relationship("GamePlayer", back_populates="game", cascade="all, delete-orphan")
    events = relationship("GameEvent", back_populates="game", cascade="all, delete-orphan")


class GamePlayer(Base):
    """Un joueur IA dans une partie."""
    __tablename__ = "game_players"

    id = Column(Integer, primary_key=True, autoincrement=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=False)
    player_name = Column(String(100), nullable=False)
    model_id = Column(String(200), nullable=False)
    provider = Column(String(50), nullable=False)
    final_score = Column(Integer, default=0)
    rank = Column(Integer, default=0)
    words_played = Column(JSON, default=list)
    best_word = Column(String(50))
    best_word_score = Column(Integer, default=0)
    tiles_exchanged = Column(Integer, default=0)
    turns_skipped = Column(Integer, default=0)
    turns_played = Column(Integer, default=0)
    premium_cells_used = Column(JSON, default=dict)
    avg_word_length = Column(Float, default=0.0)
    unique_letters_used = Column(Integer, default=0)
    invalid_attempts = Column(Integer, default=0)
    forced_passes = Column(Integer, default=0)
    reasoning_log = Column(JSON, default=list)
    won = Column(Boolean, default=False)
    # ── Métriques enrichies ──
    rare_letters_used = Column(JSON, default=dict)     # {"Q": 1, "Z": 0, ...}
    parallel_words_formed = Column(Integer, default=0)  # cross-words
    blanks_used = Column(Integer, default=0)
    dict_queries_total = Column(Integer, default=0)
    words_count = Column(Integer, default=0)
    valid_play_rate = Column(Float, default=0.0)        # played / (played + invalid)
    messages_count = Column(Integer, default=0)
    avg_turn_time = Column(Float, default=0.0)          # secondes moy. par tour
    victory_margin = Column(Integer, default=0)         # écart avec le 2e

    game = relationship("Game", back_populates="players")


class GameEvent(Base):
    """Événement dans une partie."""
    __tablename__ = "game_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=False)
    timestamp = Column(Float, nullable=False)
    event_type = Column(String(30), nullable=False)  # word_played, exchange, skip, chat, invalid_word, game_end
    round_num = Column(Integer, default=0)
    player_name = Column(String(100))
    data = Column(JSON, default=dict)

    game = relationship("Game", back_populates="events")


class ModelStats(Base):
    """Statistiques agrégées par modèle."""
    __tablename__ = "model_stats"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_id = Column(String(200), nullable=False, unique=True)

    # Générales
    total_games = Column(Integer, default=0)
    wins = Column(Integer, default=0)
    losses = Column(Integer, default=0)
    win_rate = Column(Float, default=0.0)
    avg_score = Column(Float, default=0.0)
    max_score = Column(Integer, default=0)
    avg_rank = Column(Float, default=0.0)
    avg_margin = Column(Float, default=0.0)

    # Efficacité lexicale
    total_words_played = Column(Integer, default=0)
    avg_word_length = Column(Float, default=0.0)
    avg_word_score = Column(Float, default=0.0)
    best_word = Column(String(50))
    best_word_score = Column(Integer, default=0)
    unique_words_count = Column(Integer, default=0)
    rare_letters_usage = Column(JSON, default=dict)  # {"Q": 5, "Z": 3, ...}
    lexical_diversity = Column(Float, default=0.0)   # unique_words / total_words

    # Stratégie plateau
    premium_dl_used = Column(Integer, default=0)
    premium_tl_used = Column(Integer, default=0)
    premium_dw_used = Column(Integer, default=0)
    premium_tw_used = Column(Integer, default=0)
    parallel_words_count = Column(Integer, default=0)

    # Gestion du rack
    total_exchanges = Column(Integer, default=0)
    total_skips = Column(Integer, default=0)
    total_invalid = Column(Integer, default=0)
    avg_tiles_per_exchange = Column(Float, default=0.0)
    total_blanks_used = Column(Integer, default=0)
    total_forced_passes = Column(Integer, default=0)

    # Robustesse
    score_variance = Column(Float, default=0.0)
    score_history = Column(JSON, default=list)

    # Timing
    avg_turn_time = Column(Float, default=0.0)
    total_turns_played = Column(Integer, default=0)

    # Taux de jeu valide
    total_valid_plays = Column(Integer, default=0)
    valid_play_rate = Column(Float, default=0.0)

    # Per-protocol breakdown : {"blind": {"games": 5, "wins": 3, "avg_score": 150}, ...}
    protocol_stats = Column(JSON, default=dict)

    # Historique des mots uniques joués (stocké pour diversité lexicale)
    unique_words_set = Column(JSON, default=list)

    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class EnabledModel(Base):
    """Modèle activé par l'utilisateur."""
    __tablename__ = "enabled_models"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_id = Column(String(200), unique=True, nullable=False)
    name = Column(String(200), nullable=False)
    provider = Column(String(50), nullable=False)
    category = Column(String(50), nullable=False)
    cost = Column(String(100), default="Gratuit")
    context_length = Column(Integer, default=0)
    params_info = Column(String(200), default="")
    enabled_at = Column(DateTime, default=datetime.datetime.utcnow)
