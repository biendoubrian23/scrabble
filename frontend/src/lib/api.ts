const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8001";

async function fetchAPI<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  });
  if (!res.ok) {
    const error = await res.text();
    throw new Error(error || `API error: ${res.status}`);
  }
  return res.json();
}

// ========== Game ==========

export async function startGames(config: {
  num_games: number;
  player_count?: number;
  max_rounds?: number;
  selected_models?: string[];
}) {
  return fetchAPI<{ session_id: string; message: string }>(
    "/api/game/start",
    { method: "POST", body: JSON.stringify(config) }
  );
}

export async function stopGames() {
  return fetchAPI<{ message: string }>("/api/game/stop", { method: "POST" });
}

export async function getGameDetail(gameId: string) {
  return fetchAPI<Record<string, unknown>>(`/api/game/${gameId}`);
}

export async function getGameReasoning(gameId: string) {
  return fetchAPI<Record<string, unknown>>(`/api/game/${gameId}/reasoning`);
}

// ========== Stats ==========

export async function getStats() {
  return fetchAPI<Record<string, unknown>[]>("/api/stats");
}

export async function getModelStats(modelId: string) {
  return fetchAPI<Record<string, unknown>>(`/api/stats/${encodeURIComponent(modelId)}`);
}

export async function getGamesPaginated(page = 1, perPage = 20) {
  return fetchAPI<{ games: Record<string, unknown>[]; total: number; page: number; per_page: number }>(
    `/api/games?page=${page}&per_page=${perPage}`
  );
}

export async function getSessions() {
  return fetchAPI<Record<string, unknown>[]>("/api/sessions");
}

export async function getAnalytics() {
  return fetchAPI<Record<string, unknown>>("/api/analytics");
}

export async function getDictionaryInfo() {
  return fetchAPI<Record<string, unknown>>("/api/dictionary/info");
}

// ========== Models ==========

export async function getOllamaModels() {
  const res = await fetchAPI<{ models: Record<string, unknown>[]; available: boolean }>("/api/models/ollama");
  return { models: res.models || [], available: res.available || false };
}

export async function getOpenRouterModels() {
  const res = await fetchAPI<{ models: Record<string, unknown>[]; available: boolean; credits: number | null }>("/api/models/openrouter");
  return { models: res.models || [], available: res.available || false, credits: res.credits };
}

export async function getEnabledModels() {
  const res = await fetchAPI<{ models: Record<string, unknown>[] }>("/api/models/enabled");
  return res.models || [];
}

export async function addEnabledModel(modelId: string, provider: string, displayName?: string) {
  return fetchAPI<Record<string, unknown>>("/api/models/enabled", {
    method: "POST",
    body: JSON.stringify({ model_id: modelId, provider, name: displayName || modelId.split("/").pop() || modelId }),
  });
}

export async function removeEnabledModel(modelId: string) {
  return fetchAPI<Record<string, unknown>>(`/api/models/enabled/${encodeURIComponent(modelId)}`, {
    method: "DELETE",
  });
}

export async function getModelsStatus() {
  const res = await fetchAPI<{ ollama: { available: boolean }; openrouter: { available: boolean } }>("/api/models/status");
  return { ollama: res.ollama?.available || false, openrouter: res.openrouter?.available || false };
}

export async function getModelsCatalog() {
  const res = await fetchAPI<{ catalog: { model_id: string; name: string; provider: string; category: string; cost: string; enabled: boolean; price_input?: number; price_output?: number; ping?: { ok: boolean; latency_ms: number; error: string } }[] }>("/api/models/catalog");
  return res.catalog || [];
}

// ========== Ping ==========

export async function pingAllModels() {
  return fetchAPI<{ total: number; alive: number; dead: number; models: Record<string, { ok: boolean; latency_ms: number; error: string; ts: number }> }>(
    "/api/models/ping",
    { method: "POST" }
  );
}

export async function getPingResults() {
  return fetchAPI<{ total: number; alive: number; dead: number; models: Record<string, { ok: boolean; latency_ms: number; error: string; ts: number }> }>(
    "/api/models/ping"
  );
}

export async function pingOneModel(modelId: string) {
  return fetchAPI<{ model_id: string; ok: boolean; latency_ms: number; error: string; ts: number }>(
    `/api/models/ping/${encodeURIComponent(modelId)}`,
    { method: "POST" }
  );
}

// ========== Health ==========

export async function getHealth() {
  return fetchAPI<Record<string, unknown>>("/api/health");
}

export async function getPremiumMap() {
  return fetchAPI<Record<string, string>>("/api/board/premium");
}
