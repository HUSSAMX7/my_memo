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
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { getMemory, getMonthGraph, monthShort } from "../api";
import type { Memory, MonthGraph } from "../types";
import { CenterMonthNode, DayNode, MemoryCardNode } from "./nodes";

const nodeTypes = { center: CenterMonthNode, day: DayNode, memory: MemoryCardNode };

type Props = {
  refreshKey: number;
  onAddMemory: () => void;
  onOpenMemory: (memory: Memory) => void;
};

function buildMonthGraph(graph: MonthGraph, selectedMemoryId: string | null): { nodes: Node[]; edges: Edge[] } {
  const nextNodes: Node[] = [
    {
      id: "month",
      type: "center",
      position: { x: 40, y: 220 },
      data: { label: monthShort(graph.month).toUpperCase(), dayCount: graph.day_count },
      draggable: true,
    },
  ];
  const nextEdges: Edge[] = [];
  let y = 40;
  graph.days.forEach((day) => {
    nextNodes.push({
      id: `day-${day.day}`,
      type: "day",
      position: { x: 250, y },
      data: {
        day: day.day,
        selected: day.memories.some((memory) => memory.id === selectedMemoryId),
      },
      draggable: true,
    });
    nextEdges.push({
      id: `edge-month-${day.day}`,
      source: "month",
      target: `day-${day.day}`,
      type: "straight",
      style: {
        stroke: day.memories.some((memory) => memory.id === selectedMemoryId)
          ? "#D9B77A"
          : "#3A4656",
      },
    });
    day.memories.forEach((memory, memoryIndex) => {
      nextNodes.push({
        id: memory.id,
        type: "memory",
        position: { x: 380, y: y + memoryIndex * 78 - 8 },
        data: { memory, selected: memory.id === selectedMemoryId },
        draggable: true,
        style: { width: 220, height: 68 },
      });
      nextEdges.push({
        id: `edge-${day.day}-${memory.id}`,
        source: `day-${day.day}`,
        target: memory.id,
        type: "straight",
        style: { stroke: memory.id === selectedMemoryId ? "#D9B77A" : "#3A4656" },
      });
    });
    y += Math.max(130, day.memories.length * 78 + 28);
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

function MonthMapInner({ refreshKey, onAddMemory, onOpenMemory }: Props) {
  const { year: yearParam, month: monthParam } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { fitView, zoomIn, zoomOut, getZoom } = useReactFlow();
  const year = Number(yearParam);
  const month = Number(monthParam);
  const [graph, setGraph] = useState<MonthGraph | null>(null);
  const [error, setError] = useState("");
  const [zoomLabel, setZoomLabel] = useState("100%");
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const selectedMemoryId = searchParams.get("memory");
  const layoutRef = useRef<{ nodes: Node[]; edges: Edge[] } | null>(null);
  const graphKeyRef = useRef("");

  useEffect(() => {
    setError("");
    getMonthGraph(year, month)
      .then(setGraph)
      .catch((err: Error) => setError(err.message));
  }, [year, month, refreshKey]);

  useEffect(() => {
    if (!selectedMemoryId) return;
    getMemory(selectedMemoryId)
      .then(onOpenMemory)
      .catch((err: Error) => setError(err.message));
  }, [selectedMemoryId, onOpenMemory, refreshKey]);

  useEffect(() => {
    if (!graph) return;
    const built = buildMonthGraph(graph, selectedMemoryId);
    layoutRef.current = built;
    const graphKey = `${graph.year}-${graph.month}-${refreshKey}`;
    const sameGraph = graphKeyRef.current === graphKey;
    graphKeyRef.current = graphKey;
    setNodes((previous) => (sameGraph && previous.length ? mergePositions(previous, built.nodes) : built.nodes));
    setEdges(built.edges);
  }, [graph, refreshKey, selectedMemoryId, setEdges, setNodes]);

  useEffect(() => {
    const timer = window.setTimeout(() => fitView({ padding: 0.32, duration: 280 }), 180);
    return () => window.clearTimeout(timer);
  }, [fitView, graph]);

  const onNodeClick = useCallback(
    (_: unknown, node: Node) => {
      if (node.type === "memory") {
        navigate(`/map/${year}/${String(month).padStart(2, "0")}?memory=${node.id}`);
      }
    },
    [month, navigate, year],
  );

  const resetLayout = useCallback(() => {
    if (!layoutRef.current) return;
    setNodes(layoutRef.current.nodes);
    setEdges(layoutRef.current.edges);
    window.setTimeout(() => fitView({ padding: 0.32, duration: 280 }), 20);
  }, [fitView, setEdges, setNodes]);

  return (
    <div className="map-layout month-only">
      <section className="map-main">
        <header className="page-header">
          <div>
            <p className="breadcrumb">
              <Link to={`/map/${year}`}>{year}</Link>
              <span>/</span>
              <span>{graph?.name ?? "Month"}</span>
            </p>
            <h1>
              {graph?.name ?? "Month"} {year}
            </h1>
          </div>
          <div className="header-actions">
            <button type="button" className="btn ghost" onClick={() => navigate(`/map/${year}`)}>
              ← Back
            </button>
            <button type="button" className="btn gold" onClick={onAddMemory}>
              + Add memory
            </button>
          </div>
        </header>
        {error ? <p className="banner error">{error}</p> : null}
        {graph && graph.count === 0 ? (
          <div className="empty-state">
            <h2>No memories this month</h2>
            <p>Add a memory from the assistant, then return here to see it on the map.</p>
          </div>
        ) : (
          <div className="graph-canvas">
            <ReactFlow
              nodes={nodes}
              edges={edges}
              nodeTypes={nodeTypes}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onNodeClick={onNodeClick}
              fitView
              minZoom={0.25}
              maxZoom={2.4}
              nodesDraggable
              nodesConnectable={false}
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
        )}
      </section>
    </div>
  );
}

export default function MonthMap(props: Props) {
  return (
    <ReactFlowProvider>
      <MonthMapInner {...props} />
    </ReactFlowProvider>
  );
}
