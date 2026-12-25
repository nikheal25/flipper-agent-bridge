// Draws the "How it works" figure with the isometric kit (figures/kit, MIT, see its LICENSE)
// and writes it as a string for the site.
//   node figures/how-it-works/build.mjs            writes src/components/figures/howItWorks.generated.js
//   node figures/how-it-works/build.mjs --preview <dir>   also writes standalone light and dark pages there
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import * as k from "../kit/iso-kit.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = join(HERE, "../../src/components/figures");

// ---- the model: what is true about the bridge
const AGENTS = [
  { name: "claude", label: "Claude Code", via: "hooks", tool: "Bash" },
  { name: "cursor", label: "Cursor", via: "hooks", tool: "Edit" },
  { name: "pi", label: "pi", via: "extension", tool: "bash" },
  { name: "codex", label: "Codex", via: "MCP tools", tool: "notify" },
];

// ---- the world (units of about 1 px, z up)
const WIDTH = 600;
const HEIGHT = 430;

const PLATE = { x: -194, y: -84, w: 412, d: 178, r: 8 };
const PLATE_H = 10;
const FOOT_H = 5;

const CASE = { x: -176, y: -66, w: 150, d: 74, r: 4 };
const CASE_Z = 2;
const CASE_TOP = 24;
const FRONT = CASE.y + CASE.d; // the face of the case that looks at the viewer
const SIDE = CASE.x + CASE.w;

const MON = { x: -171, y: -32, w: 140, d: 8, r: 2 };
const MON_Z = 36;
const MON_TOP = 128;
const GLASS = MON.y + MON.d;
const SCR = { x0: -165, x1: -37, z0: 44, z1: 122, r: 3, depth: 1.4 };

const KB = { x: -160, y: 30, w: 108, d: 37, r: 3 };
const KB_Z = 1.2;
const KB_TOP = 5;
const U = 7.6;
const CORD_X = -106;

const DOCK = { x: 10, y: -48, w: 196, d: 94, r: 8 };
const DOCK_TOP = 2.4;
// The Flipper, in its own coordinates: u along its length, v from its top edge to its front lip.
const FS = 1.3;
const FX = 22;
const FY = -37;
const F_Z = DOCK_TOP;
const FT = F_Z + 14; // the face with the display
const LIP_TOP = F_Z + 9.8; // the lower front lip
const fp = (u, v) => [FX + u * FS, FY + v * FS];
const fplan = (u, v, w, d, r) => ({ x: FX + u * FS, y: FY + v * FS, w: w * FS, d: d * FS, r: r * FS });
const BODY = [[26, 0, 3], [132, 0, 7], [132, 42, 1], [7.67, 42, 1], [1, 36, 2.4], [1, 28, 2.4]];
const LIP = [[7.67, 42, 0.6], [132, 42, 0.6], [132, 54, 6], [21, 54, 2.4]];
const BEZEL = fplan(30, 6, 55, 30, 2.6);
const LCD = fplan(33.5, 9, 48, 24, 1);
const PAD = fp(101, 21);
const PAD_R = 13.2 * FS;
const OK_R = 4.8 * FS;
const BACK = fp(124, 33);
const LED = fp(91.6, 38.8);
const MARK = fp(16, 25);

const LINK_FROM = [SIDE, -34, 14];
const LINK_TO = [MARK[0], MARK[1], FT];
const LINK_VIA = [6, -20, 66];

const P = k.fitProjection(
  [...k.boxCorners(PLATE, -PLATE_H - FOOT_H, 0), ...k.boxCorners(MON, MON_Z, MON_TOP + 2), LINK_VIA],
  WIDTH,
  HEIGHT,
  { pad: 22, azimuth: 47, elevation: 32 },
);

