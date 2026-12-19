"use client";
import { useEffect, useRef } from "react";
import { authToken, WS_URL, type Doc } from "./api";

export type LiveEvent =
  | { type: "document_received"; document: Doc }
  | { type: "processing_step"; document_id: number; step: string }
  | { type: "processing_data"; document_id: number; step: string; data: LiveData }
  | { type: "document_routed"; document: Doc }
  | { type: "document_updated"; document: Doc };

export type LiveData = {
  text?: string;
  is_image?: boolean;
  fields?: Record<string, string | null>;
  evidence?: string[];
  department?: string;
  label?: string | null;
  confidence?: number;
  source?: "classifier" | "llm" | null;
  derkenar?: string | null;
  executor?: string | null;
};

export function useLive(onEvent: (e: LiveEvent) => void) {
  const handler = useRef(onEvent);
  useEffect(() => {
    handler.current = onEvent;
  });
  useEffect(() => {
    let ws: WebSocket | null = null;
    let closed = false;
    let retry: ReturnType<typeof setTimeout>;
    let ping: ReturnType<typeof setInterval>;
    const connect = () => {
      const token = authToken();
      if (!token) {
        retry = setTimeout(connect, 2000);
        return;
      }
      ws = new WebSocket(`${WS_URL}?token=${encodeURIComponent(token)}`);
      ws.onmessage = (m) => {
        try {
          handler.current(JSON.parse(m.data));
        } catch {}
      };
      ws.onopen = () => {
        ping = setInterval(() => ws?.readyState === 1 && ws.send("ping"), 25000);
      };
      ws.onclose = () => {
        clearInterval(ping);
        if (!closed) retry = setTimeout(connect, 2000);
      };
    };
    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      clearInterval(ping);
      ws?.close();
    };
  }, []);
}
