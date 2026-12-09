import {
  BrainCircuit,
  ChevronRight,
  Radio,
  ShieldAlert,
  Target,
} from "lucide-react";
import { agentColor, type Drone, type Snapshot } from "../lib/types";

interface Props {
  state: Snapshot;
  drone?: Drone;
  onDisable: () => void;
  disabled: boolean;
  onPrivateView: () => void;
  privateView: boolean;
}

export function AgentInspector({
  state,
  drone,
  onDisable,
  disabled,
  onPrivateView,
  privateView,
}: Props) {
  const bdi = drone?.bdi;
  return (
    <aside className="intelligence-panel">
      <div className="section-heading">
        <span>
          <BrainCircuit size={16} /> Agent intelligence
        </span>
        <span className="micro">LIVE</span>
      </div>
      {drone ? (
        <>
          <div className="inspector-identity">
            <div
              className="identity-icon"
              style={{
                color: agentColor(drone.id),
                borderColor: `${agentColor(drone.id)}50`,
              }}
            >
              <Target size={24} />
            </div>
            <div>
              <h2>{drone.id}</h2>
              <p>Autonomous search agent</p>
            </div>
            <span className={`status-tag ${drone.active ? "" : "danger"}`}>
              {drone.status.toLowerCase()}
            </span>
          </div>
          <div className="inspector-stats">
            <div>
              <span>Assignment</span>
              <strong>{drone.assigned_sector ?? "Unassigned"}</strong>
            </div>
            <div>
              <span>Position</span>
              <strong>{drone.position.join(", ")}</strong>
            </div>
            <div>
              <span>Travelled</span>
              <strong>
                {drone.distance} <small>cells</small>
              </strong>
            </div>
          </div>
          <div className="intention-card">
            <span className="eyebrow">
              <span className="tiny-dot" /> CURRENT INTENTION
            </span>
            <p>{drone.intention}</p>
          </div>
          <div className="belief-heading">
            <strong>Private knowledge</strong>
            <span>
              {drone.known_map.length}/{state.config.size ** 2} cells
            </span>
          </div>
          <div className="progress-track">
            <span
              style={{
                width: `${(100 * drone.known_map.length) / state.config.size ** 2}%`,
              }}
            />
          </div>
          <div className="belief-stats">
            <span>{drone.direct_observations} directly sensed</span>
            <span>{drone.seen_survivors.length} survivors known</span>
          </div>
          <button
            className={`text-button knowledge-button ${privateView ? "active" : ""}`}
            onClick={onPrivateView}
            aria-pressed={privateView}
          >
            {privateView
              ? "Showing this agent’s beliefs"
              : "View this agent’s belief map"}
            <ChevronRight size={14} />
          </button>
          {bdi && (
            <section className="bdi-panel" aria-label="BDI reasoning">
              <div className="section-heading">
                <span>Belief–Desire–Intention</span>
              </div>
              <div className="bdi-beliefs">
                <span>Beliefs · revision {bdi.belief_revision}</span>
                <strong>
                  {drone.known_map.length} cells · {drone.seen_survivors.length}{" "}
                  survivors
                </strong>
              </div>
              <h3>Desires</h3>
              <div className="goal-list">
                {bdi.goals.map((goal) => (
                  <div
                    key={goal.name}
                    className={
                      goal.name === bdi.intention.goal
                        ? "goal selected-goal"
                        : "goal"
                    }
                  >
                    <div>
                      <strong>
                        {goal.name.replaceAll("_", " ").toLowerCase()}
                      </strong>
                      <span>
                        {goal.eligible ? goal.priority : "Ineligible"}
                      </span>
                    </div>
                    <p>{goal.reason}</p>
                  </div>
                ))}
              </div>
              <h3>Committed intention</h3>
              <div className="bdi-commitment">
                <strong>
                  #{bdi.intention.id} ·{" "}
                  {bdi.intention.goal.replaceAll("_", " ").toLowerCase()}
                </strong>
                <p>{bdi.intention.reason}</p>
                <span>
                  Committed at T{bdi.intention.since} ·{" "}
                  {bdi.intention.sector ?? "No sector"}
                </span>
                <p>
                  Plan:{" "}
                  {bdi.intention.path === null
                    ? "No reachable vantage"
                    : bdi.intention.path.length
                      ? bdi.intention.path
                          .slice(0, 4)
                          .map((p) => p.join(", "))
                          .join(" → ") +
                        (bdi.intention.path.length > 4 ? " …" : "")
                      : "Awaiting action"}
                </p>
              </div>
              <h3>Decision explanation</h3>
              <p className="bdi-explanation">{bdi.reconsideration}</p>
              {drone.cooperation && (
                <p className="bdi-explanation">
                  Adaptive feedback: {drone.cooperation.feedback.toFixed(1)}
                </p>
              )}
              <details className="decision-details">
                <summary>Reasoning cycle</summary>
                <ol>
                  {bdi.cycle
                    .slice()
                    .reverse()
                    .map((event, i) => (
                      <li key={i}>
                        <strong>
                          T{event.tick} · {event.stage.replaceAll("_", " ")}
                        </strong>
                        <p>{event.reason}</p>
                      </li>
                    ))}
                </ol>
              </details>
              {bdi.conflicts.length > 0 && (
                <details className="decision-details">
                  <summary>Belief conflicts ({bdi.conflicts.length})</summary>
                  <ol>
                    {bdi.conflicts.map((c, i) => (
                      <li key={i}>
                        T{c.tick} · {c.cell.join(", ")} · {c.previous} →{" "}
                        {c.incoming} ·{" "}
                        {c.accepted ? "Revised" : "Older evidence ignored"}
                      </li>
                    ))}
                  </ol>
                </details>
              )}
            </section>
          )}
          <div className="reason-block">
            <span className="eyebrow">LATEST BID REASONING</span>
            <p>
              {state.config.strategy === "centralized"
                ? (state.sectors.find((s) => s.owner === drone.id)
                    ?.last_award ?? drone.bid_reason)
                : state.config.strategy === "independent"
                  ? "Search sectors follow this agent’s fixed partition. Exploration uses its local observations."
                  : drone.bid_reason}
            </p>
          </div>
          <details className="decision-details">
            <summary>
              Recent decisions <span>{drone.decisions.length}</span>
            </summary>
            {drone.decisions.length ? (
              <ol>
                {[...drone.decisions].reverse().map((decision, i) => (
                  <li key={i}>{decision}</li>
                ))}
              </ol>
            ) : (
              <p className="empty-note">Step once to begin negotiations.</p>
            )}
          </details>
          <details className="decision-details">
            <summary>
              Received messages <span>{drone.inbox.length}</span>
            </summary>
            <div className="inbox-list">
              {[...drone.inbox]
                .reverse()
                .slice(0, 12)
                .map((m) => (
                  <div key={m.id}>
                    <span>
                      T{m.tick} · {m.sender}
                    </span>
                    <strong>{m.performative}</strong>
                  </div>
                ))}
            </div>
          </details>
          <button
            className="button danger-button"
            disabled={disabled || !drone.active}
            onClick={onDisable}
          >
            <ShieldAlert size={15} />
            {drone.active ? `Disable ${drone.id}` : `${drone.id} is disabled`}
          </button>
          <p className="form-note">Releases its task for a new negotiation.</p>
        </>
      ) : (
        <div className="empty-note">
          Select a drone to inspect its beliefs and intentions.
        </div>
      )}
      <div className="section-heading sector-heading">
        <span>
          <Radio size={15} /> Sector ownership
        </span>
        <span className="micro">CNP</span>
      </div>
      <div
        className="sector-grid"
        style={{
          gridTemplateColumns: `repeat(${state.config.sector_cols}, 1fr)`,
        }}
      >
        {state.sectors.map((sector) => (
          <div
            className={`sector-tile ${sector.state.toLowerCase()}`}
            key={sector.id}
            title={`${sector.last_award} · ${sector.progress.toFixed(0)}% observed`}
          >
            <div>
              <strong>{sector.id}</strong>
              <span
                className="tiny-dot"
                style={{
                  background: sector.owner
                    ? agentColor(sector.owner)
                    : undefined,
                }}
              />
            </div>
            <span>
              {sector.owner ??
                (sector.state === "COMPLETE"
                  ? "Complete"
                  : sector.state === "UNREACHABLE"
                    ? "Blocked"
                    : "Open")}
            </span>
            <div
              className="sector-progress"
              style={{
                width: `${sector.progress}%`,
                background: sector.owner ? agentColor(sector.owner) : undefined,
              }}
            />
          </div>
        ))}
      </div>
      {state.metrics.recoveries.length > 0 && (
        <div className="recovery-note">
          <span className="tiny-dot" />
          {state.metrics.recoveries.at(-1)!.sector} reassigned to{" "}
          {state.metrics.recoveries.at(-1)!.replacement} in{" "}
          {state.metrics.recoveries.at(-1)!.steps} ticks
        </div>
      )}
    </aside>
  );
}
