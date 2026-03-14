"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { clsx } from "clsx";
import {
  Play,
  Square,
  Zap,
  Trophy,
  MessageSquare,
  ChevronDown,
  ChevronUp,
  Clock,
  Hash,
  Loader2,
  Send,
  Gamepad2,
} from "lucide-react";
import ScrabbleBoard, {
  PlayerRack,
  ScoreDisplay,
  BoardLegend,
} from "@/components/ScrabbleBoard";
import { useWebSocket } from "@/lib/useWebSocket";
import { startGames, stopGames, getEnabledModels } from "@/lib/api";
import type { WSEvent, PlayerInfo, ChatMessage } from "@/lib/types";

// Premium map (mirroring backend)
const PREMIUM_MAP: Record<string, string> = {};
function initPremiumMap() {
  const defs: [number, number, string][] = [
    [0,0,"TW"],[0,7,"TW"],[7,0,"TW"],
    [1,1,"DW"],[2,2,"DW"],[3,3,"DW"],[4,4,"DW"],
    [1,5,"TL"],[5,1,"TL"],[5,5,"TL"],
    [0,3,"DL"],[2,6,"DL"],[3,0,"DL"],[3,7,"DL"],[6,2,"DL"],[6,6,"DL"],[7,3,"DL"],
    [7,7,"ST"],
  ];
  for (const [r, c, t] of defs) {
    // 4-axis symmetry
    const positions = new Set<string>();
    positions.add(`${r},${c}`);
    positions.add(`${r},${14-c}`);
    positions.add(`${14-r},${c}`);
    positions.add(`${14-r},${14-c}`);
    for (const pos of positions) {
      PREMIUM_MAP[pos] = t;
    }
  }
}
initPremiumMap();

interface BoardCellState {
  letter: string | null;
  premium: string | null;
  justPlayed: boolean;
}

function emptyBoard(): BoardCellState[][] {
  return Array.from({ length: 15 }, (_, r) =>
    Array.from({ length: 15 }, (_, c) => ({
      letter: null as string | null,
      premium: PREMIUM_MAP[`${r},${c}`] || null,
      justPlayed: false,
    }))
  );
}

interface EnabledModelData {
  model_id: string;
  provider: string;
  display_name: string;
}

