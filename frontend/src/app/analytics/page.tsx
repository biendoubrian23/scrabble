"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { clsx } from "clsx";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
} from "recharts";
import { BarChart3, TrendingUp, PieChartIcon, Activity } from "lucide-react";
import { getAnalytics, getStats } from "@/lib/api";

const COLORS = ["#16a34a", "#2563eb", "#d97706", "#e11d48", "#7c3aed", "#0891b2", "#be123c", "#4f46e5"];

interface AnalyticsInfo {
  total_games: number;
  total_sessions: number;
  avg_game_duration: number;
  avg_score: number;
  top_models: { model_id: string; wins: number; avg_score: number }[];
  score_distribution: { range: string; count: number }[];
  games_over_time: { date: string; count: number }[];
}

interface ModelStatsRow {
  model_id: string;
  games_played: number;
  wins: number;
  win_rate: number;
  avg_score: number;
  avg_word_score: number;
  avg_invalid_attempts: number;
  score_history: number[];
}

export default function AnalyticsPage() {
  const [analytics, setAnalytics] = useState<AnalyticsInfo | null>(null);
  const [modelStats, setModelStats] = useState<ModelStatsRow[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      getAnalytics().then((d) => setAnalytics(d as unknown as AnalyticsInfo)),
      getStats().then((d) => setModelStats(d as unknown as ModelStatsRow[])),
    ])
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-green-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  // Prepare chart data
  const winRateData = modelStats
    .filter((m) => m.games_played > 0)
    .sort((a, b) => b.win_rate - a.win_rate)
    .slice(0, 10)
    .map((m) => ({
      name: m.model_id.split("/").pop() || m.model_id,
      winRate: Math.round(m.win_rate * 100),
      avgScore: Math.round(m.avg_score),
    }));

  const winsData = modelStats
    .filter((m) => m.wins > 0)
    .sort((a, b) => b.wins - a.wins)
    .slice(0, 8)
    .map((m) => ({
      name: m.model_id.split("/").pop() || m.model_id,
      value: m.wins,
    }));

  const scoreEvolution = modelStats
    .filter((m) => m.score_history && m.score_history.length > 1)
    .slice(0, 4)
    .map((m) => ({
      model_id: m.model_id.split("/").pop() || m.model_id,
      scores: m.score_history,
    }));

  // Build line chart data
  const maxLen = Math.max(...scoreEvolution.map((m) => m.scores.length), 0);
  const evolutionData = Array.from({ length: maxLen }, (_, i) => {
    const point: Record<string, number | string> = { game: i + 1 };
    for (const m of scoreEvolution) {
      if (i < m.scores.length) {
        point[m.model_id] = m.scores[i];
      }
    }
    return point;
  });

  const wordScoreData = modelStats
    .filter((m) => m.games_played > 0)
    .sort((a, b) => b.avg_word_score - a.avg_word_score)
    .slice(0, 10)
    .map((m) => ({
      name: m.model_id.split("/").pop() || m.model_id,
      avgWordScore: Number(m.avg_word_score.toFixed(1)),
      invalidAttempts: Number(m.avg_invalid_attempts.toFixed(1)),
    }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Analytics</h1>
        <p className="text-sm text-gray-500 mt-1">Analyse détaillée des performances</p>
      </div>

      {/* Summary */}
      {analytics && (
        <div className="grid grid-cols-4 gap-4">
          {[
            { label: "Total parties", value: analytics.total_games, icon: BarChart3, color: "text-blue-600", bg: "bg-blue-50" },
            { label: "Sessions", value: analytics.total_sessions, icon: Activity, color: "text-green-600", bg: "bg-green-50" },
            { label: "Durée moy.", value: `${Math.round(analytics.avg_game_duration)}s`, icon: TrendingUp, color: "text-amber-600", bg: "bg-amber-50" },
            { label: "Score moyen", value: Math.round(analytics.avg_score), icon: PieChartIcon, color: "text-purple-600", bg: "bg-purple-50" },
          ].map((c) => (
            <div key={c.label} className="card">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs text-gray-500">{c.label}</span>
                <div className={clsx("w-8 h-8 rounded-lg flex items-center justify-center", c.bg)}>
                  <c.icon className={clsx("w-4 h-4", c.color)} />
                </div>
              </div>
              <p className="text-2xl font-bold text-gray-900">{c.value}</p>
            </div>
          ))}
        </div>
      )}

      {/* Charts grid */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* Win Rate bar chart */}
        <div className="card">
          <h3 className="text-sm font-semibold text-gray-900 mb-4">Win Rate par modèle</h3>
          {winRateData.length > 0 ? (
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={winRateData} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis type="number" domain={[0, 100]} tickFormatter={(v) => `${v}%`} />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={120}
                  tick={{ fontSize: 11 }}
                />
                <Tooltip formatter={(v: number) => `${v}%`} />
                <Bar dataKey="winRate" fill="#16a34a" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-gray-400 text-center py-8">Pas de données</p>
          )}
        </div>

        {/* Wins pie chart */}
        <div className="card">
          <h3 className="text-sm font-semibold text-gray-900 mb-4">Répartition des victoires</h3>
          {winsData.length > 0 ? (
            <ResponsiveContainer width="100%" height={300}>
              <PieChart>
                <Pie
                  data={winsData}
                  cx="50%"
                  cy="50%"
                  outerRadius={100}
                  dataKey="value"
                  label={({ name, percent }) =>
                    `${name} (${(percent * 100).toFixed(0)}%)`
                  }
                  labelLine={false}
                >
                  {winsData.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-gray-400 text-center py-8">Pas de données</p>
          )}
        </div>

        {/* Score Evolution */}
        <div className="card">
          <h3 className="text-sm font-semibold text-gray-900 mb-4">Évolution des scores</h3>
          {evolutionData.length > 0 ? (
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={evolutionData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="game" />
                <YAxis />
                <Tooltip />
                <Legend />
                {scoreEvolution.map((m, i) => (
                  <Line
                    key={m.model_id}
                    type="monotone"
                    dataKey={m.model_id}
                    stroke={COLORS[i % COLORS.length]}
                    strokeWidth={2}
                    dot={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-gray-400 text-center py-8">Pas de données</p>
          )}
        </div>

        {/* Word score vs invalid */}
        <div className="card">
          <h3 className="text-sm font-semibold text-gray-900 mb-4">Score/mot vs Erreurs</h3>
          {wordScoreData.length > 0 ? (
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={wordScoreData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis />
                <Tooltip />
                <Legend />
                <Bar dataKey="avgWordScore" name="Score/mot" fill="#16a34a" radius={[4, 4, 0, 0]} />
                <Bar dataKey="invalidAttempts" name="Erreurs/partie" fill="#e11d48" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-gray-400 text-center py-8">Pas de données</p>
          )}
        </div>
      </div>
    </div>
  );
}
