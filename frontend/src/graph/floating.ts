import type { InternalNode } from "@xyflow/react";

export type Point = { x: number; y: number };

export function nodeCenter(node: InternalNode): Point {
  const width = node.measured.width ?? node.width ?? 0;
  const height = node.measured.height ?? node.height ?? 0;
  return {
    x: node.internals.positionAbsolute.x + width / 2,
    y: node.internals.positionAbsolute.y + height / 2,
  };
}

export function nodeRadius(node: InternalNode, fallback: number): number {
  const width = node.measured.width ?? node.width;
  const height = node.measured.height ?? node.height;
  if (width && height) return Math.min(width, height) / 2;
  return fallback;
}

export function circleIntersection(from: Point, to: Point, radius: number): Point {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const distance = Math.hypot(dx, dy) || 1;
  return {
    x: from.x + (dx / distance) * radius,
    y: from.y + (dy / distance) * radius,
  };
}

export function floatingCircleEdge(
  source: InternalNode,
  target: InternalNode,
  sourceFallback: number,
  targetFallback: number,
) {
  const sourceCenter = nodeCenter(source);
  const targetCenter = nodeCenter(target);
  const start = circleIntersection(sourceCenter, targetCenter, nodeRadius(source, sourceFallback));
  const end = circleIntersection(targetCenter, sourceCenter, nodeRadius(target, targetFallback));
  return { start, end };
}