const at = (point) => k.iso(point, P);
const S = (paths, style) => k.solidSvg(paths, style);
const L = (d, style) => k.lineSvg(d, style);
const D = (points, style) => k.dotsSvg(points, style);
const n = (value) => Number(value.toFixed(2));
const byDepth = (points) => [...points].sort((a, b) => k.depthOf([a[0], a[1], 0], P) - k.depthOf([b[0], b[1], 0], P));
const planeOf = (y) => k.sideMatrix([0, y], 0, P, "left");
const flat = (x0, z0, x1, z1, r, steps = 5) =>
  k.pathOf(k.roundedPlan({ x: x0, y: z0, w: x1 - x0, d: z1 - z0, r }, steps).map(([u, z]) => [u, -z]), true);
const onSide = (x, y0, z0, y1, z1, r, steps = 5) =>
  k.pathOf(k.roundedPlan({ x: y0, y: z0, w: y1 - y0, d: z1 - z0, r }, steps).map(([u, z]) => at([x, u, z])), true);

// A polygon in the Flipper's coordinates, each corner rounded by its own radius.
function roundPoly(corners, steps = 5) {
  const ring = [];
  corners.forEach(([u, v, r], index) => {
    r *= 1;
    const [pu, pv] = corners[(index + corners.length - 1) % corners.length];
    const [qu, qv] = corners[(index + 1) % corners.length];
    const a = [pu - u, pv - v];
    const b = [qu - u, qv - v];
    const la = Math.hypot(...a);
    const lb = Math.hypot(...b);
    const from = [u + (a[0] / la) * r, v + (a[1] / la) * r];
    const to = [u + (b[0] / lb) * r, v + (b[1] / lb) * r];
    for (let step = 0; step <= steps; step++) {
      const t = step / steps;
      const x = (1 - t) * (1 - t) * from[0] + 2 * (1 - t) * t * u + t * t * to[0];
      const y = (1 - t) * (1 - t) * from[1] + 2 * (1 - t) * t * v + t * t * to[1];
      ring.push(fp(x, y));
    }
  });
  return ring;
}

// A window set back into a face that looks along +y: its walls, its back, and what shows in it.
let clips = 0;
function recess({ x0, x1, z0, z1, r, depth }, y, inside) {
  const id = `fab-clip-${clips++}`;
  const ring = k.roundedPlan({ x: x0, y: z0, w: x1 - x0, d: z1 - z0, r }, 6);
  const cx = (x0 + x1) / 2;
  const cz = (z0 + z1) / 2;
  const { sinA } = k.cameraOf(P);
  const tops = [];
  const sides = [[], [], [], []];
  ring.forEach(([ax, az], index) => {
    const [bx, bz] = ring[(index + 1) % ring.length];
    const length = Math.hypot(bx - ax, bz - az) || 1;
    let [nx, nz] = [(bz - az) / length, -(bx - ax) / length];
    if (nx * (cx - (ax + bx) / 2) + nz * (cz - (az + bz) / 2) < 0) [nx, nz] = [-nx, -nz];
    if (nx <= 0 && nz <= 0) return;
    const quad = k.pathOf([at([ax, y, az]), at([bx, y, bz]), at([bx, y - depth, bz]), at([ax, y - depth, az])], true);
    if (nz >= nx) tops.push(quad);
    else sides[Math.min(3, Math.max(0, Math.floor(((nx * -sinA + 1) / 2) * 4)))].push(quad);
  });
  const shape = flat(x0, z0, x1, z1, r);
  return [
    `<clipPath id="${id}"><path transform="${planeOf(y)}" d="${shape}"/></clipPath>`,
    `<g clip-path="url(#${id})">`,
    `<path class="iso-top" d="${tops.join("")}"/>`,
    ...sides.map((d, shade) => (d.length ? `<path class="iso-shade" data-shade="${shade}" d="${d.join("")}"/>` : "")),
    `<g transform="${planeOf(y - depth)}"><path class="fab-glass" d="${shape}"/>${inside}<path class="iso-line" data-tone="faint" d="${shape}"/></g>`,
    `</g>`,
    `<g transform="${planeOf(y)}"><path class="iso-line" data-tone="lo" d="${shape}"/></g>`,
  ].join("");
}

