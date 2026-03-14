"""Gestion de la base de données SQLite pour Scrabble AI Arena."""
import statistics
from pathlib import Path
from sqlalchemy import create_engine, desc, inspect, text
from sqlalchemy.orm import sessionmaker, Session
from database.models import Base, GameSession, Game, GamePlayer, GameEvent, ModelStats, EnabledModel


class Database:
    """Gestionnaire de base de données SQLite."""

    def __init__(self, db_path: str):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(f"sqlite:///{db_path}", echo=False)
        Base.metadata.create_all(self.engine)
        self._migrate()
        self.SessionLocal = sessionmaker(bind=self.engine)

    def _migrate(self):
        """Ajoute les colonnes manquantes aux tables existantes (migrations légères)."""
        inspector = inspect(self.engine)
        migrations = {
            "games": {
                "protocol": "VARCHAR(30) DEFAULT 'blind'",
                "config_snapshot": "TEXT DEFAULT '{}'",
                "seed": "INTEGER",
            },
            "game_players": {
                "turns_played": "INTEGER DEFAULT 0",
                "forced_passes": "INTEGER DEFAULT 0",
                "rare_letters_used": "TEXT DEFAULT '{}'",
                "parallel_words_formed": "INTEGER DEFAULT 0",
                "blanks_used": "INTEGER DEFAULT 0",
                "dict_queries_total": "INTEGER DEFAULT 0",
                "words_count": "INTEGER DEFAULT 0",
                "valid_play_rate": "FLOAT DEFAULT 0.0",
                "messages_count": "INTEGER DEFAULT 0",
                "avg_turn_time": "FLOAT DEFAULT 0.0",
                "victory_margin": "INTEGER DEFAULT 0",
            },
            "model_stats": {
                "lexical_diversity": "FLOAT DEFAULT 0.0",
                "total_blanks_used": "INTEGER DEFAULT 0",
                "total_forced_passes": "INTEGER DEFAULT 0",
                "avg_turn_time": "FLOAT DEFAULT 0.0",
                "total_turns_played": "INTEGER DEFAULT 0",
                "total_valid_plays": "INTEGER DEFAULT 0",
                "valid_play_rate": "FLOAT DEFAULT 0.0",
                "protocol_stats": "TEXT DEFAULT '{}'",
                "unique_words_set": "TEXT DEFAULT '[]'",
            },
        }
        with self.engine.connect() as conn:
            for table_name, columns in migrations.items():
                if not inspector.has_table(table_name):
                    continue
                existing = {col["name"] for col in inspector.get_columns(table_name)}
                for col_name, col_type in columns.items():
                    if col_name not in existing:
                        conn.execute(text(
                            f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}"
                        ))
            conn.commit()

    def get_session(self) -> Session:
        return self.SessionLocal()

    # ── Sessions ──────────────────────────────────────────

    def create_session(self, name: str, total_games: int, player_count: int,
                       max_rounds: int = 0, time_limit: int = 0) -> int:
        with self.get_session() as db:
            session = GameSession(
                session_name=name,
                total_games=total_games,
                player_count=player_count,
                max_rounds=max_rounds,
                time_limit=time_limit,
            )
            db.add(session)
            db.commit()
            return session.id

    def increment_session_completed(self, session_id: int):
        with self.get_session() as db:
            session = db.query(GameSession).get(session_id)
            if session:
                session.completed_games = (session.completed_games or 0) + 1
                db.commit()

    # ── Parties ───────────────────────────────────────────

    def save_game(self, metrics: dict, session_id: int | None = None) -> int:
        with self.get_session() as db:
            game = Game(
                game_id=metrics["game_id"],
                session_id=session_id,
                protocol=metrics.get("protocol", "blind"),
                config_snapshot=metrics.get("config", {}),
                winner_model=metrics.get("winner_model"),
                winner_name=metrics.get("winner_name"),
                rounds_played=metrics["rounds_played"],
                duration_seconds=metrics["duration_seconds"],
                player_count=len(metrics["players"]),
                total_words_played=metrics.get("total_words_played", 0),
                highest_word_score=metrics.get("highest_word_score", 0),
                highest_word=metrics.get("highest_word", ""),
                highest_word_player=metrics.get("highest_word_player", ""),
                seed=metrics.get("seed"),
            )
            db.add(game)
            db.flush()

            victory_margin = metrics.get("victory_margin", 0)

            for p_name, p_data in metrics["players"].items():
                player = GamePlayer(
                    game_id=game.id,
                    player_name=p_name,
                    model_id=p_data["model_id"],
                    provider=p_data.get("provider", "unknown"),
                    final_score=p_data["final_score"],
                    rank=p_data["rank"],
                    words_played=p_data.get("words_played", []),
                    best_word=p_data.get("best_word", ""),
                    best_word_score=p_data.get("best_word_score", 0),
                    tiles_exchanged=p_data.get("tiles_exchanged", 0),
                    turns_skipped=p_data.get("turns_skipped", 0),
                    turns_played=p_data.get("turns_played", 0),
                    premium_cells_used=p_data.get("premium_cells_used", {}),
                    avg_word_length=p_data.get("avg_word_length", 0.0),
                    unique_letters_used=p_data.get("unique_letters_used", 0),
                    invalid_attempts=p_data.get("invalid_attempts", 0),
                    forced_passes=p_data.get("forced_passes", 0),
                    reasoning_log=p_data.get("reasoning_log", []),
                    won=p_data.get("won", False),
                    # Métriques enrichies
                    rare_letters_used=p_data.get("rare_letters_used", {}),
                    parallel_words_formed=p_data.get("parallel_words_formed", 0),
                    blanks_used=p_data.get("blanks_used", 0),
                    dict_queries_total=p_data.get("dict_queries_total", 0),
                    words_count=p_data.get("words_count", 0),
                    valid_play_rate=p_data.get("valid_play_rate", 0.0),
                    messages_count=p_data.get("messages_sent", 0),
                    avg_turn_time=p_data.get("avg_turn_time", 0.0),
                    victory_margin=p_data.get("victory_margin", 0),
                )
                db.add(player)

            db.commit()
            self._update_model_stats(db, metrics)
            return game.id

    def save_game_events(self, game_id_str: str, events: list[dict]):
        with self.get_session() as db:
            game = db.query(Game).filter(Game.game_id == game_id_str).first()
            if not game:
                return
            for evt in events:
                event = GameEvent(
                    game_id=game.id,
                    timestamp=evt.get("timestamp", 0),
                    event_type=evt.get("event_type", "unknown"),
                    round_num=evt.get("round", 0),
                    player_name=evt.get("player"),
                    data=evt.get("data", {}),
                )
                db.add(event)
            db.commit()

    def _update_model_stats(self, db: Session, metrics: dict):
        protocol = metrics.get("protocol", "blind")
        victory_margin = metrics.get("victory_margin", 0)

        for p_name, p_data in metrics["players"].items():
            model_id = p_data["model_id"]
            stats = db.query(ModelStats).filter(ModelStats.model_id == model_id).first()
            if not stats:
                stats = ModelStats(model_id=model_id)
                db.add(stats)
                db.flush()

            # ── Générales ──
            stats.total_games += 1
            won = p_data.get("won", False)
            if won:
                stats.wins += 1
            else:
                stats.losses += 1
            stats.win_rate = stats.wins / stats.total_games if stats.total_games > 0 else 0

            score = p_data["final_score"]
            scores = list(stats.score_history or [])
            scores.append(score)
            stats.score_history = scores[-100:]
            stats.avg_score = sum(stats.score_history) / len(stats.score_history)
            if score > (stats.max_score or 0):
                stats.max_score = score

            # Rang moyen (running average)
            rank = p_data["rank"]
            total = stats.total_games
            stats.avg_rank = ((stats.avg_rank or 0) * (total - 1) + rank) / total

            # Marge moyenne de victoire
            margin = p_data.get("victory_margin", 0)
            stats.avg_margin = ((stats.avg_margin or 0) * (total - 1) + margin) / total

            # ── Efficacité lexicale ──
            words = p_data.get("words_played", [])
            new_words_count = len(words)
            stats.total_words_played = (stats.total_words_played or 0) + new_words_count

            if words:
                lengths = [len(w.get("word", "")) for w in words]
                wp_scores = [w.get("score", 0) for w in words]
                all_words = stats.total_words_played
                prev = all_words - new_words_count
                if all_words > 0:
                    stats.avg_word_length = ((stats.avg_word_length or 0) * prev + sum(lengths)) / all_words
                    stats.avg_word_score = ((stats.avg_word_score or 0) * prev + sum(wp_scores)) / all_words

            bw = p_data.get("best_word", "")
            bws = p_data.get("best_word_score", 0)
            if bws > (stats.best_word_score or 0):
                stats.best_word = bw
                stats.best_word_score = bws

            # Mots uniques et diversité lexicale
            unique_words_set = set(stats.unique_words_set or [])
            new_unique = p_data.get("unique_words", [])
            unique_words_set.update(w.upper() for w in new_unique)
            stats.unique_words_set = list(unique_words_set)[-500:]  # limiter taille
            stats.unique_words_count = len(unique_words_set)
            stats.lexical_diversity = (
                stats.unique_words_count / stats.total_words_played
                if stats.total_words_played > 0 else 0.0
            )

            # Lettres rares
            rare = p_data.get("rare_letters_used", {})
            current_rare = dict(stats.rare_letters_usage or {})
            for letter, count in rare.items():
                current_rare[letter] = current_rare.get(letter, 0) + count
            stats.rare_letters_usage = current_rare

            # ── Stratégie plateau ──
            prem = p_data.get("premium_cells_used", {})
            stats.premium_dl_used = (stats.premium_dl_used or 0) + prem.get("DL", 0)
            stats.premium_tl_used = (stats.premium_tl_used or 0) + prem.get("TL", 0)
            stats.premium_dw_used = (stats.premium_dw_used or 0) + prem.get("DW", 0)
            stats.premium_tw_used = (stats.premium_tw_used or 0) + prem.get("TW", 0)
            stats.parallel_words_count = (
                (stats.parallel_words_count or 0) + p_data.get("parallel_words_formed", 0)
            )

            # ── Gestion du rack ──
            exchanged = p_data.get("tiles_exchanged", 0)
            stats.total_exchanges = (stats.total_exchanges or 0) + exchanged
            stats.total_skips = (stats.total_skips or 0) + p_data.get("turns_skipped", 0)
            stats.total_invalid = (stats.total_invalid or 0) + p_data.get("invalid_attempts", 0)
            stats.total_blanks_used = (stats.total_blanks_used or 0) + p_data.get("blanks_used", 0)
            stats.total_forced_passes = (
                (stats.total_forced_passes or 0) + p_data.get("forced_passes", 0)
            )

            # ── Timing ──
            turns = p_data.get("turns_played", 0)
            stats.total_turns_played = (stats.total_turns_played or 0) + turns
            avg_tt = p_data.get("avg_turn_time", 0.0)
            if stats.total_turns_played > 0 and turns > 0:
                prev_turns = stats.total_turns_played - turns
                stats.avg_turn_time = (
                    ((stats.avg_turn_time or 0) * prev_turns + avg_tt * turns)
                    / stats.total_turns_played
                )

            # ── Taux de jeu valide ──
            stats.total_valid_plays = (stats.total_valid_plays or 0) + new_words_count
            total_attempts = (stats.total_valid_plays or 0) + (stats.total_invalid or 0)
            stats.valid_play_rate = (
                stats.total_valid_plays / total_attempts if total_attempts > 0 else 0.0
            )

            # ── Robustesse ──
            if len(stats.score_history) >= 2:
                stats.score_variance = statistics.variance(stats.score_history)

            # ── Stats par protocole ──
            proto_stats = dict(stats.protocol_stats or {})
            if protocol not in proto_stats:
                proto_stats[protocol] = {"games": 0, "wins": 0, "avg_score": 0.0, "scores": []}
            ps = proto_stats[protocol]
            ps["games"] += 1
            if won:
                ps["wins"] += 1
            ps["scores"] = (ps.get("scores", []) + [score])[-50:]
            ps["avg_score"] = sum(ps["scores"]) / len(ps["scores"]) if ps["scores"] else 0
            ps["win_rate"] = ps["wins"] / ps["games"] if ps["games"] > 0 else 0
            proto_stats[protocol] = ps
            stats.protocol_stats = proto_stats

        db.commit()

    # ── Requêtes ──────────────────────────────────────────

    def get_model_stats(self) -> list[dict]:
        with self.get_session() as db:
            rows = db.query(ModelStats).order_by(desc(ModelStats.win_rate)).all()
            return [self._stats_to_dict(r) for r in rows]

    def get_model_stats_by_id(self, model_id: str) -> dict | None:
        with self.get_session() as db:
            row = db.query(ModelStats).filter(ModelStats.model_id == model_id).first()
            return self._stats_to_dict(row) if row else None

    def _stats_to_dict(self, s: ModelStats) -> dict:
        return {
            "model_id": s.model_id,
            # Générales
            "total_games": s.total_games,
            "wins": s.wins,
            "losses": s.losses,
            "win_rate": round(s.win_rate, 4),
            "avg_score": round(s.avg_score or 0, 1),
            "max_score": s.max_score or 0,
            "avg_rank": round(s.avg_rank or 0, 2),
            "avg_margin": round(s.avg_margin or 0, 1),
            # Efficacité lexicale
            "total_words_played": s.total_words_played or 0,
            "avg_word_length": round(s.avg_word_length or 0, 2),
            "avg_word_score": round(s.avg_word_score or 0, 2),
            "best_word": s.best_word or "",
            "best_word_score": s.best_word_score or 0,
            "unique_words_count": s.unique_words_count or 0,
            "lexical_diversity": round(s.lexical_diversity or 0, 3),
            "rare_letters_usage": s.rare_letters_usage or {},
            # Stratégie plateau
            "premium_dl": s.premium_dl_used or 0,
            "premium_tl": s.premium_tl_used or 0,
            "premium_dw": s.premium_dw_used or 0,
            "premium_tw": s.premium_tw_used or 0,
            "parallel_words_count": s.parallel_words_count or 0,
            # Gestion du rack
            "total_exchanges": s.total_exchanges or 0,
            "total_skips": s.total_skips or 0,
            "total_invalid": s.total_invalid or 0,
            "total_blanks_used": s.total_blanks_used or 0,
            "total_forced_passes": s.total_forced_passes or 0,
            # Robustesse
            "score_variance": round(s.score_variance or 0, 2),
            # Timing
            "avg_turn_time": round(s.avg_turn_time or 0, 2),
            "total_turns_played": s.total_turns_played or 0,
            # Taux de jeu valide
            "valid_play_rate": round(s.valid_play_rate or 0, 3),
            # Per-protocol
            "protocol_stats": s.protocol_stats or {},
        }

    def get_games_paginated(self, page: int = 1, per_page: int = 30,
                            protocol: str | None = None) -> dict:
        with self.get_session() as db:
            query = db.query(Game)
            if protocol:
                query = query.filter(Game.protocol == protocol)
            total = query.count()
            games = (
                query
                .order_by(desc(Game.created_at))
                .offset((page - 1) * per_page)
                .limit(per_page)
                .all()
            )
            result = []
            for g in games:
                players = db.query(GamePlayer).filter(GamePlayer.game_id == g.id).all()
                result.append({
                    "game_id": g.game_id,
                    "winner_name": g.winner_name,
                    "winner_model": g.winner_model,
                    "rounds_played": g.rounds_played,
                    "duration_seconds": round(g.duration_seconds, 1),
                    "player_count": g.player_count,
                    "total_words": g.total_words_played,
                    "highest_word": g.highest_word,
                    "highest_word_score": g.highest_word_score,
                    "created_at": g.created_at.isoformat() if g.created_at else "",
                    "players": [
                        {
                            "name": p.player_name,
                            "model_id": p.model_id,
                            "score": p.final_score,
                            "rank": p.rank,
                            "words_count": len(p.words_played or []),
                            "best_word": p.best_word,
                            "best_word_score": p.best_word_score,
                        }
                        for p in sorted(players, key=lambda x: x.rank)
                    ],
                })
            return {"games": result, "total": total, "page": page, "per_page": per_page}

    def get_game_detail(self, game_id: str) -> dict | None:
        with self.get_session() as db:
            game = db.query(Game).filter(Game.game_id == game_id).first()
            if not game:
                return None
            players = db.query(GamePlayer).filter(GamePlayer.game_id == game.id).all()
            events = db.query(GameEvent).filter(GameEvent.game_id == game.id).order_by(GameEvent.timestamp).all()
            return {
                "game_id": game.game_id,
                "protocol": game.protocol or "blind",
                "config_snapshot": game.config_snapshot or {},
                "winner_name": game.winner_name,
                "winner_model": game.winner_model,
                "rounds_played": game.rounds_played,
                "duration_seconds": round(game.duration_seconds, 1),
                "total_words": game.total_words_played,
                "highest_word": game.highest_word,
                "highest_word_score": game.highest_word_score,
                "seed": game.seed,
                "created_at": game.created_at.isoformat() if game.created_at else "",
                "players": [
                    {
                        "name": p.player_name,
                        "model_id": p.model_id,
                        "provider": p.provider,
                        "score": p.final_score,
                        "rank": p.rank,
                        "words_played": p.words_played or [],
                        "words_count": p.words_count or 0,
                        "best_word": p.best_word,
                        "best_word_score": p.best_word_score,
                        "tiles_exchanged": p.tiles_exchanged,
                        "turns_skipped": p.turns_skipped,
                        "turns_played": p.turns_played or 0,
                        "forced_passes": p.forced_passes or 0,
                        "premium_cells_used": p.premium_cells_used or {},
                        "avg_word_length": round(p.avg_word_length, 2),
                        "invalid_attempts": p.invalid_attempts,
                        "valid_play_rate": round(p.valid_play_rate or 0, 3),
                        "rare_letters_used": p.rare_letters_used or {},
                        "parallel_words_formed": p.parallel_words_formed or 0,
                        "blanks_used": p.blanks_used or 0,
                        "dict_queries_total": p.dict_queries_total or 0,
                        "avg_turn_time": round(p.avg_turn_time or 0, 2),
                        "victory_margin": p.victory_margin or 0,
                        "reasoning_log": p.reasoning_log or [],
                        "won": p.won,
                    }
                    for p in sorted(players, key=lambda x: x.rank)
                ],
                "events": [
                    {
                        "event_type": e.event_type,
                        "round": e.round_num,
                        "player": e.player_name,
                        "data": e.data,
                        "timestamp": e.timestamp,
                    }
                    for e in events
                ],
            }

    # ── Modèles activés ──────────────────────────────────

    def get_model_recent_games(self, model_id: str, limit: int = 10) -> list[dict]:
        """Retourne les dernières parties d'un modèle donné."""
        with self.get_session() as db:
            players = (
                db.query(GamePlayer)
                .filter(GamePlayer.model_id == model_id)
                .order_by(desc(GamePlayer.id))
                .limit(limit)
                .all()
            )
            results = []
            for p in players:
                game = db.query(Game).filter(Game.id == p.game_id).first()
                if game:
                    results.append({
                        "game_id": game.game_id,
                        "protocol": game.protocol or "blind",
                        "score": p.final_score,
                        "rank": p.rank,
                        "won": p.won,
                        "words_count": p.words_count or len(p.words_played or []),
                        "best_word": p.best_word,
                        "best_word_score": p.best_word_score,
                        "created_at": game.created_at.isoformat() if game.created_at else "",
                    })
            return results

    def get_enabled_models(self) -> list[dict]:
        with self.get_session() as db:
            rows = db.query(EnabledModel).all()
            return [
                {
                    "model_id": r.model_id,
                    "name": r.name,
                    "provider": r.provider,
                    "category": r.category,
                    "cost": r.cost,
                }
                for r in rows
            ]

    def add_enabled_model(self, model_id: str, name: str, provider: str,
                          category: str = "free", cost: str = "Gratuit",
                          context_length: int = 0, params_info: str = ""):
        with self.get_session() as db:
            exists = db.query(EnabledModel).filter(EnabledModel.model_id == model_id).first()
            if not exists:
                db.add(EnabledModel(
                    model_id=model_id, name=name, provider=provider,
                    category=category, cost=cost,
                    context_length=context_length, params_info=params_info,
                ))
                db.commit()

    def remove_enabled_model(self, model_id: str):
        with self.get_session() as db:
            db.query(EnabledModel).filter(EnabledModel.model_id == model_id).delete()
            db.commit()

    def get_sessions(self) -> list[dict]:
        with self.get_session() as db:
            rows = db.query(GameSession).order_by(desc(GameSession.created_at)).all()
            return [
                {
                    "id": r.id,
                    "name": r.session_name,
                    "total_games": r.total_games,
                    "completed_games": r.completed_games or 0,
                    "player_count": r.player_count,
                    "created_at": r.created_at.isoformat() if r.created_at else "",
                }
                for r in rows
            ]
