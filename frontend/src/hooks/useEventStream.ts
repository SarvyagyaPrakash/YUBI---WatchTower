import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { getApiBaseUrl } from "../api/client";

export interface LiveEvent {
  event_type: string;
  call_id?: string;
  status: string;
  detail: string;
  timestamp: string;
}

export function useEventStream() {
  const queryClient = useQueryClient();
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<LiveEvent | null>(null);

  useEffect(() => {
    const es = new EventSource(`${getApiBaseUrl()}/api/v1/events/stream`);
    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false);

    const eventTypes = [
      "call_queued",
      "processing_started",
      "engine_a_completed",
      "engine_b_completed",
      "comparison_completed",
      "disagreement_identified",
      "human_review_required",
      "audit_completed",
      "processing_failed",
    ];

    const listener = (evt: MessageEvent<string>) => {
      try {
        const parsed = JSON.parse(evt.data) as LiveEvent;
        setLastEvent(parsed);
        queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
        queryClient.invalidateQueries({ queryKey: ["dashboard-activity"] });
        queryClient.invalidateQueries({ queryKey: ["audits"] });
      } catch {
        // ignore malformed SSE keep-alive
      }
    };

    for (const t of eventTypes) {
      es.addEventListener(t, listener as EventListener);
    }

    return () => {
      es.close();
    };
  }, [queryClient]);

  return { connected, lastEvent };
}