function plate() {
  const out = [`<path class="iso-halo" d="${k.haloOf(PLATE, -PLATE_H - FOOT_H, PLATE_H, P)}"/>`];
  for (const [x, y] of byDepth(k.corners(PLATE, 22))) {
    out.push(S(k.cylinder(x, y, 7, -PLATE_H - FOOT_H, 1.6, P, 28), { tone: "lo" }));
    out.push(S(k.cylinder(x, y, 5.4, -PLATE_H - FOOT_H + 1.6, FOOT_H - 1.6, P, 28), { tone: "mid" }));
  }
  out.push(S(k.slabOf(PLATE, -PLATE_H, PLATE_H, P, 8, 1.6), { tone: "mid" }));
  out.push(L(k.planOutline(k.insetPlan(PLATE, 5), 0, P), { tone: "lo" }));
  const screws = k.corners(PLATE, 11);
  out.push(L(screws.map(([x, y]) => k.ring(x, y, 2.2, 0, P, 16)).join(""), { tone: "lo" }));
  out.push(D(screws.map(([x, y]) => at([x, y, 0])), { size: 0.5 }));
  const label = { x: -28, y: 72, w: 44, d: 10, r: 1.2 };
  out.push(S(k.slabOf(label, 0, 0.8, P, 3), { tone: "lo", crease: "none" }));
  out.push(L(k.planOutline(k.insetPlan(label, 1.4), 0.8, P, 3), { tone: "faint" }));
  out.push(
    L(
      [30, 22, 26].map((w, i) => k.lineOnTop([label.x + 5, label.y + 2.9 + i * 2.2], [label.x + 5 + w, label.y + 2.9 + i * 2.2], 0.8, P)).join(""),
      { tone: "lo", free: true },
    ),
  );
  out.push(D([at([label.x + 2.4, label.y + 5, 0.8]), at([label.x + label.w - 2.4, label.y + 5, 0.8])], { size: 0.42 }));
  return out.join("");
}

// What the monitor shows: one pane for each agent, and the daemon's strip under them.
const PANE_W = (SCR.x1 - SCR.x0 - 8) / 2;
const PANE_H = 27;
const PANES = AGENTS.map((agent, index) => {
  const column = index % 2;
  const row = Math.floor(index / 2);
  const x0 = SCR.x0 + 3 + column * (PANE_W + 2);
  const z1 = SCR.z1 - 3 - row * (PANE_H + 2);
  return { ...agent, x0, x1: x0 + PANE_W, z0: z1 - PANE_H, z1 };
});
const STRIP = { x0: SCR.x0 + 3, x1: SCR.x1 - 3, z0: SCR.z0 + 3, z1: SCR.z0 + 15 };

