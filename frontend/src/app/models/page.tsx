"use client";

import { useState, useEffect, useCallback, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { clsx } from "clsx";
import {
  RefreshCw,
  Check,
  Cloud,
  HardDrive,
  AlertCircle,
  Loader2,
  Search,
  Zap,
} from "lucide-react";
import {
  getEnabledModels,
  addEnabledModel,
  removeEnabledModel,
  getOllamaModels,
  getModelsStatus,
  getModelsCatalog,
  pingAllModels,
  pingOneModel,
} from "@/lib/api";

interface PingResult {
  ok: boolean;
  latency_ms: number;
  error: string;
  ts: number;
}

interface CatalogModel {
  model_id: string;
  name: string;
  provider: string;
  category: string;
  cost: string;
  enabled: boolean;
  price_input?: number | null;
  price_output?: number | null;
  ping?: PingResult;
}

interface ProviderStatus {
  ollama: boolean;
  openrouter: boolean;
}

function Toggle({
  enabled,
  loading,
  onToggle,
}: {
  enabled: boolean;
  loading: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      onClick={onToggle}
      disabled={loading}
      className={clsx(
        "relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-green-500 focus:ring-offset-2",
        enabled ? "bg-green-500" : "bg-gray-300",
        loading && "opacity-50 cursor-not-allowed"
      )}
    >
      {loading ? (
        <span className="absolute inset-0 flex items-center justify-center">
          <Loader2 className="w-3.5 h-3.5 animate-spin text-white" />
        </span>
      ) : (
        <span
          className={clsx(
            "inline-block h-4 w-4 transform rounded-full bg-white shadow-sm transition-transform",
            enabled ? "translate-x-6" : "translate-x-1"
          )}
        />
      )}
    </button>
  );
}

function PingBadge({
  ping,
  isPinging,
  onPing,
}: {
  ping?: PingResult;
  isPinging: boolean;
  onPing: () => void;
}) {
  if (isPinging) {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] px-2 py-1 rounded-lg bg-gray-100 text-gray-400">
        <Loader2 className="w-3 h-3 animate-spin" /> ...
      </span>
    );
  }
  if (ping) {
    if (ping.ok) {
      const ms = ping.latency_ms;
      const color = ms < 1500 ? "text-green-700 bg-green-50 border-green-200" : ms < 4000 ? "text-amber-700 bg-amber-50 border-amber-200" : "text-red-600 bg-red-50 border-red-200";
      return (
        <button
          onClick={onPing}
          className={clsx("inline-flex items-center gap-1 text-[11px] px-2 py-1 rounded-lg border transition-colors hover:opacity-80", color)}
          title={`Re-ping • ${ping.error || "OK"}`}
        >
          <Zap className="w-3 h-3" />
          {ms}ms
        </button>
      );
    }
    return (
      <button
        onClick={onPing}
        className="inline-flex items-center gap-1 text-[11px] px-2 py-1 rounded-lg bg-red-50 text-red-600 border border-red-200 hover:bg-red-100 transition-colors"
        title={ping.error || "Erreur"}
      >
        ❌ KO
      </button>
    );
  }
  return (
    <button
      onClick={onPing}
      className="inline-flex items-center gap-1 text-[11px] px-2 py-1 rounded-lg bg-gray-50 text-gray-500 border border-gray-200 hover:bg-gray-100 transition-colors"
      title="Tester ce modèle"
    >
      <Zap className="w-3 h-3" /> Test
    </button>
  );
}

function formatPrice(price: number | null | undefined): string {
  if (price === null || price === undefined) return "—";
  if (price === 0) return "Gratuit";
  if (price < 0.1) return `$${price.toFixed(3)}`;
  return `$${price.toFixed(2)}`;
}

