// ========== Board ==========

export interface BoardCell {
  row: number;
  col: number;
  letter: string | null;
  premium: "TW" | "DW" | "TL" | "DL" | "ST" | null;
  justPlayed?: boolean;
}

export type Board = BoardCell[][];

// ========== Players ==========

export interface PlayerInfo {
  model_id: string;
  provider: string;
  score: number;
  rack: string[];
  words_played: string[];
  invalid_attempts: number;
  exchanges: number;
  premium_cells_used: number;
  is_current: boolean;
}

// ========== Game State ==========

export interface GameState {
  game_id: string;
  session_id: string;
  status: "waiting" | "playing" | "finished";
  board: Board;
  players: PlayerInfo[];
  current_player_index: number;
  round: number;
  max_rounds: number;
  tiles_remaining: number;
  last_word?: string;
  last_score?: number;
  last_player?: string;
  winner?: string;
  winner_score?: number;
  highest_word?: string;
  highest_word_score?: number;
}

// ========== Chat ==========

export interface ChatMessage {
  id: string;
  game_id: string;
  model_id: string;
  message: string;
  timestamp: string;
  round: number;
}

// ========== Events (WebSocket) ==========

export type WSEventType =
  | "game_start"
  | "turn_start"
  | "word_played"
  | "exchange"
  | "skip"
  | "invalid_word"
  | "chat"
  | "game_end"
  | "session_start"
  | "session_end"
  | "error";

export interface WSEvent {
  type: WSEventType;
  game_id?: string;
  session_id?: string;
  data: Record<string, unknown>;
  timestamp: string;
}

// ========== Stats ==========

export interface ModelStats {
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
  score_history: number[];
}

export interface GameSummary {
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

export interface GameDetail extends GameSummary {
  events: GameEvent[];
}

export interface GameEvent {
  id: number;
  event_type: string;
  model_id: string | null;
  round: number | null;
  data: Record<string, unknown>;
  timestamp: string;
}

// ========== Sessions ==========

export interface Session {
  session_id: string;
  created_at: string;
  status: string;
  total_games: number;
  completed_games: number;
  player_count: number;
}

// ========== Models ==========

export interface EnabledModel {
  model_id: string;
  provider: string;
  display_name: string;
  enabled_at: string;
}

export interface OllamaModel {
  name: string;
  size?: string;
  modified_at?: string;
}

export interface OpenRouterModel {
  id: string;
  name: string;
  pricing?: {
    prompt: string;
    completion: string;
  };
}

export interface ModelCatalog {
  ollama: string[];
  openrouter: string[];
}

// ========== Game Config ==========

export interface GameConfig {
  num_games: number;
  player_count: number;
  max_rounds: number;
  selected_models?: string[];
}

// ========== Analytics ==========

export interface AnalyticsData {
  total_games: number;
  total_sessions: number;
  avg_game_duration: number;
  avg_score: number;
  top_models: { model_id: string; wins: number; avg_score: number }[];
  score_distribution: { range: string; count: number }[];
  games_over_time: { date: string; count: number }[];
}

// ========== Premium cells map ==========

export interface PremiumMap {
  [key: string]: "TW" | "DW" | "TL" | "DL" | "ST";
}