function screenInside() {
  const out = [];
  const rule = (x0, x1, z) => `<path class="iso-line fab-rule" data-free d="M${n(x0)} ${n(-z)}H${n(x1)}"/>`;
  PANES.forEach((pane, index) => {
    const bar = pane.z1 - 8.8;
    out.push(
      `<g class="fab-pane" data-pane="${index}">`,
      `<path class="fab-pane-box" d="${flat(pane.x0, pane.z0, pane.x1, pane.z1, 1.8)}"/>`,
      `<path class="iso-line fab-pane-bar" d="M${n(pane.x0)} ${n(-bar)}H${n(pane.x1)}"/>`,
      `<circle class="fab-lamp" cx="${n(pane.x0 + 4.6)}" cy="${n(-(pane.z1 - 4.4))}" r="1.5"/>`,
      `<text class="fab-text fab-name" x="${n(pane.x0 + 8.6)}" y="${n(-(pane.z1 - 6.5))}" font-size="6.2">${pane.name}</text>`,
      `<text class="fab-text fab-tool" data-part="tool" x="${n(pane.x0 + 3.4)}" y="${n(-(bar - 7.2))}" font-size="5.4">&gt; ${pane.tool}</text>`,
      rule(pane.x0 + 3.4, pane.x0 + 40 - index * 3, bar - 11.6),
      rule(pane.x0 + 3.4, pane.x0 + 26 + index * 4, bar - 15),
      `<path class="fab-hit" d="${flat(pane.x0, pane.z0, pane.x1, pane.z1, 1.8)}"/>`,
      `</g>`,
    );
  });
  const mid = (STRIP.z0 + STRIP.z1) / 2;
  out.push(
    `<g class="fab-strip">`,
    `<path class="fab-pane-box" d="${flat(STRIP.x0, STRIP.z0, STRIP.x1, STRIP.z1, 1.8)}"/>`,
    `<text class="fab-text fab-name" x="${n(STRIP.x0 + 4)}" y="${n(-(mid - 2.1))}" font-size="6.2">daemon</text>`,
    ...AGENTS.map(
      (_, index) =>
        `<path class="fab-cell" data-cell="${index}" d="${flat(STRIP.x0 + 34 + index * 12, mid - 3, STRIP.x0 + 43 + index * 12, mid + 3, 1, 3)}"/>`,
    ),
    `<path class="iso-line fab-pane-bar" d="M${n(STRIP.x0 + 79)} ${n(-mid)}H${n(STRIP.x1 - 8)}"/>`,
    `<circle class="fab-lamp" data-part="radio" cx="${n(STRIP.x1 - 6)}" cy="${n(-mid)}" r="2"/>`,
    `</g>`,
  );
  return out.join("");
}

function computer() {
  const out = [`<path class="iso-halo" d="${k.haloOf(k.insetPlan(CASE, 2), 0, 2, P)}" style="filter:blur(5px)"/>`];
  for (const [x, y] of byDepth(k.corners(CASE, 9))) out.push(S(k.cylinder(x, y, 3.4, 0, CASE_Z, P, 16), { tone: "lo" }));
  const seam = k.sideSeam(CASE, CASE_Z + 4.4, P, 5);
  out.push(S(k.slabOf(CASE, CASE_Z, CASE_TOP - CASE_Z, P, 5, 1), { tone: "mid", inner: L(seam, { tone: "faint" }) }));
  // the front of the case: vents, a drive slot, two ports, the power button and the keyboard socket
  const face = [];
  for (let index = 0; index < 7; index++) face.push(`<path class="iso-line" data-tone="lo" d="${flat(CASE.x + 7 + index * 4.2, 10.5, CASE.x + 8.6 + index * 4.2, 20.5, 0.8, 3)}"/>`);
  face.push(`<path class="iso-line" data-tone="lo" d="${flat(CASE.x + 46, 16.4, SIDE - 40, 18.8, 1.1, 3)}"/>`);
  face.push(`<path class="iso-line" data-tone="faint" d="${flat(CASE.x + 46, 11.2, SIDE - 40, 13, 0.9, 3)}"/>`);
  for (const x of [SIDE - 32, SIDE - 24.5]) face.push(`<path class="iso-line" data-tone="lo" d="${flat(x, 10.8, x + 5.6, 13.2, 0.7, 3)}"/>`);
  face.push(`<circle class="iso-line" data-tone="mid" cx="${SIDE - 10}" cy="-16.6" r="3"/>`);
  face.push(`<circle class="fab-lamp fab-power" cx="${SIDE - 10}" cy="-16.6" r="1.1"/>`);
  face.push(`<path class="iso-line" data-tone="lo" d="${flat(CORD_X - 2.6, 8.2, CORD_X + 2.6, 11.4, 1, 3)}"/>`);
  out.push(`<g transform="${planeOf(FRONT)}">${face.join("")}</g>`);
  // the side of the case: the Bluetooth window, where the one link starts
  out.push(L(onSide(SIDE, -40, 9, -28, 19, 2), { tone: "lo" }));
  out.push(L(onSide(SIDE, -37.6, 11, -30.4, 17, 1.2), { tone: "faint" }));
  out.push(D(k.dotGrid(CASE.x + 10, CASE.y + 8, 10, 3, 4, CASE_TOP, P), { size: 0.42, tone: "lo" }));
  out.push(L(k.planOutline(k.insetPlan(CASE, 4), CASE_TOP, P, 5), { tone: "faint" }));
  // the stand
  const neck = [MON.x + MON.w / 2, MON.y + MON.d / 2 - 1];
  out.push(S(k.cylinder(neck[0], neck[1], 15, CASE_TOP, 2.2, P, 44, 0.6), { tone: "mid" }));
  out.push(D([-9, 9].map((dx) => at([neck[0] + dx, neck[1] + 6, CASE_TOP + 2.2])), { size: 0.42 }));
  out.push(S(k.cylinder(neck[0], neck[1], 5.6, CASE_TOP + 2.2, MON_Z - CASE_TOP - 2.2, P, 28), { tone: "mid", crease: "none" }));
  out.push(L(k.sideArc(neck[0], neck[1], 5.6, CASE_TOP + 6, P, 14), { tone: "faint" }));
  // the monitor
  const lid = k.sideSeam(MON, MON_TOP - 3, P, 3);
  out.push(S(k.slabOf(MON, MON_Z, MON_TOP - MON_Z, P, 3, 0.8), { tone: "mid", inner: L(lid, { tone: "faint" }) }));
  out.push(recess(SCR, GLASS, screenInside()));
  out.push(`<g transform="${planeOf(GLASS)}"><circle class="fab-lamp fab-power" cx="${n(SCR.x1 - 4)}" cy="${n(-(MON_Z + 4))}" r="0.9"/><path class="iso-line" data-tone="lo" data-free d="M${n(SCR.x0 + 2)} ${n(-(MON_Z + 4))}H${n(SCR.x0 + 20)}"/></g>`);
  return out.join("");
}

