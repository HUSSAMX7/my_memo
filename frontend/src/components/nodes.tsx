import { Handle, Position, type NodeProps } from "@xyflow/react";
import type { Memory } from "../types";

type YearData = { year: number; total: number };
type MonthData = {
  label: string;
  count: number;
  selected: boolean;
  muted: boolean;
};
type MarkerData = { count: number; selected?: boolean };
type CenterMonthData = { label: string; dayCount: number };
type DayData = { day: number; selected: boolean };
type MemoryCardData = { memory: Memory; selected: boolean };

export function YearNode({ data }: NodeProps) {
  const payload = data as YearData;
  return (
    <div className="node-year">
      <Handle type="source" position={Position.Top} className="hidden-handle" />
      <strong>{payload.year}</strong>
      <span>
        {payload.total} {payload.total === 1 ? "memory" : "memories"}
      </span>
    </div>
  );
}

export function MonthNode({ data }: NodeProps) {
  const payload = data as MonthData;
  return (
    <button
      type="button"
      className={`node-month${payload.selected ? " is-selected" : ""}${payload.muted ? " is-muted" : ""}`}
    >
      <Handle type="target" position={Position.Left} className="hidden-handle" />
      <Handle type="source" position={Position.Right} className="hidden-handle" />
      {payload.label}
    </button>
  );
}

export function MarkerNode({ data }: NodeProps) {
  const payload = data as MarkerData;
  return (
    <div className={`node-marker${payload.selected ? " is-selected" : ""}`} aria-hidden="true">
      <Handle type="target" position={Position.Top} className="hidden-handle" />
      {payload.count > 1 ? payload.count : ""}
    </div>
  );
}

export function CenterMonthNode({ data }: NodeProps) {
  const payload = data as CenterMonthData;
  return (
    <div className="node-year node-month-center">
      <Handle type="source" position={Position.Right} className="hidden-handle" />
      <strong>{payload.label}</strong>
      <span>
        {payload.dayCount} {payload.dayCount === 1 ? "day" : "days"}
      </span>
    </div>
  );
}

export function DayNode({ data }: NodeProps) {
  const payload = data as DayData;
  return (
    <div className={`node-day${payload.selected ? " is-selected" : ""}`}>
      <Handle type="target" position={Position.Left} className="hidden-handle" />
      <Handle type="source" position={Position.Right} className="hidden-handle" />
      {String(payload.day).padStart(2, "0")}
    </div>
  );
}

export function MemoryCardNode({ data }: NodeProps) {
  const payload = data as MemoryCardData;
  const memory = payload.memory;
  return (
    <button
      type="button"
      className={`node-memory${payload.selected ? " is-selected" : ""}`}
    >
      <Handle type="target" position={Position.Left} className="hidden-handle" />
      {memory.thumbnail_url ? (
        <img src={memory.thumbnail_url} alt="" />
      ) : (
        <span className="thumb-fallback" />
      )}
      <span dir="auto">{memory.title}</span>
    </button>
  );
}
