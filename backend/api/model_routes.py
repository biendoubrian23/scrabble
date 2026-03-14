"""Routes API pour la gestion des modèles IA."""
import asyncio
import time
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/models", tags=["models"])

_db = None
_ollama = None
_openrouter = None

# Cache des résultats de ping
_ping_cache: dict[str, dict] = {}

# Prix par million de tokens (input / output) — source: openrouter.ai mars 2026
OPENROUTER_PRICING: dict[str, dict] = {
    # ── Prix réels de l'API OpenRouter ($/M tokens) ──
    # Gratuits
    "mistralai/mistral-small-3.1-24b-instruct:free": {"input": 0, "output": 0},
    "google/gemma-3-27b-it:free": {"input": 0, "output": 0},
    "meta-llama/llama-3.3-70b-instruct:free": {"input": 0, "output": 0},
    "nvidia/nemotron-3-super-120b-a12b:free": {"input": 0, "output": 0},
    "qwen/qwen3-4b:free": {"input": 0, "output": 0},
    "qwen/qwen3-coder:free": {"input": 0, "output": 0},
    # OpenAI
    "openai/gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "openai/gpt-4o": {"input": 2.50, "output": 10.00},
    "openai/gpt-4.1-nano": {"input": 0.10, "output": 0.40},
    "openai/gpt-4.1-mini": {"input": 0.40, "output": 1.60},
    "openai/gpt-4.1": {"input": 2.00, "output": 8.00},
    "openai/o3-mini": {"input": 1.10, "output": 4.40},
    "openai/o3": {"input": 2.00, "output": 8.00},
    "openai/o4-mini": {"input": 1.10, "output": 4.40},
    "openai/gpt-5-nano": {"input": 0.05, "output": 0.40},
    "openai/gpt-5-mini": {"input": 0.25, "output": 2.00},
    "openai/gpt-5": {"input": 1.25, "output": 10.00},
    "openai/gpt-5.1": {"input": 1.25, "output": 10.00},
    "openai/gpt-5.2": {"input": 1.75, "output": 14.00},
    "openai/gpt-5.3-chat": {"input": 1.75, "output": 14.00},
    "openai/gpt-5.4": {"input": 2.50, "output": 15.00},
    # Anthropic
    "anthropic/claude-3-haiku": {"input": 0.25, "output": 1.25},
    "anthropic/claude-3.5-haiku": {"input": 0.80, "output": 4.00},
    "anthropic/claude-3.5-sonnet": {"input": 6.00, "output": 30.00},
    "anthropic/claude-3.7-sonnet": {"input": 3.00, "output": 15.00},
    "anthropic/claude-sonnet-4": {"input": 3.00, "output": 15.00},
    "anthropic/claude-sonnet-4.5": {"input": 3.00, "output": 15.00},
    "anthropic/claude-sonnet-4.6": {"input": 3.00, "output": 15.00},
    "anthropic/claude-haiku-4.5": {"input": 1.00, "output": 5.00},
    "anthropic/claude-opus-4": {"input": 15.00, "output": 75.00},
    "anthropic/claude-opus-4.1": {"input": 15.00, "output": 75.00},
    "anthropic/claude-opus-4.5": {"input": 5.00, "output": 25.00},
    "anthropic/claude-opus-4.6": {"input": 5.00, "output": 25.00},
    # Google
    "google/gemini-2.0-flash-lite-001": {"input": 0.075, "output": 0.30},
    "google/gemini-2.0-flash-001": {"input": 0.10, "output": 0.40},
    "google/gemini-2.5-flash-lite": {"input": 0.10, "output": 0.40},
    "google/gemini-2.5-flash": {"input": 0.30, "output": 2.50},
    "google/gemini-2.5-pro": {"input": 1.25, "output": 10.00},
    "google/gemini-3-flash-preview": {"input": 0.50, "output": 3.00},
    "google/gemini-3-pro-preview": {"input": 2.00, "output": 12.00},
    "google/gemini-3.1-flash-lite-preview": {"input": 0.25, "output": 1.50},
    "google/gemini-3.1-pro-preview": {"input": 2.00, "output": 12.00},
    # xAI
    "x-ai/grok-3-mini": {"input": 0.30, "output": 0.50},
    "x-ai/grok-3": {"input": 3.00, "output": 15.00},
    "x-ai/grok-4-fast": {"input": 0.20, "output": 0.50},
    "x-ai/grok-4": {"input": 3.00, "output": 15.00},
    "x-ai/grok-4.1-fast": {"input": 0.20, "output": 0.50},
    "x-ai/grok-4.20-beta": {"input": 2.00, "output": 6.00},
    # Mistral
    "mistralai/mistral-small-3.1-24b-instruct": {"input": 0.35, "output": 0.56},
    "mistralai/mistral-small-3.2-24b-instruct": {"input": 0.06, "output": 0.18},
    "mistralai/mistral-medium-3.1": {"input": 0.40, "output": 2.00},
    "mistralai/mistral-large-2512": {"input": 0.50, "output": 1.50},
    "mistralai/codestral-2508": {"input": 0.30, "output": 0.90},
    # DeepSeek
    "deepseek/deepseek-chat": {"input": 0.32, "output": 0.89},
    "deepseek/deepseek-chat-v3.1": {"input": 0.15, "output": 0.75},
    "deepseek/deepseek-r1": {"input": 0.70, "output": 2.50},
    "deepseek/deepseek-r1-0528": {"input": 0.45, "output": 2.15},
    "deepseek/deepseek-v3.2": {"input": 0.26, "output": 0.38},
    # Moonshot / Kimi
    "moonshotai/kimi-k2": {"input": 0.55, "output": 2.20},
    "moonshotai/kimi-k2-0905": {"input": 0.40, "output": 2.00},
    "moonshotai/kimi-k2.5": {"input": 0.45, "output": 2.20},
    # Qwen
    "qwen/qwen-2.5-72b-instruct": {"input": 0.12, "output": 0.39},
    "qwen/qwen3-32b": {"input": 0.08, "output": 0.24},
    "qwen/qwen3-235b-a22b": {"input": 0.455, "output": 1.82},
    "qwen/qwen3-coder": {"input": 0.22, "output": 1.00},
    "qwen/qwen3-max": {"input": 1.20, "output": 6.00},
    "qwen/qwen3.5-flash-02-23": {"input": 0.10, "output": 0.40},
    "qwen/qwen3.5-397b-a17b": {"input": 0.39, "output": 2.34},
    # Meta Llama
    "meta-llama/llama-3.3-70b-instruct": {"input": 0.10, "output": 0.32},
    "meta-llama/llama-3.1-8b-instruct": {"input": 0.02, "output": 0.05},
    "meta-llama/llama-4-maverick": {"input": 0.15, "output": 0.60},
    "meta-llama/llama-4-scout": {"input": 0.08, "output": 0.30},
    # Autres
    "microsoft/phi-4": {"input": 0.06, "output": 0.14},
    "amazon/nova-micro-v1": {"input": 0.035, "output": 0.14},
    "amazon/nova-lite-v1": {"input": 0.06, "output": 0.24},
    "cohere/command-a": {"input": 2.50, "output": 10.00},
    "inception/mercury-2": {"input": 0.25, "output": 0.75},
}


