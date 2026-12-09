import { useEffect, useRef, useState } from "react";
import { Stage, Layer, Rect, Group, Line, Circle, Text } from "react-konva";
import Konva from "konva";
import { Crosshair, Eye, Focus, Minus, Plus, ScanLine } from "lucide-react";
import { agentColor, type Drone, type Snapshot } from "../lib/types";

type View = "observed" | "private" | "truth";
interface Props {
  state: Snapshot;
  selected: string;
  onSelect: (id: string) => void;
  view: View;
  onView: (view: View) => void;
}

function DroneMarker({
  drone,
  cell,
  selected,
  onSelect,
  duration,
}: {
  drone: Drone;
  cell: number;
  selected: boolean;
  onSelect: () => void;
  duration: number;
}) {
  const ref = useRef<Konva.Group>(null);
  const origin = useRef(drone.position);
  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const tween = new Konva.Tween({
      node,
      x: (drone.position[0] + 0.5) * cell,
      y: (drone.position[1] + 0.5) * cell,
      duration,
      easing: Konva.Easings.EaseInOut,
    });
    tween.play();
    return () => tween.destroy();
  }, [drone.position[0], drone.position[1], cell, duration]);
  const color = drone.connected === false ? "#e6ba71" : drone.active ? agentColor(drone.id) : "#768392";
  return (
    <Group
      ref={ref}
      x={(origin.current[0] + 0.5) * cell}
      y={(origin.current[1] + 0.5) * cell}
      onClick={onSelect}
      onTap={onSelect}
    >
      <Circle
        radius={cell * 0.85}
        fill={color}
        opacity={selected ? 0.18 : 0.06}
      />
      {selected && (
        <Circle
          radius={cell * 0.8}
          stroke={color}
          strokeWidth={1}
          dash={[3, 3]}
        />
      )}
      <Circle
        radius={Math.max(5, cell * 0.32)}
        fill="#101b26"
        stroke={color}
        strokeWidth={2}
      />
      <Line points={[-5, -5, 5, 5]} stroke={color} strokeWidth={2} />
      <Line points={[-5, 5, 5, -5]} stroke={color} strokeWidth={2} />
      <Text
        text={drone.connected === false ? `${drone.id} OFF` : drone.id}
        y={-cell * 1.1}
        x={-15}
        width={30}
        align="center"
        fontSize={10}
        fontStyle="bold"
        fill={color}
      />
    </Group>
  );
}

