"""Routes API pour les statistiques et analytics."""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional

router = APIRouter(prefix="/api", tags=["stats"])

_db = None


def set_db(db):
    global _db
    _db = db


@router.get("/stats")
async def get_stats(
    sort_by: str = "win_rate",
    order: str = "desc",
    protocol: Optional[str] = None,
):
    """Liste des stats de tous les modèles, triable, filtrable par protocole."""
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    stats = _db.get_model_stats()

    # Filtre par protocole : on ne retourne que les modèles ayant joué ce protocole
    if protocol:
        filtered = []
        for s in stats:
            ps = s.get("protocol_stats", {}).get(protocol)
            if ps and ps.get("games", 0) > 0:
                # Enrichir avec les stats du protocole
                s["protocol_filter"] = ps
                filtered.append(s)
        stats = filtered

    reverse = order == "desc"
    try:
        stats.sort(key=lambda x: x.get(sort_by, 0) or 0, reverse=reverse)
    except Exception:
        pass
    return {"stats": stats, "count": len(stats)}


@router.get("/stats/compare")
async def compare_models(models: str = Query(..., description="model_ids séparés par des virgules")):
    """Comparaison head-to-head de 2+ modèles."""
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    model_ids = [m.strip() for m in models.split(",") if m.strip()]
    if len(model_ids) < 2:
        raise HTTPException(400, "Au moins 2 modèles requis")

    results = {}
    for mid in model_ids:
        stats = _db.get_model_stats_by_id(mid)
        if stats:
            results[mid] = stats

    if len(results) < 2:
        raise HTTPException(404, "Certains modèles non trouvés")

    return {"comparison": results, "count": len(results)}


@router.get("/stats/{model_id:path}/card")
async def get_model_card(model_id: str):
    """Fiche complète d'un modèle avec toutes ses métriques — la "card" du modèle."""
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    stats = _db.get_model_stats_by_id(model_id)
    if not stats:
        raise HTTPException(404, "Modèle non trouvé")

    # Récupérer les dernières parties de ce modèle
    recent_games = _db.get_model_recent_games(model_id, limit=10)

    return {
        "model_id": model_id,
        "card": {
            "performance": {
                "total_games": stats["total_games"],
                "wins": stats["wins"],
                "losses": stats["losses"],
                "win_rate": stats["win_rate"],
                "avg_score": stats["avg_score"],
                "max_score": stats["max_score"],
                "avg_rank": stats["avg_rank"],
                "avg_margin": stats["avg_margin"],
                "score_variance": stats["score_variance"],
            },
            "lexical": {
                "total_words_played": stats["total_words_played"],
                "avg_word_length": stats["avg_word_length"],
                "avg_word_score": stats["avg_word_score"],
                "best_word": stats["best_word"],
                "best_word_score": stats["best_word_score"],
                "unique_words_count": stats["unique_words_count"],
                "lexical_diversity": stats["lexical_diversity"],
                "rare_letters_usage": stats["rare_letters_usage"],
            },
            "strategy": {
                "premium_dl": stats["premium_dl"],
                "premium_tl": stats["premium_tl"],
                "premium_dw": stats["premium_dw"],
                "premium_tw": stats["premium_tw"],
                "parallel_words_count": stats["parallel_words_count"],
            },
            "rack_management": {
                "total_exchanges": stats["total_exchanges"],
                "total_skips": stats["total_skips"],
                "total_blanks_used": stats["total_blanks_used"],
                "total_forced_passes": stats["total_forced_passes"],
            },
            "robustness": {
                "score_variance": stats["score_variance"],
                "valid_play_rate": stats["valid_play_rate"],
                "total_invalid": stats["total_invalid"],
            },
            "timing": {
                "avg_turn_time": stats["avg_turn_time"],
                "total_turns_played": stats["total_turns_played"],
            },
            "protocol_breakdown": stats["protocol_stats"],
        },
        "recent_games": recent_games,
    }


@router.get("/stats/{model_id:path}")
async def get_model_stats(model_id: str):
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    stats = _db.get_model_stats_by_id(model_id)
    if not stats:
        raise HTTPException(404, "Modèle non trouvé")
    return stats