def set_dependencies(db, ollama, openrouter):
    global _db, _ollama, _openrouter
    _db = db
    _ollama = ollama
    _openrouter = openrouter


class EnableModelRequest(BaseModel):
    model_id: str
    name: str = ""
    provider: str
    category: str = "free"
    cost: str = "Gratuit"


class DisableModelRequest(BaseModel):
    model_id: str


@router.get("/ollama")
async def get_ollama_models():
    if not _ollama:
        return {"models": [], "available": False}
    available = await _ollama.is_available()
    if not available:
        return {"models": [], "available": False}
    models = await _ollama.list_models_with_details()
    return {"models": models, "available": True}


@router.get("/openrouter")
async def get_openrouter_models():
    if not _openrouter:
        return {"models": [], "available": False}
    available = await _openrouter.is_available()
    models = await _openrouter.list_models()
    credits = await _openrouter.get_credits()
    return {
        "models": [{"model_id": m, "name": m.split("/")[-1]} for m in models],
        "available": available,
        "credits": credits,
    }


@router.get("/enabled")
async def get_enabled_models():
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    return {"models": _db.get_enabled_models()}


@router.post("/enabled")
async def enable_model(req: EnableModelRequest):
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    name = req.name or req.model_id.split("/")[-1]
    _db.add_enabled_model(
        model_id=req.model_id,
        name=name,
        provider=req.provider,
        category=req.category,
        cost=req.cost,
    )
    return {"status": "enabled", "model_id": req.model_id}


@router.delete("/enabled/{model_id:path}")
async def disable_model(model_id: str):
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    _db.remove_enabled_model(model_id)
    return {"status": "disabled", "model_id": model_id}


@router.get("/status")
async def get_providers_status():
    ollama_ok = await _ollama.is_available() if _ollama else False
    openrouter_ok = await _openrouter.is_available() if _openrouter else False
    return {
        "ollama": {"available": ollama_ok},
        "openrouter": {"available": openrouter_ok},
    }


