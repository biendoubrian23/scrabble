"""Routes API pour les parties de Scrabble."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from game.game_config import GameConfig

router = APIRouter(prefix="/api/game", tags=["game"])


class StartGameRequest(BaseModel):
    players: list[dict]  # [{"model_id": "...", "provider": "openrouter|ollama"}]
    num_games: int = 1
    # Config complète (prioritaire si fourni)
    config: Optional[dict] = None
    # Preset nommé (ex: "benchmark_blind", "showcase")
    preset: Optional[str] = None
    # Legacy params (utilisés si ni config ni preset)
    max_rounds: int = 50
    time_limit: int = 0
    seed: Optional[int] = None


class StopGameRequest(BaseModel):
    game_id: str | None = None


# Les handlers seront injectés depuis main.py
_game_manager = None


def set_game_manager(manager):
    global _game_manager
    _game_manager = manager


@router.post("/start")
async def start_game(req: StartGameRequest):
    if not _game_manager:
        raise HTTPException(500, "Game manager non initialisé")

    # Résoudre la config
    game_config = None
    if req.preset:
        presets = GameConfig.presets()
        if req.preset not in presets:
            raise HTTPException(400, f"Preset inconnu: '{req.preset}'. Disponibles: {list(presets.keys())}")
        game_config = presets[req.preset]
    elif req.config:
        game_config = GameConfig.from_dict(req.config)
        errors = game_config.validate()
        if errors:
            raise HTTPException(400, f"Config invalide: {errors}")

    result = await _game_manager.start_games(
        players=req.players,
        num_games=req.num_games,
        max_rounds=req.max_rounds,
        time_limit=req.time_limit,
        seed=req.seed,
        config=game_config,
    )
    return result


@router.get("/presets")
async def get_presets():
    """Liste les presets de configuration disponibles."""
    presets = GameConfig.presets()
    return {
        name: cfg.to_dict()
        for name, cfg in presets.items()
    }


@router.get("/config/default")
async def get_default_config():
    """Retourne la configuration par défaut."""
    return GameConfig().to_dict()


@router.post("/stop")
async def stop_games(req: StopGameRequest):
    if not _game_manager:
        raise HTTPException(500, "Game manager non initialisé")
    _game_manager.stop_all()
    return {"status": "stopped"}


@router.post("/stop/{game_id}")
async def stop_game(game_id: str):
    if not _game_manager:
        raise HTTPException(500, "Game manager non initialisé")
    _game_manager.stop_game(game_id)
    return {"status": "stopped", "game_id": game_id}


@router.get("/{game_id}")
async def get_game(game_id: str):
    if not _game_manager:
        raise HTTPException(500, "Game manager non initialisé")
    detail = _game_manager.db.get_game_detail(game_id)
    if not detail:
        raise HTTPException(404, "Partie non trouvée")
    return detail


@router.get("/{game_id}/reasoning")
async def get_reasoning(game_id: str):
    if not _game_manager:
        raise HTTPException(500, "Game manager non initialisé")
    detail = _game_manager.db.get_game_detail(game_id)
    if not detail:
        raise HTTPException(404, "Partie non trouvée")
    return {
        "game_id": game_id,
        "players": [
            {"name": p["name"], "reasoning_log": p.get("reasoning_log", [])}
            for p in detail["players"]
        ],
    }
