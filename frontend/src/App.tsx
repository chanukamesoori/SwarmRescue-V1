import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  CircleHelp,
  Hexagon,
  Radio,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { strategyNames } from "./lib/types";
import { ExperimentDashboard } from "./components/ExperimentDashboard";
import { useSimulation } from "./hooks/useSimulation";
import { ScenarioPanel } from "./components/ScenarioPanel";
import { Toolbar } from "./components/Toolbar";
import { AgentInspector } from "./components/AgentInspector";
import { DisasterMap } from "./components/DisasterMap";
import { CommunicationTrace } from "./components/CommunicationTrace";
import { EventControls } from "./components/EventControls";
import { Performance } from "./components/Performance";

export default function App() {
  const [view, setView] = useState<"observed" | "private" | "truth">(
    "observed",
  );
  const { state, connected, busy, error, command, clearError } = useSimulation(
    view === "truth",
  );
  const [selected, setSelected] = useState("D01");
  const [tab, setTab] = useState<"simulation" | "experiments">("simulation");
  const [help, setHelp] = useState(false);
  useEffect(() => {
    if (state && !state.drones.some((d) => d.id === selected))
      setSelected(state.drones[0]?.id ?? "");
  }, [state, selected]);
  const disabled = busy || !connected;
  const selectDrone = (id: string) => {
    setSelected(id);
    setView("private");
  };
  const exportRun = () => {
    const a = document.createElement("a");
    a.href = "/api/simulation/export";
    a.download = `swarmrescue-seed-${state?.config.seed}-tick-${state?.tick}.json`;
    a.click();
  };
  return (
    <div className="app-shell">
      <header className="app-header">
        <a className="brand" href="/" aria-label="SwarmRescue home">
          <div className="brand-mark">
            <Hexagon size={32} />
            <Radio size={16} />
          </div>
          <div>
            <strong>
              Swarm<span>Rescue</span>
            </strong>
            <small>COOPERATIVE SEARCH SYSTEM</small>
          </div>
        </a>
        <div className="header-center">
          <span className="simulation-badge">
            <span className="tiny-dot" />
            TRAINING SIMULATION
          </span>
          <span>Synthetic data · Multi-agent systems</span>
        </div>
        <div className="header-actions">
          <span className={`connection ${connected ? "connected" : ""}`}>
            {connected ? <Wifi size={14} /> : <WifiOff size={14} />}
            {connected ? "Engine connected" : "Reconnecting…"}
          </span>
          <button
            className="icon-button"
            aria-label="Demonstration guide"
            onClick={() => setHelp(!help)}
          >
            <CircleHelp size={18} />
          </button>
        </div>
      </header>
      <main>
        <div className="workspace-heading">
          <div>
            <div className="breadcrumb">
              WORKSPACE <span>/</span> SEARCH & EXPLORATION
            </div>
            <h1>
              Collective intelligence. <span>In action.</span>
            </h1>
            <p>Autonomous agents. Shared observations. A coordinated search.</p>
          </div>
          <div className="scenario-label">
            <span className="tiny-dot" />
            <div>
              <strong>Floodplain / Scenario {state?.config.seed ?? "—"}</strong>
              <span>
                Deterministic environment <ArrowUpRight size={12} />
              </span>
            </div>
          </div>
        </div>
        {help && (
          <section className="help-panel">
            <button
              className="icon-button"
              aria-label="Close guide"
              onClick={() => setHelp(false)}
            >
              <X size={16} />
            </button>
            <strong>A three-minute MAS demonstration</strong>
            <ol>
              <li>
                Step once, then filter the trace to see CFP, PROPOSE and
                ACCEPT_PROPOSAL with matching auction IDs.
              </li>
              <li>
                Select a drone. Inspect its beliefs, competing desires,
                committed intention, plan and reasoning cycle.
              </li>
              <li>
                Disable an assigned drone. Step forward until its sector is
                awarded to another drone; inspect FAILURE and the new auction.
              </li>
              <li>
                Use Experiments to compare four strategies on matching seeds and
                export CSV. Reset the simulation to reproduce the current
                scenario.
              </li>
            </ol>
          </section>
        )}
        {error && (
          <div className="error-banner" role="alert">
            {error}
            <button
              className="icon-button"
              aria-label="Dismiss error"
              onClick={clearError}
            >
              <X size={16} />
            </button>
          </div>
        )}
        <nav className="workspace-tabs" aria-label="Research workspace">
          <button
            aria-pressed={tab === "simulation"}
            onClick={() => setTab("simulation")}
          >
            Simulation
          </button>
          <button
            aria-pressed={tab === "experiments"}
            onClick={() => setTab("experiments")}
          >
            Experiments
          </button>
          <span className="active-strategy">
            {strategyNames[state?.config.strategy ?? "fixed"]}
          </span>
        </nav>
        {tab === "experiments" && state ? (
          <ExperimentDashboard config={state.config} />
        ) : !state ? (
          <div className="loading-panel">
            <div className="loading-orbit" />
            <h2>Connecting to the simulation engine</h2>
            <p>Waiting for the local FastAPI backend on port 8000.</p>
            <code>
              python -m uvicorn app.main:app --app-dir backend --port 8000
            </code>
          </div>
        ) : (
          <>
            <Toolbar
              state={state}
              disabled={disabled}
              command={command}
              onExport={exportRun}
            />
            {!connected && (
              <div className="disconnect-banner" role="status">
                Connection interrupted. Displaying the last received state;
                controls resume when the engine reconnects.
              </div>
            )}
            <div className="simulation-layout">
              <ScenarioPanel
                state={state}
                selected={selected}
                onSelect={selectDrone}
                disabled={disabled}
                onGenerate={(config) => {
                  setView("observed");
                  void command("reset", config);
                }}
              />
              <div className="center-column">
                <DisasterMap
                  state={state}
                  selected={selected}
                  onSelect={selectDrone}
                  view={view}
                  onView={setView}
                />
                {state.terminal && (
                  <div className="terminal-banner" role="status">
                    {state.metrics.active_agents === 0
                      ? "No active agents. Generate a scenario or reset to continue."
                      : state.metrics.sectors_complete ===
                          state.metrics.sectors_total
                        ? "Search complete. All sectors observed."
                        : "Search ended. Remaining sectors are marked unreachable."}
                  </div>
                )}
                <EventControls
                  state={state}
                  disabled={disabled}
                  command={command}
                />
                <Performance state={state} />
                <CommunicationTrace state={state} />
              </div>
              <AgentInspector
                state={state}
                drone={state.drones.find((d) => d.id === selected)}
                disabled={disabled}
                onDisable={() => void command(`drones/${selected}/disable`)}
                privateView={view === "private"}
                onPrivateView={() =>
                  setView(view === "private" ? "observed" : "private")
                }
              />
            </div>
          </>
        )}
        <footer>
          <span>
            <span className="tiny-dot" /> SwarmRescue{" "}
            <span className="footer-version">v2.0</span>
          </span>
          <span>
            Software agents · Perfect local sensing · Tick-based communication
          </span>
          <span>CM3630 / MULTI-AGENT SYSTEMS</span>
        </footer>
      </main>
    </div>
  );
}
