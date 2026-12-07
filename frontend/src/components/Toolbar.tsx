import { Download, Pause, Play, RotateCcw, SkipForward } from "lucide-react";
import type { Snapshot } from "../lib/types";

interface Props {
  state: Snapshot;
  disabled: boolean;
  command: (path: string, body?: unknown) => Promise<void>;
  onExport: () => void;
}
export function Toolbar({ state, disabled, command, onExport }: Props) {
  return (
    <div className="toolbar">
      <div className="toolbar-label">
        <span className={`status-dot ${state.playing ? "live" : ""}`} />
        {state.playing
          ? "Simulation running"
          : state.terminal
            ? "Run finished"
            : state.tick
              ? "Simulation paused"
              : "Ready to explore"}
        <span className="tick-pill">
          T+{String(state.tick).padStart(4, "0")}
        </span>
      </div>
      <div className="toolbar-actions">
        <button
          className="button primary"
          disabled={disabled || state.terminal}
          onClick={() =>
            command(
              state.playing ? "pause" : "play",
              state.playing ? {} : { speed: state.speed },
            )
          }
        >
          {state.playing ? (
            <Pause size={15} />
          ) : (
            <Play size={15} fill="currentColor" />
          )}
          {state.playing ? "Pause" : state.tick ? "Resume" : "Start simulation"}
        </button>
        <button
          className="button"
          aria-label="Step one tick"
          title="Pause and advance one tick"
          disabled={disabled || state.terminal}
          onClick={() => command("step", { count: 1 })}
        >
          <SkipForward size={16} />
          <span>Step</span>
        </button>
        <button
          className="button compact"
          aria-label="Step ten ticks"
          disabled={disabled || state.terminal}
          onClick={() => command("step", { count: 10 })}
        >
          +10
        </button>
        <div className="speed-control" aria-label="Simulation speed">
          {[1, 2, 4].map((speed) => (
            <button
              key={speed}
              aria-label={`Speed ${speed}x`}
              aria-pressed={state.speed === speed}
              disabled={disabled}
              onClick={() => command("speed", { speed })}
            >
              {speed}×
            </button>
          ))}
        </div>
        <button
          className="icon-button"
          aria-label="Reset simulation"
          title="Reset with the same scenario"
          disabled={disabled}
          onClick={() => command("reset", state.config)}
        >
          <RotateCcw size={16} />
        </button>
        <button
          className="icon-button"
          aria-label="Export run JSON"
          title="Export observations, messages and metrics"
          onClick={onExport}
        >
          <Download size={16} />
        </button>
      </div>
    </div>
  );
}
