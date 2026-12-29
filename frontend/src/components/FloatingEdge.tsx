import { BaseEdge, useInternalNode, type EdgeProps } from "@xyflow/react";
import { floatingCircleEdge } from "../graph/floating";

const FALLBACK_RADIUS: Record<string, number> = {
  year: 70,
  month: 27,
  memoryDot: 6,
};

export default function FloatingEdge({ id, source, target, style }: EdgeProps) {
  const sourceNode = useInternalNode(source);
  const targetNode = useInternalNode(target);
  if (!sourceNode || !targetNode) return null;

  const { start, end } = floatingCircleEdge(
    sourceNode,
    targetNode,
    FALLBACK_RADIUS[sourceNode.type ?? ""] ?? 20,
    FALLBACK_RADIUS[targetNode.type ?? ""] ?? 20,
  );

  return (
    <BaseEdge
      id={id}
      path={`M ${start.x} ${start.y} L ${end.x} ${end.y}`}
      style={style}
    />
  );
}
