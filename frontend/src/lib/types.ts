export const strategyNames = {
  independent: "Independent agents",
  centralized: "Centralized coordination",
  fixed: "Fixed cooperative MAS",
  adaptive: "Adaptive cooperative MAS",
} as const;
export type Strategy = keyof typeof strategyNames;
export type Position = [number, number];
export interface Cell {
  x: number;
  y: number;
  terrain: "free" | "no_fly";
}
export interface Config {
  strategy?: Strategy;
  seed: number;
  size: number;
  drone_count: number;
  survivor_count: number;
  obstacle_fraction: number;
  sector_rows: number;
  sector_cols: number;
  tick_ms: number;
}
export const defaultConfig: Config = {
  seed: 42,
  size: 30,
  drone_count: 5,
  survivor_count: 8,
  obstacle_fraction: 0.1,
  sector_rows: 3,
  sector_cols: 3,
  tick_ms: 300,
};
export type Performative =
  | "CFP"
  | "PROPOSE"
  | "REFUSE"
  | "ACCEPT_PROPOSAL"
  | "REJECT_PROPOSAL"
  | "INFORM_MAP"
  | "INFORM_SURVIVOR"
  | "FAILURE"
  | "CANCEL_TASK"
  | "TASK_COMPLETE"
  | "INFORM_FLOOD"
  | "INFORM_PRIORITY"
  | "INFORM_STATUS";
export interface Message {
  id: number;
  tick: number;
  sender: string;
  recipient: string;
  performative: Performative;
  auction_id: string | null;
  payload: Record<string, unknown>;
}
export interface Drone {
  id: string;
  position: Position;
  active: boolean;
  connected?: boolean;
  cooperation?: { feedback: number };
  bdi?: {
    belief_revision: number;
    conflicts: {
      cell: Position;
      previous: string;
      incoming: string;
      accepted: boolean;
      source: string;
      tick: number;
    }[];
    goals: {
      name: string;
      priority: number;
      eligible: boolean;
      reason: string;
    }[];
    intention: {
      id: number;
      goal: string;
      sector: string | null;
      since: number;
      reason: string;
      path: Position[] | null;
    };
    reconsideration: string;
    cycle: { tick: number; stage: string; reason: string }[];
  };
  known_flood?: Position[];
  status: string;
  assigned_sector: string | null;
  known_map: Cell[];
  seen_survivors: Position[];
  direct_observations: number;
  distance: number;
  trail: Position[];
  intention: string;
  bid_reason: string;
  last_utility: number | null;
  decisions: string[];
  inbox: Message[];
}
export interface Sector {
  id: string;
  owner: string | null;
  state: string;
  priority: number;
  progress: number;
  bounds: [number, number, number, number];
  auction_id: string | null;
  last_award: string;
  bids: { drone: string; utility: number; reason: string }[];
}
export interface Metrics {
  tick: number;
  time_seconds: number;
  coverage: number;
  survivors_found: number;
  survivors_total: number;
  active_agents: number;
  sectors_complete: number;
  sectors_total: number;
  distance: number;
  messages: number;
  recoveries: {
    sector: string;
    failed_tick: number;
    assigned_tick: number;
    steps: number;
    replacement: string;
  }[];
}
export interface Snapshot {
  strategy?: Strategy;
  version: number;
  tick: number;
  config: Config;
  terminal: boolean;
  playing: boolean;
  speed: number;
  run_id: string;
  revision: number;
  base: Position;
  observed: Cell[];
  flooded?: Position[];
  environment?: {
    pending: number;
    events: { id: number; tick: number; kind: string; status: string }[];
  };
  survivors: Position[];
  drones: Drone[];
  sectors: Sector[];
  messages: Message[];
  metrics: Metrics;
  history: Metrics[];
  truth?: { blocked: Position[]; survivors: Position[]; flooded?: Position[] };
}
export const agentColors = [
  "#52dcc0",
  "#79a9ff",
  "#c299ff",
  "#ffbd75",
  "#f48faa",
  "#c8de72",
  "#60c7ed",
  "#f3a6df",
  "#acb5ff",
  "#75e5a1",
  "#e8c866",
  "#ef9191",
];
export const agentColor = (id: string) =>
  agentColors[(Number(id.slice(1)) - 1) % agentColors.length] ?? "#52dcc0";
