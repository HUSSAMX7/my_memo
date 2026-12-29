export const YEAR_SIZE = 140;
export const MONTH_SIZE = 54;
export const MEMORY_SIZE = 12;
export const MONTH_ORBIT = 248;
export const MEMORY_GAP = 22;

export function monthPosition(index: number, radius: number, cx: number, cy: number) {
  const angle = -Math.PI / 2 + (index * 2 * Math.PI) / 12;
  return {
    x: cx + radius * Math.cos(angle),
    y: cy + radius * Math.sin(angle),
    angle,
  };
}

export function memoryArcPositions(
  monthCenter: { x: number; y: number },
  yearCenter: { x: number; y: number },
  count: number,
): { x: number; y: number }[] {
  if (count <= 0) return [];
  const dx = monthCenter.x - yearCenter.x;
  const dy = monthCenter.y - yearCenter.y;
  const baseAngle = Math.atan2(dy, dx);
  const orbit = MONTH_SIZE / 2 + MEMORY_GAP + MEMORY_SIZE / 2;
  if (count === 1) {
    return [
      {
        x: monthCenter.x + Math.cos(baseAngle) * orbit,
        y: monthCenter.y + Math.sin(baseAngle) * orbit,
      },
    ];
  }

  const spread = Math.min(Math.PI * 0.72, 0.34 + (count - 1) * 0.2);
  const positions: { x: number; y: number }[] = [];
  for (let i = 0; i < count; i += 1) {
    const t = i / (count - 1) - 0.5;
    const angle = baseAngle + t * spread;
    const distance = orbit + (count > 4 ? 4 : 0);
    positions.push({
      x: monthCenter.x + Math.cos(angle) * distance,
      y: monthCenter.y + Math.sin(angle) * distance,
    });
  }
  return positions;
}
