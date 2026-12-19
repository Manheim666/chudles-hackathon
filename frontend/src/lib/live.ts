"use client";
import { useEffect, useRef } from "react";
import { WS_URL, type Doc } from "./api";

export type LiveEvent =
  | { type: "document_received"; document: Doc }
  | { type: "processing_step"; document_id: number; step: string }
  | { type: "processing_data"; document_id: number; step: string; data: LiveData }
  | { type: "document_routed"; document: Doc }
  | { type: "document_updated"; document: Doc };

/** Real partial results the pipeline sends while it works (see backend/app/ai/pipeline.py `_data`). */
export type LiveData = {
  text?: string;
  is_image?: boolean;
  fields?: Record<string, string | null>;
  evidence?: string[];
  department?: string;
  index?: number;
  k?: number;
  vote?: string | null;
  derkenar?: string | null;
  executor?: string | null;
};

/** Subscribe to backend WebSocket events, reconnecting if the API restarts. */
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
      ws = new WebSocket(WS_URL);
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