export default function GamePage() {
  // State
  const [board, setBoard] = useState(emptyBoard());
  const [players, setPlayers] = useState<PlayerInfo[]>([]);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [gameStatus, setGameStatus] = useState<"idle" | "playing" | "finished">("idle");
  const [currentRound, setCurrentRound] = useState(0);
  const [tilesRemaining, setTilesRemaining] = useState(102);
  const [sessionInfo, setSessionInfo] = useState<{ total: number; completed: number; session_id: string } | null>(null);
  const [lastEvent, setLastEvent] = useState<string>("");

  // Config
  const [numGames, setNumGames] = useState(1);
  const [playerCount, setPlayerCount] = useState(4);
  const [maxRounds, setMaxRounds] = useState(50);
  const [showConfig, setShowConfig] = useState(true);
  const [enabledModels, setEnabledModels] = useState<EnabledModelData[]>([]);
  const [loading, setLoading] = useState(false);

  // Chat
  const [showChat, setShowChat] = useState(true);
  const chatEndRef = useRef<HTMLDivElement>(null);

  // WebSocket
  const { connected, on } = useWebSocket();

  // Load enabled models
  useEffect(() => {
    getEnabledModels()
      .then((models) => {
        const arr = Array.isArray(models) ? models : [];
        setEnabledModels(arr as unknown as EnabledModelData[]);
      })
      .catch(() => {});
  }, []);

  // WebSocket event handlers
  useEffect(() => {
    const unsubs: (() => void)[] = [];

    unsubs.push(
      on("session_start", (evt: WSEvent) => {
        const d = evt.data;
        setGameStatus("playing");
        setShowConfig(false);
        setSessionInfo({
          total: (d.total_games as number) || 1,
          completed: 0,
          session_id: (d.session_id as string) || "",
        });
        setChatMessages([]);
      })
    );

    unsubs.push(
      on("game_start", (evt: WSEvent) => {
        setBoard(emptyBoard());
        setCurrentRound(0);
        setTilesRemaining(102);
        const playerModels = (evt.data.players as string[]) || [];
        setPlayers(
          playerModels.map((m, i) => ({
            model_id: m,
            provider: m.includes("/") ? "openrouter" : "ollama",
            score: 0,
            rack: [],
            words_played: [],
            invalid_attempts: 0,
            exchanges: 0,
            premium_cells_used: 0,
            is_current: i === 0,
          }))
        );
        setLastEvent(`Nouvelle partie démarrée`);
      })
    );

    unsubs.push(
      on("turn_start", (evt: WSEvent) => {
        const d = evt.data;
        setCurrentRound((d.round as number) || 0);
        const modelId = d.model_id as string;
        setPlayers((prev) =>
          prev.map((p) => ({ ...p, is_current: p.model_id === modelId }))
        );
        if (d.rack) {
          setPlayers((prev) =>
            prev.map((p) =>
              p.model_id === modelId ? { ...p, rack: d.rack as string[] } : p
            )
          );
        }
        setTilesRemaining((d.tiles_remaining as number) ?? tilesRemaining);
      })
    );

    unsubs.push(
      on("word_played", (evt: WSEvent) => {
        const d = evt.data;
        const modelId = d.model_id as string;
        const word = d.word as string;
        const score = d.score as number;
        const positions = d.positions as [number, number, string][];

        // Update board
        if (positions) {
          setBoard((prev) => {
            const newBoard = prev.map((row) =>
              row.map((cell) => ({ ...cell, justPlayed: false }))
            );
            for (const [r, c, letter] of positions) {
              newBoard[r][c] = {
                letter,
                premium: PREMIUM_MAP[`${r},${c}`] || null,
                justPlayed: true,
              };
            }
            return newBoard;
          });
        }

        // Update player
        setPlayers((prev) =>
          prev.map((p) =>
            p.model_id === modelId
              ? {
                  ...p,
                  score: (d.total_score as number) ?? p.score + score,
                  words_played: [...p.words_played, word],
                }
              : p
          )
        );

        const name = modelId.split("/").pop() || modelId;
        setLastEvent(`${name} joue "${word}" (+${score} pts)`);
      })
    );

    unsubs.push(
      on("exchange", (evt: WSEvent) => {
        const d = evt.data;
        const modelId = d.model_id as string;
        const name = modelId.split("/").pop() || modelId;
        setPlayers((prev) =>
          prev.map((p) =>
            p.model_id === modelId
              ? { ...p, exchanges: p.exchanges + 1 }
              : p
          )
        );
        setLastEvent(`${name} échange des lettres`);
      })
    );

    unsubs.push(
      on("skip", (evt: WSEvent) => {
        const d = evt.data;
        const modelId = d.model_id as string;
        const name = modelId.split("/").pop() || modelId;
        setLastEvent(`${name} passe son tour`);
      })
    );

    unsubs.push(
      on("invalid_word", (evt: WSEvent) => {
        const d = evt.data;
        const modelId = d.model_id as string;
        const name = modelId.split("/").pop() || modelId;
        const word = d.word as string;
        setPlayers((prev) =>
          prev.map((p) =>
            p.model_id === modelId
              ? { ...p, invalid_attempts: p.invalid_attempts + 1 }
              : p
          )
        );
        setLastEvent(`${name} tente "${word}" — mot invalide !`);
      })
    );

    unsubs.push(
      on("chat", (evt: WSEvent) => {
        const d = evt.data;
        setChatMessages((prev) => [
          ...prev,
          {
            id: `${Date.now()}-${Math.random()}`,
            game_id: (evt.game_id as string) || "",
            model_id: d.model_id as string,
            message: d.message as string,
            timestamp: evt.timestamp || new Date().toISOString(),
            round: (d.round as number) || 0,
          },
        ]);
      })
    );

    unsubs.push(
      on("game_end", (evt: WSEvent) => {
        const d = evt.data;
        const winner = d.winner as string;
        const name = winner ? (winner.split("/").pop() || winner) : "Égalité";
        setLastEvent(`🏆 Partie terminée — Gagnant : ${name} (${d.winner_score} pts)`);

        // Update session progress
        setSessionInfo((prev) =>
          prev ? { ...prev, completed: prev.completed + 1 } : prev
        );
      })
    );

    unsubs.push(
      on("session_end", () => {
        setGameStatus("finished");
      })
    );

    return () => unsubs.forEach((fn) => fn());
  }, [on]);

  // Scroll chat
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatMessages]);

  // Start games
  const handleStart = useCallback(async () => {
    setLoading(true);
    try {
      await startGames({
        num_games: numGames,
        player_count: playerCount,
        max_rounds: maxRounds,
      });
    } catch (err) {
      console.error(err);
      setLastEvent("Erreur au démarrage");
    } finally {
      setLoading(false);
    }
  }, [numGames, playerCount, maxRounds]);

  // Stop games
  const handleStop = useCallback(async () => {
    try {
      await stopGames();
      setGameStatus("idle");
      setLastEvent("Session arrêtée");
    } catch (err) {
      console.error(err);
    }
  }, []);

  const handleReset = useCallback(() => {
    setGameStatus("idle");
    setBoard(emptyBoard());
    setPlayers([]);
    setChatMessages([]);
    setSessionInfo(null);
    setShowConfig(true);
    setLastEvent("");
    setCurrentRound(0);
    setTilesRemaining(102);
  }, []);

  // Model colors for chat
  const modelColors = useRef<Record<string, string>>({});
  const colorPalette = ["#e11d48", "#2563eb", "#16a34a", "#d97706", "#7c3aed", "#0891b2", "#be123c", "#4f46e5"];
  function getModelColor(modelId: string) {
    if (!modelColors.current[modelId]) {
      const idx = Object.keys(modelColors.current).length;
      modelColors.current[modelId] = colorPalette[idx % colorPalette.length];
    }
    return modelColors.current[modelId];
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Partie de Scrabble</h1>
          <p className="text-sm text-gray-500 mt-1">
            {gameStatus === "idle" && "Configurez et lancez une partie"}
            {gameStatus === "playing" && lastEvent}
            {gameStatus === "finished" && "Session terminée"}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className={clsx("flex items-center gap-2 text-xs", connected ? "text-green-600" : "text-red-500")}>
            <div className={clsx("w-2 h-2 rounded-full", connected ? "bg-green-500 animate-pulse" : "bg-red-500")} />
            {connected ? "Connecté" : "Déconnecté"}
          </div>

          {gameStatus === "idle" && (
            <button
              onClick={handleStart}
              disabled={loading || enabledModels.length < 2}
              className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-sm font-medium"
            >
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
              Lancer
            </button>
          )}
          {gameStatus === "playing" && (
            <button
              onClick={handleStop}
              className="flex items-center gap-2 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors text-sm font-medium"
            >
              <Square className="w-4 h-4" />
              Arrêter
            </button>
          )}
          {gameStatus === "finished" && (
            <button
              onClick={handleReset}
              className="flex items-center gap-2 px-4 py-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition-colors text-sm font-medium"
            >
              <Zap className="w-4 h-4" />
              Nouvelle session
            </button>
          )}
        </div>
      </div>

      {/* Config panel */}
      <AnimatePresence>
        {showConfig && gameStatus === "idle" && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="card overflow-hidden"
          >
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold text-gray-900">Configuration</h2>
              <button onClick={() => setShowConfig(false)} className="text-gray-400 hover:text-gray-600">
                <ChevronUp className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-3 gap-4">
              <div>
                <label className="text-xs text-gray-500 mb-1 block">Nombre de parties</label>
                <input
                  type="number"
                  min={1}
                  max={10000}
                  value={numGames}
                  onChange={(e) => {
                    const v = parseInt(e.target.value, 10);
                    if (!isNaN(v) && v >= 1) setNumGames(v);
                  }}
                  className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent"
                />
              </div>
              <div>
                <label className="text-xs text-gray-500 mb-1 block">Joueurs par partie</label>
                <select
                  value={playerCount}
                  onChange={(e) => setPlayerCount(Number(e.target.value))}
                  className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent"
                >
                  {[2, 3, 4].map((n) => (
                    <option key={n} value={n}>{n} joueurs</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs text-gray-500 mb-1 block">Rounds max</label>
                <select
                  value={maxRounds}
                  onChange={(e) => setMaxRounds(Number(e.target.value))}
                  className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent"
                >
                  {[20, 30, 40, 50, 75, 100].map((n) => (
                    <option key={n} value={n}>{n} rounds</option>
                  ))}
                </select>
              </div>
            </div>

            {enabledModels.length < 2 && (
              <p className="mt-3 text-xs text-amber-600">
                ⚠ Activez au moins 2 modèles dans l&apos;onglet Modèles pour lancer une partie.
              </p>
            )}

            {enabledModels.length >= 2 && (
              <div className="mt-3">
                <p className="text-xs text-gray-500 mb-2">
                  {enabledModels.length} modèle{enabledModels.length > 1 ? "s" : ""} activé{enabledModels.length > 1 ? "s" : ""}
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {enabledModels.map((m) => (
                    <span key={m.model_id} className="badge badge-green">
                      {m.display_name || m.model_id.split("/").pop()}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {!showConfig && gameStatus === "idle" && (
        <button
          onClick={() => setShowConfig(true)}
          className="flex items-center gap-1 text-xs text-gray-500 hover:text-gray-700"
        >
          <ChevronDown className="w-3 h-3" /> Afficher la configuration
        </button>
      )}

      {/* Session progress */}
      {sessionInfo && gameStatus === "playing" && (
        <div className="card">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium text-gray-600">
              Progression de la session
            </span>
            <span className="text-xs text-gray-500">
              {sessionInfo.completed}/{sessionInfo.total} parties
            </span>
          </div>
          <div className="w-full bg-gray-100 rounded-full h-2">
            <motion.div
              className="bg-green-500 h-2 rounded-full"
              initial={{ width: 0 }}
              animate={{
                width: `${(sessionInfo.completed / sessionInfo.total) * 100}%`,
              }}
            />
          </div>
        </div>
      )}

      {/* Game area */}
      {(gameStatus === "playing" || gameStatus === "finished") && (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          {/* Board */}
          <div className="xl:col-span-2 space-y-4">
            {/* Stats bar */}
            <div className="flex items-center gap-4 text-xs text-gray-500">
              <div className="flex items-center gap-1.5">
                <Hash className="w-3.5 h-3.5" />
                Round {currentRound}
              </div>
              <div className="flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5" />
                {tilesRemaining} tuiles restantes
              </div>
              <BoardLegend />
            </div>

            {/* Board */}
            <div className="flex justify-center">
              <ScrabbleBoard board={board} />
            </div>

            {/* Player racks */}
            <div className="grid grid-cols-2 gap-3">
              {players.map((p) => (
                <PlayerRack
                  key={p.model_id}
                  letters={p.rack}
                  label={p.model_id.split("/").pop() || p.model_id}
                  highlight={p.is_current}
                />
              ))}
            </div>

            {/* Last event */}
            <AnimatePresence mode="wait">
              {lastEvent && (
                <motion.div
                  key={lastEvent}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -10 }}
                  className="text-center text-sm text-gray-600 bg-gray-50 rounded-lg py-2"
                >
                  {lastEvent}
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Side panel: Scores + Chat */}
          <div className="space-y-4">
            {/* Scores */}
            <div className="card">
              <div className="flex items-center gap-2 mb-3">
                <Trophy className="w-4 h-4 text-yellow-500" />
                <h3 className="text-sm font-semibold text-gray-900">Scores</h3>
              </div>
              <ScoreDisplay players={players} />
            </div>

            {/* Chat */}
            <div className="card">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <MessageSquare className="w-4 h-4 text-blue-500" />
                  <h3 className="text-sm font-semibold text-gray-900">Discussion</h3>
                </div>
                <button
                  onClick={() => setShowChat(!showChat)}
                  className="text-gray-400 hover:text-gray-600"
                >
                  {showChat ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                </button>
              </div>

              <AnimatePresence>
                {showChat && (
                  <motion.div
                    initial={{ height: 0 }}
                    animate={{ height: "auto" }}
                    exit={{ height: 0 }}
                    className="overflow-hidden"
                  >
                    <div className="max-h-80 overflow-y-auto space-y-3 pr-1">
                      {chatMessages.length === 0 ? (
                        <p className="text-xs text-gray-400 text-center py-4">
                          Les IA discuteront ici pendant la partie...
                        </p>
                      ) : (
                        chatMessages.map((msg) => {
                          const name = msg.model_id.split("/").pop() || msg.model_id;
                          const color = getModelColor(msg.model_id);
                          return (
                            <motion.div
                              key={msg.id}
                              initial={{ opacity: 0, x: -10 }}
                              animate={{ opacity: 1, x: 0 }}
                              className="text-xs"
                            >
                              <div className="flex items-center gap-1.5 mb-0.5">
                                <div
                                  className="w-2 h-2 rounded-full flex-shrink-0"
                                  style={{ backgroundColor: color }}
                                />
                                <span className="font-semibold" style={{ color }}>
                                  {name}
                                </span>
                                <span className="text-gray-400">R{msg.round}</span>
                              </div>
                              <p className="text-gray-600 ml-3.5 leading-relaxed">
                                {msg.message}
                              </p>
                            </motion.div>
                          );
                        })
                      )}
                      <div ref={chatEndRef} />
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </div>
      )}

      {/* Idle state */}
      {gameStatus === "idle" && (
        <div className="card text-center py-16">
          <div className="w-16 h-16 mx-auto mb-4 rounded-2xl bg-green-50 flex items-center justify-center">
            <Gamepad2 className="w-8 h-8 text-green-600" />
          </div>
          <h2 className="text-lg font-semibold text-gray-900 mb-2">
            Prêt à jouer ?
          </h2>
          <p className="text-sm text-gray-500 max-w-md mx-auto">
            Configurez le nombre de parties et de joueurs, puis cliquez sur Lancer pour
            voir les IA s&apos;affronter au Scrabble.
          </p>
        </div>
      )}
    </div>
  );
}