function keyboard() {
  const out = [`<path class="iso-halo" d="${k.haloOf(k.insetPlan(KB, 2), 0, 2, P)}" style="filter:blur(4px)"/>`];
  // the cord, from the socket on the case to the back of the keyboard
  const socket = at([CORD_X, FRONT, 9.8]);
  const plug = at([CORD_X, KB.y, 3.4]);
  out.push(k.wireSvg(socket, plug, { via: [at([CORD_X, FRONT + 3, 0.4]), at([CORD_X, KB.y - 4, 0.4])], tone: "mid", size: 1 }));
  for (const [x, y] of byDepth(k.corners(KB, 7))) out.push(S(k.cylinder(x, y, 2.6, 0, KB_Z, P, 14), { tone: "lo" }));
  out.push(S(k.slabOf(KB, KB_Z, KB_TOP - KB_Z, P, 5, 0.8), { tone: "mid" }));
  const x0 = KB.x + (KB.w - U * 13) / 2;
  const y0 = KB.y + 3.2;
  out.push(L(k.planOutline({ x: x0 - 1.2, y: y0 - 1.2, w: U * 13 + 2.4, d: U * 4 + 2.4, r: 1.8 }, KB_TOP, P, 4), { tone: "lo" }));
  const rows = [
    Array(13).fill(1),
    [1.5, ...Array(10).fill(1), 1.5],
    [1.75, ...Array(9).fill(1), 2.25],
    [1.25, 1.25, 1.25, 5.5, 1.25, 1.25, 1.25],
  ];
  rows.forEach((row, r) => {
    let x = x0;
    for (const width of row) {
      const plan = { x: x + 0.7, y: y0 + r * U + 0.7, w: width * U - 1.4, d: U - 1.4, r: 1.2 };
      out.push(S(k.slabOf(plan, KB_TOP, 1.7 - r * 0.15, P, 2, 0.3), { tone: "mid", crease: "faint" }));
      x += width * U;
    }
  });
  return out.join("");
}

