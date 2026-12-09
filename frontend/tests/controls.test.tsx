import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, afterEach } from "vitest";
import { Toolbar } from "../src/components/Toolbar";
import { ScenarioPanel } from "../src/components/ScenarioPanel";
import { request, filterMessages } from "../src/lib/api";
import { defaultConfig, type Snapshot, type Message } from "../src/lib/types";
const snapshot = {
  config: defaultConfig,
  run_id: "test",
  tick: 0,
  terminal: false,
  playing: false,
  speed: 1,
  drones: [],
  sectors: [],
  metrics: { active_agents: 0 },
} as unknown as Snapshot;
afterEach(() => vi.unstubAllGlobals());

describe("Backend controls", () => {
  it("sends correct start, step, speed, reset and export actions", async () => {
    const command = vi.fn().mockResolvedValue(undefined),
      onExport = vi.fn();
    render(
      <Toolbar
        state={snapshot}
        disabled={false}
        command={command}
        onExport={onExport}
      />,
    );
    fireEvent.click(screen.getByText("Start simulation"));
    expect(command).toHaveBeenLastCalledWith("play", { speed: 1 });
    fireEvent.click(screen.getByLabelText("Step one tick"));
    expect(command).toHaveBeenLastCalledWith("step", { count: 1 });
    fireEvent.click(screen.getByLabelText("Step ten ticks"));
    expect(command).toHaveBeenLastCalledWith("step", { count: 10 });
    fireEvent.click(screen.getByLabelText("Speed 4x"));
    expect(command).toHaveBeenLastCalledWith("speed", { speed: 4 });
    expect(command).toHaveBeenCalledTimes(4);
    fireEvent.click(screen.getByLabelText("Reset simulation"));
    expect(command).toHaveBeenLastCalledWith("reset", defaultConfig);
    fireEvent.click(screen.getByLabelText("Export run JSON"));
    expect(onExport).toHaveBeenCalledOnce();
  });
  it("pauses a running simulation and prevents commands when disconnected", () => {
    const command = vi.fn();
    const { rerender } = render(
      <Toolbar
        state={{ ...snapshot, playing: true }}
        disabled={false}
        command={command}
        onExport={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByText("Pause"));
    expect(command).toHaveBeenCalledWith("pause", {});
    rerender(
      <Toolbar
        state={snapshot}
        disabled
        command={command}
        onExport={vi.fn()}
      />,
    );
    expect(screen.getByLabelText("Step one tick")).toBeDisabled();
    expect(screen.getByText("Start simulation")).toBeDisabled();
  });
  it("preserves scenario edits across live snapshots and applies them to reset", () => {
    const generate = vi.fn();
    const props = {
      selected: "",
      onSelect: vi.fn(),
      disabled: false,
      onGenerate: generate,
    };
    const { rerender } = render(<ScenarioPanel {...props} state={snapshot} />);
    fireEvent.change(screen.getByLabelText("Random seed"), {
      target: { value: "123" },
    });
    rerender(
      <ScenarioPanel
        {...props}
        state={{ ...snapshot, tick: 1, config: { ...defaultConfig } }}
      />,
    );
    expect(screen.getByLabelText("Random seed")).toHaveValue(123);
    fireEvent.click(screen.getByText("Generate scenario"));
    expect(generate).toHaveBeenCalledWith({ ...defaultConfig, seed: 123 });
    rerender(
      <ScenarioPanel
        {...props}
        state={{
          ...snapshot,
          run_id: "reset",
          config: { ...defaultConfig, seed: 7 },
        }}
      />,
    );
    expect(screen.getByLabelText("Random seed")).toHaveValue(7);
  });
  it("uses JSON POST commands and surfaces API errors", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValue({ ok: true, json: async () => snapshot });
    vi.stubGlobal("fetch", fetcher);
    expect(await request("step", { count: 1 })).toEqual(snapshot);
    expect(fetcher).toHaveBeenCalledWith(
      "/api/simulation/step",
      expect.objectContaining({ method: "POST", body: '{"count":1}' }),
    );
    fetcher.mockResolvedValue({
      ok: false,
      status: 404,
      json: async () => ({ detail: "Unknown drone" }),
    });
    await expect(request("drones/missing/disable", {})).rejects.toThrow(
      "Unknown drone",
    );
  });
  it("filters direct and broadcast messages by agent and performative", () => {
    const messages = [
      { sender: "S01", recipient: "*", performative: "CFP" },
      { sender: "D01", recipient: "S01", performative: "PROPOSE" },
      { sender: "D02", recipient: "S02", performative: "PROPOSE" },
    ] as Message[];
    expect(filterMessages(messages, "D01", "")).toEqual(messages.slice(0, 2));
    expect(filterMessages(messages, "D01", "PROPOSE")).toEqual([messages[1]]);
  });
});