@router.get("/leaderboard")
async def get_leaderboard(
    sort_by: str = Query("win_rate", description="Critère de tri"),
    protocol: Optional[str] = Query(None, description="Filtrer par protocole"),
    limit: int = Query(20, ge=1, le=100),
):
    """Classement des modèles par n'importe quelle métrique."""
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    stats = _db.get_model_stats()

    if protocol:
        stats = [
            s for s in stats
            if s.get("protocol_stats", {}).get(protocol, {}).get("games", 0) > 0
        ]

    try:
        stats.sort(key=lambda x: x.get(sort_by, 0) or 0, reverse=True)
    except Exception:
        pass

    for i, s in enumerate(stats[:limit], 1):
        s["leaderboard_rank"] = i

    return {
        "leaderboard": stats[:limit],
        "sort_by": sort_by,
        "protocol": protocol,
        "total_models": len(stats),
    }


@router.get("/games/paginated")
async def get_games_paginated(
    page: int = Query(1, ge=1),
    per_page: int = Query(30, ge=1, le=100),
    protocol: Optional[str] = None,
):
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    return _db.get_games_paginated(page, per_page, protocol=protocol)


@router.get("/sessions")
async def get_sessions():
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    return {"sessions": _db.get_sessions()}


@router.get("/analytics")
async def get_analytics(protocol: Optional[str] = None):
    """Vue analytics enrichie avec leaderboards multiples."""
    if not _db:
        raise HTTPException(500, "Database non initialisée")
    stats = _db.get_model_stats()
    if not stats:
        return {"models": [], "overview": {}}

    # Filtre protocole
    if protocol:
        stats = [
            s for s in stats
            if s.get("protocol_stats", {}).get(protocol, {}).get("games", 0) > 0
        ]

    if not stats:
        return {"models": [], "overview": {}}

    total_games = sum(s["total_games"] for s in stats) // max(len(stats), 1)
    avg_score = sum(s["avg_score"] for s in stats) / max(len(stats), 1)

    # Leaderboards
    by_winrate = sorted(stats, key=lambda x: x["win_rate"], reverse=True)
    by_score = sorted(stats, key=lambda x: x["avg_score"], reverse=True)
    by_words = sorted(stats, key=lambda x: x["avg_word_score"], reverse=True)
    by_diversity = sorted(stats, key=lambda x: x.get("lexical_diversity", 0), reverse=True)
    by_margin = sorted(stats, key=lambda x: x.get("avg_margin", 0), reverse=True)
    by_consistency = sorted(stats, key=lambda x: x.get("score_variance", 999))  # lower = better
    by_rare = sorted(
        stats,
        key=lambda x: sum((x.get("rare_letters_usage") or {}).values()),
        reverse=True,
    )

    return {
        "models": stats,
        "overview": {
            "total_models": len(stats),
            "total_games": total_games,
            "avg_score": round(avg_score, 1),
            "protocol_filter": protocol,
        },
        "leaderboards": {
            "by_win_rate": by_winrate[:10],
            "by_avg_score": by_score[:10],
            "by_word_efficiency": by_words[:10],
            "by_lexical_diversity": by_diversity[:10],
            "by_victory_margin": by_margin[:10],
            "by_consistency": by_consistency[:10],
            "by_rare_letters": by_rare[:10],
        },
    }


@router.get("/protocols")
async def get_protocols():
    """Liste les protocoles disponibles avec leur description."""
    return {
        "protocols": [
            {"id": "blind", "name": "Aveugle", "description": "Aucun accès dictionnaire. Capacité lexicale brute."},
            {"id": "tool", "name": "Outil", "description": "Accès limité au dictionnaire (budget strict)."},
            {"id": "timed", "name": "Chronométré", "description": "Timeout strict par tour. Réactivité sous pression."},
            {"id": "mirror", "name": "Miroir", "description": "Tirage identique pour tous. Comparaison équitable."},
            {"id": "no_exchange", "name": "Sans échange", "description": "Aucun échange autorisé. Lexique pur."},
            {"id": "full_history", "name": "Historique complet", "description": "L'IA reçoit l'historique complet des coups."},
            {"id": "speed", "name": "Rapide", "description": "Partie ultra-rapide, peu de tours."},
        ]
    }


@router.get("/dictionary/info")
async def dictionary_info():
    from game.dictionary import get_dictionary_size
    return {"size": get_dictionary_size(), "language": "fr"}
