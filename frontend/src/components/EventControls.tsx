import { useState } from "react";
import type { Snapshot } from "../lib/types";

export function EventControls({ state, disabled, command }: {
  state: Snapshot; disabled: boolean;
  command: (path: string, body?: unknown) => Promise<void>;
}) {
  const [kind, setKind] = useState("FLOOD");
  const [delay, setDelay] = useState(1);
  const [x, setX] = useState(0), [y, setY] = useState(0);
  const [radius, setRadius] = useState(1);
  const [drone, setDrone] = useState("D01"), [sector, setSector] = useState("S01");
  const [priority, setPriority] = useState(2);
  const communication = kind === "DISCONNECT" || kind === "RESTORE";
  return <section className="performance-panel">
    <details><summary>Environmental events · {state.environment?.pending ?? 0} scheduled</summary>
      <form className="scenario-form event-form" onSubmit={e => {
        e.preventDefault();
        const event = { kind, tick: state.tick + delay,
          ...(communication ? { drone } : kind === "PRIORITY" ? { sector, priority } :
            { x, y, ...(kind === "FLOOD" ? { radius } : {}) }) };
        void command("events", event);
      }}>
        <label>Event<select aria-label="Environmental event" value={kind} onChange={e => setKind(e.target.value)}>
          <option value="FLOOD">Flood expansion</option><option value="BLOCK">Block cell</option>
          <option value="SURVIVOR_REPORT">New survivor report</option><option value="PRIORITY">Sector priority</option>
          <option value="DISCONNECT">Interrupt communication</option><option value="RESTORE">Restore communication</option>
        </select></label>
        <label>Ticks from now<input aria-label="Event delay" required type="number" min={1} max={10000 - state.tick} value={delay} onChange={e => setDelay(Number(e.target.value))} /></label>
        {communication ? <label>Drone<select aria-label="Event drone" value={drone} onChange={e => setDrone(e.target.value)}>
          {state.drones.map(d => <option key={d.id}>{d.id}</option>)}</select></label> :
          kind === "PRIORITY" ? <><label>Sector<select value={sector} onChange={e => setSector(e.target.value)}>
            {state.sectors.map(s => <option key={s.id}>{s.id}</option>)}</select></label>
            <label>Priority<input type="number" required min={1} max={10} value={priority} onChange={e => setPriority(Number(e.target.value))} /></label></> :
          <><label>Cell X<input aria-label="Event X" required type="number" min={0} max={state.config.size - 1} value={x} onChange={e => setX(Number(e.target.value))} /></label>
            <label>Cell Y<input aria-label="Event Y" required type="number" min={0} max={state.config.size - 1} value={y} onChange={e => setY(Number(e.target.value))} /></label>
            {kind === "FLOOD" && <label>Expansion radius<input aria-label="Flood radius" type="number" required min={0} max={5} value={radius} onChange={e => setRadius(Number(e.target.value))} /></label>}</>}
        <button className="button" disabled={disabled || (communication && !state.drones.length)}>Schedule event</button>
      </form>
      <p className="form-note">Advance the simulation to execute scheduled events. Floodwater is traversable. Obstacle and survivor cells cannot overlap.</p>
      <div className="inbox-list">{state.environment?.events.slice().reverse().slice(0, 8).map(e =>
        <div key={e.id}><span>T{e.tick} · {e.kind}</span><strong>{e.status}</strong></div>)}</div>
      <p className="form-note">Offline drones: {state.drones.filter(d => d.connected === false).map(d => d.id).join(", ") || "None"}</p>
    </details>
  </section>;
}
