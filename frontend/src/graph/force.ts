export type ForceBody = {
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  mass: number;
};

export type ForceLink = {
  source: string;
  target: string;
  rest: number;
};

const LINK_STRENGTH = 0.12;
const CHARGE = 380;
const DAMPING = 0.78;
const MAX_SPEED = 28;
const COLLIDE_GAP = 10;
const COLLIDE_ITERS = 4;

function pushApart(a: ForceBody, b: ForceBody, pinnedId: string | null, overlap: number, nx: number, ny: number) {
  const aPinned = a.id === pinnedId;
  const bPinned = b.id === pinnedId;
  if (aPinned && bPinned) return;

  if (aPinned) {
    b.x += nx * overlap;
    b.y += ny * overlap;
    b.vx += nx * overlap * 0.45;
    b.vy += ny * overlap * 0.45;
    return;
  }
  if (bPinned) {
    a.x -= nx * overlap;
    a.y -= ny * overlap;
    a.vx -= nx * overlap * 0.45;
    a.vy -= ny * overlap * 0.45;
    return;
  }

  const total = a.mass + b.mass;
  const aShare = b.mass / total;
  const bShare = a.mass / total;
  a.x -= nx * overlap * aShare;
  a.y -= ny * overlap * aShare;
  b.x += nx * overlap * bShare;
  b.y += ny * overlap * bShare;
}

export function resolveCollisions(bodies: ForceBody[], pinnedId: string | null): void {
  for (let iter = 0; iter < COLLIDE_ITERS; iter += 1) {
    for (let i = 0; i < bodies.length; i += 1) {
      for (let j = i + 1; j < bodies.length; j += 1) {
        const a = bodies[i];
        const b = bodies[j];
        let dx = b.x - a.x;
        let dy = b.y - a.y;
        let distance = Math.hypot(dx, dy);
        if (distance < 0.01) {
          dx = 0.8;
          dy = 0.6;
          distance = 1;
        }
        const minDist = a.radius + b.radius + COLLIDE_GAP;
        if (distance >= minDist) continue;
        pushApart(a, b, pinnedId, minDist - distance, dx / distance, dy / distance);
      }
    }
  }
}

export function hasOverlap(bodies: ForceBody[]): boolean {
  for (let i = 0; i < bodies.length; i += 1) {
    for (let j = i + 1; j < bodies.length; j += 1) {
      const a = bodies[i];
      const b = bodies[j];
      const distance = Math.hypot(b.x - a.x, b.y - a.y);
      if (distance < a.radius + b.radius + COLLIDE_GAP - 0.5) return true;
    }
  }
  return false;
}

export function tickForce(
  bodies: ForceBody[],
  links: ForceLink[],
  pinnedId: string | null,
): void {
  const byId = new Map(bodies.map((body) => [body.id, body]));

  for (const link of links) {
    const source = byId.get(link.source);
    const target = byId.get(link.target);
    if (!source || !target) continue;
    const dx = target.x - source.x;
    const dy = target.y - source.y;
    const distance = Math.hypot(dx, dy) || 0.01;
    const force = (distance - link.rest) * LINK_STRENGTH;
    const fx = (dx / distance) * force;
    const fy = (dy / distance) * force;
    source.vx += fx / source.mass;
    source.vy += fy / source.mass;
    target.vx -= fx / target.mass;
    target.vy -= fy / target.mass;
  }

  for (let i = 0; i < bodies.length; i += 1) {
    for (let j = i + 1; j < bodies.length; j += 1) {
      const a = bodies[i];
      const b = bodies[j];
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const distance = Math.hypot(dx, dy) || 0.01;
      const minDist = a.radius + b.radius + COLLIDE_GAP;
      const reach = minDist * 2.8;
      if (distance > reach) continue;
      const force = CHARGE / (distance * distance) + (distance < minDist ? (minDist - distance) * 0.35 : 0);
      const fx = (dx / distance) * force;
      const fy = (dy / distance) * force;
      a.vx -= fx / a.mass;
      a.vy -= fy / a.mass;
      b.vx += fx / b.mass;
      b.vy += fy / b.mass;
    }
  }

  for (const body of bodies) {
    if (body.id === pinnedId) {
      body.vx = 0;
      body.vy = 0;
      continue;
    }
    body.vx *= DAMPING;
    body.vy *= DAMPING;
    const speed = Math.hypot(body.vx, body.vy);
    if (speed > MAX_SPEED) {
      body.vx = (body.vx / speed) * MAX_SPEED;
      body.vy = (body.vy / speed) * MAX_SPEED;
    }
    body.x += body.vx;
    body.y += body.vy;
  }

  resolveCollisions(bodies, pinnedId);
}

export function forceEnergy(bodies: ForceBody[]): number {
  return bodies.reduce((sum, body) => sum + Math.hypot(body.vx, body.vy), 0);
}
