"use client";

import { motion, AnimatePresence } from "framer-motion";
import { clsx } from "clsx";
import { Star } from "lucide-react";

// Points par lettre (Scrabble français)
const LETTER_VALUES: Record<string, number> = {
  A: 1, B: 3, C: 3, D: 2, E: 1, F: 4, G: 2, H: 4, I: 1,
  J: 8, K: 10, L: 1, M: 2, N: 1, O: 1, P: 3, Q: 8, R: 1,
  S: 1, T: 1, U: 1, V: 4, W: 10, X: 10, Y: 10, Z: 10,
};

// Premium cells labels
const PREMIUM_LABELS: Record<string, string> = {
  TW: "MOT ×3",
  DW: "MOT ×2",
  TL: "LET ×3",
  DL: "LET ×2",
  ST: "★",
};

interface BoardCellData {
  letter: string | null;
  premium: string | null;
  justPlayed?: boolean;
}

interface ScrabbleBoardProps {
  board: BoardCellData[][];
  compact?: boolean;
}

export default function ScrabbleBoard({ board, compact = false }: ScrabbleBoardProps) {
  const cellSize = compact ? "min-w-[22px] min-h-[22px]" : "min-w-[32px] min-h-[32px]";

  return (
    <div className="scrabble-board select-none" style={{ maxWidth: compact ? 400 : 560 }}>
      {board.map((row, r) =>
        row.map((cell, c) => {
          const key = `${r}-${c}`;
          const hasLetter = cell.letter !== null && cell.letter !== "";

          return (
            <div
              key={key}
              className={clsx(
                "board-cell relative",
                cellSize,
                !hasLetter && getPremiumClass(cell.premium),
                !hasLetter && !cell.premium && "empty"
              )}
              title={
                hasLetter
                  ? `${cell.letter} (${LETTER_VALUES[cell.letter!.toUpperCase()] || 0} pts)`
                  : cell.premium
                  ? PREMIUM_LABELS[cell.premium] || ""
                  : `${r + 1}, ${c + 1}`
              }
            >
              {hasLetter ? (
                <AnimatePresence>
                  <motion.div
                    className={clsx(
                      "board-tile",
                      cell.justPlayed && "ring-2 ring-yellow-400 ring-offset-1"
                    )}
                    initial={cell.justPlayed ? { scale: 0, rotate: -15 } : false}
                    animate={{ scale: 1, rotate: 0 }}
                    transition={{
                      type: "spring",
                      stiffness: 300,
                      damping: 20,
                      delay: cell.justPlayed ? (c * 0.05) : 0,
                    }}
                  >
                    {cell.letter!.toUpperCase()}
                    <span className="points">
                      {LETTER_VALUES[cell.letter!.toUpperCase()] || 0}
                    </span>
                  </motion.div>
                </AnimatePresence>
              ) : cell.premium === "ST" ? (
                <Star className="w-3 h-3" />
              ) : cell.premium ? (
                <span className={clsx("text-center leading-tight", compact ? "text-[5px]" : "text-[7px]")}>
                  {PREMIUM_LABELS[cell.premium]}
                </span>
              ) : null}
            </div>
          );
        })
      )}
    </div>
  );
}

function getPremiumClass(premium: string | null): string {
  switch (premium) {
    case "TW": return "tw";
    case "DW": return "dw";
    case "TL": return "tl";
    case "DL": return "dl";
    case "ST": return "star";
    default: return "";
  }
}

// ========== Rack Component ==========

interface RackProps {
  letters: string[];
  label?: string;
  highlight?: boolean;
}

export function PlayerRack({ letters, label, highlight }: RackProps) {
  return (
    <div className="space-y-1">
      {label && (
        <p className={clsx("text-xs font-medium", highlight ? "text-green-600" : "text-gray-500")}>
          {label}
        </p>
      )}
      <div className={clsx("rack", highlight && "ring-2 ring-green-400 ring-offset-2")}>
        {letters.map((letter, i) => (
          <motion.div
            key={`${letter}-${i}`}
            className="rack-tile"
            initial={{ y: -20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: i * 0.05 }}
          >
            {letter.toUpperCase()}
            <span className="points">{LETTER_VALUES[letter.toUpperCase()] || 0}</span>
          </motion.div>
        ))}
        {/* Empty slots */}
        {Array.from({ length: Math.max(0, 7 - letters.length) }).map((_, i) => (
          <div
            key={`empty-${i}`}
            className="w-9 h-9 rounded border-2 border-dashed border-amber-700/30"
          />
        ))}
      </div>
    </div>
  );
}

// ========== Score display ==========

interface ScoreDisplayProps {
  players: {
    model_id: string;
    score: number;
    is_current: boolean;
    words_played: string[];
  }[];
}

export function ScoreDisplay({ players }: ScoreDisplayProps) {
  const sorted = [...players].sort((a, b) => b.score - a.score);

  return (
    <div className="space-y-2">
      {sorted.map((p, i) => {
        const name = p.model_id.split("/").pop() || p.model_id;
        return (
          <motion.div
            key={p.model_id}
            layout
            className={clsx(
              "flex items-center justify-between px-3 py-2 rounded-lg text-sm",
              p.is_current
                ? "bg-green-50 border border-green-200"
                : "bg-gray-50 border border-gray-100"
            )}
          >
            <div className="flex items-center gap-2 min-w-0">
              <span className={clsx(
                "w-5 h-5 rounded-full flex items-center justify-center text-xs font-bold",
                i === 0 ? "bg-yellow-400 text-yellow-900" :
                i === 1 ? "bg-gray-300 text-gray-700" :
                "bg-orange-200 text-orange-800"
              )}>
                {i + 1}
              </span>
              <span className="truncate font-medium" title={p.model_id}>
                {name}
              </span>
              {p.is_current && (
                <span className="badge badge-green text-[10px]">En jeu</span>
              )}
            </div>
            <motion.span
              key={p.score}
              className="font-bold text-lg tabular-nums"
              initial={{ scale: 1.3 }}
              animate={{ scale: 1 }}
            >
              {p.score}
            </motion.span>
          </motion.div>
        );
      })}
    </div>
  );
}

// ========== Legend ==========

export function BoardLegend() {
  const items = [
    { label: "Mot ×3", className: "bg-scrabble-tw" },
    { label: "Mot ×2", className: "bg-scrabble-dw" },
    { label: "Lettre ×3", className: "bg-scrabble-tl" },
    { label: "Lettre ×2", className: "bg-scrabble-dl" },
  ];

  return (
    <div className="flex gap-4 text-xs text-gray-600">
      {items.map((item) => (
        <div key={item.label} className="flex items-center gap-1.5">
          <div className={clsx("w-3 h-3 rounded-sm", item.className)} />
          {item.label}
        </div>
      ))}
    </div>
  );
}