export default function ModelsPage() {
  const [catalog, setCatalog] = useState<CatalogModel[]>([]);
  const [enabledSet, setEnabledSet] = useState<Set<string>>(new Set());
  const [ollamaCount, setOllamaCount] = useState(0);
  const [status, setStatus] = useState<ProviderStatus>({ ollama: false, openrouter: false });
  const [tab, setTab] = useState<"all" | "ollama" | "openrouter">("all");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [pingResults, setPingResults] = useState<Record<string, PingResult>>({});
  const [pingingId, setPingingId] = useState<string | null>(null);
  const [pingAllRunning, setPingAllRunning] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [enabled, ollamaData, st, cat] = await Promise.all([
        getEnabledModels().catch(() => []),
        getOllamaModels().catch(() => ({ models: [], available: false })),
        getModelsStatus().catch(() => ({ ollama: false, openrouter: false })),
        getModelsCatalog().catch(() => []),
      ]);
      const enabledArr = Array.isArray(enabled) ? enabled : [];
      const enabledIds = new Set(
        enabledArr.map((m: Record<string, unknown>) => m.model_id as string)
      );
      setEnabledSet(enabledIds);

      const catArr = Array.isArray(cat) ? cat : [];
      const mapped = catArr.map((m: CatalogModel) => ({ ...m, enabled: enabledIds.has(m.model_id) }));
      setCatalog(mapped);

      // Extract ping from catalog if present
      const pings: Record<string, PingResult> = {};
      for (const m of mapped) {
        if (m.ping) pings[m.model_id] = m.ping;
      }
      if (Object.keys(pings).length > 0) {
        setPingResults((prev) => ({ ...prev, ...pings }));
      }

      const ollamaModels = Array.isArray(ollamaData?.models) ? ollamaData.models : [];
      setOllamaCount(ollamaModels.length);
      setStatus(st as ProviderStatus);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleToggle = async (model: CatalogModel) => {
    const modelId = model.model_id;
    setActionLoading(modelId);
    try {
      if (enabledSet.has(modelId)) {
        await removeEnabledModel(modelId);
        setEnabledSet((prev) => {
          const next = new Set(prev);
          next.delete(modelId);
          return next;
        });
        setCatalog((prev) =>
          prev.map((m) => (m.model_id === modelId ? { ...m, enabled: false } : m))
        );
      } else {
        await addEnabledModel(modelId, model.provider, model.name);
        setEnabledSet((prev) => new Set(prev).add(modelId));
        setCatalog((prev) =>
          prev.map((m) => (m.model_id === modelId ? { ...m, enabled: true } : m))
        );
      }
    } catch {
      // ignore
    } finally {
      setActionLoading(null);
    }
  };

  const handlePingOne = async (modelId: string) => {
    setPingingId(modelId);
    try {
      const res = await pingOneModel(modelId);
      setPingResults((prev) => ({ ...prev, [modelId]: { ok: res.ok, latency_ms: res.latency_ms, error: res.error, ts: res.ts } }));
    } catch {
      // ignore
    }
    setPingingId(null);
  };

  const handlePingAll = async () => {
    setPingAllRunning(true);
    try {
      const res = await pingAllModels();
      if (res.models) setPingResults((prev) => ({ ...prev, ...res.models }));
    } catch {
      // ignore
    }
    setPingAllRunning(false);
  };

  const enabledCount = enabledSet.size;

  const filtered = useMemo(() => {
    let models = catalog;
    if (tab === "ollama") models = models.filter((m) => m.provider === "ollama");
    if (tab === "openrouter") models = models.filter((m) => m.provider === "openrouter");
    if (search.trim()) {
      const q = search.toLowerCase();
      models = models.filter(
        (m) =>
          m.model_id.toLowerCase().includes(q) ||
          m.name.toLowerCase().includes(q)
      );
    }
    return models.sort((a, b) => {
      if (a.enabled !== b.enabled) return a.enabled ? -1 : 1;
      return a.model_id.localeCompare(b.model_id);
    });
  }, [catalog, tab, search]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-green-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Modèles</h1>
          <p className="text-sm text-gray-500 mt-1">
            {enabledCount} modèle{enabledCount > 1 ? "s" : ""} activé{enabledCount > 1 ? "s" : ""} sur {catalog.length}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handlePingAll}
            disabled={pingAllRunning || enabledCount === 0}
            className={clsx(
              "flex items-center gap-1.5 px-3 py-1.5 text-sm rounded-lg transition-colors",
              pingAllRunning
                ? "bg-amber-100 text-amber-500 cursor-wait"
                : "bg-amber-50 text-amber-700 hover:bg-amber-100 border border-amber-200"
            )}
            title="Ping tous les modèles activés"
          >
            {pingAllRunning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Zap className="w-3.5 h-3.5" />}
            {pingAllRunning ? "Ping..." : "Ping tout"}
          </button>
          <button
            onClick={loadData}
            className="flex items-center gap-2 px-3 py-1.5 text-sm text-gray-600 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Rafraîchir
          </button>
        </div>
      </div>

      {/* Provider status */}
      <div className="grid grid-cols-2 gap-4">
        <div className={clsx("card flex items-center gap-3", status.ollama ? "border-green-200" : "border-red-200")}>
          <div className={clsx("w-10 h-10 rounded-lg flex items-center justify-center", status.ollama ? "bg-green-50" : "bg-red-50")}>
            <HardDrive className={clsx("w-5 h-5", status.ollama ? "text-green-600" : "text-red-500")} />
          </div>
          <div>
            <p className="text-sm font-medium text-gray-900">Ollama</p>
            <p className={clsx("text-xs", status.ollama ? "text-green-600" : "text-red-500")}>
              {status.ollama ? `${ollamaCount} modèle${ollamaCount > 1 ? "s" : ""} installé${ollamaCount > 1 ? "s" : ""}` : "Non connecté"}
            </p>
          </div>
        </div>
        <div className={clsx("card flex items-center gap-3", status.openrouter ? "border-green-200" : "border-red-200")}>
          <div className={clsx("w-10 h-10 rounded-lg flex items-center justify-center", status.openrouter ? "bg-green-50" : "bg-red-50")}>
            <Cloud className={clsx("w-5 h-5", status.openrouter ? "text-green-600" : "text-red-500")} />
          </div>
          <div>
            <p className="text-sm font-medium text-gray-900">OpenRouter</p>
            <p className={clsx("text-xs", status.openrouter ? "text-green-600" : "text-red-500")}>
              {status.openrouter ? "Connecté" : "Non connecté"}
            </p>
          </div>
        </div>
      </div>

      {/* Search */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
        <input
          type="text"
          placeholder="Rechercher un modèle..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full pl-9 pr-3 py-2 text-sm border border-gray-200 rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent"
        />
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-gray-100 rounded-lg p-1">
        {[
          { key: "all" as const, label: `Tous (${catalog.length})`, icon: Check },
          { key: "ollama" as const, label: `Ollama (${catalog.filter((m) => m.provider === "ollama").length})`, icon: HardDrive },
          { key: "openrouter" as const, label: `OpenRouter (${catalog.filter((m) => m.provider === "openrouter").length})`, icon: Cloud },
        ].map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={clsx(
              "flex-1 flex items-center justify-center gap-2 py-2 rounded-md text-sm font-medium transition-colors",
              tab === t.key
                ? "bg-white text-gray-900 shadow-sm"
                : "text-gray-500 hover:text-gray-700"
            )}
          >
            <t.icon className="w-4 h-4" />
            {t.label}
          </button>
        ))}
      </div>

      {/* Column headers */}
      <div className="flex items-center px-4 py-2 text-[10px] font-semibold text-gray-400 uppercase tracking-wider">
        <div className="flex-1">Modèle</div>
        <div className="w-28 text-center">Prix /M tokens</div>
        <div className="w-24 text-center">Ping</div>
        <div className="w-14 text-center">Actif</div>
      </div>

      {/* Model list */}
      <AnimatePresence mode="wait">
        <motion.div
          key={tab + search}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="space-y-1.5"
        >
          {filtered.length === 0 ? (
            <div className="card text-center py-12">
              <AlertCircle className="w-8 h-8 text-gray-300 mx-auto mb-3" />
              <p className="text-sm text-gray-500">Aucun modèle trouvé</p>
            </div>
          ) : (
            filtered.map((m) => {
              const ping = pingResults[m.model_id];
              return (
                <div
                  key={m.model_id}
                  className={clsx(
                    "card flex items-center py-3 px-4 transition-colors",
                    m.enabled && "border-green-200 bg-green-50/30"
                  )}
                >
                  {/* Model info */}
                  <div className="flex items-center gap-3 min-w-0 flex-1">
                    {m.provider === "ollama" ? (
                      <HardDrive className="w-4 h-4 text-gray-400 flex-shrink-0" />
                    ) : (
                      <Cloud className="w-4 h-4 text-gray-400 flex-shrink-0" />
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-gray-900 truncate">
                        {m.name}
                      </p>
                      <div className="flex items-center gap-2 mt-0.5">
                        <span className="text-[10px] text-gray-400 truncate">{m.model_id}</span>
                        <span className={clsx(
                          "text-[10px] px-1.5 py-0.5 rounded-full flex-shrink-0",
                          m.category === "free" || m.category === "local" ? "bg-green-100 text-green-700" : "bg-amber-100 text-amber-700"
                        )}>
                          {m.cost}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Pricing */}
                  <div className="w-28 text-center flex-shrink-0">
                    {m.provider === "ollama" ? (
                      <span className="text-[11px] text-green-600 font-medium">Local</span>
                    ) : m.price_input !== null && m.price_input !== undefined ? (
                      <div className="text-[11px] leading-tight">
                        <span className="text-gray-500">
                          <span className="text-blue-600 font-medium">{formatPrice(m.price_input)}</span>
                          {" / "}
                          <span className="text-purple-600 font-medium">{formatPrice(m.price_output)}</span>
                        </span>
                      </div>
                    ) : (
                      <span className="text-[11px] text-gray-300">—</span>
                    )}
                  </div>

                  {/* Ping */}
                  <div className="w-24 text-center flex-shrink-0">
                    <PingBadge
                      ping={ping}
                      isPinging={pingingId === m.model_id}
                      onPing={() => handlePingOne(m.model_id)}
                    />
                  </div>

                  {/* Toggle */}
                  <div className="w-14 flex justify-center flex-shrink-0">
                    <Toggle
                      enabled={m.enabled}
                      loading={actionLoading === m.model_id}
                      onToggle={() => handleToggle(m)}
                    />
                  </div>
                </div>
              );
            })
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
