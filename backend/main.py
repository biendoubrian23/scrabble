"""Backend principal - Scrabble AI Arena.

FastAPI + WebSocket pour orchestrer les parties de Scrabble entre IA.
"""
import asyncio
import json
import sys
import uuid
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware

sys.path.insert(0, str(Path(__file__).parent))

from config import settings
from game.engine import ScrabbleEngine
from game.dictionary import get_dictionary, download_dictionary
from game.game_config import GameConfig
from ai.ollama_provider import OllamaProvider
from ai.openrouter_provider import OpenRouterProvider
from database.db import Database

# ── Initialisation ──────────────────────────────────────

db = Database(settings.DATABASE_PATH)
ollama = OllamaProvider(settings.OLLAMA_BASE_URL)
openrouter = OpenRouterProvider(settings.OPENROUTER_API_KEY)

active_connections: list[WebSocket] = []
running_games: dict[str, asyncio.Task] = {}
game_stop_flags: dict[str, bool] = {}
batch_stop_flag: bool = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path(settings.DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    # Charger le dictionnaire
    dictionnaire = get_dictionary()
    print(f"[Scrabble] Dictionnaire chargé : {len(dictionnaire)} mots")
    if len(dictionnaire) < 2000:
        download_dictionary()
        dictionnaire = get_dictionary()
        print(f"[Scrabble] Dictionnaire mis à jour : {len(dictionnaire)} mots")
    yield
    await ollama.close()
    await openrouter.close()


app = FastAPI(
    title="Scrabble AI Arena",
    description="Faites jouer des IA au Scrabble !",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── WebSocket ───────────────────────────────────────────

async def broadcast(data: dict):
    message = json.dumps(data, ensure_ascii=False)
    disconnected = []
    for ws in active_connections:
        try:
            await ws.send_text(message)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        if ws in active_connections:
            active_connections.remove(ws)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    active_connections.append(ws)
    try:
        while True:
            data = await ws.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("command") == "stop":
                    game_id = msg.get("game_id")
                    if game_id and game_id in game_stop_flags:
                        game_stop_flags[game_id] = True
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        if ws in active_connections:
            active_connections.remove(ws)


# ── AI Chat Helper ──────────────────────────────────────

async def ai_chat(model_id: str, provider: str, system_prompt: str,
                  user_prompt: str, max_tokens: int = 300) -> str:
    if provider == "ollama":
        return await ollama.chat(model_id, system_prompt, user_prompt, max_tokens)
    else:
        return await openrouter.chat(model_id, system_prompt, user_prompt, max_tokens)


# ── Game Manager ────────────────────────────────────────

class GameManager:
    def __init__(self):
        self.db = db

    async def start_games(self, players: list[dict], num_games: int = 1,
                          max_rounds: int = 50, time_limit: int = 0,
                          seed: int | None = None,
                          config: GameConfig | None = None) -> dict:
        global batch_stop_flag
        batch_stop_flag = False

        # Si pas de config explicite, en créer une depuis les params legacy
        if config is None:
            config = GameConfig(
                max_rounds=max_rounds,
                turn_timeout=time_limit,
                seed=seed,
            )

        # Créer les configs joueurs
        player_configs = []
        for i, p in enumerate(players):
            model_id = p["model_id"]
            provider = p.get("provider", "openrouter")
            name = model_id.split("/")[-1].split(":")[0]
            # Noms uniques si même modèle
            existing_names = [pc["name"] for pc in player_configs]
            base_name = name
            counter = 2
            while name in existing_names:
                name = f"{base_name}_{counter}"
                counter += 1
            player_configs.append({
                "name": name,
                "model_id": model_id,
                "provider": provider,
            })

        # Session
        session_name = f"Session {len(player_configs)}J x{num_games} [{config.protocol}]"
        session_id = db.create_session(session_name, num_games, len(player_configs),
                                       config.max_rounds, config.turn_timeout)

        await broadcast({
            "type": "batch_start",
            "session_id": session_id,
            "total_games": num_games,
            "players": player_configs,
        })

        # Lancer les parties séquentiellement
        for game_num in range(num_games):
            if batch_stop_flag:
                break

            gid = f"G{uuid.uuid4().hex[:8].upper()}"
            game_stop_flags[gid] = False

            engine = ScrabbleEngine(
                ai_chat_fn=ai_chat,
                broadcast_fn=broadcast,
                config=config,
            )

            await broadcast({
                "type": "batch_progress",
                "session_id": session_id,
                "game_num": game_num + 1,
                "total_games": num_games,
                "game_id": gid,
            })

            try:
                metrics = await engine.run_game(
                    player_configs, gid,
                    stop_flag=lambda gid=gid: game_stop_flags.get(gid, False) or batch_stop_flag,
                )
                db.save_game(metrics, session_id)
                db.save_game_events(gid, metrics.get("events", []))
                db.increment_session_completed(session_id)
            except Exception as e:
                print(f"[GameManager] Erreur partie {gid}: {e}")
                await broadcast({
                    "type": "game_error",
                    "game_id": gid,
                    "error": str(e),
                })

            game_stop_flags.pop(gid, None)

        await broadcast({
            "type": "batch_end",
            "session_id": session_id,
            "total_games": num_games,
        })

        return {"session_id": session_id, "status": "completed"}

    def stop_game(self, game_id: str):
        game_stop_flags[game_id] = True

    def stop_all(self):
        global batch_stop_flag
        batch_stop_flag = True
        for gid in game_stop_flags:
            game_stop_flags[gid] = True


game_manager = GameManager()

# ── Enregistrer les routes ──────────────────────────────

from api.game_routes import router as game_router, set_game_manager
from api.stats_routes import router as stats_router, set_db
from api.model_routes import router as model_router, set_dependencies

set_game_manager(game_manager)
set_db(db)
set_dependencies(db, ollama, openrouter)

app.include_router(game_router)
app.include_router(stats_router)
app.include_router(model_router)


# ── Routes utilitaires ──────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok", "game": "scrabble"}


@app.get("/api/board/premium")
async def get_premium_map():
    """Retourne la carte des cases premium pour le frontend."""
    from game.board import PREMIUM_MAP
    return {
        "premium": {f"{r},{c}": v for (r, c), v in PREMIUM_MAP.items()},
        "size": 15,
    }


# ── Lancement ───────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.BACKEND_HOST,
        port=settings.BACKEND_PORT,
        reload=True,
    )