@router.get("/catalog")
async def get_catalog():
    """Catalogue complet des modèles disponibles."""
    catalog = []

    # Ollama
    if _ollama and await _ollama.is_available():
        ollama_models = await _ollama.list_models_with_details()
        for m in ollama_models:
            catalog.append({
                "model_id": m["name"],
                "name": m["name"],
                "provider": "ollama",
                "category": "local",
                "cost": "Gratuit (local)",
                "size": m.get("size", ""),
            })

    # OpenRouter — always show hardcoded list
    if _openrouter:
        or_models = await _openrouter.list_models()
        for m in or_models:
            name = m.split("/")[-1]
            is_free = ":free" in m
            pricing = OPENROUTER_PRICING.get(m, {})
            catalog.append({
                "model_id": m,
                "name": name,
                "provider": "openrouter",
                "category": "free" if is_free else "paid",
                "cost": "Gratuit" if is_free else "Payant",
                "price_input": pricing.get("input", None),
                "price_output": pricing.get("output", None),
            })

    # Marquer ceux qui sont enabled + ajouter ping cache
    enabled = {m["model_id"] for m in (_db.get_enabled_models() if _db else [])}
    for item in catalog:
        item["enabled"] = item["model_id"] in enabled
        ping = _ping_cache.get(item["model_id"])
        if ping:
            item["ping"] = ping

    return {"catalog": catalog}


# ────────── Ping ──────────

async def _ping_one_model(model_id: str, provider: str) -> dict:
    """Ping un seul modèle avec un appel ultra-léger."""
    t0 = time.time()
    try:
        if provider == "ollama":
            resp = await _ollama.chat(model_id, "Reply OK.", "Hi", max_tokens=5)
            latency = int((time.time() - t0) * 1000)
            if not resp or (isinstance(resp, str) and "error" in resp.lower() and resp.strip().startswith("{")):
                return {"ok": False, "latency_ms": latency, "error": resp or "empty", "ts": time.time()}
            return {"ok": True, "latency_ms": latency, "error": "", "ts": time.time()}
        else:
            # Appel direct ultra-léger, sans retry
            url = f"{_openrouter.BASE_URL}/chat/completions"
            headers = {
                "Authorization": f"Bearer {_openrouter.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:3001",
                "X-Title": "Scrabble AI Arena",
            }
            payload = {
                "model": model_id,
                "messages": [{"role": "user", "content": "Hi"}],
            }
            if not model_id.startswith("openai/"):
                payload["max_tokens"] = 1
            response = await _openrouter.client.post(url, json=payload, headers=headers, timeout=15.0)
            latency = int((time.time() - t0) * 1000)
            if response.status_code == 200:
                return {"ok": True, "latency_ms": latency, "error": "", "ts": time.time()}
            elif response.status_code == 429:
                return {"ok": True, "latency_ms": latency, "error": "rate-limited", "ts": time.time()}
            else:
                body = response.text[:150]
                return {"ok": False, "latency_ms": latency, "error": f"HTTP {response.status_code}: {body}", "ts": time.time()}
    except Exception as e:
        return {"ok": False, "latency_ms": int((time.time() - t0) * 1000), "error": str(e)[:150], "ts": time.time()}


@router.post("/ping")
async def ping_all_models():
    """Ping tous les modèles activés en parallèle."""
    global _ping_cache
    if not _db:
        raise HTTPException(500, "Database non initialisée")

    enabled = _db.get_enabled_models()
    if not enabled:
        return {"total": 0, "alive": 0, "dead": 0, "models": {}}

    tasks = {}
    for m in enabled:
        model_id = m["model_id"]
        provider = m["provider"]
        tasks[model_id] = _ping_one_model(model_id, provider)

    print(f"\n🏓 Ping de {len(tasks)} modèles en cours...")
    results_list = await asyncio.gather(*tasks.values())

    results = {}
    alive = 0
    for model_id, result in zip(tasks.keys(), results_list):
        results[model_id] = result
        _ping_cache[model_id] = result
        if result["ok"]:
            alive += 1
            print(f"  ✅ {model_id} — {result['latency_ms']}ms")
        else:
            err = result["error"][:60] if result["error"] else "?"
            print(f"  ❌ {model_id} — {err}")

    dead = len(results) - alive
    print(f"🏓 Résultat: {alive} OK, {dead} KO\n")

    return {"total": len(results), "alive": alive, "dead": dead, "models": results}


@router.get("/ping")
async def get_ping_results():
    """Retourne les résultats du dernier ping (cache)."""
    return {
        "total": len(_ping_cache),
        "alive": sum(1 for v in _ping_cache.values() if v["ok"]),
        "dead": sum(1 for v in _ping_cache.values() if not v["ok"]),
        "models": _ping_cache,
    }


@router.post("/ping/{model_id:path}")
async def ping_single_model(model_id: str):
    """Ping un seul modèle et met à jour le cache."""
    global _ping_cache
    # Déterminer le provider
    ollama_models = await _ollama.list_models() if _ollama else []
    provider = "ollama" if model_id in ollama_models else "openrouter"
    result = await _ping_one_model(model_id, provider)
    _ping_cache[model_id] = result
    status = "✅" if result["ok"] else "❌"
    print(f"🏓 Ping {model_id} → {status} ({result['latency_ms']}ms)")
    return {"model_id": model_id, **result}
