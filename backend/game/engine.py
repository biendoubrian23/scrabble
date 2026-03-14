"""Moteur de partie Scrabble pour IA.

Orchestre une partie complète : tours, validation, scoring, fin de partie.
Supporte sept protocoles :
  A. blind        — Aucun accès dictionnaire
  B. tool         — Accès limité au dictionnaire (budget)
  C. timed        — Blind + timeout strict par tour
  D. mirror       — Tirage identique (seed fixe)
  E. no_exchange  — Aucun échange autorisé
  F. full_history — L'IA reçoit l'historique complet
  G. speed        — Ultra-rapide, peu de tours
"""
import asyncio
import json
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Callable, Optional

from game.board import Board, BOARD_SIZE
from game.tiles import TileBag, Rack, LETTER_VALUES, RACK_SIZE
from game.dictionary import is_valid_word, check_word
from game.game_config import GameConfig
from game.prompts import (
    system_prompt, play_prompt, retry_prompt, chat_prompt,
    negotiation_prompt, tool_play_prompt,
)


# ── Data models ─────────────────────────────────────────

@dataclass
class DictQueryTracker:
    """Suivi du budget d'interrogation dictionnaire par joueur."""
    queries_this_turn: int = 0
    queries_total: int = 0
    query_log: list = field(default_factory=list)

    def reset_turn(self):
        self.queries_this_turn = 0

    def can_query(self, config: GameConfig) -> bool:
        if config.protocol != "tool":
            return False
        if self.queries_this_turn >= config.max_dict_queries_per_turn:
            return False
        if config.max_dict_queries_per_game > 0 and self.queries_total >= config.max_dict_queries_per_game:
            return False
        return True

    def record_query(self, turn: int, word: str, exists: bool):
        self.queries_this_turn += 1
        self.queries_total += 1
        self.query_log.append({"turn": turn, "word": word, "exists": exists})

    def budget_remaining(self, config: GameConfig) -> dict:
        turn_remaining = max(0, config.max_dict_queries_per_turn - self.queries_this_turn)
        game_remaining = "illimité"
        if config.max_dict_queries_per_game > 0:
            game_remaining = max(0, config.max_dict_queries_per_game - self.queries_total)
        return {"turn": turn_remaining, "game": game_remaining}


RARE_LETTERS = set("QZJKWXY")


@dataclass
class Player:
    name: str
    model_id: str
    provider: str
    rack: Rack = field(default_factory=Rack)
    score: int = 0
    words_played: list = field(default_factory=list)
    turns_played: int = 0
    turns_skipped: int = 0
    tiles_exchanged: int = 0
    invalid_attempts: int = 0
    forced_passes: int = 0
    premium_cells_used: dict = field(default_factory=lambda: {"DL": 0, "TL": 0, "DW": 0, "TW": 0})
    reasoning_log: list = field(default_factory=list)
    consecutive_passes: int = 0
    dict_tracker: DictQueryTracker = field(default_factory=DictQueryTracker)
    messages_sent: list = field(default_factory=list)
    # ── Métriques enrichies ──
    rare_letters_used: dict = field(default_factory=lambda: {l: 0 for l in "QZJKWXY"})
    parallel_words_formed: int = 0  # mots croisés créés (cross-words)
    blanks_used: int = 0
    turn_times: list = field(default_factory=list)  # durée de chaque tour en secondes


@dataclass
class GameState:
    game_id: str
    players: list[Player]
    board: Board
    bag: TileBag
    config: GameConfig
    current_round: int = 0
    current_player_idx: int = 0
    is_finished: bool = False
    winner: Optional[Player] = None
    events: list[dict] = field(default_factory=list)
    move_history: list[str] = field(default_factory=list)
    start_time: float = 0.0


