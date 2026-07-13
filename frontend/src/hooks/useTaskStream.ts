import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../api";
import { EVENT_TYPES, mergeEvents } from "../event-stream";
import type { RunEvent, TaskDetail } from "../types";
import { TERMINAL_STATUSES } from "../types";

type StreamState = "idle" | "connecting" | "live" | "reconnecting" | "closed";

export function useTaskStream(taskId: string | null, onTaskChanged: () => void) {
  const [detail, setDetail] = useState<TaskDetail | null>(null);
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [streamState, setStreamState] = useState<StreamState>("idle");
  const eventSourceRef = useRef<EventSource | null>(null);

  const refresh = useCallback(async () => {
    if (!taskId) return;
    const next = await api.task(taskId);
    setDetail(next);
    onTaskChanged();
  }, [onTaskChanged, taskId]);

  useEffect(() => {
    eventSourceRef.current?.close();
    eventSourceRef.current = null;
    setDetail(null);
    setEvents([]);
    setError(null);
    setStreamState(taskId ? "connecting" : "idle");
    if (!taskId) return;

    let active = true;
    let refreshTimer: number | undefined;

    const scheduleRefresh = () => {
      window.clearTimeout(refreshTimer);
      refreshTimer = window.setTimeout(() => {
        if (active) void refresh();
      }, 80);
    };

    const connect = async () => {
      setLoading(true);
      try {
        const [nextDetail, history] = await Promise.all([
          api.task(taskId),
          api.events(taskId),
        ]);
        if (!active) return;
        setDetail(nextDetail);
        setEvents((current) => mergeEvents(current, history));
        setLoading(false);

        if (TERMINAL_STATUSES.includes(nextDetail.task.status)) {
          setStreamState("closed");
          return;
        }

        const source = new EventSource(api.eventStreamUrl(taskId));
        eventSourceRef.current = source;
        source.onopen = () => setStreamState("live");
        source.onerror = () => setStreamState("reconnecting");

        for (const eventType of EVENT_TYPES) {
          source.addEventListener(eventType, (message) => {
            const event = JSON.parse((message as MessageEvent<string>).data) as RunEvent;
            setEvents((current) => mergeEvents(current, [event]));
            scheduleRefresh();
            if (
              ["TASK_COMPLETED", "TASK_PARTIAL", "TASK_FAILED", "TASK_CANCELLED"].includes(
                event.type,
              )
            ) {
              source.close();
              setStreamState("closed");
            }
          });
        }
      } catch (reason) {
        if (!active) return;
        setLoading(false);
        setError(reason instanceof Error ? reason.message : "任务数据加载失败。");
        setStreamState("closed");
      }
    };

    void connect();
    return () => {
      active = false;
      window.clearTimeout(refreshTimer);
      eventSourceRef.current?.close();
      eventSourceRef.current = null;
    };
  }, [refresh, taskId]);

  return { detail, events, loading, error, streamState, refresh };
}