// Exercise real hook lifecycles without a network server.
import { useSimulation } from "../src/hooks/useSimulation";
import { act } from "@testing-library/react";
class FakeSocket {
  static all: FakeSocket[] = [];
  onopen?: () => void;
  onclose?: () => void;
  onmessage?: (e: { data: string }) => void;
  constructor() {
    FakeSocket.all.push(this);
  }
  close() {
    this.onclose?.();
  }
  sendSnapshot(state: Snapshot) {
    this.onmessage?.({
      data: JSON.stringify({ type: "snapshot", payload: state }),
    });
  }
}
function HookProbe() {
  const { state, connected } = useSimulation(false);
  return (
    <div>
      {connected ? "online" : "offline"}:{state?.tick}
    </div>
  );
}
it("accepts a restarted server with a lower revision and reconnects", async () => {
  FakeSocket.all = [];
  vi.stubGlobal("WebSocket", FakeSocket);
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ ...snapshot, revision: 20, tick: 20 }),
    }),
  );
  render(<HookProbe />);
  await waitFor(() =>
    expect(screen.getByText("offline:20")).toBeInTheDocument(),
  );
  act(() => {
    FakeSocket.all[0].onopen?.();
    FakeSocket.all[0].sendSnapshot({ ...snapshot, revision: 21, tick: 21 });
  });
  expect(screen.getByText("online:21")).toBeInTheDocument();
  act(() => FakeSocket.all[0].close());
  await waitFor(() => expect(FakeSocket.all).toHaveLength(2), {
    timeout: 2000,
  });
  act(() => {
    FakeSocket.all[1].onopen?.();
    FakeSocket.all[1].sendSnapshot({
      ...snapshot,
      run_id: "new-server",
      revision: 0,
    });
  });
  expect(screen.getByText("online:0")).toBeInTheDocument();
});

import { AgentInspector } from "../src/components/AgentInspector";
import type { Drone } from "../src/lib/types";
it("renders BDI goals, commitment, plan and reasoning from the selected drone", () => {
  const drone = {
    id: "D01",
    position: [1, 2],
    active: true,
    status: "SEARCHING",
    assigned_sector: "S01",
    distance: 4,
    known_map: [{ x: 1, y: 2, terrain: "free" }],
    seen_survivors: [],
    direct_observations: 1,
    intention: "Next planned step: (2, 2)",
    bid_reason: "Adaptive adjustment 3.5",
    decisions: [],
    inbox: [],
    bdi: {
      belief_revision: 3,
      goals: [
        {
          name: "EXPLORE",
          priority: 100,
          eligible: true,
          reason: "Honor contract",
        },
      ],
      intention: {
        id: 7,
        goal: "EXPLORE",
        sector: "S01",
        since: 2,
        reason: "Honor contract",
        path: [
          [2, 2],
          [3, 2],
        ],
      },
      reconsideration: "New evidence changed the route",
      conflicts: [],
      cycle: [],
    },
  } as unknown as Drone;
  render(
    <AgentInspector
      state={
        {
          ...snapshot,
          sectors: [],
          metrics: { recoveries: [] },
        } as unknown as Snapshot
      }
      drone={drone}
      onDisable={vi.fn()}
      disabled={false}
      onPrivateView={vi.fn()}
      privateView
    />,
  );
  expect(screen.getByText("Beliefs · revision 3")).toBeInTheDocument();
  expect(screen.getByText("#7 · explore")).toBeInTheDocument();
  expect(
    screen.getByText("New evidence changed the route"),
  ).toBeInTheDocument();
  expect(screen.getByText("Plan: 2, 2 → 3, 2")).toBeInTheDocument();
});
it("applies the selected cooperation strategy when generating a scenario", () => {
  const generate = vi.fn();
  render(
    <ScenarioPanel
      state={snapshot}
      selected=""
      onSelect={vi.fn()}
      disabled={false}
      onGenerate={generate}
    />,
  );
  fireEvent.change(screen.getByLabelText("Cooperation strategy"), {
    target: { value: "adaptive" },
  });
  expect(generate).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Generate scenario"));
  expect(generate).toHaveBeenCalledWith({
    ...defaultConfig,
    strategy: "adaptive",
  });
});
