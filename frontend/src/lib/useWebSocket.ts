"use client";

import { useEffect, useRef, useCallback, useState } from "react";
import type { WSEvent } from "./types";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8001/ws";

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const [connected, setConnected] = useState(false);
  const [events, setEvents] = useState<WSEvent[]>([]);
  const listenersRef = useRef<Map<string, Set<(event: WSEvent) => void>>>(new Map());

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const ws = new WebSocket(WS_URL);

    ws.onopen = () => {
      setConnected(true);
    };

    ws.onmessage = (msg) => {
      try {
        const event: WSEvent = JSON.parse(msg.data);
        setEvents((prev) => [...prev.slice(-500), event]);

        // Notify type-specific listeners
        const typeListeners = listenersRef.current.get(event.type);
        if (typeListeners) {
          typeListeners.forEach((fn) => fn(event));
        }
        // Notify wildcard listeners
        const allListeners = listenersRef.current.get("*");
        if (allListeners) {
          allListeners.forEach((fn) => fn(event));
        }
      } catch {
        // ignore malformed messages
      }
    };

    ws.onclose = () => {
      setConnected(false);
      // Reconnect after 3 seconds
      setTimeout(() => connect(), 3000);
    };

    ws.onerror = () => {
      ws.close();
    };

    wsRef.current = ws;
  }, []);

  const disconnect = useCallback(() => {
    wsRef.current?.close();
    wsRef.current = null;
  }, []);

  const on = useCallback((type: string, handler: (event: WSEvent) => void) => {
    if (!listenersRef.current.has(type)) {
      listenersRef.current.set(type, new Set());
    }
    listenersRef.current.get(type)!.add(handler);

    return () => {
      listenersRef.current.get(type)?.delete(handler);
    };
  }, []);

  const clearEvents = useCallback(() => {
    setEvents([]);
  }, []);

  useEffect(() => {
    connect();
    return () => disconnect();
  }, [connect, disconnect]);

  return { connected, events, on, clearEvents, connect, disconnect };
}
