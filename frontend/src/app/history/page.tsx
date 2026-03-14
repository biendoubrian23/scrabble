"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { clsx } from "clsx";
import {
  History,
  ChevronRight,
  Trophy,
  Clock,
  Users,
  Hash,
  Star,
  X,
} from "lucide-react";
import { getGamesPaginated, getGameDetail } from "@/lib/api";

interface GameSummaryData {
  game_id: string;
  session_id: string;
  created_at: string;
  status: string;
  winner: string | null;
  winner_score: number | null;
  player_count: number;
  rounds: number;
  duration: number | null;
  highest_word: string | null;
  highest_word_score: number | null;
  players: {
    model_id: string;
    provider: string;
    score: number;
    rank: number;
    words_played: string[];
  }[];
}

interface GameDetailData extends GameSummaryData {
  events: {
    id: number;
    event_type: string;
    model_id: string | null;
    round: number | null;
    data: Record<string, unknown>;
    timestamp: string;
  }[];
}

export default function HistoryPage() {
  const [games, setGames] = useState<GameSummaryData[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [selectedGame, setSelectedGame] = useState<GameDetailData | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    getGamesPaginated(page, 20)
      .then((data) => {
        setGames(data.games as unknown as GameSummaryData[]);
        setTotal(data.total);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [page]);

  const handleViewDetail = async (gameId: string) => {
    setDetailLoading(true);
    try {
      const detail = await getGameDetail(gameId);
      setSelectedGame(detail as unknown as GameDetailData);
    } catch {
      // ignore
    } finally {
      setDetailLoading(false);
    }
  };

  const totalPages = Math.ceil(total / 20);

  const formatDate = (dateStr: string) => {
    try {
      return new Date(dateStr).toLocaleDateString("fr-FR", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return dateStr;
    }
  };

  const formatDuration = (seconds: number | null) => {
    if (!seconds) return "—";
    if (seconds < 60) return `${Math.round(seconds)}s`;
    return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-green-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Historique</h1>
        <p className="text-sm text-gray-500 mt-1">
          {total} partie{total > 1 ? "s" : ""} enregistrée{total > 1 ? "s" : ""}
        </p>
      </div>

      {games.length === 0 ? (
        <div className="card text-center py-12">
          <History className="w-8 h-8 text-gray-300 mx-auto mb-3" />
          <p className="text-sm text-gray-500">Aucune partie jouée pour le moment</p>
        </div>
      ) : (
        <>
          <div className="space-y-2">
            {games.map((game, i) => {
              const winnerName = game.winner?.split("/").pop() || game.winner;
              return (
                <motion.div
                  key={game.game_id}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.03 }}
                  onClick={() => handleViewDetail(game.game_id)}
                  className="card flex items-center gap-4 cursor-pointer hover:shadow-md transition-shadow"
                >
                  {/* Status */}
                  <div className={clsx(
                    "w-10 h-10 rounded-lg flex items-center justify-center flex-shrink-0",
                    game.status === "completed" ? "bg-green-50" : "bg-gray-50"
                  )}>
                    <Trophy className={clsx(
                      "w-5 h-5",
                      game.status === "completed" ? "text-green-600" : "text-gray-400"
                    )} />
                  </div>

                  {/* Info */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-medium text-gray-900">
                        {winnerName
                          ? `Gagnant : ${winnerName}`
                          : game.status === "completed"
                          ? "Partie terminée"
                          : "En cours"}
                      </p>
                      {game.winner_score && (
                        <span className="badge badge-green">{game.winner_score} pts</span>
                      )}
                    </div>
                    <div className="flex items-center gap-3 mt-1 text-xs text-gray-400">
                      <span className="flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        {formatDate(game.created_at)}
                      </span>
                      <span className="flex items-center gap-1">
                        <Users className="w-3 h-3" />
                        {game.player_count} joueurs
                      </span>
                      <span className="flex items-center gap-1">
                        <Hash className="w-3 h-3" />
                        {game.rounds} rounds
                      </span>
                      <span>{formatDuration(game.duration)}</span>
                    </div>
                  </div>

                  {/* Best word */}
                  {game.highest_word && (
                    <div className="text-right flex-shrink-0">
                      <div className="flex items-center gap-1 text-xs text-amber-600">
                        <Star className="w-3 h-3" />
                        {game.highest_word}
                      </div>
                      <p className="text-[10px] text-gray-400">{game.highest_word_score} pts</p>
                    </div>
                  )}

                  <ChevronRight className="w-4 h-4 text-gray-300 flex-shrink-0" />
                </motion.div>
              );
            })}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-2">
              <button
                onClick={() => setPage(Math.max(1, page - 1))}
                disabled={page <= 1}
                className="px-3 py-1.5 text-sm bg-gray-100 rounded-lg hover:bg-gray-200 disabled:opacity-50 transition-colors"
              >
                Précédent
              </button>
              <span className="text-sm text-gray-500">
                Page {page}/{totalPages}
              </span>
              <button
                onClick={() => setPage(Math.min(totalPages, page + 1))}
                disabled={page >= totalPages}
                className="px-3 py-1.5 text-sm bg-gray-100 rounded-lg hover:bg-gray-200 disabled:opacity-50 transition-colors"
              >
                Suivant
              </button>
            </div>
          )}
        </>
      )}

      {/* Detail modal */}
      {selectedGame && (
        <div
          className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4"
          onClick={() => setSelectedGame(null)}
        >
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            onClick={(e) => e.stopPropagation()}
            className="bg-white rounded-2xl p-6 max-w-2xl w-full shadow-2xl max-h-[80vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-gray-900">Détail de la partie</h2>
              <button onClick={() => setSelectedGame(null)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Players ranking */}
            <div className="space-y-2 mb-4">
              <h3 className="text-sm font-semibold text-gray-700">Classement</h3>
              {selectedGame.players
                ?.sort((a, b) => a.rank - b.rank)
                .map((p) => {
                  const name = p.model_id.split("/").pop() || p.model_id;
                  return (
                    <div
                      key={p.model_id}
                      className="flex items-center justify-between bg-gray-50 rounded-lg px-3 py-2"
                    >
                      <div className="flex items-center gap-2">
                        <span className={clsx(
                          "w-5 h-5 rounded-full flex items-center justify-center text-xs font-bold",
                          p.rank === 1 ? "bg-yellow-400 text-yellow-900" :
                          p.rank === 2 ? "bg-gray-300 text-gray-700" :
                          "bg-gray-100 text-gray-500"
                        )}>
                          {p.rank}
                        </span>
                        <span className="text-sm font-medium text-gray-900">{name}</span>
                        <span className="text-[10px] text-gray-400">{p.provider}</span>
                      </div>
                      <div className="text-right">
                        <span className="text-sm font-bold text-gray-900">{p.score} pts</span>
                        <p className="text-[10px] text-gray-400">{p.words_played?.length || 0} mots</p>
                      </div>
                    </div>
                  );
                })}
            </div>

            {/* Events timeline */}
            {selectedGame.events && selectedGame.events.length > 0 && (
              <div>
                <h3 className="text-sm font-semibold text-gray-700 mb-2">
                  Événements ({selectedGame.events.length})
                </h3>
                <div className="max-h-60 overflow-y-auto space-y-1">
                  {selectedGame.events.slice(0, 100).map((evt) => {
                    const name = evt.model_id?.split("/").pop() || "";
                    return (
                      <div
                        key={evt.id}
                        className="flex items-center gap-2 text-xs py-1 border-b border-gray-50"
                      >
                        <span className={clsx(
                          "badge",
                          evt.event_type === "word_played" ? "badge-green" :
                          evt.event_type === "chat" ? "badge-blue" :
                          evt.event_type === "invalid_word" ? "badge-red" :
                          evt.event_type === "game_end" ? "badge-amber" :
                          "badge-gray"
                        )}>
                          {evt.event_type}
                        </span>
                        {name && <span className="font-medium text-gray-700">{name}</span>}
                        {evt.round && <span className="text-gray-400">R{evt.round}</span>}
                        {evt.data?.word ? (
                          <span className="text-green-600 font-medium">
                            &quot;{String(evt.data.word)}&quot;
                            {evt.data.score ? ` +${evt.data.score}` : null}
                          </span>
                        ) : null}
                        {evt.data?.message ? (
                          <span className="text-gray-500 truncate max-w-xs">
                            {String(evt.data.message)}
                          </span>
                        ) : null}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </motion.div>
        </div>
      )}
    </div>
  );
}