export function DisasterMap({
  state,
  selected,
  onSelect,
  view,
  onView,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [hover, setHover] = useState("Drag to pan · scroll to zoom");
  useEffect(() => {
    const observer = new ResizeObserver((entries) =>
      setWidth(entries[0].contentRect.width),
    );
    if (container.current) observer.observe(container.current);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }, [state.run_id]);
  const height = Math.min(620, Math.max(360, width * 0.88));
  const side = Math.min(width - 52, height - 52);
  const cell = side / state.config.size;
  const offset = { x: (width - side) / 2, y: (height - side) / 2 };
  const drone = state.drones.find((d) => d.id === selected);
  const known = new Map(
    (view === "private" ? (drone?.known_map ?? []) : state.observed).map(
      (c) => [`${c.x},${c.y}`, c.terrain],
    ),
  );
  const flooded = new Set((view === "private" ? drone?.known_flood ?? [] :
    view === "truth" ? state.truth?.flooded ?? [] : state.flooded ?? []).map(p => p.join(",")));
  const blocked = new Set(state.truth?.blocked.map((p) => p.join(",")));
  const survivors =
    view === "truth"
      ? (state.truth?.survivors ?? [])
      : view === "private"
        ? (drone?.seen_survivors ?? [])
        : state.survivors;
  const changeZoom = (next: number) => setZoom(Math.min(3, Math.max(1, next)));
  return (
    <section className="map-panel">
      <div className="map-heading">
        <div>
          <span className="eyebrow">LIVE ENVIRONMENT</span>
          <h2>
            Search area{" "}
            <span>
              {state.config.size} × {state.config.size}
            </span>
          </h2>
        </div>
        <div className="map-mode">
          <button
            aria-pressed={view === "observed"}
            onClick={() => onView("observed")}
          >
            <Eye size={13} />
            Observed
          </button>
          <button
            disabled={!drone}
            aria-pressed={view === "private"}
            onClick={() => onView("private")}
          >
            <Focus size={13} />
            Agent beliefs
          </button>
          <button
            aria-pressed={view === "truth"}
            onClick={() => onView("truth")}
          >
            <ScanLine size={13} />
            Ground truth (debug)
          </button>
        </div>
      </div>
      <div className={`map-notice ${view === "truth" ? "debug-notice" : ""}`}>
        <span className="tiny-dot" />
        {view === "truth"
          ? "DEBUG VIEW · Hidden terrain and survivors are visible to you only."
          : view === "private"
            ? `${selected} PRIVATE BELIEFS · Direct sensing + received observations`
            : "COLLECTIVE OBSERVATIONS · Unobserved cells remain hidden"}
      </div>
      <div
        ref={container}
        className="map-canvas"
        role="img"
        aria-label={`Simulation map: ${view} view, ${state.metrics.coverage}% explored, ${state.survivors.length} survivors located`}
      >
        <Stage
          width={width}
          height={height}
          onWheel={(e) => {
            e.evt.preventDefault();
            const pointer = e.target.getStage()?.getPointerPosition();
            if (!pointer) return;
            const next = Math.min(
              3,
              Math.max(1, zoom * (e.evt.deltaY < 0 ? 1.12 : 1 / 1.12)),
            );
            const old = { x: offset.x + pan.x, y: offset.y + pan.y };
            setPan({
              x: pointer.x - ((pointer.x - old.x) / zoom) * next - offset.x,
              y: pointer.y - ((pointer.y - old.y) / zoom) * next - offset.y,
            });
            setZoom(next);
          }}
        >
          <Layer>
            <Group
              x={offset.x + pan.x}
              y={offset.y + pan.y}
              scaleX={zoom}
              scaleY={zoom}
              draggable
              onDragEnd={(e) => {
                if (e.target === e.currentTarget)
                  setPan({
                    x: e.target.x() - offset.x,
                    y: e.target.y() - offset.y,
                  });
              }}
              onMouseMove={(e) => {
                const p = e.currentTarget.getRelativePointerPosition();
                if (!p) return;
                const x = Math.floor(p.x / cell),
                  y = Math.floor(p.y / cell);
                if (
                  x >= 0 &&
                  y >= 0 &&
                  x < state.config.size &&
                  y < state.config.size
                )
                  setHover(
                    `Cell ${x}, ${y} · ${view === "truth" ? (blocked.has(`${x},${y}`) ? "No-fly obstacle" : "Accessible") : (known.get(`${x},${y}`) ?? "Unobserved")}`,
                  );
              }}
            >
              {Array.from({ length: state.config.size ** 2 }, (_, i) => {
                const x = i % state.config.size,
                  y = Math.floor(i / state.config.size),
                  key = `${x},${y}`;
                const terrain =
                  view === "truth" && state.truth
                    ? blocked.has(key)
                      ? "no_fly"
                      : "free"
                    : known.get(key);
                return (
                  <Group key={key}>
                    <Rect
                      x={x * cell}
                      y={y * cell}
                      width={cell - 0.6}
                      height={cell - 0.6}
                      fill={
                        terrain === "no_fly"
                          ? "#344452"
                          : terrain === "free"
                            ? flooded.has(key) ? "#235477" : "#17362f"
                            : "#131f2b"
                      }
                    />
                    {terrain === "no_fly" && (
                      <Line
                        points={[
                          x * cell + 3,
                          y * cell + cell - 3,
                          x * cell + cell - 3,
                          y * cell + 3,
                        ]}
                        stroke="#718290"
                        strokeWidth={1}
                        listening={false}
                      />
                    )}
                  </Group>
                );
              })}
              {state.sectors.map((s) => (
                <Group key={s.id} listening={false}>
                  <Rect
                    x={s.bounds[0] * cell}
                    y={s.bounds[1] * cell}
                    width={(s.bounds[2] - s.bounds[0]) * cell}
                    height={(s.bounds[3] - s.bounds[1]) * cell}
                    stroke={
                      s.owner === selected ? agentColor(selected) : "#496071"
                    }
                    opacity={s.owner === selected ? 0.7 : 0.45}
                    strokeWidth={1}
                    dash={[4, 4]}
                  />
                  <Text
                    text={`${s.id}${s.owner ? ` / ${s.owner}` : ""}`}
                    x={s.bounds[0] * cell + 5}
                    y={s.bounds[1] * cell + 5}
                    fontSize={9}
                    fill={s.owner ? agentColor(s.owner) : "#73889a"}
                    opacity={0.8}
                  />
                </Group>
              ))}
              {state.drones
                .filter((d) => view !== "private" || d.id === selected)
                .map((d) => (
                  <Line
                    key={d.id}
                    listening={false}
                    points={d.trail.flatMap((p) => [
                      (p[0] + 0.5) * cell,
                      (p[1] + 0.5) * cell,
                    ])}
                    stroke={agentColor(d.id)}
                    strokeWidth={d.id === selected ? 2 : 1}
                    opacity={d.id === selected ? 0.65 : 0.25}
                  />
                ))}
              {survivors.map((p) => (
                <Group
                  key={p.join(",")}
                  x={(p[0] + 0.5) * cell}
                  y={(p[1] + 0.5) * cell}
                  listening={false}
                >
                  <Circle
                    radius={cell * 0.35}
                    fill="#75e3ad"
                    shadowColor="#75e3ad"
                    shadowBlur={8}
                  />
                  <Line
                    points={[-3, 0, 3, 0]}
                    stroke="#10291c"
                    strokeWidth={1.5}
                  />
                  <Line
                    points={[0, -3, 0, 3]}
                    stroke="#10291c"
                    strokeWidth={1.5}
                  />
                </Group>
              ))}
              <Rect
                x={state.base[0] * cell}
                y={state.base[1] * cell}
                width={cell}
                height={cell}
                stroke="#ddc084"
                strokeWidth={2}
                listening={false}
              />
              {state.drones
                .filter((d) => view !== "private" || d.id === selected)
                .map((d) => (
                  <DroneMarker
                    key={`${state.run_id}-${d.id}`}
                    drone={d}
                    cell={cell}
                    selected={selected === d.id}
                    onSelect={() => onSelect(d.id)}
                    duration={Math.min(
                      0.28,
                      (state.config.tick_ms / 1000 / state.speed) * 0.85,
                    )}
                  />
                ))}
            </Group>
          </Layer>
        </Stage>
        <div className="map-controls">
          <button
            className="icon-button"
            aria-label="Zoom in"
            onClick={() => changeZoom(zoom + 0.2)}
          >
            <Plus size={16} />
          </button>
          <span>{zoom.toFixed(1)}×</span>
          <button
            className="icon-button"
            aria-label="Zoom out"
            onClick={() => changeZoom(zoom - 0.2)}
          >
            <Minus size={16} />
          </button>
          <button
            className="icon-button"
            aria-label="Center map"
            onClick={() => {
              setZoom(1);
              setPan({ x: 0, y: 0 });
            }}
          >
            <Crosshair size={16} />
          </button>
        </div>
        <span className="map-coordinate">{hover}</span>
      </div>
      <div className="map-legend"><span><i style={{ background: "#235477" }} />Observed floodwater</span><span>Amber drones: communication offline</span>
        <span>
          <i className="unknown" />
          Unobserved
        </span>
        <span>
          <i className="explored" />
          Explored
        </span>
        <span>
          <i className="obstacle" />
          No-fly
        </span>
        <span>
          <i className="survivor" />
          Survivor located
        </span>
        <span>
          <i className="base" />
          Base
        </span>
      </div>
    </section>
  );
}
