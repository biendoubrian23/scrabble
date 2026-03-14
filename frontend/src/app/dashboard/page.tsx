"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { clsx } from "clsx";
import {
  Trophy,
  Target,
  Gamepad2,
  TrendingUp,
  Award,
  Zap,
  BookOpen,
  AlertTriangle,
} from "lucide-react";
import { getStats, getDictionaryInfo } from "@/lib/api";

interface ModelStatsData {
  model_id: string;
  provider: string;
  games_played: number;
  wins: number;
  win_rate: number;
  avg_score: number;
  max_score: number;
  total_words: number;
  avg_words_per_game: number;
  avg_word_score: number;
  best_word: string;
  best_word_score: number;
  avg_invalid_attempts: number;
  avg_exchanges: number;
  avg_premium_cells: number;
  score_variance: number;
}

interface DictInfo {
  total_words: number;
  source: string;
}

export default function DashboardPage() {
  const [stats, setStats] = useState<ModelStatsData[]>([]);
  const [dictInfo, setDictInfo] = useState<DictInfo | null>(null);
  const [selectedModel, setSelectedModel] = useState<ModelStatsData | null>(null);
  const [sortBy, setSortBy] = useState<"win_rate" | "avg_score" | "games_played">("win_rate");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      getStats().then((d) => setStats(d as unknown as ModelStatsData[])),
      getDictionaryInfo().then((d) => setDictInfo(d as unknown as DictInfo)),
    ])
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const sorted = [...stats].sort((a, b) => {
    if (sortBy === "win_rate") return b.win_rate - a.win_rate;
    if (sortBy === "avg_score") return b.avg_score - a.avg_score;
    return b.games_played - a.games_played;
  });

  const totalGames = stats.reduce((s, m) => s + m.games_played, 0);
  const avgScore = stats.length ? stats.reduce((s, m) => s + m.avg_score, 0) / stats.length : 0;
  const bestModel = sorted[0];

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
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-sm text-gray-500 mt-1">Vue d&apos;ensemble des performances</p>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-4 gap-4">
        {[
          {
            label: "Parties jouées",
            value: totalGames,
            icon: Gamepad2,
            color: "text-blue-600",
            bg: "bg-blue-50",
          },
          {
            label: "Modèles actifs",
            value: stats.length,
            icon: Target,
            color: "text-green-600",
            bg: "bg-green-50",
          },
          {
            label: "Score moyen",
            value: Math.round(avgScore),
            icon: TrendingUp,
            color: "text-amber-600",
            bg: "bg-amber-50",
          },
          {
            label: "Mots dictionnaire",
            value: dictInfo?.total_words?.toLocaleString() || "—",
            icon: BookOpen,
            color: "text-purple-600",
            bg: "bg-purple-50",
          },
        ].map((card) => (
          <motion.div
            key={card.label}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="card"
          >
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs text-gray-500">{card.label}</span>
              <div className={clsx("w-8 h-8 rounded-lg flex items-center justify-center", card.bg)}>
                <card.icon className={clsx("w-4 h-4", card.color)} />
              </div>
            </div>
            <p className="text-2xl font-bold text-gray-900">{card.value}</p>
          </motion.div>
        ))}
      </div>

      {/* Sort controls */}
      <div className="flex items-center gap-2">
        <span className="text-xs text-gray-500">Trier par :</span>
        {[
          { key: "win_rate" as const, label: "Win rate" },
          { key: "avg_score" as const, label: "Score moyen" },
          { key: "games_played" as const, label: "Parties" },
        ].map((opt) => (
          <button
            key={opt.key}
            onClick={() => setSortBy(opt.key)}
            className={clsx(
              "px-3 py-1 rounded-full text-xs font-medium transition-colors",
              sortBy === opt.key
                ? "bg-green-100 text-green-700"
                : "bg-gray-100 text-gray-600 hover:bg-gray-200"
            )}
          >
            {opt.label}
          </button>
        ))}
      </div>

      {/* Rankings */}
      {stats.length === 0 ? (
        <div className="card text-center py-12">
          <AlertTriangle className="w-8 h-8 text-gray-300 mx-auto mb-3" />
          <p className="text-sm text-gray-500">Aucune statistique disponible. Lancez des parties d&apos;abord !</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {sorted.map((model, i) => {
            const name = model.model_id.split("/").pop() || model.model_id;
            return (
              <motion.div
                key={model.model_id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.05 }}
                onClick={() => setSelectedModel(model)}
                className="card cursor-pointer hover:shadow-md transition-shadow"
              >
                <div className="flex items-start justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <span className={clsx(
                      "w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold",
                      i === 0 ? "bg-yellow-400 text-yellow-900" :
                      i === 1 ? "bg-gray-300 text-gray-700" :
                      i === 2 ? "bg-orange-200 text-orange-800" :
                      "bg-gray-100 text-gray-500"
                    )}>
                      {i + 1}
                    </span>
                    <div>
                      <p className="font-semibold text-sm text-gray-900 truncate max-w-[180px]" title={model.model_id}>
                        {name}
                      </p>
                      <p className="text-[10px] text-gray-400">{model.provider}</p>
                    </div>
                  </div>
                  {i === 0 && <Trophy className="w-5 h-5 text-yellow-500" />}
                </div>

                <div className="grid grid-cols-3 gap-2 text-center">
                  <div>
                    <p className="text-lg font-bold text-gray-900">
                      {Math.round(model.win_rate * 100)}%
                    </p>
                    <p className="text-[10px] text-gray-400">Win rate</p>
                  </div>
                  <div>
                    <p className="text-lg font-bold text-gray-900">
                      {Math.round(model.avg_score)}
                    </p>
                    <p className="text-[10px] text-gray-400">Score moy.</p>
                  </div>
                  <div>
                    <p className="text-lg font-bold text-gray-900">
                      {model.games_played}
                    </p>
                    <p className="text-[10px] text-gray-400">Parties</p>
                  </div>
                </div>

                {model.best_word && (
                  <div className="mt-3 pt-2 border-t border-gray-100 flex items-center justify-between text-xs">
                    <span className="text-gray-500">Meilleur mot</span>
                    <span className="font-semibold text-green-600">
                      {model.best_word} ({model.best_word_score} pts)
                    </span>
                  </div>
                )}
              </motion.div>
            );
          })}
        </div>
      )}

      {/* Model detail modal */}
      {selectedModel && (
        <div
          className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4"
          onClick={() => setSelectedModel(null)}
        >
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            onClick={(e) => e.stopPropagation()}
            className="bg-white rounded-2xl p-6 max-w-lg w-full shadow-2xl"
          >
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-lg font-bold text-gray-900">
                  {selectedModel.model_id.split("/").pop()}
                </h2>
                <p className="text-xs text-gray-500">{selectedModel.model_id}</p>
              </div>
              <span className="badge badge-green">{selectedModel.provider}</span>
            </div>

            <div className="grid grid-cols-2 gap-3">
              {[
                { label: "Parties", value: selectedModel.games_played },
                { label: "Victoires", value: selectedModel.wins },
                { label: "Win rate", value: `${Math.round(selectedModel.win_rate * 100)}%` },
                { label: "Score moyen", value: Math.round(selectedModel.avg_score) },
                { label: "Score max", value: selectedModel.max_score },
                { label: "Mots totaux", value: selectedModel.total_words },
                { label: "Mots/partie", value: selectedModel.avg_words_per_game.toFixed(1) },
                { label: "Score/mot", value: selectedModel.avg_word_score.toFixed(1) },
                { label: "Meilleur mot", value: `${selectedModel.best_word} (${selectedModel.best_word_score})` },
                { label: "Cases premium/partie", value: selectedModel.avg_premium_cells.toFixed(1) },
                { label: "Échanges/partie", value: selectedModel.avg_exchanges.toFixed(1) },
                { label: "Erreurs/partie", value: selectedModel.avg_invalid_attempts.toFixed(1) },
              ].map((item) => (
                <div key={item.label} className="bg-gray-50 rounded-lg px-3 py-2">
                  <p className="text-[10px] text-gray-500">{item.label}</p>
                  <p className="text-sm font-semibold text-gray-900">{item.value}</p>
                </div>
              ))}
            </div>

            <button
              onClick={() => setSelectedModel(null)}
              className="mt-4 w-full py-2 bg-gray-100 text-gray-600 text-sm rounded-lg hover:bg-gray-200 transition-colors"
            >
              Fermer
            </button>
          </motion.div>
        </div>
      )}
    </div>
  );
}
