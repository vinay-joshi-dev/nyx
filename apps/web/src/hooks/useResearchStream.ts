'use client';

import { useEffect, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { buildSseEventsUrl } from '@/lib/api';
import type { ResearchSSEEvent } from '@/types/nyx';

const STREAM_EVENT_TYPES = [
  'session_status',
  'node_started',
  'node_completed',
  'plan_generated',
  'source_discovered',
  'claim_extracted',
  'conflict_detected',
  'citation_validated',
  'report_ready',
  'error',
];

export function useResearchStream(sessionId: string, active: boolean) {
  const queryClient = useQueryClient();
  const [events, setEvents] = useState<ResearchSSEEvent[]>([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    if (!sessionId || !active) {
      setConnected(false);
      return;
    }

    const source = new EventSource(buildSseEventsUrl(sessionId));

    const handleEvent = (rawEvent: MessageEvent<string>) => {
      try {
        const parsed = JSON.parse(rawEvent.data) as ResearchSSEEvent;
        setEvents((prev) => {
          if (prev.some((e) => e.sequence === parsed.sequence)) return prev;
          return [...prev, parsed];
        });
        void queryClient.invalidateQueries({ queryKey: ['research', sessionId] });
      } catch {
        // Ignore malformed frame
      }
    };

    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);

    for (const evType of STREAM_EVENT_TYPES) {
      source.addEventListener(evType, handleEvent as EventListener);
    }

    return () => {
      for (const evType of STREAM_EVENT_TYPES) {
        source.removeEventListener(evType, handleEvent as EventListener);
      }
      source.close();
      setConnected(false);
    };
  }, [sessionId, active, queryClient]);

  return { events, connected };
}