function dock() {
  const out = [`<path class="iso-halo" d="${k.haloOf(k.insetPlan(DOCK, 3), 0, 1, P)}" style="filter:blur(5px)"/>`];
  out.push(S(k.slabOf(DOCK, 0, DOCK_TOP, P, 7, 0.7), { tone: "lo" }));
  out.push(L(k.planOutline(k.insetPlan(DOCK, 3.6), DOCK_TOP, P, 7), { tone: "faint" }));
  const pins = k.corners(DOCK, 7);
  out.push(L(pins.map(([x, y]) => k.ring(x, y, 1.7, DOCK_TOP, P, 12)).join(""), { tone: "lo" }));
  out.push(D(pins.map(([x, y]) => at([x, y, DOCK_TOP])), { size: 0.42 }));
  return out.join("");
}

// The Flipper's display, drawn flat on its top face. Units are the display's own: 48 by 24.
function display() {
  const W = 48;
  const rule = (x0, x1, y, cls = "") => `<path class="iso-line fab-ink ${cls}" data-free d="M${n(x0)} ${n(y)}H${n(x1)}"/>`;
  const list = [rule(2, 15, 2.7, "fab-bold"), `<path class="iso-line fab-ink" d="M0 5H${W}"/>`, `<circle class="fab-ink-dot" cx="${W - 2.8}" cy="2.6" r="0.9"/>`];
  AGENTS.forEach((agent, index) => {
    const y = 5.6 + index * 4.5;
    list.push(
      `<g class="fab-row" data-row="${index}">`,
      `<rect class="fab-row-bar" x="0.8" y="${n(y)}" width="${W - 1.6}" height="4" rx="0.6"/>`,
      `<circle class="fab-row-dot" cx="3.2" cy="${n(y + 2)}" r="0.95"/>`,
      rule(5.8, 5.8 + 12 + (index % 2) * 4, y + 2, "fab-row-line fab-bold"),
      rule(W - 12 + index, W - 2.8, y + 2, "fab-row-line"),
      `</g>`,
    );
  });
  const ask = [
    rule(2, 23, 2.9, "fab-bold"),
    `<path class="fab-ink-dot" d="M${W - 5.4} 1.2h3v3h-3z"/>`,
    rule(2, 35, 6.6),
    rule(2, 26, 9.2),
    `<g class="fab-row is-on"><rect class="fab-row-bar" x="0.8" y="11.4" width="${W - 1.6}" height="4.4" rx="0.6"/>${rule(3.4, 14, 13.6, "fab-row-line fab-bold")}</g>`,
    `<g class="fab-row">${rule(3.4, 12, 18.2, "fab-row-line fab-bold")}</g>`,
    rule(2, 13, 22, ""),
    `<rect class="fab-ink-dot" x="18" y="20.2" width="14" height="3.8" rx="0.8"/>`,
  ];
  return [
    `<g transform="${k.topMatrix([LCD.x, LCD.y], FT + 0.05, P, "x")} scale(${FS})">`,
    `<rect class="fab-lcd" width="${W}" height="24" rx="1"/>`,
    `<g data-view="list">${list.join("")}</g>`,
    `<g data-view="ask">${ask.join("")}</g>`,
    `</g>`,
  ].join("");
}