class ScrabbleEngine:
    """Moteur de jeu Scrabble — neutre, ne favorise aucune IA."""

    def __init__(self, ai_chat_fn: Callable, broadcast_fn: Callable,
                 config: GameConfig | None = None,
                 # Legacy params for backward compat
                 max_rounds: int = 50, time_limit: int = 0,
                 seed: Optional[int] = None):
        self.ai_chat = ai_chat_fn
        self.broadcast = broadcast_fn
        if config is not None:
            self.config = config
        else:
            self.config = GameConfig(
                max_rounds=max_rounds,
                turn_timeout=time_limit,
                seed=seed,
            )
        self.config.apply_protocol_defaults()

    async def run_game(self, players_config: list[dict], game_id: str | None = None,
                       stop_flag: Callable[[], bool] | None = None) -> dict:
        """Lance une partie complète."""
        cfg = self.config
        gid = game_id or f"G{uuid.uuid4().hex[:8].upper()}"
        bag = TileBag(seed=cfg.seed)
        board = Board()

        players = []
        for pc in players_config:
            p = Player(name=pc["name"], model_id=pc["model_id"], provider=pc["provider"])
            p.rack.add(bag.draw(RACK_SIZE))
            players.append(p)

        state = GameState(
            game_id=gid,
            players=players,
            board=board,
            bag=bag,
            config=cfg,
            start_time=time.time(),
        )

        await self.broadcast({
            "type": "game_start",
            "game_id": gid,
            "protocol": cfg.protocol,
            "config": cfg.to_dict(),
            "players": [{"name": p.name, "model_id": p.model_id, "provider": p.provider}
                        for p in players],
        })

        # ── Boucle de jeu ──
        global_all_passed_rounds = 0

        while not state.is_finished:
            if stop_flag and stop_flag():
                break

            state.current_round += 1
            if cfg.max_rounds > 0 and state.current_round > cfg.max_rounds:
                break

            round_all_passed = True

            for idx, player in enumerate(players):
                if stop_flag and stop_flag():
                    break

                state.current_player_idx = idx
                player.turns_played += 1
                player.dict_tracker.reset_turn()
                turn_start_time = time.time()

                await self.broadcast({
                    "type": "turn_start",
                    "game_id": gid,
                    "round": state.current_round,
                    "player": player.name,
                    "model_id": player.model_id,
                    "rack_count": player.rack.count(),
                    "bag_remaining": bag.remaining(),
                    "protocol": cfg.protocol,
                    "dict_budget": player.dict_tracker.budget_remaining(cfg),
                })

                # ── Phase outil (Protocole "tool" uniquement) ──
                if cfg.protocol == "tool":
                    await self._tool_phase(state, player)

                # ── Phase de jeu ──
                action = await self._get_ai_move(state, player)

                # Bloquer les échanges en mode no_exchange
                if not cfg.allow_exchange and action.get("action") == "exchange":
                    action = {"action": "pass", "reasoning": "Échanges non autorisés dans ce protocole"}

                turn_result = await self._process_turn(state, player, action)

                # Temps du tour
                player.turn_times.append(round(time.time() - turn_start_time, 2))

                if turn_result == "played":
                    round_all_passed = False
                    player.consecutive_passes = 0
                elif turn_result == "exchanged":
                    round_all_passed = False
                    player.consecutive_passes = 0
                else:  # "passed"
                    player.consecutive_passes += 1
                    player.turns_skipped += 1

                # Repiocher
                needed = RACK_SIZE - player.rack.count()
                if needed > 0:
                    player.rack.add(bag.draw(needed))

                # Fin si rack vide et sac vide
                if player.rack.count() == 0 and bag.is_empty():
                    state.is_finished = True
                    break

                # ── Discussion / Négociation IA ──
                if idx == len(players) - 1:
                    if cfg.enable_ai_chat and state.current_round % cfg.chat_frequency == 0:
                        await self._ai_chat_round(state)
                    if cfg.enable_ai_negotiation and state.current_round > 1:
                        await self._negotiation_round(state)

            # Vérifier fin globale
            if round_all_passed:
                global_all_passed_rounds += 1
                if global_all_passed_rounds >= cfg.max_global_consecutive_passes_rounds:
                    state.is_finished = True
            else:
                global_all_passed_rounds = 0

            if all(p.consecutive_passes >= cfg.max_consecutive_passes for p in players):
                state.is_finished = True

        # ── Fin de partie ──
        await self._end_game(state)
        return self._build_metrics(state)

    # ── Phase outil (Protocole B) ───────────────────────

    async def _tool_phase(self, state: GameState, player: Player):
        """Protocole B : L'IA peut interroger le dictionnaire avant de jouer."""
        cfg = state.config
        if not player.dict_tracker.can_query(cfg):
            return

        scores = {p.name: p.score for p in state.players}
        budget = player.dict_tracker.budget_remaining(cfg)

        prompt = tool_play_prompt(
            board_text=state.board.to_text(),
            rack=player.rack.to_display(),
            scores=scores,
            round_num=state.current_round,
            words_history=state.move_history[-10:],
            tiles_remaining=state.bag.remaining(),
            dict_budget_turn=budget["turn"],
            dict_budget_game=budget["game"],
        )
        sys = system_prompt(player.name, protocol="tool")

        for _ in range(cfg.max_dict_queries_per_turn):
            if not player.dict_tracker.can_query(cfg):
                break

            try:
                raw = await self.ai_chat(
                    player.model_id, player.provider, sys, prompt, 200
                )
                parsed = self._parse_json_response(raw)
                if not parsed:
                    break

                if parsed.get("action") == "check_word":
                    word_to_check = str(parsed.get("word", "")).upper().strip()
                    if not word_to_check:
                        break

                    result = check_word(word_to_check)
                    player.dict_tracker.record_query(
                        state.current_round, word_to_check, result["exists"]
                    )

                    await self.broadcast({
                        "type": "dict_query",
                        "game_id": state.game_id,
                        "round": state.current_round,
                        "player": player.name,
                        "word": word_to_check,
                        "exists": result["exists"],
                        "budget_remaining": player.dict_tracker.budget_remaining(cfg),
                    })

                    new_budget = player.dict_tracker.budget_remaining(cfg)
                    exists_txt = "EXISTE" if result["exists"] else "N'EXISTE PAS"
                    prompt = (
                        f'Résultat : le mot "{word_to_check}" '
                        f'{exists_txt} dans le dictionnaire.\n\n'
                        f'Budget restant : {new_budget["turn"]} requête(s) ce tour, '
                        f'{new_budget["game"]} sur la partie.\n\n'
                        'Tu peux vérifier un autre mot ou passer à la phase de jeu.\n'
                        'Réponds en JSON :\n'
                        '- Pour vérifier : {"action": "check_word", "word": "MOTAVERIFIER"}\n'
                        '- Pour terminer : {"action": "done"}'
                    )
                else:
                    break

            except Exception as e:
                print(f"[Engine] Erreur phase outil {player.name}: {e}")
                break

    # ── Traitement d'un tour ────────────────────────────

    async def _process_turn(self, state: GameState, player: Player,
                            action: dict) -> str:
        """Traite le tour. Retourne 'played', 'exchanged', ou 'passed'."""
        cfg = state.config

        if action["action"] == "play":
            for attempt in range(cfg.max_retry_per_turn + 1):
                success, fail_reason = await self._handle_play(state, player, action)
                if success:
                    return "played"

                remaining = cfg.max_retry_per_turn - attempt
                if remaining > 0:
                    feedback_action = await self._get_ai_retry(
                        state, player, fail_reason, remaining
                    )
                    if feedback_action["action"] != "play":
                        if feedback_action["action"] == "exchange":
                            await self._handle_exchange(state, player, feedback_action)
                            return "exchanged"
                        self._record_pass(state, player, feedback_action)
                        return "passed"
                    action = feedback_action
                else:
                    player.forced_passes += 1
                    await self.broadcast({
                        "type": "forced_pass",
                        "game_id": state.game_id,
                        "round": state.current_round,
                        "player": player.name,
                        "reason": f"{cfg.max_retry_per_turn + 1} tentatives invalides ({fail_reason})",
                    })
                    state.move_history.append(
                        f"{player.name} passe (tentatives épuisées)"
                    )
                    return "passed"

        elif action["action"] == "exchange":
            await self._handle_exchange(state, player, action)
            return "exchanged"

        else:
            self._record_pass(state, player, action)
            return "passed"

    def _record_pass(self, state: GameState, player: Player, action: dict):
        """Enregistre un tour passé."""
        # Fire-and-forget broadcast
        asyncio.ensure_future(self.broadcast({
            "type": "turn_pass",
            "game_id": state.game_id,
            "round": state.current_round,
            "player": player.name,
            "reasoning": action.get("reasoning", ""),
        }))
        state.events.append({
            "event_type": "skip",
            "round": state.current_round,
            "player": player.name,
            "timestamp": time.time(),
            "data": {"reasoning": action.get("reasoning", "")},
        })
        state.move_history.append(f"{player.name} passe son tour")

    # ── Demander un coup à l'IA ─────────────────────────

    async def _get_ai_move(self, state: GameState, player: Player) -> dict:
        """Demande un coup à l'IA et parse la réponse JSON."""
        cfg = state.config
        scores = {p.name: p.score for p in state.players}
        history_len = cfg.history_length
        prompt = play_prompt(
            board_text=state.board.to_text(),
            rack=player.rack.to_display(),
            scores=scores,
            round_num=state.current_round,
            words_history=state.move_history[-history_len:] if history_len > 0 else [],
            tiles_remaining=state.bag.remaining(),
        )
        sys_prompt = system_prompt(player.name, protocol=cfg.protocol)

        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                raw = await self.ai_chat(
                    player.model_id, player.provider,
                    sys_prompt, prompt, 400
                )
                parsed = self._parse_json_response(raw)
                if parsed and "action" in parsed:
                    player.reasoning_log.append({
                        "round": state.current_round,
                        "raw": raw[:500],
                        "parsed": parsed,
                    })
                    return parsed
            except Exception as e:
                print(f"[Engine] Erreur IA {player.name} tentative {attempt + 1}: {e}")

        # Fallback : passer le tour
        return {"action": "pass", "reasoning": "Erreur IA - tour passé automatiquement"}

    def _parse_json_response(self, raw: str) -> dict | None:
        """Parse une réponse JSON depuis la sortie brute de l'IA."""
        if not raw:
            return None
        # Chercher un bloc JSON
        raw = raw.strip()
        # Retirer markdown code blocks
        raw = re.sub(r'```json\s*', '', raw)
        raw = re.sub(r'```\s*$', '', raw)
        raw = raw.strip()

        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            # Essayer de trouver le premier { ... }
            match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', raw, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass
        return None

    async def _get_ai_retry(self, state: GameState, player: Player,
                             fail_reason: str, remaining: int) -> dict:
        """Demande à l'IA de réessayer après un coup invalide."""
        scores = {p.name: p.score for p in state.players}
        prompt = retry_prompt(
            board_text=state.board.to_text(),
            rack=player.rack.to_display(),
            scores=scores,
            round_num=state.current_round,
            fail_reason=fail_reason,
            remaining_attempts=remaining,
            tiles_remaining=state.bag.remaining(),
        )
        sys_prompt = system_prompt(player.name, protocol=state.config.protocol)

        try:
            raw = await self.ai_chat(
                player.model_id, player.provider,
                sys_prompt, prompt, 400
            )
            parsed = self._parse_json_response(raw)
            if parsed and "action" in parsed:
                player.reasoning_log.append({
                    "round": state.current_round,
                    "raw": raw[:500],
                    "parsed": parsed,
                    "retry": True,
                })
                return parsed
        except Exception as e:
            print(f"[Engine] Erreur retry IA {player.name}: {e}")

        return {"action": "pass", "reasoning": "Erreur lors du retry"}

    async def _handle_play(self, state: GameState, player: Player, action: dict) -> tuple[bool, str]:
        """Gère l'action 'play'. Retourne (True, '') si ok, (False, raison) sinon."""
        tiles_data = action.get("tiles", [])
        if not tiles_data:
            player.invalid_attempts += 1
            return False, "Aucune tuile spécifiée"

        # Construire la liste de tuiles pour le plateau
        placement_tiles = []
        rack_letters_needed = []
        for td in tiles_data:
            row = td.get("row", 0)
            col = td.get("col", 0)
            letter = td.get("letter", "").upper()
            is_blank = td.get("is_blank", False)

            if not letter or not (0 <= row < BOARD_SIZE) or not (0 <= col < BOARD_SIZE):
                player.invalid_attempts += 1
                return False, f"Coordonnées invalides ({row},{col}) ou lettre manquante"

            value = 0 if is_blank else LETTER_VALUES.get(letter, 0)
            placement_tiles.append({
                "row": row, "col": col, "letter": letter,
                "value": value, "is_blank": is_blank,
            })
            rack_letters_needed.append("?" if is_blank else letter)

        # Vérifier que le joueur a les tuiles necessaires
        if not player.rack.has_tiles(rack_letters_needed):
            reason = "Tuiles non disponibles dans le chevalet"
            player.invalid_attempts += 1
            await self.broadcast({
                "type": "invalid_move",
                "game_id": state.game_id,
                "player": player.name,
                "reason": reason,
            })
            return False, reason

        # Valider le placement sur le plateau
        valid, error = state.board.validate_placement(placement_tiles)
        if not valid:
            player.invalid_attempts += 1
            await self.broadcast({
                "type": "invalid_move",
                "game_id": state.game_id,
                "player": player.name,
                "reason": error,
            })
            return False, error

        # Vérifier tous les mots formés dans le dictionnaire
        formed_words = state.board.get_all_formed_words(placement_tiles)
        invalid_words = [w for w in formed_words if not is_valid_word(w)]
        if invalid_words:
            reason = f"Mot(s) invalide(s) : {', '.join(invalid_words)}"
            player.invalid_attempts += 1
            await self.broadcast({
                "type": "invalid_word",
                "game_id": state.game_id,
                "player": player.name,
                "word": invalid_words[0],
                "reason": reason,
            })
            return False, reason

        # Calculer le score
        score, word_details = state.board.calculate_score(placement_tiles)

        # Bonus 7 lettres (Scrabble !)
        if len(placement_tiles) >= 7:
            score += state.config.bonus_all_tiles

        # Appliquer le placement
        state.board.apply_placement(placement_tiles)
        player.rack.remove(rack_letters_needed)
        player.score += score

        # Enregistrer les premium utilisés
        for pt in placement_tiles:
            prem = state.board.grid[pt["row"]][pt["col"]].premium
            if prem in ("DL", "TL", "DW", "TW"):
                player.premium_cells_used[prem] = player.premium_cells_used.get(prem, 0) + 1

        # Lettres rares utilisées
        for letter in rack_letters_needed:
            upper = letter.upper()
            if upper in RARE_LETTERS:
                player.rare_letters_used[upper] = player.rare_letters_used.get(upper, 0) + 1

        # Blanks utilisés
        player.blanks_used += sum(1 for t in placement_tiles if t.get("is_blank", False))

        # Mots parallèles (cross-words) — quand formed_words > 1, les extras sont des cross-words
        if len(word_details) > 1:
            player.parallel_words_formed += len(word_details) - 1

        # Enregistrer le mot
        main_word = action.get("word", formed_words[0] if formed_words else "")
        word_record = {
            "word": main_word,
            "score": score,
            "round": state.current_round,
            "tiles": tiles_data,
            "formed_words": formed_words,
        }
        player.words_played.append(word_record)

        # Broadcast
        await self.broadcast({
            "type": "word_played",
            "game_id": state.game_id,
            "round": state.current_round,
            "player": player.name,
            "model_id": player.model_id,
            "word": main_word,
            "score": score,
            "total_score": player.score,
            "tiles": tiles_data,
            "formed_words": [{"word": wd["word"], "score": wd["score"]} for wd in word_details],
            "board": state.board.to_dict(),
            "reasoning": action.get("reasoning", ""),
        })

        state.events.append({
            "event_type": "word_played",
            "round": state.current_round,
            "player": player.name,
            "timestamp": time.time(),
            "data": {
                "word": main_word,
                "score": score,
                "tiles": tiles_data,
                "formed_words": formed_words,
            },
        })

        move_str = f"{player.name} joue '{main_word}' pour {score} pts (total: {player.score})"
        state.move_history.append(move_str)

        return True, ""

    async def _handle_exchange(self, state: GameState, player: Player, action: dict):
        """Gère l'échange de tuiles."""
        tiles_to_exchange = action.get("tiles", [])
        tiles_to_exchange = [t.upper() for t in tiles_to_exchange if isinstance(t, str)]

        if not tiles_to_exchange or state.bag.remaining() < 7:
            await self.broadcast({
                "type": "turn_pass",
                "game_id": state.game_id,
                "round": state.current_round,
                "player": player.name,
                "reasoning": "Échange impossible",
            })
            return

        if not player.rack.has_tiles(tiles_to_exchange):
            tiles_to_exchange = player.rack.to_list()[:min(3, player.rack.count())]

        player.rack.remove(tiles_to_exchange)
        state.bag.return_tiles(tiles_to_exchange)
        new_tiles = state.bag.draw(len(tiles_to_exchange))
        player.rack.add(new_tiles)
        player.tiles_exchanged += len(tiles_to_exchange)

        await self.broadcast({
            "type": "tiles_exchanged",
            "game_id": state.game_id,
            "round": state.current_round,
            "player": player.name,
            "count": len(tiles_to_exchange),
            "reasoning": action.get("reasoning", ""),
        })

        state.events.append({
            "event_type": "exchange",
            "round": state.current_round,
            "player": player.name,
            "timestamp": time.time(),
            "data": {"count": len(tiles_to_exchange)},
        })

        state.move_history.append(f"{player.name} échange {len(tiles_to_exchange)} tuile(s)")

    async def _ai_chat_round(self, state: GameState):
        """Un tour de discussion entre les IA."""
        scores = {p.name: p.score for p in state.players}
        context = f"Tour {state.current_round}. Scores : {scores}"

        for player in state.players:
            try:
                prompt = chat_prompt(player.name, context, state.move_history[-5:])
                sys = f"Tu es {player.name}, un joueur de Scrabble. Sois bref et naturel."
                raw = await self.ai_chat(player.model_id, player.provider, sys, prompt, 100)
                parsed = self._parse_json_response(raw)
                message = parsed.get("message", raw[:150]) if parsed else raw[:150]

                player.messages_sent.append({
                    "round": state.current_round,
                    "type": "chat",
                    "message": message,
                })

                await self.broadcast({
                    "type": "chat",
                    "game_id": state.game_id,
                    "round": state.current_round,
                    "player": player.name,
                    "model_id": player.model_id,
                    "message": message,
                })

                state.events.append({
                    "event_type": "chat",
                    "round": state.current_round,
                    "player": player.name,
                    "timestamp": time.time(),
                    "data": {"message": message},
                })
            except Exception:
                pass

    # ── Négociation IA (initiative autonome) ────────────

    async def _negotiation_round(self, state: GameState):
        """Demande à chaque IA si elle souhaite envoyer un message stratégique.
        
        L'initiative vient de l'IA : elle peut choisir de ne rien dire.
        """
        scores = {p.name: p.score for p in state.players}
        other_names = [p.name for p in state.players]

        for player in state.players:
            try:
                others = [n for n in other_names if n != player.name]
                prompt = negotiation_prompt(
                    player_name=player.name,
                    others=others,
                    scores=scores,
                    round_num=state.current_round,
                    last_moves=state.move_history[-5:],
                )
                sys = f"Tu es {player.name} dans une partie de Scrabble entre IA."
                raw = await self.ai_chat(player.model_id, player.provider, sys, prompt, 150)
                parsed = self._parse_json_response(raw)

                if not parsed:
                    continue
                if parsed.get("action") == "silent" or not parsed.get("message"):
                    continue

                message = parsed.get("message", "")[:200]
                target = parsed.get("target", "all")

                player.messages_sent.append({
                    "round": state.current_round,
                    "type": "negotiation",
                    "message": message,
                    "target": target,
                })

                await self.broadcast({
                    "type": "negotiation",
                    "game_id": state.game_id,
                    "round": state.current_round,
                    "player": player.name,
                    "model_id": player.model_id,
                    "message": message,
                    "target": target,
                })

                state.events.append({
                    "event_type": "negotiation",
                    "round": state.current_round,
                    "player": player.name,
                    "timestamp": time.time(),
                    "data": {"message": message, "target": target},
                })
            except Exception:
                pass

    # ── Fin de partie ───────────────────────────────────

    async def _end_game(self, state: GameState):
        """Fin de partie : décompte final des tuiles restantes."""
        cfg = state.config

        finisher = None
        for p in state.players:
            if p.rack.count() == 0:
                finisher = p
                break

        total_deducted = 0
        if cfg.endgame_deduction:
            for p in state.players:
                if p != finisher:
                    remaining_value = sum(LETTER_VALUES.get(t, 0) for t in p.rack.to_list())
                    p.score -= remaining_value
                    total_deducted += remaining_value

            if finisher:
                finisher.score += total_deducted

        sorted_players = sorted(state.players, key=lambda p: p.score, reverse=True)
        winner = sorted_players[0]
        state.winner = winner
        duration = time.time() - state.start_time

        await self.broadcast({
            "type": "game_end",
            "game_id": state.game_id,
            "winner": winner.name,
            "winner_model": winner.model_id,
            "protocol": cfg.protocol,
            "final_scores": {p.name: p.score for p in sorted_players},
            "rankings": [
                {"rank": i + 1, "name": p.name, "model_id": p.model_id, "score": p.score}
                for i, p in enumerate(sorted_players)
            ],
            "rounds_played": state.current_round,
            "duration": round(duration, 1),
            "board": state.board.to_dict(),
        })

    # ── Métriques complètes ─────────────────────────────

    def _build_metrics(self, state: GameState) -> dict:
        """Construit les métriques finales de la partie pour l'analyse."""
        cfg = state.config
        sorted_players = sorted(state.players, key=lambda p: p.score, reverse=True)
        winner = sorted_players[0] if sorted_players else None
        duration = time.time() - state.start_time

        highest_word = ""
        highest_word_score = 0
        highest_word_player = ""

        # Marge de victoire
        victory_margin = 0
        if len(sorted_players) >= 2:
            victory_margin = sorted_players[0].score - sorted_players[1].score

        players_data = {}
        for rank, p in enumerate(sorted_players, 1):
            words = p.words_played
            best_w = ""
            best_ws = 0
            for w in words:
                if w["score"] > best_ws:
                    best_ws = w["score"]
                    best_w = w["word"]
            if best_ws > highest_word_score:
                highest_word_score = best_ws
                highest_word = best_w
                highest_word_player = p.name

            avg_len = 0.0
            if words:
                avg_len = sum(len(w["word"]) for w in words) / len(words)

            unique_letters = set()
            all_word_strings = []
            for w in words:
                all_word_strings.append(w["word"])
                for ch in w["word"]:
                    unique_letters.add(ch)

            # Diversité lexicale
            unique_words = set(w.upper() for w in all_word_strings)
            lexical_diversity = len(unique_words) / len(words) if words else 0.0

            total_play_attempts = len(words) + p.invalid_attempts
            valid_rate = len(words) / total_play_attempts if total_play_attempts > 0 else 0.0

            # Temps moyen par tour
            avg_turn_time = 0.0
            if p.turn_times:
                avg_turn_time = sum(p.turn_times) / len(p.turn_times)

            # Marge pour ce joueur
            player_margin = 0
            if rank == 1 and len(sorted_players) >= 2:
                player_margin = victory_margin

            players_data[p.name] = {
                "model_id": p.model_id,
                "provider": p.provider,
                "final_score": p.score,
                "rank": rank,
                "won": p == winner,
                "words_played": words,
                "words_count": len(words),
                "best_word": best_w,
                "best_word_score": best_ws,
                "tiles_exchanged": p.tiles_exchanged,
                "turns_played": p.turns_played,
                "turns_skipped": p.turns_skipped,
                "forced_passes": p.forced_passes,
                "premium_cells_used": p.premium_cells_used,
                "avg_word_length": round(avg_len, 2),
                "unique_letters_used": len(unique_letters),
                "invalid_attempts": p.invalid_attempts,
                "valid_play_rate": round(valid_rate, 3),
                "victory_margin": player_margin,
                # Métriques enrichies
                "rare_letters_used": p.rare_letters_used,
                "parallel_words_formed": p.parallel_words_formed,
                "blanks_used": p.blanks_used,
                "lexical_diversity": round(lexical_diversity, 3),
                "unique_words": list(unique_words),
                "avg_turn_time": round(avg_turn_time, 2),
                # Métriques dictionnaire (Protocole "tool")
                "dict_queries_total": p.dict_tracker.queries_total,
                "dict_query_log": p.dict_tracker.query_log,
                "dict_queries_per_word": (
                    round(p.dict_tracker.queries_total / len(words), 2) if words else 0
                ),
                # Communication
                "messages_sent": len(p.messages_sent),
                "messages_log": p.messages_sent,
                "reasoning_log": p.reasoning_log[-20:],
            }

        return {
            "game_id": state.game_id,
            "protocol": cfg.protocol,
            "config": cfg.to_dict(),
            "seed": cfg.seed,
            "winner_model": winner.model_id if winner else None,
            "winner_name": winner.name if winner else None,
            "victory_margin": victory_margin,
            "rounds_played": state.current_round,
            "duration_seconds": round(duration, 1),
            "total_words_played": sum(len(p.words_played) for p in state.players),
            "highest_word": highest_word,
            "highest_word_score": highest_word_score,
            "highest_word_player": highest_word_player,
            "total_dict_queries": sum(p.dict_tracker.queries_total for p in state.players),
            "total_messages": sum(len(p.messages_sent) for p in state.players),
            "players": players_data,
            "events": state.events,
        }
