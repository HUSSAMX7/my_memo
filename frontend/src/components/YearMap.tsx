import { useCallback, useEffect, useRef, useState } from "react";
import {
  Background,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import { useNavigate, useParams } from "react-router-dom";
import { formatDate, getYearSummary, getYears, monthShort } from "../api";
import { forceEnergy, hasOverlap, tickForce, type ForceBody, type ForceLink } from "../graph/force";
import {
  MEMORY_SIZE,
  MONTH_ORBIT,
  MONTH_SIZE,
  YEAR_SIZE,
  memoryArcPositions,
  monthPosition,
} from "../layout";
import type { Memory, MonthSummary, YearSummary } from "../types";
import FloatingEdge from "./FloatingEdge";
import { MarkerNode, MonthNode, YearNode } from "./nodes";

const nodeTypes = { year: YearNode, month: MonthNode, memoryDot: MarkerNode };
const edgeTypes = { floating: FloatingEdge };
const MAX_MEMORY_NODES = 6;

type Props = {
  refreshKey: number;
  onAddMemory: () => void;
};

function nodeSize(node: Node): number {
  if (node.type === "year") return YEAR_SIZE;
  if (node.type === "month") return MONTH_SIZE;
  return MEMORY_SIZE;
}

function nodeMass(node: Node): number {
  if (node.type === "year") return 7;
  if (node.type === "month") return 2.6;
  return 1;
}

function memoryNodesForMonth(
  month: MonthSummary,
  monthCenter: { x: number; y: number },
  yearCenter: { x: number; y: number },
  selected: boolean,
): { nodes: Node[]; edges: Edge[] } {
  const memories = month.preview;
  if (!month.count || memories.length === 0) return { nodes: [], edges: [] };

  const overflow = month.count > MAX_MEMORY_NODES;
  const visibleMemories: Array<Memory | { id: string; aggregate: number }> = overflow
    ? [...memories.slice(0, MAX_MEMORY_NODES - 1), { id: `more-${month.month}`, aggregate: month.count - (MAX_MEMORY_NODES - 1) }]
    : memories.slice(0, month.count);
  const positions = memoryArcPositions(monthCenter, yearCenter, visibleMemories.length);
  const nodes: Node[] = [];
  const edges: Edge[] = [];

  visibleMemories.forEach((item, index) => {
    const pos = positions[index];
    const aggregate = "aggregate" in item ? item.aggregate : 1;
    const id = "aggregate" in item ? item.id : `memory-${item.id}`;
    nodes.push({
      id,
      type: "memoryDot",
      position: { x: pos.x - MEMORY_SIZE / 2, y: pos.y - MEMORY_SIZE / 2 },
      data: { count: aggregate, selected, month: month.month, memoryId: "aggregate" in item ? null : item.id },
      draggable: true,
      selectable: false,
      width: MEMORY_SIZE,
      height: MEMORY_SIZE,
    });
    edges.push({
      id: `edge-${month.month}-${id}`,
      source: `month-${month.month}`,
      target: id,
      type: "floating",
      style: {
        stroke: selected ? "#D9B77A" : "#C4A46A",
        strokeWidth: selected ? 1.4 : 1.1,
      },
    });
  });

  return { nodes, edges };
}

function buildYearGraph(summary: YearSummary, selectedMonth: number | null): { nodes: Node[]; edges: Edge[] } {
  const cx = 430;
  const cy = 350;
  const yearCenter = { x: cx, y: cy };
  const nextNodes: Node[] = [
    {
      id: "year",
      type: "year",
      position: { x: cx - YEAR_SIZE / 2, y: cy - YEAR_SIZE / 2 },
      data: { year: summary.year, total: summary.total },
      draggable: true,
      selectable: false,
      width: YEAR_SIZE,
      height: YEAR_SIZE,
    },
  ];
  const nextEdges: Edge[] = [];
  summary.months.forEach((month, index) => {
    const pos = monthPosition(index, MONTH_ORBIT, cx, cy);
    const selected = selectedMonth === month.month;
    nextNodes.push({
      id: `month-${month.month}`,
      type: "month",
      position: { x: pos.x - MONTH_SIZE / 2, y: pos.y - MONTH_SIZE / 2 },
      data: {
        label: monthShort(month.month),
        count: month.count,
        selected,
        muted: month.count === 0,
      },
      draggable: true,
      selectable: false,
      width: MONTH_SIZE,
      height: MONTH_SIZE,
    });
    nextEdges.push({
      id: `edge-year-${month.month}`,
      source: "year",
      target: `month-${month.month}`,
      type: "floating",
      style: {
        stroke: selected ? "#D9B77A" : "#4A596C",
        strokeWidth: selected ? 1.6 : 1.15,
      },
    });
    const memories = memoryNodesForMonth(month, pos, yearCenter, selected);
    nextNodes.push(...memories.nodes);
    nextEdges.push(...memories.edges);
  });
  return { nodes: nextNodes, edges: nextEdges };
}

function mergePositions(previous: Node[], next: Node[]): Node[] {
  const previousById = new Map(previous.map((node) => [node.id, node]));
  return next.map((node) => {
    const old = previousById.get(node.id);
    return old ? { ...node, position: old.position } : node;
  });
}

function applySelection(nodes: Node[], edges: Edge[], selectedMonth: number | null): { nodes: Node[]; edges: Edge[] } {
  return {
    nodes: nodes.map((node) => {
      if (node.type === "month") {
        const month = Number(node.id.replace("month-", ""));
        return {
          ...node,
          data: { ...node.data, selected: selectedMonth === month },
        };
      }
      if (node.type === "memoryDot") {
        const month = Number((node.data as { month?: number }).month);
        return {
          ...node,
          data: { ...node.data, selected: selectedMonth === month },
        };
      }
      return node;
    }),
    edges: edges.map((edge) => {
      const monthMatch = edge.id.match(/^edge-(?:year-)?(\d+)/);
      const month = monthMatch ? Number(monthMatch[1]) : null;
      const selected = month !== null && selectedMonth === month;
      const memoryEdge = edge.source.startsWith("month-");
      return {
        ...edge,
        style: {
          stroke: selected ? "#D9B77A" : memoryEdge ? "#C4A46A" : "#4A596C",
          strokeWidth: selected ? (memoryEdge ? 1.4 : 1.6) : memoryEdge ? 1.1 : 1.15,
        },
      };
    }),
  };
}

function bodiesFromNodes(nodes: Node[]): ForceBody[] {
  return nodes.map((node) => {
    const size = nodeSize(node);
    return {
      id: node.id,
      x: node.position.x + size / 2,
      y: node.position.y + size / 2,
      vx: 0,
      vy: 0,
      radius: size / 2,
      mass: nodeMass(node),
    };
  });
}

function linksFromGraph(nodes: Node[], edges: Edge[]): ForceLink[] {
  const byId = new Map(nodes.map((node) => [node.id, node]));
  return edges.flatMap((edge) => {
    const source = byId.get(edge.source);
    const target = byId.get(edge.target);
    if (!source || !target) return [];
    const sourceSize = nodeSize(source);
    const targetSize = nodeSize(target);
    const dx = target.position.x + targetSize / 2 - (source.position.x + sourceSize / 2);
    const dy = target.position.y + targetSize / 2 - (source.position.y + sourceSize / 2);
    return [{ source: edge.source, target: edge.target, rest: Math.hypot(dx, dy) || 1 }];
  });
}

function YearMapInner({ refreshKey, onAddMemory }: Props) {
  const { year: yearParam } = useParams();
  const navigate = useNavigate();
  const { fitView, zoomIn, zoomOut, getZoom } = useReactFlow();
  const [years, setYears] = useState<number[]>([]);
  const [summary, setSummary] = useState<YearSummary | null>(null);
  const [selectedMonth, setSelectedMonth] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [zoomLabel, setZoomLabel] = useState("100%");
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const year = Number(yearParam) || new Date().getFullYear();
  const layoutRef = useRef<{ nodes: Node[]; edges: Edge[] } | null>(null);
  const yearRef = useRef(year);
  const nodesRef = useRef(nodes);
  const edgesRef = useRef(edges);
  const bodiesRef = useRef<ForceBody[]>([]);
  const linksRef = useRef<ForceLink[]>([]);
  const pinnedRef = useRef<string | null>(null);
  const frameRef = useRef(0);
  const settleRef = useRef(0);
  nodesRef.current = nodes;
  edgesRef.current = edges;

  const stopSimulation = useCallback(() => {
    if (frameRef.current) {
      window.cancelAnimationFrame(frameRef.current);
      frameRef.current = 0;
    }
    pinnedRef.current = null;
    settleRef.current = 0;
  }, []);

  const writeBodiesToNodes = useCallback(() => {
    const byId = new Map(bodiesRef.current.map((body) => [body.id, body]));
    setNodes((current) =>
      current.map((node) => {
        if (node.id === pinnedRef.current) return node;
        const body = byId.get(node.id);
        if (!body) return node;
        const size = nodeSize(node);
        return {
          ...node,
          position: { x: body.x - size / 2, y: body.y - size / 2 },
        };
      }),
    );
  }, [setNodes]);

  const runSimulation = useCallback(() => {
    const step = () => {
      if (pinnedRef.current) {
        const dragged = nodesRef.current.find((node) => node.id === pinnedRef.current);
        const body = bodiesRef.current.find((item) => item.id === pinnedRef.current);
        if (dragged && body) {
          const size = nodeSize(dragged);
          body.x = dragged.position.x + size / 2;
          body.y = dragged.position.y + size / 2;
        }
      }
      tickForce(bodiesRef.current, linksRef.current, pinnedRef.current);
      writeBodiesToNodes();
      if (pinnedRef.current) {
        frameRef.current = window.requestAnimationFrame(step);
        return;
      }
      settleRef.current += 1;
      const stillMoving = forceEnergy(bodiesRef.current) > 0.12;
      const overlapping = hasOverlap(bodiesRef.current);
      if (settleRef.current < 90 && (stillMoving || overlapping)) {
        frameRef.current = window.requestAnimationFrame(step);
        return;
      }
      frameRef.current = 0;
    };
    if (!frameRef.current) {
      frameRef.current = window.requestAnimationFrame(step);
    }
  }, [writeBodiesToNodes]);

  useEffect(() => () => stopSimulation(), [stopSimulation]);

  useEffect(() => {
    setSelectedMonth(null);
  }, [year]);

  useEffect(() => {
    getYears()
      .then((data) => setYears(data.years))
      .catch((err: Error) => setError(err.message));
  }, [refreshKey]);

  useEffect(() => {
    setError("");
    getYearSummary(year)
      .then((data) => {
        setSummary(data);
        setSelectedMonth((current) => {
          if (current) return current;
          const now = new Date();
          if (now.getFullYear() === year) {
            const currentMonth = data.months.find((item) => item.month === now.getMonth() + 1);
            if (currentMonth) return currentMonth.month;
          }
          return data.months.find((item) => item.count)?.month ?? 1;
        });
      })
      .catch((err: Error) => setError(err.message));
  }, [year, refreshKey]);

  useEffect(() => {
    if (!summary) return;
    stopSimulation();
    const built = buildYearGraph(summary, selectedMonth);
    layoutRef.current = built;
    const sameYear = yearRef.current === year;
    yearRef.current = year;
    setNodes((previous) => (sameYear && previous.length ? mergePositions(previous, built.nodes) : built.nodes));
    setEdges(built.edges);
  }, [summary, year, setEdges, setNodes, stopSimulation]);

  useEffect(() => {
    setNodes((current) => applySelection(current, edgesRef.current, selectedMonth).nodes);
    setEdges((current) => applySelection(nodesRef.current, current, selectedMonth).edges);
  }, [selectedMonth, setEdges, setNodes]);

  useEffect(() => {
    const timer = window.setTimeout(() => fitView({ padding: 0.16, duration: 320 }), 50);
    return () => window.clearTimeout(timer);
  }, [fitView, summary, year]);

  const selected: MonthSummary | undefined = summary?.months.find(
    (item) => item.month === selectedMonth,
  );

  const onNodeClick = useCallback(
    (_: unknown, node: Node) => {
      if (node.id.startsWith("month-")) {
        setSelectedMonth(Number(node.id.replace("month-", "")));
        return;
      }
      const month = Number((node.data as { month?: number }).month);
      if (month) {
        setSelectedMonth(month);
        const memoryId = (node.data as { memoryId?: string | null }).memoryId;
        if (memoryId) {
          navigate(`/map/${year}/${String(month).padStart(2, "0")}?memory=${memoryId}`);
        }
      }
    },
    [navigate, year],
  );

  const onNodeDragStart = useCallback(
    (_: unknown, node: Node) => {
      stopSimulation();
      bodiesRef.current = bodiesFromNodes(nodesRef.current);
      linksRef.current = linksFromGraph(nodesRef.current, edgesRef.current);
      pinnedRef.current = node.id;
      settleRef.current = 0;
      runSimulation();
    },
    [runSimulation, stopSimulation],
  );

  const onNodeDrag = useCallback((_: unknown, node: Node) => {
    const body = bodiesRef.current.find((item) => item.id === node.id);
    if (!body) return;
    const size = nodeSize(node);
    body.x = node.position.x + size / 2;
    body.y = node.position.y + size / 2;
  }, []);

  const onNodeDragStop = useCallback(() => {
    linksRef.current = linksFromGraph(nodesRef.current, edgesRef.current);
    pinnedRef.current = null;
    settleRef.current = 0;
    runSimulation();
  }, [runSimulation]);

  const resetLayout = useCallback(() => {
    if (!layoutRef.current) return;
    stopSimulation();
    const restored = applySelection(layoutRef.current.nodes, layoutRef.current.edges, selectedMonth);
    setNodes(restored.nodes);
    setEdges(restored.edges);
    window.setTimeout(() => fitView({ padding: 0.16, duration: 280 }), 20);
  }, [fitView, selectedMonth, setEdges, setNodes, stopSimulation]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (!selectedMonth) return;
      if (event.key === "ArrowRight" || event.key === "ArrowDown") {
        setSelectedMonth((selectedMonth % 12) + 1);
      }
      if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
        setSelectedMonth(selectedMonth === 1 ? 12 : selectedMonth - 1);
      }
      if (event.key === "Enter") {
        navigate(`/map/${year}/${String(selectedMonth).padStart(2, "0")}`);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navigate, selectedMonth, year]);

  return (
    <div className="map-layout">
      <section className="map-main">
        <header className="page-header">
          <div>
            <p className="eyebrow">Memory Map</p>
            <h1>Your year</h1>
          </div>
          <div className="header-actions">
            <label className="year-picker">
              <span className="sr-only">Year</span>
              <select
                value={year}
                onChange={(event) => navigate(`/map/${event.target.value}`)}
              >
                {(years.length ? years : [year]).map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>
            <button type="button" className="btn gold" onClick={onAddMemory}>
              + Add memory
            </button>
          </div>
        </header>
        {error ? <p className="banner error">{error}</p> : null}
        <div className="graph-canvas">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            edgeTypes={edgeTypes}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onNodeClick={onNodeClick}
            onNodeDragStart={onNodeDragStart}
            onNodeDrag={onNodeDrag}
            onNodeDragStop={onNodeDragStop}
            fitView
            minZoom={0.25}
            maxZoom={2.4}
            nodesDraggable
            nodesConnectable={false}
            nodesFocusable={false}
            elementsSelectable={false}
            panOnDrag
            panOnScroll={false}
            zoomOnScroll
            zoomOnPinch
            autoPanOnNodeDrag
            nodeDragThreshold={3}
            deleteKeyCode={null}
            proOptions={{ hideAttribution: true }}
            onMoveEnd={() => setZoomLabel(`${Math.round(getZoom() * 100)}%`)}
          >
            <Background color="#1C2531" gap={28} />
          </ReactFlow>
          <div className="zoom-controls">
            <button type="button" onClick={() => zoomOut()} aria-label="Zoom out">
              −
            </button>
            <span>{zoomLabel}</span>
            <button type="button" onClick={() => zoomIn()} aria-label="Zoom in">
              +
            </button>
            <button type="button" className="reset-layout" onClick={resetLayout}>
              Reset
            </button>
          </div>
        </div>
      </section>
      <aside className="month-preview">
        {selected ? (
          <>
            <h2>
              {selected.name} {year}
            </h2>
            <p className="muted">
              {selected.count} {selected.count === 1 ? "memory" : "memories"}
            </p>
            {selected.preview.length === 0 ? (
              <p className="empty-copy">No memories in this month yet.</p>
            ) : (
              <ul className="preview-list">
                {selected.preview.map((memory) => (
                  <li key={memory.id}>
                    <button
                      type="button"
                      onClick={() => navigate(`/map/${year}/${String(selected.month).padStart(2, "0")}?memory=${memory.id}`)}
                    >
                      {memory.thumbnail_url ? <img src={memory.thumbnail_url} alt="" /> : <span />}
                      <span>
                        <small>{formatDate(memory.event_date)}</small>
                        <strong dir="auto">{memory.title}</strong>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <button
              type="button"
              className="btn gold wide"
              onClick={() => navigate(`/map/${year}/${String(selected.month).padStart(2, "0")}`)}
            >
              Explore month →
            </button>
          </>
        ) : (
          <p className="empty-copy">Select a month to preview its memories.</p>
        )}
      </aside>
    </div>
  );
}

export default function YearMap(props: Props) {
  return (
    <ReactFlowProvider>
      <YearMapInner {...props} />
    </ReactFlowProvider>
  );
}
