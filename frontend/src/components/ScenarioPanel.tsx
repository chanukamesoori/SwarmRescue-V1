import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  ChevronDown,
  Drone as DroneIcon,
  Settings2,
  Shuffle,
} from "lucide-react";
import {
  strategyNames,
  type Strategy,
  agentColor,
  type Config,
  type Snapshot,
} from "../lib/types";

interface Props {
  state: Snapshot;
  selected: string;
  onSelect: (id: string) => void;
  disabled: boolean;
  onGenerate: (config: Config) => void;
}

export function ScenarioPanel({
  state,
  selected,
  onSelect,
  disabled,
  onGenerate,
}: Props) {
  const [form, setForm] = useState(state.config);
  // Streaming snapshots contain a new config object each tick; retain edits until reset.
  useEffect(() => setForm(state.config), [state.run_id]);
  const change = (key: keyof Config, value: string) =>
    setForm((previous) => ({ ...previous, [key]: Number(value) }));
  return (
    <aside className="left-sidebar">
      <div className="section-heading">
        <span>
          <Settings2 size={15} /> Scenario setup
        </span>
        <span className="micro">01</span>
      </div>
      <div className="scenario-card">
        <div className="scenario-icon">
          <span />
          <span />
          <span />
          <span />
          <span />
          <span />
          <span />
          <span />
          <span />
        </div>
        <div>
          <strong>Floodplain search</strong>
          <p>Synthetic environment</p>
        </div>
        <ChevronDown size={14} />
      </div>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onGenerate(form);
        }}
        className="scenario-form"
      >
        <label>
          Cooperation strategy
          <select
            aria-label="Cooperation strategy"
            value={form.strategy ?? "fixed"}
            onChange={(e) =>
              setForm({ ...form, strategy: e.target.value as Strategy })
            }
          >
            {Object.entries(strategyNames).map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Random seed <span className="field-hint">Reproducible</span>
          <input
            aria-label="Random seed"
            type="number"
            min="0"
            max="2147483647"
            required
            value={form.seed}
            onChange={(e) => change("seed", e.target.value)}
          />
        </label>
        <div className="field-pair">
          <label>
            Grid size
            <input
              aria-label="Grid size"
              type="number"
              min="12"
              max="50"
              required
              value={form.size}
              onChange={(e) => change("size", e.target.value)}
            />
          </label>
          <label>
            Drone agents
            <input
              aria-label="Drone count"
              type="number"
              min="0"
              max="12"
              required
              value={form.drone_count}
              onChange={(e) => change("drone_count", e.target.value)}
            />
          </label>
        </div>
        <div className="field-pair">
          <label>
            Survivors
            <input
              aria-label="Survivor count"
              type="number"
              min="0"
              max="50"
              required
              value={form.survivor_count}
              onChange={(e) => change("survivor_count", e.target.value)}
            />
          </label>
          <label>
            Sectors
            <div className="readonly-input">
              {form.sector_rows * form.sector_cols}{" "}
              <span>
                {form.sector_rows} × {form.sector_cols}
              </span>
            </div>
          </label>
        </div>
        <label className="range-label">
          No-fly density{" "}
          <strong>{Math.round(form.obstacle_fraction * 100)}%</strong>
          <input
            aria-label="Obstacle density"
            type="range"
            min="0"
            max="35"
            step="1"
            value={Math.round(form.obstacle_fraction * 100)}
            onChange={(e) =>
              setForm({
                ...form,
                obstacle_fraction: Number(e.target.value) / 100,
              })
            }
          />
        </label>
        <button type="submit" className="button generate" disabled={disabled}>
          <Shuffle size={14} /> Generate scenario <ArrowUpRight size={14} />
        </button>
        <p className="form-note">Applies settings and resets the run.</p>
      </form>
      <div className="section-heading fleet-heading">
        <span>
          <DroneIcon size={16} /> Agent fleet
        </span>
        <span className="count">
          {state.metrics.active_agents}/{state.config.drone_count}
        </span>
      </div>
      <div className="agent-list">
        {state.drones.length === 0 ? (
          <p className="empty-note">
            No agents configured. Add drones to begin.
          </p>
        ) : (
          state.drones.map((drone) => (
            <button
              key={drone.id}
              className={`agent-row ${selected === drone.id ? "selected" : ""} ${!drone.active ? "disabled-agent" : ""}`}
              aria-label={`Select ${drone.id}`}
              aria-pressed={selected === drone.id}
              onClick={() => onSelect(drone.id)}
            >
              <div
                className="drone-avatar"
                style={{
                  color: agentColor(drone.id),
                  background: `${agentColor(drone.id)}12`,
                }}
              >
                <DroneIcon size={20} />
              </div>
              <div>
                <strong>
                  {drone.id}{" "}
                  <span className="agent-name">
                    / Drone {Number(drone.id.slice(1))}
                  </span>
                </strong>
                <p>
                  {drone.active
                    ? drone.assigned_sector
                      ? `Searching ${drone.assigned_sector}`
                      : "Awaiting assignment"
                    : "Disabled"}
                </p>
              </div>
              <span
                className={`tiny-dot ${drone.active ? "" : "failed"}`}
                style={drone.active ? { background: agentColor(drone.id) } : {}}
              />
            </button>
          ))
        )}
      </div>
      <div className="sidebar-footer">
        <span className="tiny-dot" />{" "}
        {strategyNames[state.config.strategy ?? "fixed"]}
        <p>Apply strategy changes with Generate scenario.</p>
      </div>
    </aside>
  );
}
