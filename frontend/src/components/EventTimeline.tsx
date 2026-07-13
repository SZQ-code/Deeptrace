import { Activity, CircleDotDashed, Radio } from "lucide-react";

import type { RunEvent } from "../types";

export function EventTimeline({
  events,
  streamState,
}: {
  events: RunEvent[];
  streamState: "idle" | "connecting" | "live" | "reconnecting" | "closed";
}) {
  return (
    <section className="events-panel" aria-labelledby="events-title">
      <header className="panel-header">
        <div>
          <span className="panel-kicker">TRACE LOG</span>
          <h2 id="events-title">实时轨迹</h2>
        </div>
        <span className={`stream-state stream-${streamState}`}>
          {streamState === "live" ? <Radio size={13} /> : <Activity size={13} />}
          {streamStateLabel(streamState)}
        </span>
      </header>
      <div className="event-list">
        {events.map((event) => (
          <article className="event-row" key={event.sequence}>
            <div className="event-sequence">{String(event.sequence).padStart(2, "0")}</div>
            <span className="event-node" aria-hidden="true">
              <CircleDotDashed size={15} />
            </span>
            <div className="event-content">
              <div>
                <strong>{event.summary}</strong>
                <code>{event.type}</code>
              </div>
              <p>
                <span>{event.actor}</span>
                <time dateTime={event.created_at}>{formatTime(event.created_at)}</time>
              </p>
            </div>
          </article>
        ))}
        {events.length === 0 && <div className="panel-empty">等待第一条研究事件…</div>}
      </div>
    </section>
  );
}

function streamStateLabel(value: string) {
  if (value === "live") return "实时连接";
  if (value === "reconnecting") return "正在重连";
  if (value === "closed") return "轨迹已封存";
  return "正在连接";
}

function formatTime(value: string) {
  return new Intl.DateTimeFormat("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(new Date(value));
}