function flipper() {
  const body = roundPoly(BODY);
  const lip = roundPoly(LIP, 4);
  const out = [`<path class="iso-halo" d="${k.extrude(roundPoly(BODY.map(([u, v, r]) => [u, v === 42 ? 52 : v, r])), F_Z, 0.4, P).fill}" style="filter:blur(4px)"/>`];
  out.push(S(k.extrude(body, F_Z, FT - F_Z, P, { convex: true, bevel: 1 }), { tone: "hi", crease: "lo", inner: L(k.ringSeam(body, F_Z + 3.2, P), { tone: "lo" }) }));
  // the lower front lip, with the openings on its edge
  out.push(S(k.extrude(lip, F_Z, LIP_TOP - F_Z, P, { convex: true, bevel: 0.8 }), { tone: "hi", crease: "lo", inner: L(k.ringSeam(lip, F_Z + 3.2, P), { tone: "lo" }) }));
  out.push(`<g transform="${planeOf(fp(0, 54)[1])}"><path class="iso-line" data-tone="mid" d="${flat(fp(50, 0)[0], F_Z + 5.2, fp(66, 0)[0], F_Z + 7.4, 1, 3)}"/><path class="iso-line" data-tone="lo" d="${flat(fp(94, 0)[0], F_Z + 4.8, fp(101, 0)[0], F_Z + 7.8, 1.4, 4)}"/></g>`);
  out.push(L(k.lineOnTop(fp(44, 48), fp(96, 48), LIP_TOP, P), { tone: "lo", free: true }));
  out.push(L(onSide(fp(132, 0)[0], fp(0, 13)[1], F_Z + 6.4, fp(0, 22)[1], F_Z + 10.4, 1.8, 4), { tone: "mid" }));
  // the top: the display in its dark bezel
  out.push(`<path class="fab-bezel" d="${k.planOutline(BEZEL, FT, P, 5)}"/>`);
  out.push(display());
  out.push(L(k.planOutline(LCD, FT + 0.05, P, 4), { tone: "hi" }));
  // the status light, and the mark the link lands on
  out.push(L(k.ring(LED[0], LED[1], 2.2, FT, P, 14), { tone: "lo" }));
  out.push(`<circle class="fab-led" data-part="led" cx="${n(at([LED[0], LED[1], FT])[0])}" cy="${n(at([LED[0], LED[1], FT])[1])}" r="1.6"/>`);
  out.push(L(k.ring(MARK[0], MARK[1], 3, FT, P, 14), { tone: "mid" }));
  out.push(L(k.ring(MARK[0], MARK[1], 6, FT, P, 20), { tone: "faint" }));
  // the direction pad, with the OK button in its middle, and the Back button
  out.push(S(k.cylinder(PAD[0], PAD[1], PAD_R, FT, 1.3, P, 56, 0.6), { tone: "hi", crease: "lo", className: "fab-orange" }));
  const arrow = (dx, dy) => {
    const [cx, cy] = [PAD[0] + dx * 9.6 * FS, PAD[1] + dy * 9.6 * FS];
    const tip = [cx + dx * 1.5 * FS, cy + dy * 1.5 * FS];
    const base = [cx - dx * FS, cy - dy * FS];
    return k.onTop([[base[0] - dy * 2 * FS, base[1] + dx * 2 * FS], tip, [base[0] + dy * 2 * FS, base[1] - dx * 2 * FS]], FT + 1.3, P, true);
  };
  out.push(`<path class="iso-line fab-glyph" d="${[[0, -1], [1, 0], [0, 1], [-1, 0]].map(([dx, dy]) => arrow(dx, dy)).join("")}"/>`);
  out.push(`<path class="iso-line fab-glyph" d="${k.ring(PAD[0], PAD[1], OK_R + 1.8, FT + 1.3, P, 32)}"/>`);
  out.push(`<g data-part="ok">${S(k.cylinder(PAD[0], PAD[1], OK_R, FT + 1.3, 1.6, P, 32, 0.4), { tone: "hi", className: "fab-orange" })}</g>`);
  out.push(S(k.cylinder(BACK[0], BACK[1], 4.2 * FS, FT, 1.3, P, 26, 0.3), { tone: "hi", crease: "lo", className: "fab-orange" }));
  out.push(`<path class="iso-line fab-glyph" d="${k.ring(BACK[0], BACK[1], 2.1 * FS, FT + 1.3, P, 14)}"/>`);
  out.push(`<path class="fab-hit" data-part="flipper-hit" d="${k.extrude(roundPoly([[26, 0, 3], [132, 0, 7], [132, 54, 6], [21, 54, 2.4], [1, 36, 2.4], [1, 28, 2.4]]), F_Z, FT - F_Z + 2, P).fill}"/>`);
  return out.join("");
}

