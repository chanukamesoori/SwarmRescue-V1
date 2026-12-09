import { useState } from "react";
import { ArrowRight, MessagesSquare } from "lucide-react";
import { filterMessages } from "../lib/api";
import type { Snapshot, Performative } from "../lib/types";
const kinds: Performative[] = [
  "CFP",
  "PROPOSE",
  "REFUSE",
  "ACCEPT_PROPOSAL",
  "REJECT_PROPOSAL",
  "INFORM_MAP",
  "INFORM_SURVIVOR",
  "FAILURE",
  "CANCEL_TASK",
  "TASK_COMPLETE",
  "INFORM_FLOOD",
  "INFORM_PRIORITY",
  "INFORM_STATUS",
];
export function CommunicationTrace({ state }: { state: Snapshot }) {
  const [agent, setAgent] = useState("");
  const [kind, setKind] = useState("");
  const messages = filterMessages(state.messages, agent, kind)
    .slice()
    .reverse();
  return (
    <section className="communication-panel">
      <div className="communication-heading">
        <div className="section-heading">
          <span>
            <MessagesSquare size={16} /> Communication trace
          </span>
          <span className="count">
            {state.metrics.messages.toLocaleString()}
          </span>
        </div>
        <div className="trace-filters">
          <select
            aria-label="Filter messages by agent"
            value={agent}
            onChange={(e) => setAgent(e.target.value)}
          >
            <option value="">All agents</option>
            {[...state.drones, ...state.sectors].map((a) => (
              <option key={a.id}>{a.id}</option>
            ))}
          </select>
          <select
            aria-label="Filter message type"
            value={kind}
            onChange={(e) => setKind(e.target.value)}
          >
            <option value="">All message types</option>
            {kinds.map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </div>
      </div>
      <div className="trace-caption">
        <span>
          Actual messages · newest first · latest 300 retained in live view
        </span>
        <span>
          CFP <ArrowRight size={11} /> PROPOSE <ArrowRight size={11} /> ACCEPT
        </span>
      </div>
      <div className="message-list" data-testid="message-list">
        {messages.length ? (
          messages.map((m) => (
            <details className="message-row" key={m.id}>
              <summary>
                <span className="message-time">
                  T{String(m.tick).padStart(3, "0")}
                </span>
                <span className={`message-kind kind-${m.performative}`}>
                  {m.performative}
                </span>
                <span className="message-route">
                  {m.sender}
                  <ArrowRight size={12} />
                  {m.recipient === "*" ? "ALL" : m.recipient}
                </span>
                <span className="message-auction">
                  {m.auction_id ?? `#${m.id}`}
                </span>
              </summary>
              <pre>{JSON.stringify(m.payload, null, 2)}</pre>
            </details>
          ))
        ) : (
          <div className="trace-empty">
            No matching messages. Step the simulation to watch agents negotiate.
          </div>
        )}
      </div>
    </section>
  );
}