// The one Bluetooth link: an arc from the case to the Flipper, with a dot that travels along it.
function link() {
  const from = at(LINK_FROM);
  const to = at(LINK_TO);
  const via = at(LINK_VIA);
  const d = `M${n(from[0])} ${n(from[1])}Q${n(via[0])} ${n(via[1])} ${n(to[0])} ${n(to[1])}`;
  return [
    `<g class="iso-wire" data-tone="mid">`,
    `<path class="iso-line fab-link" data-part="link" data-tone="mid" data-dotted d="${d}"/>`,
    `<circle class="iso-wire-end" cx="${n(from[0])}" cy="${n(from[1])}" r="1.6"/>`,
    `<circle class="iso-wire-end" cx="${n(to[0])}" cy="${n(to[1])}" r="1.6"/>`,
    `</g>`,
    `<circle class="fab-pulse" data-part="pulse" cx="${n(from[0])}" cy="${n(from[1])}" r="2.6"/>`,
  ].join("");
}

const LABEL =
  "A desk computer and a Flipper Zero on a bench. The monitor shows four agent sessions, Claude Code, Cursor, pi and Codex, and under them the daemon with one cell for each session. A dotted Bluetooth link runs from the computer to the Flipper, whose display lists the same four sessions. When an agent reports, its cell lights, a dot travels along the link and the session's row lights on the Flipper. When Claude Code asks a question, pressing OK on the Flipper sends the answer back the same way.";

const svg = k.figureSvg({ width: WIDTH, height: HEIGHT, label: LABEL, body: [plate(), computer(), keyboard(), dock(), flipper(), link()] });

const READOUT = "4 sessions · 1 Bluetooth link";
const figure = k.plateHtml({
  fig: "Fig 1",
  title: "How it works",
  hint: "Point at a session · click the Flipper",
  readout: READOUT,
  keys: [
    { mark: "raised", label: "Your computer: the agents and the daemon" },
    { mark: "dotted", label: "One Bluetooth link" },
    { mark: "lit", label: "Your Flipper: one row for each session" },
  ],
  caption:
    "Each agent on your computer reports to the daemon, a small background program. The daemon keeps one row for each session and sends every change to the Flipper over one Bluetooth link. Your button press goes back the same way. Claude Code, Cursor and pi report by themselves after setup. Any other AI agent, such as Codex, connects through the MCP tools.",
  body: `<div class="iso-stage fab-stage" tabindex="0" role="button" aria-label="How it works. Press Enter: Claude Code asks a question, and the Flipper answers it.">${svg}</div>`,
});

const ok = k.axisVector(P, [0, 0, -1.2]);
const DATA = { agents: AGENTS, readout: READOUT, okDown: [n(ok[0]), n(ok[1])] };

writeFileSync(
  join(OUT, "howItWorks.generated.js"),
  `// Generated by figures/how-it-works/build.mjs. Do not edit: change the build script and run it again.\nexport const FIGURE_HTML = ${JSON.stringify(figure)};\nexport const FIGURE_DATA = ${JSON.stringify(DATA)};\n`,
);
console.log("wrote howItWorks.generated.js", Math.round(figure.length / 1024) + " KB,", (figure.match(/class="iso-solid/g) || []).length, "solids,", (figure.match(/<path/g) || []).length, "paths");

const preview = process.argv.indexOf("--preview");
if (preview > 0) {
  const dir = process.argv[preview + 1];
  const css = readFileSync(join(OUT, "howItWorks.css"), "utf8");
  const live = readFileSync(join(OUT, "howItWorksLive.js"), "utf8").replace(/^export /gm, "");
  for (const theme of ["light", "dark"]) {
    const page = k
      .pageHtml({ title: "How it works", theme, width: 900, body: `<div class="fab-fig iso" data-theme="${theme}">${figure}</div>`, script: `${live}\nwindow.__fig = startFigure(document.querySelector(".fab-fig"), ${JSON.stringify(DATA)});` })
      .replace("</style>", `${css}</style>`);
    writeFileSync(join(dir, `how-it-works${theme === "light" ? "-light" : ""}.html`), page);
  }
  console.log("wrote previews to", dir);
}
