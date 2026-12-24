// Escenas con aspecto 3D, dibujadas en el mismo lienzo 2D: caben en 4 GB y no necesitan tarjeta gráfica.
// Todo sale del tiempo t: el mismo fotograma se dibuja siempre igual. Ejes: x derecha, y arriba, z hacia la cámara.
"use strict";
(() => {
/* ---- cuentas ---- */
const resta = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], punto = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cruz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const uno = a => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const mez3 = (a, b, x) => [mez(a[0], b[0], x), mez(a[1], b[1], x), mez(a[2], b[2], x)];
const seno = (t, v = 1, f = 0) => Math.sin(t * v * TAU + f), bote = x => { x = lim(x); const n = 7.5625, d = 2.75; return x < 1 / d ? n * x * x : x < 2 / d ? n * (x -= 1.5 / d) * x + .75 : x < 2.5 / d ? n * (x -= 2.25 / d) * x + .9375 : n * (x -= 2.625 / d) * x + .984375; };
/* Matriz de 3x4 por filas: giro, tamaño y sitio. */
const QUIETA = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0];
const por = (A, B) => { const r = new Array(12); for (let i = 0; i < 3; i++) for (let j = 0; j < 4; j++) r[i * 4 + j] = A[i * 4] * B[j] + A[i * 4 + 1] * B[4 + j] + A[i * 4 + 2] * B[8 + j] + (j === 3 ? A[i * 4 + 3] : 0); return r; };
const ap = (M, x, y, z) => [M[0] * x + M[1] * y + M[2] * z + M[3], M[4] * x + M[5] * y + M[6] * z + M[7], M[8] * x + M[9] * y + M[10] * z + M[11]];
function giro(rx = 0, ry = 0, rz = 0, x = 0, y = 0, z = 0, sx = 1, sy = sx, sz = sx) { // primero rz, luego rx, luego ry
  const a = Math.cos(rx), b = Math.sin(rx), d = Math.cos(ry), e = Math.sin(ry), f = Math.cos(rz), g = Math.sin(rz);
  return [(d * f + e * b * g) * sx, (e * b * f - d * g) * sy, e * a * sz, x, a * g * sx, a * f * sy, -b * sz, y, (d * b * g - e * f) * sx, (e * g + d * b * f) * sy, d * a * sz, z];
}
const art = (M, x, y, z, rx = 0, ry = 0, rz = 0, s = 1) => por(M, giro(rx, ry, rz, x, y, z, s));

/* ---- color, cámara y luz ---- */
const memoC = new Map();
const rgb = h => { if (typeof h !== "string") return h; let v = memoC.get(h); if (!v) memoC.set(h, v = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16))); return v; };
const css = (q, a = 1) => a >= 1 ? `rgb(${q[0] | 0},${q[1] | 0},${q[2] | 0})` : `rgba(${q[0] | 0},${q[1] | 0},${q[2] | 0},${lim(a).toFixed(3)})`;
const hex = q => "#" + q.map(x => Math.round(lim(x, 0, 255)).toString(16).padStart(2, "0")).join("");
const mc = (a, b, x) => mez3(rgb(a), rgb(b), x), aclara = (q, x) => mc(q, [255, 255, 255], x), oscuro = (q, x) => mc(q, [12, 8, 30], x);
const fuerza = q => { q = rgb(q); return (q[0] * .3 + q[1] * .59 + q[2] * .11) / 255; };
let K, L;
const CERCA = .3;
function camara(ojo, mira, foco = 1300, cy = CY, ladeo = 0) {
  const f = uno(resta(mira, ojo)); let r = uno(cruz(f, [0, 1, 0])), u = cruz(r, f);
  if (ladeo) { const a = Math.cos(ladeo), b = Math.sin(ladeo), q = r; r = q.map((x, i) => x * a + u[i] * b); u = u.map((x, i) => x * a - q[i] * b); }
  K = { ojo, f, r, u, foco, cy };
}
/** Luz del escenario: sol (hacia dónde está), su color, el ambiente y la niebla de color entre dos distancias. */
const luces = o => L = { sol: uno(o.sol ?? [-.45, .8, .5]), solC: (o.solC ?? [.6, .54, .44]).map(x => x * 1.22), amb: (o.amb ?? [.5, .52, .64]).map(x => x * 1.16), nie: rgb(o.nie ?? tema.fondo), n0: o.n0 ?? 18, n1: o.n1 ?? 60, nm: o.nm ?? .95 };
const niebla = p => p <= L.n0 ? 0 : L.nm * Math.min(1, (p - L.n0) / (L.n1 - L.n0)) ** .8;
function tono(q, n, p, luz = 0) { // color de una cara según hacia dónde mira y lo lejos que está
  q = rgb(q); const k = Math.max(0, punto(n, L.sol)), h = .72 + .28 * n[1], f = niebla(p), r = [0, 0, 0];
  for (let i = 0; i < 3; i++) { const v = luz ? q[i] * mez(1, L.amb[i] * h + L.solC[i] * k, 1 - luz) : q[i] * (L.amb[i] * h + L.solC[i] * k); r[i] = Math.min(255, v) * (1 - f) + L.nie[i] * f; }
  return r;
}
const ve = (x, y, z) => { const o = K.ojo; x -= o[0]; y -= o[1]; z -= o[2]; return [x * K.r[0] + y * K.r[1] + z * K.r[2], x * K.u[0] + y * K.u[1] + z * K.u[2], x * K.f[0] + y * K.f[1] + z * K.f[2]]; };
const enX = q => CX + q[0] * K.foco / q[2], enY = q => K.cy - q[1] * K.foco / q[2];
const enPantalla = p => { const q = ve(p[0], p[1], p[2]); return q[2] < CERCA ? null : [enX(q), enY(q), q[2], K.foco / q[2]]; };
/** Añade al trazado un polígono del espacio, recortado por delante de la cámara. */
function traza(ps, x = c) {
  let q = ps.map(p => ve(p[0], p[1], p[2])); if (q.every(p => p[2] < CERCA)) return false;
  if (q.some(p => p[2] < CERCA)) { const r = []; for (let i = 0; i < q.length; i++) { const a = q[i], b = q[(i + 1) % q.length], da = a[2] - CERCA, db = b[2] - CERCA; if (da >= 0) r.push(a); if (da * db < 0) r.push(mez3(a, b, da / (da - db))); } q = r; }
  if (q.length < 3) return false;
  q.forEach((p, i) => i ? x.lineTo(enX(p), enY(p)) : x.moveTo(enX(p), enY(p))); x.closePath(); return true;
}
const poli = (ps, estilo) => { c.beginPath(); if (traza(ps)) { c.fillStyle = estilo; c.fill(); } };

/* ---- sólidos convexos ---- */
const ABAJO = 3, ARRIBA = 2, FRENTE = 4, ATRAS = 5, DER = 0, IZQ = 1;
const CAJA = [[5, 1, 3, 7], [0, 4, 6, 2], [6, 7, 3, 2], [0, 1, 5, 4], [4, 5, 7, 6], [1, 0, 2, 3]]; // cada cara: abajo izq., abajo der., arriba der., arriba izq.
function solido(v, caras, col, o = {}) {
  const s = { v, caras, col: rgb(col), o, cen: v.reduce((a, p) => [a[0] + p[0], a[1] + p[1], a[2] + p[2]], [0, 0, 0]).map(x => x / v.length) };
  s.n = caras.map(f => uno(cruz(resta(v[f[1]], v[f[0]]), resta(v[f[f.length - 1]], v[f[0]])))); s.d = s.n.map((n, i) => punto(n, v[caras[i][0]]));
  return s;
}
/** Caja con su centro en (x,y,z) de la matriz M. */
function caja3(M, x, y, z, w, h, d, col, o) { const v = []; for (let i = 0; i < 8; i++) v.push(ap(M, x + (i & 1 ? w : -w) / 2, y + (i & 2 ? h : -h) / 2, z + (i & 4 ? d : -d) / 2)); return solido(v, CAJA, col, o); }
/** Bloque recto apoyado en y. */
const bloque = (x, y, z, w, h, d, col, o) => caja3(QUIETA, x, y + h / 2, z, w, h, d, col, o);
/** Prisma o cono de n lados; r1 es el radio de arriba. */
function prisma(M, x, y, z, r0, r1, h, n, col, o, gira = 0) {
  const v = [], caras = [];
  for (const [r, yy] of [[r0, y], [r1, y + h]]) for (let i = 0; i < n; i++) { const a = gira + i / n * TAU; v.push(ap(M, x + Math.cos(a) * r, yy, z - Math.sin(a) * r)); }
  for (let i = 0; i < n; i++) { const j = (i + 1) % n; caras.push(r1 > .001 ? [i, j, n + j, n + i] : [i, j, n + i]); }
  if (r1 > .001) caras.push([...Array(n).keys()].map(i => n + i)); caras.push([...Array(n).keys()].reverse()); return solido(v, caras, col, o);
}
/** 1 si a va detrás de b (se pinta antes), -1 al revés. Exacto si algún plano los separa; si se tocan (un codo), manda el plano que menos los corta. */
function detras(a, b) {
  if (a.o.piezas && !b.o.piezas && b.tope < .3) return -1; if (b.o.piezas && !a.o.piezas && a.tope < .3) return 1; // el suelo, siempre antes que quien lo pisa
  for (const [p, q, s] of [[a, b, 1], [b, a, -1]]) for (let i = 0; i < p.n.length; i++) {
    const n = p.n[i], d = p.d[i] - .004; let fuera = true; for (const v of q.v) if (v[0] * n[0] + v[1] * n[1] + v[2] * n[2] < d) { fuera = false; break; }
    if (fuera) return punto(n, K.ojo) > p.d[i] ? s : -s;
  }
  let mejor = -1e9, r = 0; for (const [p, q, s] of [[a, b, 1], [b, a, -1]]) for (let i = 0; i < p.n.length; i++) { let m = 1e9; for (const v of q.v) m = Math.min(m, punto(v, p.n[i]) - p.d[i]); if (m > mejor) { mejor = m; r = punto(p.n[i], K.ojo) > p.d[i] ? s : -s; } }
  return r / 2; // dudoso: cede si contradice a los seguros
}
function ordena(L0) {
  const v = [];
  for (const s of L0) {
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, z0 = 1e9, z1 = -1e9; s.p = [];
    s.tope = -1e9; for (const p of s.v) { const q = ve(p[0], p[1], p[2]); s.tope = Math.max(s.tope, p[1]); z0 = Math.min(z0, q[2]); z1 = Math.max(z1, q[2]); if (q[2] >= CERCA) { const x = enX(q), y = enY(q); s.p.push([x, y]); x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); } else s.p.push(null); }
    if (z1 < CERCA) continue; if (z0 < CERCA) { x0 = y0 = -1e9; x1 = y1 = 1e9; s.corta = true; }
    if (x1 < -30 || x0 > W + 30 || y1 < -30 || y0 > H + 30) continue;
    s.b = [x0, y0, x1, y1]; s.z0 = z0; const e = resta(s.cen, K.ojo); s.lejos = Math.hypot(...e); v.push(s);
  }
  v.sort((a, b) => b.lejos - a.lejos); const n = v.length, firme = new Int16Array(n), duda = new Int16Array(n), tras = v.map(() => []);
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) { const a = v[i].b, b = v[j].b; if (a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]) { const r = detras(v[i], v[j]), [p, q] = r > 0 ? [i, j] : [j, i], f = Math.abs(r) === 1; tras[p].push(f ? q : -q - 1); (f ? firme : duda)[q]++; } }
  const hecho = new Uint8Array(n), sal = []; // del más lejano al más cercano; si hay un nudo, se rompe por un orden dudoso
  while (sal.length < n) { let k = -1, m = -1, u = -1; for (let i = 0; i < n; i++) if (!hecho[i]) { if (u < 0) u = i; if (!firme[i]) { if (m < 0) m = i; if (!duda[i]) { k = i; break; } } } if (k < 0) k = m < 0 ? u : m; hecho[k] = 1; sal.push(v[k]); for (const q of tras[k]) q < 0 ? duda[-q - 1]-- : firme[q]--; }
  return sal;
}
/** Punto (u,v) de una cara, de abajo a la izquierda (0,0) a arriba a la derecha (1,1). */
const enCara = (s, f, u, v, sale = 0) => { const [a, b, , d] = s.caras[f].map(i => s.v[i]), n = s.n[f]; return [0, 1, 2].map(k => a[k] + (b[k] - a[k]) * u + (d[k] - a[k]) * v + n[k] * sale); };
/** Cuadros (redondeados si r > 0) sobre una cara, todos del mismo color y en un solo trazado. */
function sobre(s, f, cuadros, col, o = {}) {
  c.beginPath(); const e = o.sale ?? 0;
  for (const [u0, v0, u1, v1, r = 0, ry = r] of cuadros) {
    if (!r) { traza([[u0, v0], [u1, v0], [u1, v1], [u0, v1]].map(q => enCara(s, f, ...q, e))); continue; }
    const p = []; for (const [cu, cv, a0] of [[u1 - r, v0 + ry, -.25], [u1 - r, v1 - ry, 0], [u0 + r, v1 - ry, .25], [u0 + r, v0 + ry, .5]]) for (let i = 0; i < 4; i++) { const a = (a0 + i / 12) * TAU; p.push(enCara(s, f, cu + Math.cos(a) * r, cv + Math.sin(a) * ry, e)); }
    traza(p);
  }
  c.fillStyle = typeof col === "string" && !/^#/.test(col) ? col : css(tono(col, s.n[f], s.lejos, o.luz ?? 0), o.a ?? 1); c.fill();
}
/** Varias piezas que se ordenan entre sí y cuentan como un solo bulto para lo demás: un personaje entero, por ejemplo. */
function grupo(piezas) { const a = [1e9, 1e9, 1e9], b = [-1e9, -1e9, -1e9]; for (const s of piezas) for (const v of s.v) for (let i = 0; i < 3; i++) { a[i] = Math.min(a[i], v[i]); b[i] = Math.max(b[i], v[i]); } return caja3(QUIETA, ...a.map((x, i) => (x + b[i]) / 2), ...a.map((x, i) => b[i] - x), "#000000", { piezas, s: 0 }); }
function pintaSolido(s) {
  if (s.o.piezas) return dibuja(s.o.piezas);
  const o = s.o, vis = s.n.map((n, i) => punto(n, K.ojo) > s.d[i] + 1e-6), px = K.foco / Math.max(.8, s.lejos), T0 = s.caras.map((f, i) => vis[i] ? tono(o.tapa && i === ARRIBA ? o.tapa : s.col, s.n[i], s.lejos, o.luz ?? 0) : null);
  if (o.a !== undefined) c.globalAlpha *= o.a;
  // Cantos redondos: un trazo alrededor del bulto (su contorno es convexo), otro para el borde de arriba, y las caras encima.
  const lw = Math.min((o.r ?? .05) * 2 * px, 26); if (!s.corta && lw > 5) {
    const h = casco(s.p.map(p => [p[0], p[1]])), cubo = s.caras === CAJA, la = [0, 1, 4, 5].filter(i => T0[i]); let e = css((cubo && la.length ? T0[la[0]] : T0.reduce((m, q) => q && (!m || fuerza(q) > fuerza(m)) ? q : m, null)) ?? T0.find(Boolean) ?? s.col);
    if (cubo && la.length === 2) { const [f, g] = la, m = k => { const l = s.caras[k]; return [0, 1].map(j => l.reduce((n, i) => n + s.p[i][j], 0) / 4); }, A = m(f), B = m(g), co = s.caras[f].filter(i => s.caras[g].includes(i)), M = [0, 1].map(j => (s.p[co[0]][j] + s.p[co[1]][j]) / 2), dx = B[0] - A[0], dy = B[1] - A[1], u = lim(((M[0] - A[0]) * dx + (M[1] - A[1]) * dy) / (dx * dx + dy * dy || 1), .02, .97), gr = c.createLinearGradient(A[0], A[1], B[0], B[1]); gr.addColorStop(u, css(T0[f])); gr.addColorStop(u + .02, css(T0[g])); e = gr; }
    c.lineJoin = "round"; c.lineCap = "round"; c.lineWidth = lw; c.beginPath(); h.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.closePath(); c.strokeStyle = e; c.stroke();
    if (cubo && T0[ARRIBA]) { s.arista ??= aristas(s.caras); c.beginPath(); for (const [a, b, f, g] of s.arista) if ((f === ARRIBA && !vis[g]) || (g === ARRIBA && !vis[f])) { c.moveTo(s.p[a][0], s.p[a][1]); c.lineTo(s.p[b][0], s.p[b][1]); } c.strokeStyle = css(T0[ARRIBA]); c.stroke(); }
  }
  s.caras.forEach((f, i) => {
    if (!vis[i]) return; const q = T0[i];
    c.beginPath();
    if (s.corta) { if (!traza(f.map(k => s.v[k]))) return; }
    else { let mx = 0, my = 0; for (const k of f) { mx += s.p[k][0]; my += s.p[k][1]; } mx /= f.length; my /= f.length; // un pelo más grande: tapa la juntura entre caras
      f.forEach((k, j) => { const x = s.p[k][0] - mx, y = s.p[k][1] - my, z = 1 + .8 / Math.max(1, Math.hypot(x, y)); j ? c.lineTo(mx + x * z, my + y * z) : c.moveTo(mx + x * z, my + y * z); }); c.closePath(); }
    let e = css(q);
    if (!s.corta && o.g && i !== ARRIBA && i !== ABAJO) { const [a, b, , d] = f.map(k => s.p[k]), y0 = (a[1] + b[1]) / 2, y1 = d[1]; if (Math.abs(y0 - y1) > 14) { const g = c.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, css(mc(q, tono(o.gc ?? [20, 16, 50], s.n[i], s.lejos, .4), o.g))); g.addColorStop(.55, e); g.addColorStop(1, css(aclara(q, .08))); e = g; } }
    else if (!s.corta && o.lustre && i === FRENTE) { const a = s.p[f[3]], b = s.p[f[1]], g = c.createLinearGradient(a[0], a[1], b[0], b[1]); g.addColorStop(0, css(aclara(q, .22))); g.addColorStop(.5, e); g.addColorStop(1, css(oscuro(q, .1))); e = g; }
    c.fillStyle = e; c.fill();
    if (o.cara) o.cara(s, i);
  });
  if (o.canto !== 0 && !s.corta && px > 30) { // aristas que cogen la luz: es lo que hace que parezca un juguete y no un dibujo plano
    s.arista ??= aristas(s.caras); c.beginPath(); let m = 0;
    for (const [a, b, f, g] of s.arista) if (vis[f] && vis[g]) { c.moveTo(s.p[a][0], s.p[a][1]); c.lineTo(s.p[b][0], s.p[b][1]); m = 1; }
    if (m) { const base = tono(o.tapa ?? s.col, [0, 1, 0], s.lejos, o.luz ?? 0); c.strokeStyle = css(aclara(base, .45), (o.canto ?? .6) * (1 - niebla(s.lejos))); c.lineWidth = Math.max(.8, Math.min(.035 * px, 6)); c.lineCap = "round"; c.stroke(); }
  }
  if (o.a !== undefined) c.globalAlpha /= o.a;
  o.luego?.(s);
}
const memoA = new Map();
function aristas(caras) {
  if (memoA.has(caras)) return memoA.get(caras); const m = new Map(), r = [];
  caras.forEach((f, i) => f.forEach((a, j) => { const b = f[(j + 1) % f.length], k = a < b ? a * 99 + b : b * 99 + a; if (m.has(k)) r.push([a, b, m.get(k), i]); else m.set(k, i); }));
  if (caras === CAJA) memoA.set(caras, r); return r;
}
const dibuja = L0 => ordena(L0).forEach(pintaSolido);

/* ---- sombras y suelo ---- */
function casco(p) { // contorno convexo en el plano xz
  p.sort((a, b) => a[0] - b[0] || a[1] - b[1]); const lado = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]), h = [];
  for (const L1 of [p, [...p].reverse()]) { const n = h.length; for (const q of L1) { while (h.length >= n + 2 && lado(h[h.length - 2], h[h.length - 1], q) <= 0) h.pop(); h.push(q); } h.pop(); } return h;
}
/** Sombra de los sólidos sobre el plano y = Y: una sola mancha, sin que se oscurezca donde se juntan. 'dentro' recorta a un polígono. */
function sombra(lista, Y, a = .3, col = [14, 10, 44], dentro) {
  con(() => {
    if (dentro) { c.beginPath(); if (!traza(dentro)) return; c.clip(); } c.beginPath();
    for (const s of lista) { if (s.o.s === 0) continue; const h = casco(s.v.map(p => { const k = Math.max(0, p[1] - Y) / L.sol[1]; return [p[0] - L.sol[0] * k, p[2] - L.sol[2] * k]; })); if (h.length > 2) traza(h.map(p => [p[0], Y, p[1]])); }
    c.fillStyle = dentro ? css(col, a) : degSuelo(Y, col, a, true); c.fill();
  });
}
const horizonte = () => { const l = Math.hypot(K.f[0], K.f[2]), d = [K.f[0] / l, 0, K.f[2] / l]; return K.cy - K.foco * punto(d, K.u) / punto(d, K.f); };
/** Color de un plano horizontal con la niebla exacta en cada altura de la pantalla: vale para polígonos de cualquier largo. */
function degSuelo(Y, col, a = 1, sombras = false) {
  const h = horizonte(), alto = K.ojo[1] - Y, y1 = Math.max(H, h + 10), g = c.createLinearGradient(0, h, 0, y1), base = sombras ? rgb(col) : null; col = rgb(col);
  for (let i = 0; i <= 14; i++) { const u = (i / 14) ** 2, y = h + (y1 - h) * u, p = alto * K.foco / Math.max(.5, (y - h)) / Math.max(.2, Math.hypot(K.f[0], K.f[2])); g.addColorStop(u, sombras ? css(base, a * (1 - niebla(p) / L.nm)) : css(tono(col, [0, 1, 0], p), a)); }
  return g;
}
function suelo(Y, col) { const h = horizonte(); if (h > H + 40) return; c.fillStyle = degSuelo(Y, col); c.fillRect(-60, h - 1, W + 120, H + 60 - h); }
/** Rectángulos sobre el plano y = Y, con el mismo color y niebla. */
function losas(Y, rects, col, a = 1) { c.beginPath(); for (const [x0, z0, x1, z1] of rects) traza([[x0, Y, z0], [x1, Y, z0], [x1, Y, z1], [x0, Y, z1]]); c.fillStyle = degSuelo(Y, col, a); c.fill(); }
/** Mancha suave donde algo toca el suelo. */
function contacto(x, Y, z, r, a = .5) { const p = enPantalla([x, Y, z]); if (!p) return; const rx = r * p[3], ry = rx * Math.abs(K.ojo[1] - Y) / Math.hypot(K.ojo[0] - x, K.ojo[1] - Y, K.ojo[2] - z); if (rx < 2) return;
  con(() => { c.translate(p[0], p[1]); c.scale(1, Math.max(.08, ry / rx)); const g = c.createRadialGradient(0, 0, 0, 0, 0, rx); g.addColorStop(0, `rgba(10,6,34,${a})`); g.addColorStop(.5, `rgba(10,6,34,${a * .5})`); g.addColorStop(1, "rgba(10,6,34,0)"); c.fillStyle = g; c.fillRect(-rx, -rx, 2 * rx, 2 * rx); }); }

/* ---- dibujos guardados ---- */
const guarda = {};
function guardado(nombre, w, h, nit, pinta) { // lienzo propio que se hace una vez; 'nit' es su nitidez
  const k = nombre + escala; if (!guarda[k]) { const o = new OffscreenCanvas(Math.ceil(w * nit * escala), Math.ceil(h * nit * escala)), prev = c; c = o.getContext("2d"); c.scale(nit * escala, nit * escala); pinta(); c = prev; guarda[k] = o; } return guarda[k];
}

/* ---- letras: el contorno de cada una sale de su dibujo, así vale cualquier tipografía ---- */
const LADO = 200, MED = 288, memoL = {};
function contorno(d, w, h) { // de transparencia a polígonos (cuadrados marchantes); el material queda a la izquierda
  const v = (x, y) => d[(y * w + x) * 4 + 3] / 255 - .5, sig = new Map(), pt = new Map();
  const borde = (x, y, l) => { const [xa, ya, xb, yb, id] = l === 0 ? [x, y, x + 1, y, (y * w + x) * 2] : l === 1 ? [x + 1, y, x + 1, y + 1, (y * w + x + 1) * 2 + 1] : l === 2 ? [x, y + 1, x + 1, y + 1, ((y + 1) * w + x) * 2] : [x, y, x, y + 1, (y * w + x) * 2 + 1];
    if (!pt.has(id)) { const a = v(xa, ya), b = v(xb, yb), k = a / (a - b); pt.set(id, [xa + (xb - xa) * k, ya + (yb - ya) * k]); } return id; };
  const T0 = { 1: [3, 0], 2: [0, 1], 4: [1, 2], 8: [2, 3], 3: [3, 1], 6: [0, 2], 12: [1, 3], 9: [2, 0], 5: [3, 0, 1, 2], 10: [0, 1, 2, 3], 7: [3, 2], 11: [2, 1], 13: [1, 0], 14: [0, 3] };
  for (let y = 0; y < h - 1; y++) for (let x = 0; x < w - 1; x++) { const k = (v(x, y) > 0) + 2 * (v(x + 1, y) > 0) + 4 * (v(x + 1, y + 1) > 0) + 8 * (v(x, y + 1) > 0), q = T0[k]; if (q) for (let i = 0; i < q.length; i += 2) sig.set(borde(x, y, q[i]), borde(x, y, q[i + 1])); }
  const r = []; while (sig.size) { const [ini] = sig.keys(), l = []; let k = ini; while (sig.has(k)) { l.push(pt.get(k)); const n = sig.get(k); sig.delete(k); k = n; } if (l.length > 8) r.push(simple(l)); } return r;
}
function simple(l) { // quita puntos que no se notan (Douglas-Peucker en anillo)
  let m = 0, lejos = 0; l.forEach((p, i) => { const d = Math.hypot(p[0] - l[0][0], p[1] - l[0][1]); if (d > lejos) { lejos = d; m = i; } });
  const dp = (a, b) => { const p = l[a], q = l[b % l.length], dx = q[0] - p[0], dy = q[1] - p[1], n = Math.hypot(dx, dy) || 1; let k = -1, max = .22; for (let i = a + 1; i < b; i++) { const e = Math.abs((l[i][0] - p[0]) * dy - (l[i][1] - p[1]) * dx) / n; if (e > max) { max = e; k = i; } } return k < 0 ? [p] : [...dp(a, k), ...dp(k, b)]; };
  return [...dp(0, m), ...dp(m, l.length)];
}
function traje(w, h, pinta) { const o = new OffscreenCanvas(w, h), x = o.getContext("2d", { willReadFrequently: true }); pinta(x); return contorno(x.getImageData(0, 0, w, h).data, w, h); }
/** Contornos de un carácter en altura de letra 1, con la línea base en y = 0. */
function letra(ch) {
  return memoL[ch] ??= (() => { const x0 = 44, y0 = 210, p = traje(MED + 80, MED, x => { x.font = fuente(LADO); x.textBaseline = "alphabetic"; x.fillText(ch, x0, y0); });
    return p.map(l => { const q = l.map(([x, y]) => [(x - x0) / LADO, (y0 - y) / LADO]); return { p: q, n: q.map((a, i) => { const b = q[(i + 1) % q.length], dx = b[0] - a[0], dy = b[1] - a[1], n = Math.hypot(dx, dy) || 1; return [dy / n, -dx / n]; }) }; }); })();
}
const figuras = {}; // iconos del motor convertidos en contornos, en un cuadro de -0.5 a 0.5
const figura = n => figuras[n] ??= traje(220, 220, x => { x.translate(10, 10); x.scale(2, 2); x.lineWidth = 9; x.lineCap = x.lineJoin = "round"; x.stroke(new Path2D(ICONO[n])); }).map(l => l.map(([x, y]) => [(x - 110) / 200, (110 - y) / 200]));
/** Sitio de cada letra de una línea, centrada, en altura de letra 1. */
function reparte(txt) { c.font = fuente(100); const w = c.measureText(txt).width / 100; return { w, l: [...txt].map((ch, i, a) => { const s = a.slice(0, i + 1).join(""), an = c.measureText(ch).width / 100; return { ch, x: c.measureText(s).width / 100 - an - w / 2, an }; }) }; }
function parte(txt, max) { // en líneas de hasta max letras, sin partir palabras
  if (txt.includes("\n")) return txt.split("\n"); const r = [""]; for (const p of txt.split(" ")) { const u = r.length - 1; if (r[u] && (r[u] + " " + p).length > max) r.push(p); else r[u] += (r[u] ? " " : "") + p; } return r;
}
/** Texto plano sobre un plano del espacio: M lleva de (x,y) a su sitio. Devuelve el trazado hecho. */
function escribe(M, txt, tam, x, y, ancho = 1e9) { const r = reparte(txt), k = Math.min(tam, ancho / r.w); for (const q of r.l) if (q.ch !== " ") for (const l of letra(q.ch)) traza(l.p.map(p => ap(M, x + (q.x + p[0]) * k, y + p[1] * k, 0))); return k; }

/* ---- letras con volumen ---- */
/** Materiales: frente (paradas del degradado), lado, bisel oscuro y claro. */
const MATERIA = {
  oro: () => ({ frente: [[0, "#FFF6CF"], [.3, "#FFDD75"], [.47, "#FFC02E"], [.53, "#B96A06"], [.72, "#F3A21B"], [1, "#FFE390"]], lado: "#D98A12", hondo: "#6B2F04", bisel: ["#7A3B02", "#FFFBE6"] }),
  neon: () => ({ frente: [[0, hex(oscuro(tema.a, .74))], [1, hex(oscuro(tema.b, .82))]], lado: hex(oscuro(tema.a, .5)), hondo: "#05030E", bisel: [tema.a, tema.b], luz: 1 }),
  piedra: () => ({ frente: [[0, "#C9CBD3"], [.6, "#9EA1AD"], [1, "#7C7F8D"]], lado: "#7D7F8C", hondo: "#2C2D3A", bisel: ["#4B4D5B", "#F4F5FA"], mota: 1 }),
  hielo: () => ({ frente: [[0, "#F4FDFF"], [.4, "#A9E6FF"], [.75, "#5FBDF2"], [1, "#C4F1FF"]], lado: "#4FA9E6", hondo: "#1C5FA8", bisel: ["#3A8FD0", "#FFFFFF"], vetas: 1 }),
  juguete: (q, l) => ({ frente: [[0, hex(aclara(q, .4))], [.6, hex(rgb(q))], [1, hex(mc(q, l, .14))]], lado: l, hondo: hex(oscuro(l, .5)), bisel: [hex(mc(q, l, .34)), "#FFFFFF"] }),
};
/** Una letra con volumen. M: matriz de la letra (altura 1); g: grosor. o.espejo la dibuja como reflejo barato. */
function volumen(ch, M, g, m, o = {}) {
  const ls = letra(ch); if (!ls.length) return; const lados = [], frente = [], atras = [], oj = K.ojo;
  const n0 = uno([M[2], M[6], M[10]]), cen = ap(M, 0, 0, g / 2), deFrente = punto(n0, resta(oj, cen)) > 0;
  let y0 = 1e9, y1 = -1e9, prof = 0, np = 0;
  for (const { p, n } of ls) {
    const F = [], B = []; for (const [x, y] of p) { const a = ap(M, x, y, g / 2), b = ap(M, x, y, -g / 2), qa = ve(...a), qb = ve(...b); if (qa[2] < CERCA || qb[2] < CERCA) return; F.push([enX(qa), enY(qa), qa[2], a]); B.push([enX(qb), enY(qb), qb[2]]); }
    for (const q of F) { y0 = Math.min(y0, q[1]); y1 = Math.max(y1, q[1]); prof += q[2]; np++; }
    frente.push(F); atras.push(B);
    if (!o.espejo || o.lados) for (let i = 0; i < p.length; i++) { const j = (i + 1) % p.length, nn = uno([M[0] * n[i][0] + M[1] * n[i][1], M[4] * n[i][0] + M[5] * n[i][1], M[8] * n[i][0] + M[9] * n[i][1]]); if (punto(nn, resta(oj, F[i][3])) > 0) lados.push([(F[i][2] + F[j][2] + B[i][2] + B[j][2]) / 4, F[i], F[j], B[j], B[i], nn]); }
  }
  prof /= np; const px = Math.hypot(M[1], M[5], M[9]) * K.foco / prof, cara = deFrente ? frente : atras, f = niebla(prof);
  const camino = L0 => { c.beginPath(); for (const l of L0) { l.forEach((q, i) => i ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1])); c.closePath(); } };
  if (o.filo) { // contorno oscuro: unos pocos cortes del grosor bastan, sin repasar cada lado
    let e = 0; frente.forEach((F, h) => F.forEach((q, i) => { e = Math.max(e, Math.hypot(q[0] - atras[h][i][0], q[1] - atras[h][i][1])); })); const n = Math.min(6, Math.ceil(e / (o.gordo * 1.5))) || 1;
    c.lineJoin = "round"; c.strokeStyle = o.filo; c.lineWidth = o.gordo * 2; for (let k = 0; k <= n; k++) { camino(frente.map((F, h) => F.map((q, i) => [mez(atras[h][i][0], q[0], k / n), mez(atras[h][i][1], q[1], k / n)]))); c.stroke(); } if (o.soloFilo) return;
  }
  lados.sort((a, b) => b[0] - a[0]);
  for (const [p, a, b, d, e, n] of lados) { const k = m.luz ? .5 : lim(.5 + .5 * punto(n, L.sol)), q = mc(m.hondo, m.lado, .25 + .85 * k), z = k > .86 ? aclara(q, (k - .86) * 2.6) : q; const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, ux = (b[0] - a[0]) / l * .7, uy = (b[1] - a[1]) / l * .7; c.beginPath(); c.moveTo(a[0] - ux, a[1] - uy); c.lineTo(b[0] + ux, b[1] + uy); c.lineTo(d[0] + ux, d[1] + uy); c.lineTo(e[0] - ux, e[1] - uy); c.closePath(); c.fillStyle = css(mc(z, L.nie, f)); c.fill(); }
  camino(cara); const gr = c.createLinearGradient(0, y0, 0, y1); for (const [k, q] of m.frente) gr.addColorStop(k, css(mc(q, L.nie, f))); c.fillStyle = gr; c.fill("evenodd");
  if (o.espejo) return;
  if (m.luz) { // tubo de neón por todo el borde
    c.lineJoin = "round"; const col = o.neon ?? tema.b; c.save(); c.globalCompositeOperation = "lighter"; for (const [w, a] of [[.13, .16], [.07, .4], [.034, 1]]) { c.lineWidth = w * px; c.strokeStyle = rgba(hex(rgb(col)), a * (o.a ?? 1)); c.stroke(); } c.restore(); c.lineWidth = Math.max(1.5, .013 * px); c.strokeStyle = "#FFFFFF"; c.stroke(); return;
  }
  c.save(); c.clip("evenodd");
  if (m.mota) for (let i = 0; i < 26; i++) { const k = i + ch.charCodeAt(0) * 31, q = ve(...ap(M, azar(k) * .7, azar(k + 5) * .75, g / 2)), r = (.012 + .03 * azar(k + 9)) * px; c.fillStyle = azar(k + 3) > .45 ? "rgba(52,54,70,.32)" : "rgba(255,255,255,.35)"; c.beginPath(); c.ellipse(enX(q), enY(q), r * 1.5, r, azar(k + 7) * 3, 0, TAU); c.fill(); }
  if (m.vetas) { c.lineWidth = .012 * px; for (let i = 0; i < 7; i++) { const k = i + ch.charCodeAt(0) * 17, a = ve(...ap(M, azar(k) * .7, azar(k + 5) * .8, g / 2)), b = ve(...ap(M, azar(k + 1) * .7, azar(k + 6) * .8, g / 2)); c.strokeStyle = `rgba(255,255,255,${.25 + .4 * azar(k + 2)})`; c.beginPath(); c.moveTo(enX(a), enY(a)); c.lineTo(enX(b), enY(b)); c.stroke(); } }
  // bisel: cada borde coge más o menos luz según hacia dónde mira
  const cubos = new Map(), sg = deFrente ? 1 : -1; ls.forEach(({ p, n }, h) => { const l = cara[h]; for (let i = 0; i < p.length; i++) { const w = uno([M[0] * n[i][0] + M[1] * n[i][1] + n0[0] * sg * .8, M[4] * n[i][0] + M[5] * n[i][1] + n0[1] * sg * .8, M[8] * n[i][0] + M[9] * n[i][1] + n0[2] * sg * .8]), k = Math.round(lim(punto(w, L.sol) * .62 + .38) * 6); let z = cubos.get(k); if (!z) cubos.set(k, z = []); z.push(l[i], l[(i + 1) % l.length]); } });
  c.lineWidth = Math.min(.075 * px, 30); c.lineCap = "butt"; for (const [k, z] of [...cubos].sort((a, b) => a[0] - b[0])) { c.beginPath(); for (let i = 0; i < z.length; i += 2) { c.moveTo(z[i][0], z[i][1]); c.lineTo(z[i + 1][0], z[i + 1][1]); } const x = k / 6; c.strokeStyle = css(mc(mc(m.bisel[0], m.bisel[1], x), L.nie, f), .35 + .6 * Math.abs(x - .45) * 1.6); c.stroke(); }
  if (o.cruza !== undefined) { const x = o.cruza, g1 = c.createLinearGradient(x - 90, 0, x + 90, 55); g1.addColorStop(0, "rgba(255,255,255,0)"); g1.addColorStop(.5, "rgba(255,255,255,.95)"); g1.addColorStop(1, "rgba(255,255,255,0)"); c.fillStyle = g1; c.fillRect(x - 130, y0 - 40, 260, y1 - y0 + 80); }
  c.restore();
}
/** Título de juguete, arriba y siempre legible; al terminar de entrar se guarda y solo se pega. **clave** va en el color clave. */
function titular(txt, t, y0, o = {}) {
  const ls = lineas(parte(txt.replaceAll("\\n", "\n"), o.max ?? 14).join("\n")), planas = ls.map(l => l.map(p => p.t).join(" ")), an = planas.map(l => reparte(l).w), tam = Math.min(o.tam ?? 150, (o.ancho ?? 900) / Math.max(...an)), alto = tam * 1.12 * ls.length;
  const total = planas.reduce((n, l) => n + l.length, 0), fin = .05 + total * .022 + .5, k0 = K, l0 = L;
  const pinta = q => { camara([0, 0, 1000], [0, 0, 0], 1000, y0 + alto / 2); luces({ sol: [-.5, .75, .6], n0: 1e6, n1: 2e6 }); let n = 0; const J = [];
    ls.forEach((l, i) => { const r = reparte(planas[i]); let w = 0; const claves = l.flatMap(p => [...p.t, " "].map(() => p.k)); r.l.forEach((g, j) => { const e = P(q, .05 + n * .022, .5 + n * .022); n++; if (g.ch === " " || e <= 0) return; const z = Math.max(.01, muelle(e)); J.push([g.ch, giro(-.2 - (1 - e) * .9, 0, (1 - e) * (azar(n) - .5) * .8, (g.x + g.an / 2) * tam, alto / 2 - (i + .86) * tam * 1.12 + (1 - sale(e)) * 120, 0, tam * z), g.an, claves[j]]); }); });
    const M0 = J.map(([ch, M, a, k]) => [ch, art(M, -a / 2, 0, 0), k]), lado = o.lado ?? hex(mc(tema.a, [20, 8, 60], .35)), mat = [MATERIA.juguete("#FFFFFF", lado), MATERIA.juguete(tema.clave, hex(mc(tema.clave, [120, 40, 0], .62)))];
    for (const [ch, M] of M0) volumen(ch, M, .34, mat[0], { filo: "rgba(10,6,30,.9)", gordo: tam * .055, soloFilo: 1 });
    for (const [ch, M, k] of M0) volumen(ch, M, .34, mat[k ? 1 : 0]); };
  if (t >= fin) { const o1 = guardado("tit" + txt + y0 + tam, W, alto + 160, 1.03, () => { c.translate(0, 80 - y0); pinta(99); }); c.drawImage(o1, 0, y0 - 80, W, alto + 160); } else if (t > 0) pinta(t);
  K = k0; L = l0; return y0 + alto;
}
/** Línea secundaria en una pastilla, para que se lea encima de cualquier fondo. */
function pastilla(txt, y, t, tam = 46, col = "rgba(10,8,28,.78)") { const e = sale(P(t, 0, .35)); if (e <= 0) return; con(() => { c.globalAlpha *= e; c.font = fuente(tam, 700); const w0 = c.measureText(txt).width, z = Math.min(1, 860 / w0), w = w0 * z + 76; c.translate(CX, y + (1 - e) * 30); caja(-w / 2, -tam * .86, w, tam * 1.72, tam * .86); c.fillStyle = col; c.fill(); c.font = fuente(tam * z, 700); c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = "#FFFFFF"; c.fillText(txt, 0, tam * .05); }); }

/* ---- piezas de decorado ---- */
/** Pared de bloques que respira: da profundidad a las escenas de estudio. */
function muro(t, o = {}) {
  const { z = -9, luzY = 1, a = tema.a, b = tema.b, paso = 2.5, alto = 7, piso = -6, onda = 1 } = o, base = piso - .6, L0 = [], fo = rgb(tema.fondo);
  for (let i = -4; i <= 4; i++) for (let j = 0; j < alto; j++) {
    const x = i * paso, y = base + (j + .5) * paso, w = Math.sin(t * 1.3 * onda + i * .9 + j * .7) * .5 + Math.sin(t * .8 * onda - i * .5 + j * 1.3) * .5, r = Math.hypot(x, (y - luzY) * .8), k = Math.exp(-r * r / 60);
    const q = mc(mc(fo, a, .16 + .10 * w), mc(a, b, .5 + .5 * Math.sin(i + j * .6)), k * (.32 + .16 * w));
    L0.push(caja3(QUIETA, x, y, z + w * .75, paso * .94, paso * .94, 1.6, q, { r: .07, canto: .3 + .5 * k }));
  }
  const zf = z + 1.6; con(() => { c.beginPath(); if (traza([[-40, piso, zf], [40, piso, zf], [40, 60, zf], [-40, 60, zf]])) c.clip(); dibuja(L0); }); // por debajo del suelo no se ve
  const p = enPantalla([0, piso, zf]); if (p) { const g = c.createLinearGradient(0, p[1] - 150, 0, p[1] + 90); g.addColorStop(0, rgba(tema.fondo, 0)); g.addColorStop(.62, rgba(tema.fondo, .6)); g.addColorStop(1, rgba(tema.fondo, 0)); c.fillStyle = g; c.fillRect(-60, p[1] - 150, W + 120, 240); }
}
function chispa(x, y, r, a, col = "#FFFFFF") { if (a <= 0) return; con(() => { c.globalCompositeOperation = "lighter"; c.translate(x, y); brillo(0, 0, r * 1.1, col, a * .55); c.fillStyle = `rgba(255,255,255,${lim(a)})`; c.beginPath(); for (let i = 0; i < 8; i++) { const q = i / 8 * TAU, l = i % 2 ? r * .08 : r; c.lineTo(Math.cos(q) * l, Math.sin(q) * l); } c.closePath(); c.fill(); }); }
/** Polvo de luz que sube despacio. */
function polvo(t, n, col, y0 = 300, y1 = 1500, baja = 0, tam = 1) { con(() => { c.globalCompositeOperation = "lighter"; for (let i = 0; i < n; i++) { const v = .05 + azar(i) * .1, k = (azar(i + 20) + t * v) % 1, y = baja ? mez(y0, y1, k) : mez(y1, y0, k), x = azar(i + 50) * W + Math.sin(t * .9 + i) * 34, a = Math.sin(k * Math.PI) * (.35 + .65 * azar(i + 7)) * (.6 + .4 * Math.sin(t * 5 + i * 2)), r = (2 + 5 * azar(i + 3) ** 3) * tam; c.fillStyle = rgba(col[i % col.length], a); c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); if (r > 4.5) brillo(x, y, r * 6, col[i % col.length], a * .35); } }); }
/** Trocitos que saltan de un golpe y caen. */
function trozos(L0, t, n, x, y, z, col, fza = 1, semilla = 0) { if (t <= 0 || t > 1.6) return; for (let i = 0; i < n; i++) { const k = semilla + i * 7.3, an = azar(k) * TAU, v = (2 + 3.5 * azar(k + 1)) * fza, vy = (3 + 4 * azar(k + 2)) * fza, h = Math.max(0, y + vy * t - 9 * t * t), s = (.1 + .16 * azar(k + 3)) * lim((1.6 - t) * 2.5); if (s > .01) L0.push(caja3(giro(t * 7 * azar(k + 4), t * 8 * azar(k + 5), 0, x + Math.cos(an) * v * t, h + s / 2, z + Math.sin(an) * v * t), 0, 0, 0, s, s, s, Array.isArray(col[0]) || typeof col === "object" ? col[i % col.length] : col, { r: .02, canto: 0 })); } }
/** Papelitos de fiesta. */
function confeti(t, n, a = 1, y0 = -80) { if (t <= 0) return; const q = [tema.clave, tema.a, tema.b, "#FFFFFF", "#FF5D73", "#3DDC84"]; con(() => { for (let i = 0; i < n; i++) { const v = 330 + 300 * azar(i), y = y0 - azar(i + 5) * 900 + v * t, x = azar(i + 9) * W + Math.sin(t * 2.2 + i) * 50, g = t * (3 + 5 * azar(i + 2)) + i; if (y < -40 || y > H) continue; c.save(); c.globalAlpha = a; c.translate(x, y); c.rotate(g * .6); c.scale(1, Math.cos(g * 1.7)); c.fillStyle = q[i % 6]; const s = 13 + 13 * azar(i + 4); c.fillRect(-s / 2, -s * .32, s, s * .64); c.restore(); } }); }

/* ---- escenas ---- */
const ESCENA3 = {
  /** La palabra, con volumen de verdad: cada letra tiene lados, bisel y luz propia. */
  texto3d(e, t, d) {
    const est = e.estilo ?? "oro", mov = e.movimiento ?? "gira", m = MATERIA[est](), ls = parte(e.texto.replaceAll("**", "").replaceAll("\\n", "\n"), 8), R = ls.map(reparte), tam = Math.min(4.2, 8.7 / Math.max(...R.map(r => r.w))), alza = [1.55, 1.25, 1.05][ls.length - 1] ?? 1, al = tam * alza * .98, alto = al * ls.length, cy = guion.subs ? 830 : 930;
    const luzc = { oro: ["#FFB21E", "#FFE9A8"], neon: [tema.a, tema.b], piedra: ["#8FA0C8", "#FFD9A0"], hielo: ["#2E8BE8", "#BDF1FF"] }[est];
    const golpe = i => .28 + i * .085, total = R.reduce((n, r) => n + r.l.length, 0), choque = mov === "cae" ? [...Array(total).keys()].reduce((s, i) => s + (t > golpe(i) + .3 ? Math.exp(-(t - golpe(i) - .3) * 14) : 0), 0) : 0;
    camara([Math.sin(t * .5) * .9, 1.7 + Math.sin(t * 90) * .04 * choque, 17], [0, .1 + Math.cos(t * 77) * .05 * choque, 0], 1660, cy); luces({ sol: [-.5, .72, .62], solC: [.75, .68, .56], amb: [.42, .42, .54], nie: hex(oscuro(tema.fondo, .2)), n0: 24, n1: 60 });
    const Y = -alto / 2 - .12, ent = mov === "vuela" ? sale(P(t, 0, 1.15)) : mov === "gira" ? sale(P(t, 0, 1.25)) : 1;
    suelo(Y, hex(mc(tema.fondo, luzc[0], .2))); muro(t, { a: est === "neon" ? tema.a : luzc[0], b: luzc[1], piso: Y, alto: 8, luzY: .5, z: -7 }); // suelo pulido con juntas
    con(() => { c.lineWidth = 2; for (const [z, k] of [[-5, .5], [-2.5, .6], [0, .7], [2.5, .8], [5, 1], [7.5, 1]]) { const p = enPantalla([-20, Y, z]), q = enPantalla([20, Y, z]); if (p && q) { c.strokeStyle = rgba(hex(mc(tema.fondo, luzc[0], .5)), .35 * k); c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke(); } } for (let i = -5; i <= 5; i++) { const p = enPantalla([i * 2.5 + 1.25, Y, -6.5]), q = enPantalla([i * 2.5 + 1.25, Y, 11]); if (p && q) { c.strokeStyle = rgba(hex(mc(tema.fondo, luzc[0], .5)), .3); c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke(); } } });
    if (est === "neon") con(() => { c.globalCompositeOperation = "lighter"; c.lineWidth = 2.5; for (let i = -12; i <= 12; i++) { c.beginPath(); const z = ((i * 1.5 + t * 1.6) % 36 + 36) % 36 - 7; const a = enPantalla([-22, Y, z]), b = enPantalla([22, Y, z]), p = enPantalla([i * 1.5, Y, -7]), q = enPantalla([i * 1.5, Y, 13]); c.strokeStyle = rgba(tema.b, .3 * lim((13 - z) / 8)); if (a && b) { c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.stroke(); } c.strokeStyle = rgba(tema.a, .32); if (p && q) { c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke(); } } });
    const pc = enPantalla([0, Y, 0]); con(() => { c.globalCompositeOperation = "lighter"; brillo(CX, cy, 720, luzc[0], .3 * P(t, .1, .8)); c.translate(pc[0], pc[1]); c.scale(1, .16); brillo(0, 0, 620, luzc[1], .55 * P(t, .2, .9)); });
    const G = mov === "vuela" ? giro(mez(1.1, .03, ent), mez(-1.2, 0, ent) + Math.sin((t - 1.1) * 1.1) * .3 * P(t, .9, 1.6), mez(-.7, 0, ent), 0, mez(5, 0, ent), mez(-46, 0, ent)) : giro(0, mov === "gira" ? mez(-4.4, 0, ent) + Math.sin((t - 1.2) * 1.15) * .36 * P(t, 1, 1.7) : Math.sin((t - 1.4) * 1.1) * .26 * P(t, 1.3, 2.1), 0, 0, mov === "gira" ? (1 - ent) * -1.2 : 0, 0, mov === "gira" ? mez(.35, 1, ent) : 1);
    let n = 0; const J = [];
    ls.forEach((l, i) => R[i].l.forEach(g => { const k = n++; if (g.ch === " ") return; let y = alto / 2 - (i + 1) * al + tam * alza * .14, rz = 0, rx = 0, a = 1;
      if (mov === "cae") { const q = P(t, golpe(k) - .28, golpe(k) + .62); if (q <= 0) return; y += (1 - bote(q)) * 13; const w = Math.exp(-Math.max(0, t - golpe(k) - .05) * 5); rz = (azar(k) - .5) * 1.1 * (1 - sale(q)) + Math.sin(t * 17 + k) * .1 * w * (t > golpe(k)); rx = (1 - sale(q)) * -.8; }
      if (est === "neon") a = t < .9 ? (azar(Math.floor(t * 22) + k * 3) > .45 - t * .5 ? 1 : .25) : 1;
      J.push({ ch: g.ch, M: art(art(G, (g.x + g.an / 2) * tam, y, 0, rx, 0, rz, tam), -g.an / 2, 0, 0).map((x, i) => i % 4 === 1 ? x * alza : x), a, k }); }));
    J.sort((p, q) => Math.hypot(...resta([q.M[3], q.M[7], q.M[11]], K.ojo)) - Math.hypot(...resta([p.M[3], p.M[7], p.M[11]], K.ojo)));
    con(() => { c.globalAlpha *= est === "neon" ? .5 : .3; const E = [1, 0, 0, 0, 0, -1, 0, 2 * Y, 0, 0, 1, 0]; for (const j of J) volumen(j.ch, por(E, j.M), .5, m, { espejo: 1, lados: 1 }); }); // reflejo
    const y0 = enPantalla([0, Y, 3.5])[1], g = c.createLinearGradient(0, pc[1], 0, pc[1] + 520); g.addColorStop(0, rgba(tema.fondo, .1)); g.addColorStop(1, rgba(tema.fondo, .8)); c.fillStyle = g; c.fillRect(-50, pc[1], W + 100, H - pc[1] + 50);
    if (mov === "vuela") rayos(t * 1.8, 1 - P(t, .7, 1.4), cy, 70);
    const S = []; if (est === "piedra") for (let i = 0; i < 16; i++) { const s = .18 + .4 * azar(i + 2), x = (azar(i) - .5) * 11, z = .8 + azar(i + 9) * 2.6; S.push(caja3(giro(azar(i) * 2, azar(i + 4) * 3, azar(i + 6), x, Y + s * .35, z), 0, 0, 0, s, s * .8, s, "#8A8C99", { r: .03 })); }
    if (mov === "cae") J.forEach(j => trozos(S, t - golpe(j.k) - .04, 5, j.M[3] + .5, 0, 1, est === "oro" ? ["#FFD35A", "#C97C10"] : est === "hielo" ? ["#D8F6FF", "#7CC8F2"] : est === "neon" ? [tema.a, tema.b] : ["#A5A8B4", "#6D7080"], .75, j.k * 40));
    for (const s of S) if (mov === "cae" && s.o.canto === 0) { s.v.forEach(p => p[1] += Y); s.cen[1] += Y; s.d = s.n.map((n, i) => punto(n, s.v[s.caras[i][0]])); }
    const cr = P(t, 1.4, 2.2), pasa = cr > 0 && cr < 1 ? mez(-150, W + 150, cr) : undefined;
    for (const j of J) volumen(j.ch, j.M, .5, m, { cruza: pasa, a: j.a, neon: j.k % 2 ? tema.a : tema.b });
    if (S.length) dibuja(S);
    if (est === "oro" || est === "hielo") for (let i = 0; i < 5; i++) { const T1 = .9 + i * .47, k = (t - T1) % 2.35, j = J[Math.floor(azar(i * 3 + Math.floor((t - T1) / 2.35)) * J.length)]; if (t > T1 && k < .5 && j) { const p = enPantalla(ap(j.M, .1 + .4 * azar(i), .72, .25)); if (p) chispa(p[0], p[1], 90 * Math.sin(k / .5 * Math.PI), Math.sin(k / .5 * Math.PI), luzc[1]); } }
    polvo(t, est === "hielo" ? 60 : 36, est === "hielo" ? ["#FFFFFF", "#CFF3FF"] : luzc, 260, 1480, est === "hielo", est === "hielo" ? 1.3 : 1);
    if (e.sub) texto(e.sub, Math.min(1440, pc[1] + 190), 66, t - .9, { peso: 700, color: "#EDEFFA" });
  },
};

/* ---- personajes de bloques: diseño propio, cabezones, con codos, rodillas y zapatillas ---- */
const COLORES = { rojo: "#FF4B4B", azul: "#2F7BFF", verde: "#2DBE68", amarillo: "#FFC629", morado: "#8757FF", naranja: "#FF8A2A", rosa: "#FF6FB5", turquesa: "#1CC5D6", negro: "#33364A", blanco: "#EEF2FB" };
const PIEL = ["#FFD0A3", "#9A6340", "#F2B585", "#C98B5F"], PELO = ["#5A3320", "#241F33", "#D97B29", "#3B2A66"], PANT = ["#34406B", "#2B2F45", "#3E3A6E", "#4A3B34"];
function ropaDe(e, i) { const s = String(e.colores?.[i] ?? "").trim().toLowerCase(), q = /^#[0-9a-f]{6}$/.test(s) ? s : COLORES[s] ?? [tema.b, tema.clave, tema.a, "#FF5D73"][i % 4]; return { ropa: q, ropa2: fuerza(q) > .8 ? "#3A4060" : "#F4F6FD", piel: PIEL[i % 4], pelo: PELO[i % 4], pant: PANT[i % 4], tipo: i % 4 }; }
const NADA = { y: 0, ry: 0, rz: 0, tor: [0, 0, 0], cab: [0, 0, 0], bI: [0, .1, .15], bD: [0, .1, .15], pI: [0, .02, 0], pD: [0, .02, 0], sy: 1, ojos: 0, boca: 0 };
function rostro(q, p, t, i) {
  return (s, f) => {
    if (f !== FRENTE) return; const neg = "#1C1633", guiño = (t * .9 + i * .37) % 2.6 < .11;
    sobre(s, f, [[.07, .25, .19, .34, .03], [.81, .25, .93, .34, .03]], "#FF7D7D", { a: .55 });
    for (const u of [.29, .71]) {
      if (p.ojos === 2) { sobre(s, f, [0, 1].map(k => [u - .09, .5 - .02, u + .09, .5 + .02]), neg); sobre(s, f, [[u - .02, .4, u + .02, .6]], neg); }
      else if (p.ojos === 1) { c.beginPath(); const L1 = []; for (let k = 0; k <= 8; k++) { const a = Math.PI * k / 8; L1.push([u - Math.cos(a) * .1, .42 + Math.sin(a) * .15]); } for (let k = 8; k >= 0; k--) { const a = Math.PI * k / 8; L1.push([u - Math.cos(a) * .055, .42 + Math.sin(a) * .075]); } traza(L1.map(z => enCara(s, f, z[0], z[1]))); c.fillStyle = css(tono(neg, s.n[f], s.lejos)); c.fill(); }
      else if (guiño) sobre(s, f, [[u - .09, .44, u + .09, .48, .02]], neg);
      else { sobre(s, f, [[u - .085, .33, u + .085, .64, .06, .07]], neg); sobre(s, f, [[u - .06, .5, u + .015, .6, .025, .03], [u + .02, .37, u + .06, .42, .015, .02]], "#FFFFFF", { luz: 1 }); }
      if (p.ojos !== 1) { const k = p.ojos === 2 ? .03 : 0; sobre(s, f, [[u - .1, .71 - k, u + .1, .765 - k, .02]], q.pelo); }
    }
    if (p.boca === 1) { sobre(s, f, [[.37, .1, .63, .29, .07, .07]], "#7B1F38"); sobre(s, f, [[.41, .235, .59, .285, .015]], "#FFFFFF", { luz: .6 }); sobre(s, f, [[.43, .11, .57, .165, .03, .025]], "#FF7A8A"); }
    else if (p.boca === 2) sobre(s, f, [[.44, .12, .56, .26, .05, .06]], "#7B1F38");
    else { const L1 = []; for (let k = 0; k <= 8; k++) { const a = Math.PI * k / 8; L1.push([.5 - Math.cos(a) * .13, .25 - Math.sin(a) * .09]); } for (let k = 8; k >= 0; k--) { const a = Math.PI * k / 8; L1.push([.5 - Math.cos(a) * .1, .255 - Math.sin(a) * .045]); } c.beginPath(); traza(L1.map(z => enCara(s, f, z[0], z[1]))); c.fillStyle = css(tono("#7B1F38", s.n[f], s.lejos)); c.fill(); }
  };
}
/** Las piezas de un personaje. M lo coloca en el suelo mirando a +z; p es su postura. */
function muneco(M, q, p0, t = 0, i = 0) {
  const p = { ...NADA, ...p0 }, L0 = []; let zona = "tronco"; const pon = (m, x, y, z, w, h, d, col, o) => { const s = caja3(m, x, y, z, w, h, d, col, o); s.zona = zona; L0.push(s); };
  const ro = rgb(q.ropa), hondo = oscuro(ro, .28), B0 = por(M, giro(0, p.ry, p.rz, 0, (.99 + p.y) * p.sy, 0, 2 - p.sy > 1 ? 1 + (1 - p.sy) * .5 : 1, p.sy)), T0 = art(B0, 0, 0, 0, ...p.tor);
  for (const [s, a] of [[-1, p.pI], [1, p.pD]]) { zona = "pierna" + s;
    const J = art(B0, s * .27, 0, 0, a[0], 0, s * a[1]); pon(J, 0, -.2, 0, .43, .44, .48, q.pant, { r: .04 });
    const R = art(J, 0, -.42, 0, a[2]); pon(R, 0, -.165, 0, .4, .33, .44, q.pant, { r: .04 }); pon(R, 0, -.42, .07, .46, .18, .64, q.ropa, { r: .05 }); pon(R, 0, -.54, .07, .5, .06, .7, "#FFFFFF", { r: .03 });
  }
  zona = "tronco"; pon(T0, 0, .075, 0, 1.0, .15, .62, oscuro(rgb(q.pant), .3), { r: .03 });
  pon(T0, 0, .57, 0, 1.06, .84, .66, ro, { r: .07, lustre: 1, cara: (s, f) => { if (f !== FRENTE) return;
    if (q.tipo === 0) { sobre(s, f, [[0, .42, 1, .62]], q.ropa2); sobre(s, f, [[0, .36, 1, .4]], hondo); }
    else if (q.tipo === 1) { sobre(s, f, [[.485, 0, .515, 1]], hondo); sobre(s, f, [[.12, .1, .4, .36, .04], [.6, .1, .88, .36, .04]], hondo); }
    else if (q.tipo === 2) { c.beginPath(); traza([[.57, .88], [.34, .46], [.48, .46], [.4, .12], [.68, .56], [.53, .56], [.62, .88]].map(z => enCara(s, f, ...z))); c.fillStyle = css(tono(q.ropa2, s.n[f], s.lejos)); c.fill(); }
    else { sobre(s, f, [[.24, .08, .76, .4, .08]], hondo); sobre(s, f, [[.36, .55, .39, .95], [.61, .55, .64, .95]], q.ropa2); } } });
  for (const [s, a] of [[-1, p.bI], [1, p.bD]]) { zona = "brazo" + s;
    const A = art(T0, s * .73, .84, 0, a[0], 0, s * a[1]); pon(A, 0, -.13, 0, .36, .46, .42, ro, { r: .05 });
    const E = art(A, 0, -.36, 0, -a[2]); pon(E, 0, -.13, 0, .34, .26, .4, q.tipo === 0 || q.tipo === 2 ? q.ropa2 : ro, { r: .04 }); pon(E, 0, -.38, 0, .36, .24, .42, q.piel, { r: .06 });
  }
  zona = "cabeza"; const C = art(T0, 0, 1.0, 0, ...p.cab); pon(C, 0, .6, 0, 1.4, 1.14, 1.22, q.piel, { r: .09, cara: rostro(q, p, t, i) });
  const pe = q.pelo, ac = q.ropa, h = { r: .05 };
  if (q.tipo === 0) { pon(C, 0, .72, -.7, 1.44, .9, .18, pe, h); for (const s of [-1, 1]) pon(C, s * .77, .82, -.24, .14, .62, .74, pe, h); pon(C, 0, 1.36, -.06, 1.56, .36, 1.38, ac, { r: .08 }); pon(C, 0, 1.23, .87, 1.24, .1, .48, oscuro(ro, .2), h); pon(C, 0, 1.59, -.06, .3, .1, .3, q.ropa2, h); }
  else if (q.tipo === 1) { pon(C, 0, .35, -.7, 1.62, 1.7, .18, pe, h); for (const s of [-1, 1]) pon(C, s * .78, .7, -.1, .16, 1.12, 1.0, pe, h); pon(C, 0, 1.28, -.09, 1.72, .22, 1.4, pe, h); pon(C, -.24, 1.05, .68, .92, .26, .13, pe, h); pon(C, .5, 1.1, .68, .5, .16, .13, pe, h); for (const s of [-1, 1]) pon(C, .52 + s * .2, 1.5, .3, .3, .24, .16, ac, h); pon(C, .52, 1.49, .3, .1, .14, .2, "#FFFFFF", h); }
  else if (q.tipo === 2) { pon(C, 0, .8, -.7, 1.44, .84, .18, pe, h); [[-.5, .2, .34], [-.17, .2, .5], [.17, .16, .42], [.5, .12, .28]].forEach(([x, z, a]) => pon(C, x, 1.18 + a / 2, z - .16, .33, a, 1.06, pe, h)); for (const s of [-1, 1]) { pon(C, s * .82, .62, 0, .22, .54, .5, "#2B2E42", h); pon(C, s * .96, .62, 0, .05, .34, .32, ac, { r: .04, luz: .4 }); pon(C, s * .82, 1.18, 0, .1, .56, .16, "#2B2E42", { r: .03 }); } }
  else { pon(C, 0, .74, -.7, 1.44, .84, .18, pe, h); for (const s of [-1, 1]) pon(C, s * .77, .9, -.1, .14, .46, .9, pe, h); pon(C, 0, 1.24, 0, 1.6, .16, 1.42, q.ropa2, { r: .06 }); pon(C, 0, 1.46, 0, 1.46, .27, 1.28, ac, { r: .08 }); pon(C, 0, 1.68, 0, .96, .15, .86, ac, { r: .07 }); pon(C, 0, 1.92, 0, .34, .32, .34, q.ropa2, { r: .09 }); }
  return L0;
}
/** El personaje como un solo bulto: primero se ordenan cabeza, tronco, brazos y piernas, y luego las piezas de cada parte. */
const entero = L0 => { const z = new Map(), r = []; for (const s of L0) if (!s.zona) r.push(s); else if (z.has(s.zona)) z.get(s.zona).push(s); else z.set(s.zona, [s]); return grupo([...r, ...[...z.values()].map(grupo)]); };
const LUGAR = [[[0, 0]], [[-1.12, .1], [1.12, -.1]], [[0, .7], [-2, -.5], [2, -.5]], [[-.92, .6], [.92, .6], [-2.55, -.5], [2.55, -.5]]];
/** Postura de cada acción en el instante t; B: segundos por tiempo de la música. */
const POSE = {
  corre(t, i) { const f = t * TAU * 1.42 + i * 1.9, s = Math.sin(f), k = Math.cos(f); return { y: .13 * Math.abs(k), tor: [.24, -s * .16, 0], cab: [-.16, s * .1, 0], pI: [-.95 * s - .1, .02, .2 + 1.35 * Math.max(0, k)], pD: [.95 * s - .1, .02, .2 + 1.35 * Math.max(0, -k)], bI: [1.0 * s - .1, .12, 1.5], bD: [-1.0 * s - .1, .12, 1.5], boca: 1 }; },
  salta(t, i, B, o) { const u = o.u ?? ((t + 9 - i * .13) / .95) % 1, a = lim((u - .2) / .58), v = 4 * a * (1 - a), ag = u < .2 ? Math.sin(u / .2 * Math.PI) : u > .78 ? Math.sin((u - .78) / .22 * Math.PI) : 0; return { y: v * 1.75, sy: 1 - ag * .17 + v * .05, tor: [ag * .3, 0, 0], cab: [-ag * .2, 0, 0], pI: [-v * 1.15 - ag * .5, .08 * v, v * 1.5 + ag], pD: [v * .35 - ag * .5, .08 * v, v * .9 + ag], bI: [-ag * -.8, .2 + v * 2.35, .2], bD: [-ag * -.8, .2 + v * 2.35, .2], boca: v > .2 ? 1 : 0, ojos: 0 }; },
  baila(t, i, B) { const b = t / B, m = Math.floor(b / 4) % 3, s = Math.sin(b * Math.PI), z = Math.abs(s), g = b % 16 >= 14 ? ambos((b % 16 - 14) / 2) * TAU : 0, q = { y: -.06 + .12 * z, ry: g, pI: [-.25 * Math.max(0, s), .06, .5 * Math.max(0, s)], pD: [-.25 * Math.max(0, -s), .06, .5 * Math.max(0, -s)], boca: 1, ojos: b % 8 < 4 ? 1 : 0 };
    if (m === 0) return { ...q, tor: [0, s * .22, s * .13], cab: [.1 * z, 0, -s * .2], bI: [0, 1.4 + 1.2 * Math.max(0, s), .3], bD: [0, 1.4 + 1.2 * Math.max(0, -s), .3] };
    if (m === 1) return { ...q, tor: [.08, -s * .35, 0], cab: [0, s * .3, 0], bI: [-1.5 + .5 * s, .35, .9], bD: [-1.5 - .5 * s, .35, .9] };
    return { ...q, tor: [0, 0, -s * .2], cab: [0, 0, s * .22], bI: [-2.6, .25 + s * .35, .4], bD: [-2.6, .25 - s * .35, .4] }; },
  saluda(t, i) { const e = sale(P(t, .15 + i * .14, .6 + i * .14)), w = Math.sin(t * 11 + i) * .38, r = Math.sin(t * 2.4 + i); return { y: 0, sy: 1 + r * .012, tor: [0, .08 * r, .04 * r], cab: [0, 0, -.12 * e + .05 * r], bI: [0, .14 + .04 * r, .2], bD: [0, .14 + e * (2.35 + w), e * .25], boca: 1, ojos: t % 3 > 2 ? 1 : 0 }; },
  celebra(t, i, B) { const u = ((t + i * .21) / .56) % 1, v = 4 * u * (1 - u), s = Math.sin(t * 9 + i * 2); return { y: v * .62, sy: 1 - (1 - v) * .06, tor: [-.06, s * .1, 0], cab: [-.12, 0, s * .1], pI: [-v * .5, .1, v * .9], pD: [v * .1, .1, v * .5], bI: [0, 2.55 + s * .22, .25], bD: [0, 2.55 - s * .22, .25], boca: 1, ojos: 1 }; },
  cae(t, i, B, o) { const t0 = i * .07, T1 = o.T1, x = t - t0; // caída, rebote y sentado con estrellas
    if (x < T1) { const f = t * 15 + i; return { y: 16 * (1 - (Math.max(0, x) / T1) ** 2), tor: [-.25, 0, .16 * Math.sin(f * .4)], rz: Math.sin(t * 3 + i) * .2, cab: [.2, 0, 0], bI: [Math.sin(f) * .5, 2.3 + Math.sin(f) * .4, .2], bD: [Math.cos(f) * .5, 2.3 + Math.cos(f) * .4, .2], pI: [-.6 + Math.sin(f) * .5, .15, .7], pD: [-.6 - Math.sin(f) * .5, .15, .7], boca: 2 }; }
    const w = x - T1, r = Math.exp(-w * 5.5) * Math.abs(Math.sin(w * 9)) * .8, a = Math.exp(-w * 9), l = Math.sin(t * 3.1 + i); return { y: -.7 + r, sy: 1 - a * .3, tor: [-.16, 0, l * .06], cab: [.05, l * .18, l * .14], bI: [.35, .45, .1], bD: [.35, .45, .1], pI: [-1.42, .28, .05], pD: [-1.42, .28, .05], ojos: w < 1.1 ? 2 : 0, boca: w < 1.1 ? 2 : 0, golpe: a, mareo: P(w, .1, .35) }; },
};
function chapa(txt, x, y, col, a = 1, max = 330) { con(() => { c.globalAlpha *= a; let tam = 38; c.font = fuente(tam); const w0 = c.measureText(txt).width; tam *= Math.min(1, (max - 60) / w0); c.font = fuente(tam); const w = c.measureText(txt).width + 60; caja(x - w / 2, y - 31, w, 62, 31); c.fillStyle = "rgba(14,10,34,.86)"; c.fill(); c.lineWidth = 4; c.strokeStyle = hex(aclara(rgb(col), .15)); c.stroke(); c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = "#FFFFFF"; c.fillText(txt, x, y + 2); }); }

/* ---- escenarios: una avenida de tramos de 6 bloques que puede correr hacia atrás ---- */
const TR = 6, elige = (l, k) => l[Math.floor(azar(k) * l.length) % l.length];
function cielo(nombre, paradas, bajo) { // el color de abajo cae justo en el horizonte y es el de la niebla
  const h = horizonte(), o = guardado("cielo" + nombre + tema.a, 60, 700, 1, () => { const g = c.createLinearGradient(0, 0, 0, 700); paradas.forEach((q, i) => g.addColorStop(i / (paradas.length - 1), hex(rgb(q)))); c.fillStyle = g; c.fillRect(0, 0, 60, 700); });
  c.fillStyle = css(rgb(paradas[0])); c.fillRect(-60, -60, W + 120, H + 120); c.drawImage(o, -60, h - 1500, W + 120, 1500); if (h > H) return; c.fillStyle = css(L.nie); if (bajo) { const g = c.createLinearGradient(0, h, 0, Math.max(H, h + 200)); g.addColorStop(0, css(L.nie)); bajo.forEach((q, i) => g.addColorStop((i + 1) / bajo.length, hex(rgb(q)))); c.fillStyle = g; } c.fillRect(-60, h - 2, W + 120, H + 62 - h);
}
/** Disco en el cielo: sol o luna, siempre en la misma dirección del mundo. */
function astro(dir, r, col, halo, fz = .6) { const d = uno(dir), p = enPantalla(d.map((x, i) => K.ojo[i] + x * 300)); if (!p) return; con(() => { c.globalCompositeOperation = "lighter"; brillo(p[0], p[1], r * 5, halo, fz); }); c.fillStyle = col; c.beginPath(); c.arc(p[0], p[1], r, 0, TAU); c.fill(); return p; }
function nube(L0, x, y, z, s, k, col = "#FFFFFF", cerca = .35) { const o = { r: .16, luz: .35, cerca, canto: .35, s: 0 }; L0.push(bloque(x, y, z, 4.2 * s, 1.1 * s, 2 * s, col, o), bloque(x - .5 * s, y + 1.14 * s, z, 2.3 * s, .9 * s, 1.6 * s, col, o)); if (azar(k) > .4) L0.push(bloque(x + 2.75 * s, y + .1 * s, z, 1.2 * s, .7 * s, 1.4 * s, col, o)); }
function nubes(L0, t, n, y0, y1, col, cerca) { for (let i = 0; i < n; i++) nube(L0, ((azar(i + 3) * 44 + t * (.25 + .3 * azar(i))) % 44) - 22, mez(y0, y1, azar(i + 11)), -30 - azar(i + 5) * 16, .8 + azar(i + 8) * .9, i, col, cerca); }
function arbol(L0, x, y, z, k, col = "#3DBB5E") { const s = .85 + azar(k) * .35; L0.push(bloque(x, y, z, .36 * s, 1.2 * s, .36 * s, "#8A5A3A"), bloque(x, y + 1.2 * s, z, 1.7 * s, 1.15 * s, 1.7 * s, col, { r: .1 }), bloque(x + .1, y + 2.36 * s, z, 1.1 * s, .75 * s, 1.1 * s, aclara(rgb(col), .12), { r: .1 })); }
function palmera(L0, x, y, z, k, t) { const l = azar(k) > .5 ? 1 : -1; let px = x, h = y; for (let i = 0; i < 5; i++) { L0.push(bloque(px, h, z, .42 - i * .03, .72, .42 - i * .03, i % 2 ? "#A9764A" : "#B98656")); h += .72; px += l * .07 * i; }
  for (let i = 0; i < 6; i++) { const a = i / 6 * TAU + azar(k) * 2, m = art(QUIETA, px, h + .05, z, 0, a, Math.sin(t * 1.6 + i + k) * .05); L0.push(caja3(art(m, .22, .1, 0, 0, 0, .12), .5, 0, 0, 1, .16, .56, "#35B863", { r: .05 }), caja3(art(m, 1.2, .2, 0, 0, 0, -.6), .5, 0, 0, 1.05, .14, .46, "#2BA357", { r: .05 })); }
  L0.push(bloque(px, h - .02, z, .5, .3, .5, "#6B4226")); }
/** Ventanas en rejilla sobre las caras que se ven; enc: parte encendida. */
const ventanas = (nx, ny, col, o = {}) => (s, f) => { if (f === ARRIBA || f === ABAJO || s.lejos > (o.lejos ?? 46)) return; const a = [], b = [], v0 = o.v0 ?? .08, k0 = o.k ?? 0, n = f === FRENTE || f === ATRAS ? o.nz ?? nx : nx; for (let i = 0; i < n; i++) for (let j = 0; j < ny; j++) { const u = (i + .2) / n, v = v0 + (j + .22) / ny * (.96 - v0), r = [u, v, u + .6 / n, v + .56 / ny * (.96 - v0)]; (azar(k0 + i * 7 + j * 13 + f * 29) < (o.enc ?? 0) ? b : a).push(r); }
  if (a.length) sobre(s, f, a, col, { luz: o.luz0 ?? 0 }); if (b.length) sobre(s, f, b, o.col2 ?? "#FFD977", { luz: 1 }); };
const PARED = ["#FF8F6B", "#FFC95C", "#5CC8C0", "#F4EDE0", "#A79BF0", "#FF9FB2", "#7FB8F0"];
function edificio(L0, x, z, w, h, d, k, o = {}) { const col = o.col ?? elige(PARED, k), ny = Math.max(2, Math.round(h / 1.75)); L0.push(bloque(x, 0, z, w, h, d, col, { r: .04, g: .28, cara: ventanas(3, ny, o.vid ?? "#3E5C8E", { k, enc: o.enc ?? .12, v0: 2.4 / h, luz0: o.luz0, col2: o.col2, nz: Math.max(2, Math.round(w / 1.6)) }) }), bloque(x, h, z, w + .34, .36, d + .34, o.cornisa ?? aclara(rgb(col), .4), { r: .05 }));
  if (azar(k + 4) > .35) L0.push(bloque(x + (azar(k + 6) - .5) * w * .4, h + .36, z, 1.5, 1 + azar(k) * .8, 1.5, o.cornisa ?? oscuro(rgb(col), .25))); }
const listas = (a, b, n) => (s, f) => { if (f === ARRIBA || f === FRENTE || f === IZQ || f === DER) sobre(s, f, [...Array(n).keys()].filter(i => i % 2).map(i => [i / n, 0, (i + 1) / n, 1]), b); };
const haz = (x, y, z, ang, incl, largo, ancho, col, a) => { const d = [Math.sin(ang) * Math.cos(incl), Math.sin(incl), Math.cos(ang) * Math.cos(incl)], p = enPantalla([x, y, z]), q = enPantalla([x + d[0] * largo, y + d[1] * largo, z + d[2] * largo]); if (!p || !q) return; con(() => { c.globalCompositeOperation = "lighter"; const vx = q[0] - p[0], vy = q[1] - p[1], l = Math.hypot(vx, vy) || 1, w = ancho * q[3], g = c.createLinearGradient(p[0], p[1], q[0], q[1]); g.addColorStop(0, rgba(col, a)); g.addColorStop(1, rgba(col, 0)); for (const m of [1, .45]) { c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0] - vy / l * w * m, q[1] + vx / l * w * m); c.lineTo(q[0] + vy / l * w * m, q[1] - vx / l * w * m); c.closePath(); c.fillStyle = g; c.fill(); } }); };

const TEATRO = {
  ciudad: {
    luz: () => ({ sol: [-.5, .78, .55], solC: [.66, .58, .44], amb: [.5, .54, .66], nie: "#FFE6D0", n0: 16, n1: 62 }),
    fondo(t, b) { cielo("ciudad", ["#1E7BF2", "#4FA8FF", "#A9DBFF", "#FFE6D0"], b && ["#A9D8FA", "#4F9FF0"]); astro([-.32, .42, -1], 74, "#FFF8E0", "#FFE9A8", .6); },
    suelo(t, z) { suelo(0, "#5D6580"); losas(0, [[-3.35, -70, -3.2, 14], [3.2, -70, 3.35, 14]], "#F4F6FF"); const r = []; for (let k = -12; k < 5; k++) r.push([-.1, z(k), .1, z(k) + 2.6]); losas(0, r, "#FFFFFF", .9); },
    tramo(L0, k, z, t, cerca) {
      for (const s of [-1, 1]) { const q = k * 7 + s * 3 + 60, x = s * (5.5 + 2.6);
        L0.push(bloque(s * 5.05, 0, z, 3.1, .24, TR, "#D5D9E6", { r: 0, canto: .8, s: 0 })); const h = 6 + Math.floor(azar(q) * 5) * 1.8; edificio(L0, x + s * .6, z, 5.2, h, 5.5, q);
        L0.push(bloque(s * 5.95, 2.35, z, .95, .2, 4.4, elige([tema.a, "#FF5D5D", "#2FB5A8", tema.clave], q + 2), { r: .04, cara: listas(0, "#FFFFFF", 7) }));
        if (cerca) continue;
        if ((k + (s > 0)) % 2) arbol(L0, s * 4.25, .24, z + 1.2, q); else L0.push(bloque(s * 4.0, .24, z, .16, 3.5, .16, "#3C4260"), bloque(s * 3.7, 3.74, z, .8, .14, .22, "#3C4260"), bloque(s * 3.45, 3.6, z, .34, .12, .26, "#FFF2B8", { luz: 1 })); }
    },
    lejos(L0, t) { nubes(L0, t, 5, 12, 22, "#FFFFFF"); },
  },
  isla: {
    luz: () => ({ sol: [-.45, .82, .5], solC: [.62, .56, .42], amb: [.54, .6, .68], nie: "#D8F7FF", n0: 20, n1: 80 }),
    fondo(t, b) { cielo("isla", ["#0A84E0", "#2FB4F5", "#8FE3FF", "#D8F7FF"], b && ["#6FC9F7", "#1F86DC"]); astro([.34, .46, -1], 72, "#FFFDF0", "#FFF3C0", .65); },
    suelo(t, z) { suelo(-.5, "#12B3CF"); const o = []; for (let i = 0; i < 90; i++) { const x = (azar(i) - .5) * 70, zz = -58 + ((azar(i + 200) * 72 + t * .5) % 72), l = (.5 + azar(i + 7) * 1.6) * (.5 + .5 * Math.sin(t * 1.6 + i)); if (Math.abs(x) > 4.6) o.push([x - l, zz, x + l, zz + .09]); } losas(-.5, o, "#FFFFFF", .6);
      const borde = (m, col, y = 0, a = 1) => { const p = []; for (let i = 0; i <= 34; i++) { const zz = -66 + i * 2.4; p.push([m + Math.sin(zz * .5) * .35 + Math.sin(t * 1.3 + zz * .3) * .1, y, zz]); } c.beginPath(); traza([...p, ...p.map(q => [-q[0] - .2, y, q[2]]).reverse()]); c.fillStyle = degSuelo(y, col, a); c.fill(); };
      borde(5.1, "#6FE0E0", -.48, .8); borde(4.5, "#FFFFFF", -.2, .95); borde(4.2, "#DDB271", -.05); borde(3.85, "#F3CD8C"); const r = []; for (let k = -11; k < 3; k++) for (let j = 0; j < 3; j++) { const x = (azar(k * 3 + j + 40) - .5) * 5, zz = z(k) + azar(k + j * 9) * 6; r.push([x, zz, x + .3, zz + .16]); } losas(.002, r, "#E2B874"); },
    tramo(L0, k, z, t, cerca) { for (const s of [-1, 1]) { const q = k * 5 + s * 2 + 40; if ((k + (s > 0)) % 2) cerca || palmera(L0, s * 3.95, 0, z, q, t); else { const w = .8 + azar(q); L0.push(bloque(s * 3.6, 0, z, w, .5 + azar(q + 1) * .5, w * .9, "#A9B4C4", { r: .1 }), bloque(s * 3.0, 0, z + 1.3, .6, .34, .5, "#8E9AAE", { r: .08 })); }
        if (k % 4 === 0) { const x = s * 11.5; L0.push(bloque(x, -.5, z - 3, 6, 1, 5, "#F6DDA0", { r: .1, s: 0 }), bloque(x, .5, z - 3, 5, .5, 4, "#54C66C", { r: .1, s: 0 })); arbol(L0, x, 1, z - 3, q); } } },
    lejos(L0, t) { nubes(L0, t, 5, 9, 20, "#FFFFFF"); },
  },
  torre: {
    luz: () => ({ sol: [-.55, .62, .55], solC: [.78, .54, .4], amb: [.5, .44, .66], nie: "#FFB98E", n0: 16, n1: 66 }), vacio: 1,
    fondo(t) { cielo("torre", ["#2B1E78", "#7A3C9C", "#E8718A", "#FFB98E"], ["#EE8F9C", "#B867A6", "#7A4A9E"]); astro([.22, .1, -1], 128, "#FFF0C4", "#FFC46B", .8); },
    tramo(L0, k, z, t, cerca) { const q = k * 9 + 100; L0.push(bloque(0, -.7, z, 6.6, .7, TR - .02, k % 2 ? "#C2B2A6" : "#B5A59B", { r: 0, s: 0, piso: 1, cara: (s, f) => { if (f !== ARRIBA || s.lejos > 40) return; const r = []; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { const w = (j % 2) * .12; r.push([(i + .04) / 4 + (i ? 0 : 0) + w * .2, (j + .05) / 4, (i + .96) / 4 + w * .2 - (i === 3 ? w * .2 : 0), (j + .95) / 4]); } sobre(s, f, r, k % 2 ? "#D3C3B5" : "#C7B6A9"); } }), bloque(0, -3.4, z, 2.2, 2.7, 2.2, "#A8968F", { s: 0 }));
      for (const s of [-1, 1]) { L0.push(bloque(s * 3.05, 0, z, .5, .55, TR - .02, "#BFB0A4", { r: 0, s: 0 })); for (const j of [-1.9, .1, 2.1]) L0.push(bloque(s * 3.05, .55, z + j, .56, .5, 1.0, "#D2C4B6", { r: .05 }));
        if (!cerca && (k + (s > 0 ? 1 : 0)) % 2) { L0.push(bloque(s * 3.05, 1.05, z + .1, .14, 2.2, .14, "#6B5560", { s: 0 })); const m = art(QUIETA, s * 3.05, 2.65, z + .1, 0, -.3 * Math.sin(t * 3 + k), 0); L0.push(caja3(m, .62 * s, 0, 0, 1.15, .8, .07, elige([tema.a, tema.clave, tema.b], q + s), { s: 0, r: .03 })); }
        const x = s * (9.5 + azar(q + s) * 3), h = 4 + azar(q + s * 5) * 9, w = 3.2; if ((k + s + 40) % 3 === 0) { L0.push(bloque(x, -14, z, w, 14 + h, w, "#C9A9A6", { r: .06, s: 0, g: .5, gc: [120, 60, 130], cara: ventanas(2, 9, "#6B4A6E", { k: q, enc: .5, v0: .4 }) }), bloque(x, h, z, w + .7, .7, w + .7, "#E0C6BC", { r: .06, s: 0 }), prisma(QUIETA, x, h + .7, z, w * .78, 0, 3.4, 4, elige([tema.a, "#D8506E", "#5E6BD8"], q), { s: 0, r: .05 }, Math.PI / 4)); } } },
    lejos(L0, t) { nubes(L0, t, 4, 8, 18, "#FFD9C9", .3); for (let i = 0; i < 7; i++) nube(L0, (i % 2 ? 1 : -1) * (6 + azar(i) * 9), -9 - azar(i + 3) * 4, -6 - i * 6, 1.3 + azar(i + 1), i, "#FFD6CC", .5); },
  },
  parkour: {
    luz: () => ({ sol: [-.45, .8, .55], solC: [.6, .56, .46], amb: [.52, .56, .7], nie: "#BDF1FF", n0: 18, n1: 64 }), vacio: 1,
    fondo(t) { cielo("parkour", ["#3A2BD0", "#3B7BF5", "#63CBFF", "#BDF1FF"], ["#7CC4FA", "#4A5FE0"]); astro([.36, .26, -1], 62, "#FFFFFF", "#D8F4FF", .5); },
    tramo(L0, k, z, t, cerca, quieto) { const q = ((k % 6) + 6) % 6, col = [tema.a, "#FF5D73", tema.clave, "#2FC48D", tema.b, "#FF8A3D"][q], gr = quieto === 1, w = gr ? 7.4 : 5.6, d = gr ? 6 : quieto === 2 ? 5.8 : 4.5;
      L0.push(bloque(0, -.75, z, w, .5, d, "#F3F5FF", { r: .06, s: 0, g: .2 }), bloque(0, -.25, z, w, .25, d, col, { r: .05, s: 0, piso: 1, cara: (s, f) => { if (f === ARRIBA) { sobre(s, f, [[.04, .05, .96, .95, .03]], hex(aclara(rgb(col), .22))); sobre(s, f, [0, 1, 2].map(i => [.46, .16 + i * .25, .54, .3 + i * .25, .02]), "#FFFFFF", { a: .55 }); } } }));
      if (k % 2 === 0) L0.push(bloque(0, -1.6, z, 1.6, .85, 1.6, hex(oscuro(rgb(col), .15)), { s: 0 }));
      for (const s of [-1, 1]) { const r = k * 3 + s + 80, x = s * (5.8 + azar(r) * 3.4), y = (azar(r + 1) - .35) * 6 + Math.sin(t * 1.2 + r) * .35, c1 = [tema.b, tema.clave, "#FF5D73", tema.a, "#2FC48D"][((k + s * 2) % 5 + 5) % 5], tp = ((k + s) % 4 + 4) % 4;
        if (tp === 0) for (let i = 0; i < 3; i++) L0.push(caja3(giro(0, t * .8 + i, 0, x, y + i * 1.25, z), 0, 0, 0, 1.15 - i * .2, 1.15 - i * .2, 1.15 - i * .2, i % 2 ? "#FFFFFF" : c1, { r: .08, s: 0 }));
        else if (tp === 1) { L0.push(bloque(x, y - 1, z, 2.4, .4, 2.4, "#F3F5FF", { s: 0 }), caja3(giro(0, t * 1.9, 0, x, y - .2, z), 0, 0, 0, 3.6, .34, .34, "#FF3B52", { luz: .45, s: 0 }), bloque(x, y - .6, z, .3, .24, .3, "#3A3F60", { s: 0 })); }
        else if (tp === 2) L0.push(bloque(x, y - 1.2, z, 2.2, .45, 2.2, c1, { s: 0 }), bloque(x, y - .75, z, .16, 2.4, .16, "#FFFFFF", { s: 0 }), caja3(art(QUIETA, x + .08, y + 1.2, z, 0, .25 * Math.sin(t * 3 + r), 0), .6, 0, 0, 1.1, .75, .07, "#2FC48D", { s: 0 }));
        else { L0.push(bloque(x, y - 1.2, z, 2.6, .9, 2.6, "#7FD58B", { tapa: "#54C66C", s: 0, r: .08 })); arbol(L0, x, y - .3, z, r); } } },
    lejos(L0, t) { nubes(L0, t, 5, 8, 20, "#FFFFFF"); for (let i = 0; i < 6; i++) nube(L0, (i % 2 ? 1 : -1) * (4 + azar(i) * 9), -8 - azar(i + 3) * 5, -4 - i * 6, 1.1 + azar(i + 1), i, "#F2FBFF", .5); },
  },
  noche: {
    luz: () => ({ sol: [-.5, .68, .62], solC: [.68, .63, .7], amb: [.43, .43, .56], nie: hex(mc(mc(tema.fondo, tema.a, .3), "#23305E", .45)), n0: 13, n1: 58 }),
    fondo(t, b) { cielo("noche", [hex(oscuro(tema.fondo, .1)), hex(mc(tema.fondo, "#101A3E", .7)), hex(mc(tema.fondo, "#1C2858", .75)), hex(L.nie)], b && [hex(mc(tema.fondo, L.nie, .4)), tema.fondo]);
      for (let i = 0; i < 60; i++) { const d = enPantalla([K.ojo[0] + (azar(i) - .5) * 300, K.ojo[1] + 20 + azar(i + 70) * 260, K.ojo[2] - 260]); if (d && d[1] < 1000) { c.fillStyle = `rgba(255,255,255,${.25 + .6 * azar(i + 9) * (.6 + .4 * Math.sin(t * 2 + i))})`; c.fillRect(d[0], d[1], 3, 3); } }
      const p = astro([.3, .46, -1], 92, "#FFF6DA", tema.clave, .5); if (p) { c.fillStyle = "rgba(214,196,150,.35)"; for (const [x, y, r] of [[-30, -18, 17], [26, 22, 23], [12, -40, 10], [-22, 38, 12]]) { c.beginPath(); c.arc(p[0] + x, p[1] + y, r, 0, TAU); c.fill(); } }
      for (const [x, s] of [[-9, 1], [8, -1]]) haz(x, 6, -34, s * (.3 + .35 * Math.sin(t * .7 + x)), 1.15, 46, 5, tema.clave, .3); },
    suelo(t, z) { suelo(0, "#1B2034"); const r = [], g = []; for (let k = -11; k < 4; k++) { r.push([-.08, z(k), .08, z(k) + 2.4]); g.push([-3.2, z(k) - .5, -1.1, z(k) + .5], [1.1, z(k) - .5, 3.2, z(k) + .5]); } losas(0, r, tema.clave, .95); losas(0, [[-3.34, -70, -3.2, 14], [3.2, -70, 3.34, 14]], "#6E7CA8", .8);
      con(() => { c.globalCompositeOperation = "lighter"; for (let k = -8; k < 2; k++) for (const s of [-1, 1]) { const p = enPantalla([s * 2.5, 0, z(k)]); if (p) { c.save(); c.translate(p[0], p[1]); c.scale(1, .3); brillo(0, 0, 2.6 * p[3], (k + s) % 2 ? tema.a : tema.clave, .28 * (1 - niebla(p[2]))); c.restore(); } } }); },
    tramo(L0, k, z, t, cerca) { for (const s of [-1, 1]) { const q = k * 7 + s * 3 + 60, x = s * 8.7, h = 8 + Math.floor(azar(q) * 6) * 2, neon = [tema.clave, tema.a, tema.b][((k + (s > 0)) % 3 + 3) % 3];
        L0.push(bloque(s * 5.05, 0, z, 3.1, .22, TR, "#39415E", { r: 0, canto: .5, s: 0 })); edificio(L0, x, z, 5.2, h, 5.5, q, { col: elige(["#2B3352", "#343A5E", "#273049", "#3A3558"], q), vid: "#1A2038", enc: .46, cornisa: "#4A5378", col2: azar(q + 8) > .4 ? "#FFD98A" : "#FFC36B" });
        L0.push(bloque(s * 6.0, 2.5, z, .5, .13, 4.8, neon, { luz: 1, r: .03, s: 0 }), bloque(s * 6.0, 5.2 + azar(q + 1) * 2, z - 1, .22, 2.6, .9, neon, { luz: .9, r: .05, s: 0, cara: (S, f) => { if (f === FRENTE || f === IZQ || f === DER) sobre(S, f, [0, 1, 2].map(i => [.2, .12 + i * .29, .8, .29 + i * .29, .06, .03]), "#141830"); } }));
        if (cerca) continue; if ((k + (s > 0)) % 2) L0.push(bloque(s * 4.0, .22, z, .16, 3.5, .16, "#59648C"), bloque(s * 3.7, 3.72, z, .8, .14, .22, "#59648C"), bloque(s * 3.45, 3.58, z, .36, .13, .28, "#FFF0B0", { luz: 1, luego: S => { const p = enPantalla(S.cen); if (p) con(() => { c.globalCompositeOperation = "lighter"; brillo(p[0], p[1], 1.5 * p[3], tema.clave, .55 * (1 - niebla(p[2]))); }); } })); else L0.push(bloque(s * 4.4, .22, z, .8, .8, .8, "#4C567C"), bloque(s * 4.4, 1.02, z, .5, .4, .5, "#5C6892")); } },
    lejos() {},
  },
  arena: {
    luz: () => ({ sol: [-.5, .74, .6], solC: [.66, .6, .66], amb: [.46, .44, .68], nie: hex(mc(tema.a, "#2A1A6E", .62)), n0: 18, n1: 66 }),
    fondo(t, b) { cielo("arena", ["#0B0826", "#1C1152", "#2F1D7A", hex(L.nie)], b && ["#3A2290", "#150C44"]); for (let i = 0; i < 6; i++) { const s = i % 2 ? 1 : -1; haz(s * (7 + i), 15, -20 - i * 4, -s * .5 + Math.sin(t * .9 + i * 1.7) * .5, -.5, 34, 3.2, [tema.b, tema.clave, tema.a][i % 3], .34); } },
    suelo(t, z) { suelo(0, "#4B3AA0"); losas(0, [[-3.5, -70, 3.5, 14]], "#6A55CC"); const r = []; for (const x of [-3.5, -1.75, 0, 1.75, 3.5]) r.push([x - .06, -70, x + .06, 14]); losas(0, r, "#FFFFFF", .75); const g = []; for (let k = -11; k < 4; k++) g.push([-3.5, z(k), 3.5, z(k) + .22]); losas(0, g, tema.clave, .8); },
    tramo(L0, k, z, t) { for (const s of [-1, 1]) { L0.push(bloque(s * 4.15, 0, z, .3, 1.0, TR - .04, "#EDF0FF", { r: .03, cara: (S, f) => { if (f === (s > 0 ? IZQ : DER)) sobre(S, f, [[.03, .15, .97, .85, .02, .1]], [tema.a, tema.b, tema.clave][((k + (s > 0)) % 3 + 3) % 3], { luz: .7 }); } }));
        for (let j = 0; j < 4; j++) { const x = s * (5.0 + j * 1.35), y = .7 + j * .95; L0.push(bloque(x, 0, z, 1.33, y, TR - .04, j % 2 ? "#43339A" : "#3A2C88", { r: 0, s: 0, canto: .5 })); if (z > -27) for (let i = 0; i < 3; i++) { const q = k * 31 + j * 7 + i * 3 + s * 11 + 400, b = Math.max(0, Math.sin(t * 9 + q)) * .3, col = elige([tema.b, tema.clave, "#FF5D73", "#FFFFFF", "#3DDC84", tema.a, "#FF9F43"], q); L0.push(bloque(x, y + b, z - 2 + i * 2, .7, .62, .6, col, { s: 0, r: .06 }), bloque(x - s * .02, y + b + .63, z - 2 + i * 2, .52, .5, .5, elige(PIEL, q + 1), { s: 0, r: .06 })); } }
        if (k % 2 === 0) L0.push(bloque(s * 10.9, 0, z, .4, 12.5, .4, "#5C4DB8", { s: 0 }), bloque(s * 10.6, 12.5, z, 1.6, 1.1, 1.8, "#EDF0FF", { luz: 1, s: 0 })); } },
    lejos(L0, t) { L0.push(bloque(0, 0, -52, 17, 13, 1, "#2A1C74", { s: 0, cerca: .45 }), bloque(0, 5, -51.2, 14, 6.6, .4, tema.b, { s: 0, luz: .7, cerca: .3 })); },
  },
};

Object.assign(ESCENA3, {
  /** Personajes de bloques haciendo algo en un escenario, con el título arriba. */
  bloques(e, t, d) {
    const E = TEATRO[e.escenario], ac = e.accion, n = e.personajes.length, B = 60 / guion.musica.bpm, lug = LUGAR[n - 1], corre = ac === "corre", hueco = E.vacio && ac === "salta";
    const paso = .95, u0 = (t + 9) / paso, u = u0 % 1, avance = corre ? t * 9.5 : hueco && e.escenario === "parkour" ? (Math.floor(u0) - 9 + lim((u - .2) / .58)) * TR : 0, z = k => (k - avance / TR + Math.floor(avance / TR)) * TR, i0 = Math.floor(avance / TR);
    const T1 = Math.min(1.25, d * .4), poses = lug.map((_, i) => POSE[ac](t, i, B, { T1, u: hueco ? u : undefined })), caida = ac === "cae" ? poses.reduce((s, p) => s + p.y, 0) / n : 0, golpe = poses.reduce((s, p) => s + (p.golpe ?? 0), 0);
    const k = ambos(P(t, 0, d)), D = [6.7, 8.2, 9.6, 10.6][n - 1] * mez(1.12, .97, k), a = (corre ? mez(.95, .45, k) : ac === "baila" ? Math.sin(t * .7) * .8 : mez(-1, .55, k)) * Math.min(.44, 2.75 / D), alto = Math.max(0, caida), oj = [Math.sin(a) * D + golpe * Math.sin(t * 95) * .07, (corre ? 1.7 : 2.25) + alto * .8, Math.cos(a) * D], mi = [corre ? .15 : 0, 1.62 + alto * .92 + golpe * Math.cos(t * 83) * .08, 0];
    luces(E.luz()); camara(oj, mi, 1300, guion.subs ? 1010 : 1180); E.fondo(t); E.suelo?.(t, z);
    const L0 = [], F = []; for (let i = -8; i <= 2; i++) if (z(i) < oj[2] + 2) E.tramo(L0, i - i0 + 60, z(i), t, !corre && z(i) > .5, corre ? 2 : +(!hueco && i === 0)); E.lejos(L0, t);
    const M = lug.map(([x, zz], i) => giro(0, corre ? 0 : -x * .07, 0, x, 0, zz)), chars = M.map((m, i) => muneco(m, ropaDe(e, i), poses[i], t, i));
    if (corre) for (let i = 0; i < n; i++) for (let j = 0; j < 6; j++) { const g = (t * 2.84 + j / 6 + i * .3) % 1, s = .34 * (1 - g) * Math.min(1, g * 6); if (s > .02) F.push(caja3(giro(g * 3 + j, j, 0, lug[i][0] + (azar(j + i * 7) - .5) * .7, .12 + g * .55, lug[i][1] - .5 - g * 3.4), 0, 0, 0, s, s, s, "#FFFFFF", { a: .8 * (1 - g), r: .04, canto: 0, s: 0 })); }
    if (ac === "cae") lug.forEach(([x, zz], i) => trozos(F, t - i * .07 - T1, 9, x, 0, zz, ["#FFFFFF", tema.clave, "#C9CFE4"], .9, i * 50));
    if (ac === "cae") poses.forEach((p, i) => { if (!p.mareo) return; const C = ap(M[i], 0, 2.35, -.15); for (let j = 0; j < 4; j++) { const q = t * 4 + j / 4 * TAU; chars[i].push(caja3(giro(t * 3, q, .7, C[0] + Math.cos(q) * 1.05, C[1] + .55 + Math.sin(q * 2) * .08, C[2] + Math.sin(q) * 1.05), 0, 0, 0, .24 * p.mareo, .24 * p.mareo, .24 * p.mareo, tema.clave, { luz: .6, s: 0, r: .04 })); } });
    ESTA(L0, chars, F);
    if (ac === "cae" && caida > .6) con(() => { c.globalCompositeOperation = "lighter"; for (let i = 0; i < 34; i++) { const y = ((azar(i + 3) * H * 1.4 - t * (2600 + 1600 * azar(i))) % (H * 1.4) + H * 1.4) % (H * 1.4) - 200; c.fillStyle = `rgba(255,255,255,${.12 + .22 * azar(i + 5)})`; c.fillRect(azar(i) * W, y, 3 + 3 * azar(i + 1), 150 + 200 * azar(i + 8)); } });
    if (ac === "celebra") confeti(t - .1, 90); if (ac === "baila") polvo(t, 26, [tema.clave, tema.b, tema.a], 500, 1450);
    const ap0 = P(t, .35, .65), largos = n > 2 && e.personajes.some(q => q.length > 7); lug.forEach(([x, zz], i) => { const p = enPantalla([x, 3.62 + (chars[i].alza ?? 0) + Math.max(-.7, Math.min(caida > 4 ? 0 : 99, poses[i].y)), zz]); if (p && !(ac === "cae" && t < T1 + i * .07)) chapa(e.personajes[i], lim(p[0], 150, W - 150), Math.max(p[1] - 26 - (largos && (i === 1 || i === 2) ? 72 : 0), 470), ropaDe(e, i).ropa, ap0, largos ? 330 : 380); });
    const y = titular(e.texto, t, 168, { tam: 168, ancho: 930 }); if (e.sub) pastilla(e.sub, y + 58, t - .7);
  },
});
/** Sombras, sólidos y manchas de contacto en su orden. */
function ESTA(L0, chars, F) {
  const cuerpo = chars.flat(), gente = chars.map(entero);
  const pisos = L0.filter(s => s.o.piso), otros = L0.filter(s => !s.o.piso), todo = [...otros, ...gente, ...F];
  if (pisos.length) { // sin suelo: la sombra cae sobre cada plataforma, justo después de pintarla
    for (const p of pisos) { const antes = p.o; p.o = { ...antes, luego: () => { const cara = p.caras[ARRIBA].map(i => p.v[i]), Y = cara[0][1], cerca = [...cuerpo, ...otros.filter(s => s.o.s !== 0)].filter(s => Math.abs(s.cen[2] - p.cen[2]) < 7); if (cerca.length) sombra(cerca, Y + .002, .3, [30, 14, 60], cara); } }; }
    dibuja([...pisos, ...todo]);
  } else { sombra([...otros, ...cuerpo], 0); dibuja(todo); }
}

/* ---- mundos: una isla flotante distinta por escenario, con el cartel de letras gigantes ---- */
const RAD = 7; // casillas desde el centro
/** Suelo flotante por columnas; alto(i,j) da la altura (null = vacío) y capa(i,j,h) el color de arriba. */
function terreno(L0, alto, capa, tierra, o = {}) { // une casillas iguales de cada fila en una sola caja: muchas menos caras
  for (let j = -RAD; j <= RAD; j++) for (let i = -RAD; i <= RAD;) { const h = alto(i, j); if (h === null) { i++; continue; } const q = capa(i, j, h); let n = 1; while (i + n <= RAD && n < 5 && alto(i + n, j) === h && capa(i + n, j, h) === q) n++;
    const borde = j === RAD || alto(i, j + 1) === null || i + n > RAD || i === -RAD || alto(i - 1, j) === null || alto(i + n, j) === null || j === -RAD || alto(i, j - 1) === null, fondo = borde ? 1.1 + azar(i * 3 + j * 7 + 50) * 1.6 : .4;
    L0.push(bloque(i + (n - 1) / 2, -fondo, j, n, h + fondo, 1, tierra, { tapa: q, r: 0, canto: o.canto ?? .28, s: h > .5 ? 1 : 0, g: borde ? .35 : 0, cara: o.hierba ? (s, f) => { if (f !== ARRIBA && f !== ABAJO && h >= 0) sobre(s, f, [[0, 1 - .3 / (h + fondo), 1, 1]], o.hierba(i, j, h, q)); } : 0 })); i += n; }
}
const redonda = (r, k = 0) => (i, j) => Math.hypot(i, j) + (azar(i * 5 + j * 11 + k) - .5) * 1.1 <= r;
function islote(L0, x, y, z, r, col, tierra, k, t) { const h = y + Math.sin(t * .8 + k) * .25; L0.push(bloque(x, h, z, r * 2, .5, r * 2, col, { s: 0, r: .1, cerca: .7 }), bloque(x, h - .9, z, r * 1.6, .9, r * 1.6, tierra, { s: 0, r: .1, g: .3, cerca: .7 }), bloque(x + .1, h - 1.7, z, r * .8, .8, r * .8, tierra, { s: 0, r: .1, cerca: .7 })); arbol(L0, x, h + .5, z, k, col); }
const MUNDO = {
  ciudad(L0, t) {
    const via = (i, j) => Math.abs(i) === 3 || j === 1 || j === -4;
    terreno(L0, () => .3, (i, j) => via(i, j) ? "#596078" : "#7ED08A", "#8C6A54");
    for (let i = -6; i <= 6; i++) for (let j = -7; j <= 0; j++) { if (via(i, j) || via(i + 1, j) || (i + 60) % 2 || (j + 60) % 2 === 0 && j !== 0) continue; const q = i * 7 + j * 13 + 300; if (azar(q) < .18) { arbol(L0, i, .3, j, q); continue; } const h = 1.8 + azar(q) * 3.4 + (j < -4 ? 2.2 : 0), col = elige(PARED, q); L0.push(bloque(i + .1, .3, j, 1.75, h, 1.55, col, { r: .04, g: .25, cara: ventanas(3, Math.round(h * 1.5), "#3E5C8E", { k: q, enc: .15 }) }), bloque(i + .1, .3 + h, j, 1.9, .16, 1.7, aclara(rgb(col), .4), { r: .03 })); }
    for (let n = 0; n < 5; n++) { const q = ((azar(n) * 14 + t * (1.6 + azar(n + 5))) % 14) - 7, s = n % 2, x = s ? q : (n % 4 ? 3 : -3) + .2, z = s ? 1.18 : q; L0.push(bloque(x, .36, z, s ? 1.05 : .55, .28, s ? .55 : 1.05, elige([tema.a, "#FF5D5D", tema.clave, "#FFFFFF", tema.b], n), { r: .05 }), bloque(x, .64, z, s ? .55 : .48, .22, s ? .48 : .55, "#2C3553", { r: .04 })); }
    for (const [x, z] of [[-5, 3], [-1.2, 5.6], [1.6, 6], [5.4, 3.4], [6, 5.4], [-6, 5.6], [-4.6, 5]]) arbol(L0, x, .3, z, x * 3 + z + 20);
  },
  isla(L0, t) {
    const dentro = redonda(6.6), H0 = (i, j) => { if (i === -1 && j > 4) return j < 7 ? .2 : null; if (!dentro(i, j)) return null; const m = Math.hypot(i + 2.5, j + 3.5), c0 = Math.max(0, 5.2 - m * 1.35), r = Math.hypot(i, j); return r > 5.3 ? .2 : .5 + Math.round(c0 * 2) / 2; };
    terreno(L0, H0, (i, j, h) => h <= .2 ? "#F2CD88" : h > 4 ? "#FFFFFF" : h > 2.6 ? "#9AA3B5" : (i + j) % 2 ? "#5CC96F" : "#54C067", "#A97C55");
    const agua = { luz: .45, r: .02, s: 0, canto: .3 }; L0.push(bloque(-1, .5, 2, 1, .03, 5, "#3FC3EE", agua), bloque(-1, .2, 5.56, 1, .33, 2.08, "#3FC3EE", agua), bloque(-1, -2.4, 6.66, 1, 2.75, .12, "#7FDDF8", { ...agua, cara: (s, f) => { if (f === FRENTE) sobre(s, f, [0, 1, 2, 3, 4].map(i => { const v = (azar(i) + 1 - t * .9 % 1) % 1; return [.1 + i * .17, Math.max(0, v - .22), .17 + i * .17, v]; }), "#FFFFFF", { luz: 1, a: .7 }); } }));
    for (const [x, z] of [[4.6, 1.2], [3.6, 4.2], [-5.4, 1.6], [-3.6, 4.7], [5.6, -2]]) palmera(L0, x, .3, z, x + z * 3 + 30, t);
    L0.push(bloque(3.2, .5, -2.4, 2, 1.3, 1.7, "#E9C08A", { cara: (s, f) => { if (f === FRENTE) { sobre(s, f, [[.4, 0, .62, .6]], "#7A4B2C"); sobre(s, f, [[.1, .35, .28, .65], [.74, .35, .92, .65]], "#FFE9A0", { luz: 1 }); } } }), prisma(QUIETA, 3.2, 1.8, -2.4, 1.75, 0, 1.1, 4, "#E2574C", { r: .04 }, Math.PI / 4));
    for (const [x, z] of [[2, -5], [4.4, -4.4], [1.4, 3.2]]) arbol(L0, x, .5, z, x + 40);
  },
  torre(L0, t) {
    terreno(L0, (i, j) => redonda(5.8, 3)(i, j) ? .4 : null, (i, j) => (i + j) % 2 ? "#B7A6C9" : "#AC9ABF", "#75608F");
    let y = .4; [[5.4, 2.6], [4.4, 2.4], [3.5, 2.2], [2.6, 2]].forEach(([w, h], n) => { L0.push(bloque(0, y, -2.4, w, h, w, n % 2 ? "#E9D3C4" : "#DCC0B4", { r: .05, g: .3, gc: [100, 50, 120], cara: ventanas(3, 1, "#7A4C70", { k: n * 9, enc: .7, v0: .3 }) }), bloque(0, y + h, -2.4, w + .5, .32, w + .5, "#F4E4D6", { r: .05 }));
      for (let k = 0; k < 4; k++) { const a = n * 1.2 + k / 4 * TAU + .4; L0.push(caja3(QUIETA, Math.cos(a) * (w / 2 + .75), y + h * (.25 + k * .22), -2.4 + Math.sin(a) * (w / 2 + .75), 1.1, .22, .9, [tema.a, tema.clave, tema.b, "#FF5D73"][k], { r: .05 })); } y += h + .32; });
    L0.push(prisma(QUIETA, 0, y, -2.4, 1.9, 0, 3, 4, tema.a, { r: .05 }, Math.PI / 4), bloque(0, y + 2.9, -2.4, .1, 1.3, .1, "#5B4260"), caja3(art(QUIETA, .05, y + 3.8, -2.4, 0, Math.sin(t * 3) * .3), .55, 0, 0, 1.1, .7, .06, tema.clave));
    for (const s of [-1, 1]) L0.push(bloque(s * 4, .4, 1.4, 1.3, 2.4, 1.3, "#DCC0B4", { cara: ventanas(1, 1, "#7A4C70", { enc: 1, v0: .4 }) }), prisma(QUIETA, s * 4, 2.8, 1.4, 1.15, 0, 1.5, 4, "#D8506E", { r: .04 }, Math.PI / 4)); for (const [x, z] of [[-3, 4], [3.2, 4], [-5, -1], [5, -2]]) arbol(L0, x, .4, z, x + 50, "#E07AA0");
  },
  parkour(L0, t) {
    const col = [tema.a, "#FF5D73", tema.clave, "#2FC48D", tema.b, "#FF8A3D"];
    terreno(L0, (i, j) => Math.max(Math.abs(i), Math.abs(j)) <= 4 ? .4 : null, (i, j) => (i + j) % 2 ? "#F3F5FF" : "#DDE4FF", "#8E9BE8");
    for (let n = 0; n < 22; n++) { const a = n * .62 + 1, r = 5.4 + Math.sin(n * 1.3) * .5, y = .4 + n * .42; L0.push(caja3(giro(0, -a, 0, Math.cos(a) * r, y + Math.sin(t * 1.5 + n) * .07, -1 + Math.sin(a) * r * .92), 0, 0, 0, 1.45, .34, 1.45, col[n % 6], { r: .07 })); if (n % 6 === 5) L0.push(bloque(Math.cos(a) * r, y + .2, -1 + Math.sin(a) * r * .92, .1, 1.5, .1, "#FFFFFF"), caja3(giro(0, Math.sin(t * 3 + n) * .3, 0, Math.cos(a) * r + .45, y + 1.4, -1 + Math.sin(a) * r * .92), 0, 0, 0, .85, .5, .06, "#2FC48D")); }
    for (const [x, z, h] of [[-2.6, -2.6, 2.6], [2.6, -2.8, 4], [0, -3.4, 5.4]]) for (let k = 0; k < h; k++) L0.push(bloque(x, .4 + k, z, 1.5 - k * .1, .96, 1.5 - k * .1, col[(k + Math.round(x + 6)) % 6], { r: .07 }));
    L0.push(caja3(giro(0, t * 1.8, 0, 0, 1.05, 2.2), 0, 0, 0, 5.4, .3, .3, "#FF3B52", { luz: .4 }), bloque(0, .4, 2.2, .5, .46, .5, "#3A3F60"));
  },
  noche(L0, t) {
    const via = (i, j) => Math.abs(i) === 3 || j === 1 || j === -4;
    terreno(L0, () => .3, (i, j) => via(i, j) ? "#272E48" : "#3B4566", "#2A2F4C");
    for (let i = -6; i <= 6; i++) for (let j = -7; j <= 0; j++) { if (via(i, j) || via(i + 1, j) || (i + 60) % 2 || (j + 60) % 2 === 0 && j !== 0) continue; const q = i * 7 + j * 13 + 300, h = 2.4 + azar(q) * 4 + (j < -4 ? 2.6 : 0), neon = [tema.clave, tema.a, tema.b][(i + 60) % 3]; L0.push(bloque(i + .1, .3, j, 1.75, h, 1.55, elige(["#303A60", "#3A4070", "#2B3558"], q), { r: .04, cara: ventanas(3, Math.round(h * 1.5), "#1A2038", { k: q, enc: .5, col2: "#FFD98A" }) }), bloque(i + .1, .3 + h, j, 1.86, .13, 1.66, neon, { luz: 1, r: .03, s: 0 })); if (azar(q + 2) > .6) L0.push(bloque(i, .43 + h, j, .1, 1.3, .1, "#5B668F")); }
    for (let n = 0; n < 6; n++) { const q = ((azar(n) * 14 + t * (1.8 + azar(n + 5))) % 14) - 7, s = n % 2, x = s ? q : (n % 4 ? 3 : -3) + .2, z = s ? 1.18 : q; L0.push(bloque(x, .36, z, s ? 1.05 : .5, .34, s ? .5 : 1.05, "#141A30", { r: .05 }), bloque(s ? x + .56 : x, .42, s ? z : z + .56, s ? .08 : .42, .16, s ? .42 : .08, "#FFF3C4", { luz: 1, s: 0 })); }
    for (const [x, z] of [[-5, 3], [5.4, 3.4], [-6, 5.6], [6, 5.6], [0, 6]]) L0.push(bloque(x, .3, z, .12, 1.6, .12, "#59648C"), bloque(x, 1.9, z, .4, .3, .4, "#FFF0B0", { luz: 1, s: 0, luego: s => { const p = enPantalla(s.cen); if (p) con(() => { c.globalCompositeOperation = "lighter"; brillo(p[0], p[1], 1.6 * p[3], tema.clave, .5); }); } }));
  },
  arena(L0, t) {
    terreno(L0, (i, j) => { const r = Math.max(Math.abs(i), Math.abs(j)); return r <= 3 ? .3 : r <= 6 ? (j > 2 && Math.abs(i) < 4 ? .3 : .5 + (r - 3) * .8) : null; }, (i, j) => { const r = Math.max(Math.abs(i), Math.abs(j)); return r <= 3 || (j > 2 && Math.abs(i) < 4) ? ((i + j) % 2 ? "#7A63DB" : "#6C55CF") : r % 2 ? "#4B3AA6" : "#56449F"; }, "#3A2A80");
    for (let j = -6; j <= 4; j++) for (let i = -6; i <= 6; i++) { const r = Math.max(Math.abs(i), Math.abs(j)); if (r < 4 || (j > 2 && Math.abs(i) < 4)) continue; const q = i * 17 + j * 5 + 300; if (azar(q) < .22) continue; const y = .5 + (r - 3) * .8 + Math.max(0, Math.sin(t * 9 + q)) * .16; L0.push(bloque(i, y, j, .5, .72, .46, elige([tema.b, tema.clave, "#FF5D73", "#FFFFFF", "#3DDC84", tema.a], q), { s: 0, r: .05, cara: (s, f) => { if (f !== ABAJO && f !== ARRIBA) sobre(s, f, [[0, .52, 1, 1]], elige(PIEL, q + 1)); } })); }
    L0.push(bloque(0, .3, -.4, 3, .3, 3, "#F1F3FF", { r: .06 }), bloque(0, .6, -.4, 2.2, .3, 2.2, tema.clave, { r: .06 }));
    for (const s of [-1, 1]) for (const z of [-6, 5]) L0.push(bloque(s * 6.4, 0, z, .35, 7, .35, "#6A5AD0", { s: 0 }), bloque(s * 6.2, 7, z, 1.1, .7, 1, "#FFFFFF", { luz: 1, s: 0, luego: S => { const p = enPantalla(S.cen); if (p) con(() => { c.globalCompositeOperation = "lighter"; brillo(p[0], p[1], 3 * p[3], "#FFFFFF", .5); }); } }));
  },
};
Object.assign(ESCENA3, {
  /** Vuelo sobre una isla de bloques hasta quedar delante del cartel. */
  mundo(e, t, d) {
    const E = TEATRO[e.escenario], v = sale(P(t, 0, Math.min(2.6, d * .62))), q = P(t, 0, d), a = mez(-1.5, -.16, v) + .3 * q, R = mez(34, 24.5, v), h = mez(21, 9.5, v) - q * 1.2, oj = [Math.sin(a) * R, h, Math.cos(a) * R], cy = guion.subs ? 930 : 1090;
    luces({ ...E.luz(), n0: 34, n1: 110 }); camara(oj, [0, mez(1.5, 4.3, v), 0], 1330, cy); E.fondo(t, true);
    const col = { torre: "#FFD6CC", noche: hex(mc(L.nie, "#8FA0DA", .35)), arena: hex(mc(L.nie, "#FFFFFF", .25)) }[e.escenario] ?? "#FFFFFF", N0 = []; for (let i = 0; i < 7; i++) { const g = i / 7 * TAU + t * .03 + .3; nube(N0, Math.sin(g) * (15 + azar(i) * 10), -7 - azar(i + 3) * 5, Math.cos(g) * (15 + azar(i) * 10), 1.2 + azar(i + 1) * .8, i, col, .8); } for (let i = 0; i < 4; i++) nube(N0, -18 + i * 12 + t * .4, 9 + azar(i) * 6, -26 - azar(i + 2) * 8, 1.1, i + 20, col, .7); dibuja(N0);
    const verde = { torre: "#D98BB0", noche: "#4E5C8C", arena: tema.a, parkour: "#2FC48D" }[e.escenario] ?? "#5CC96F", tierra = { torre: "#75608F", noche: "#2A2F4C", arena: "#3A2A80", parkour: "#8E9BE8" }[e.escenario] ?? "#A97C55", F = [], L0 = []; islote(F, -11.5, 2.5, -7, 1.6, verde, tierra, 3, t); islote(F, 12, -.5, -5, 1.9, verde, tierra, 5, t); islote(F, 9.5, 6.5, -13, 1.3, verde, tierra, 8, t); dibuja(F);
    MUNDO[e.escenario](L0, t); const suel = L0.filter(s => s.o.s === 0 || s.cen[1] < .6), cosas = L0.filter(s => !suel.includes(s)); dibuja(suel.filter(s => s.o.tapa)); sombra(cosas, .42, .26, [20, 14, 60], [[-7.5, .42, -7.5], [7.5, .42, -7.5], [7.5, .42, 7.5], [-7.5, .42, 7.5]]); dibuja(L0.filter(s => !(s.o.tapa && suel.includes(s))));
    // el cartel gira un poco hacia la cámara: se lee durante casi todo el vuelo
    const ls = parte(e.texto.replaceAll("**", "").replaceAll("\\n", "\n"), 8), Q = ls.map(reparte), tam = Math.min(ls.length > 1 ? 3.6 : 4.2, 14.4 / Math.max(...Q.map(r => r.w))), al = tam * 1.06, base = 8.6 + Math.sin(t * 1.4) * .12, G = giro(-.1, a * .62, 0, 0, base, 1.5), m = [MATERIA.juguete("#FFFFFF", hex(mc(tema.a, "#140A3C", .35))), MATERIA.juguete(tema.clave, hex(mc(tema.clave, "#7A2A00", .6)))], J = []; let n = 0;
    ls.forEach((l, i) => Q[i].l.forEach(g => { const k = n++; if (g.ch === " ") return; const z = muelle(P(t, .15 + k * .035, .75 + k * .035)); if (z <= 0) return; J.push([g.ch, art(art(G, (g.x + g.an / 2) * tam, (ls.length - 1 - i) * al, 0, 0, 0, 0, tam * z), -g.an / 2, 0, 0), m[ls.length > 1 ? i % 2 : 1]]); }));
    J.sort((p, r) => Math.hypot(...resta([r[1][3], r[1][7], r[1][11]], oj)) - Math.hypot(...resta([p[1][3], p[1][7], p[1][11]], oj)));
    const px = tam * K.foco / R; for (const [ch, M] of J) volumen(ch, M, .42, m[0], { filo: "rgba(10,6,30,.85)", gordo: px * .05, soloFilo: 1 }); for (const [ch, M, x] of J) volumen(ch, M, .42, x);
    if (e.sub) { const p = enPantalla([0, base + ls.length * al, 1.5]); pastilla(e.sub, p[1] > 270 ? p[1] - 70 : guion.subs ? 1440 : 1570, t - 1.2, 50); }
  },
});

/* ---- escenas de estudio: cubo, podio y carta ---- */
const VIVOS = () => [tema.a, tema.b, tema.clave, "#FF5D73", "#2FC48D", "#FF8A3D"], tinta = q => fuerza(q) > .56 ? "#15102B" : "#FFFFFF";
/** Matriz de una cara: (0,0) abajo a la izquierda, (1,1) arriba a la derecha. */
const deCara = (s, f, sale = .01) => { const o = enCara(s, f, 0, 0, sale), a = resta(enCara(s, f, 1, 0, sale), o), b = resta(enCara(s, f, 0, 1, sale), o), n = s.n[f]; return [a[0], b[0], n[0], o[0], a[1], b[1], n[1], o[1], a[2], b[2], n[2], o[2]]; };
/** Texto en varias líneas centrado en (x,y) de una cara; 'as' = ancho/alto de la cara. */
function rotuloCara(M, txt, x, y, ancho, alto, col, o = {}) {
  const ls = Array.isArray(txt) ? txt : parte(txt, o.max ?? 10), as = o.as ?? 1, R = ls.map(reparte), tam = Math.min(o.tam ?? 9, ancho * as / Math.max(...R.map(r => r.w)), alto / ls.length / 1.12), q = por(M, [1 / as, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]);
  const pon = (dx, dy, estilo) => { c.beginPath(); ls.forEach((l, i) => escribe(q, l, tam, (o.izq ? x * as + R[i].w * tam / 2 : o.der ? x * as - R[i].w * tam / 2 : x * as) + dx, y + ((ls.length - 1) / 2 - i) * tam * 1.12 - tam * .36 + dy)); c.fillStyle = estilo; c.fill("evenodd"); };
  if (o.sombra !== 0) pon(tam * .03, -tam * .05, "rgba(8,4,24,.35)"); pon(0, 0, col); return tam;
}
function encabeza(e, t) { const ls = parte(e.texto.replaceAll("\\n", "\n"), 15), n = ls.length; return texto(ls.join("\n"), n > 1 ? 292 : 380, n > 2 ? 100 : 118, t, { ancho: 920 }); }
function pisoEstudio(t, pared, Y, col, luzPie = .5, x = 0, z = 0) { suelo(Y, hex(mc(tema.fondo, col, .16))); muro(t, { ...pared, piso: Y }); con(() => { c.lineWidth = 2; for (let i = -6; i <= 6; i++) { const p = enPantalla([i * 2.5 + 1.25, Y, -7.4]), q = enPantalla([i * 2.5 + 1.25, Y, 10]); if (p && q) { c.strokeStyle = rgba(hex(mc(tema.fondo, col, .5)), .28); c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke(); } } for (let k = -3; k <= 3; k++) { const p = enPantalla([-20, Y, k * 2.5]), q = enPantalla([20, Y, k * 2.5]); if (p && q) { c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke(); } } const p = enPantalla([x, Y, z]); c.globalCompositeOperation = "lighter"; c.translate(p[0], p[1]); c.scale(1, .22); brillo(0, 0, 760, col, luzPie); }); }
const LUZ_ESTUDIO = () => ({ sol: [-.45, .74, .62], solC: [.72, .68, .62], amb: [.46, .46, .56], nie: hex(oscuro(tema.fondo, .2)), n0: 26, n1: 64 });
function onda(Y, x, z, r, a, col) { if (a <= 0) return; const p = []; for (let i = 0; i < 40; i++) p.push([x + Math.cos(i / 40 * TAU) * r, Y, z + Math.sin(i / 40 * TAU) * r]); con(() => { c.globalCompositeOperation = "lighter"; c.beginPath(); traza(p); for (const [w, k] of [[26, .2], [7, .9]]) { c.lineWidth = w * a; c.strokeStyle = rgba(col, a * k); c.stroke(); } }); }

function corona(M, s = 1) { const L0 = [], o = { r: .03, luz: .18 }; for (let i = 0; i < 10; i++) { const a = i / 10 * TAU, m = art(M, Math.cos(a) * .92 * s, 0, -Math.sin(a) * .92 * s, 0, a + Math.PI / 2); L0.push(caja3(m, 0, .22 * s, 0, .6 * s, .44 * s, .14 * s, "#FFC52E", o)); if (i % 2 === 0) { L0.push(caja3(m, 0, .68 * s, 0, .26 * s, .5 * s, .14 * s, "#FFD04A", o), caja3(m, 0, 1.03 * s, 0, .24 * s, .24 * s, .24 * s, i % 4 ? "#FF4D6A" : "#35C8FF", { r: .04, luz: .5 })); } else L0.push(caja3(m, 0, .54 * s, 0, .22 * s, .22 * s, .13 * s, "#FFD867", o)); } return L0; }
const OBJETO = {
  gema: (M, q) => [prisma(M, 0, -1.25, 0, .02, 1.15, 1.35, 8, q, { luz: .55, r: .03, canto: 1 }), prisma(M, 0, .1, 0, 1.15, .66, .55, 8, hex(aclara(rgb(q), .35)), { luz: .6, r: .03, canto: .9 })],
  corona: M => corona(art(M, 0, -.55, 0, .22, 0, 0), 1.15),
  espada: (M, q) => { const m = art(M, 0, -.1, 0, 0, 0, -.7); return [caja3(m, 0, .72, 0, .36, 2.0, .13, "#E8F0FF", { r: .03, canto: 1 }), caja3(m, 0, 1.84, 0, .2, .24, .12, "#FFFFFF", { r: .05 }), caja3(m, 0, -.36, 0, 1.2, .2, .3, q, { r: .05, luz: .2 }), caja3(m, 0, -.78, 0, .2, .62, .2, "#6B4530", { r: .03 }), caja3(m, 0, -1.2, 0, .34, .24, .34, q, { r: .06, luz: .3 })]; },
  cofre: (M, q, t) => { const ab = -.32 - .1 * Math.sin(t * 2.2), T0 = art(M, 0, .12, -.6, ab), h = { r: .04 }; return [caja3(M, 0, -.42, 0, 2, 1.04, 1.24, "#A0673C", { ...h, cara: (s, f) => { if (f === FRENTE) sobre(s, f, [[0, .46, 1, .52]], "#7E4D2A"); } }), ...[-.72, .72].map(x => caja3(M, x, -.42, .02, .2, 1.1, 1.32, "#59627C", h)), caja3(M, 0, .24, .1, 1.7, .26, .9, "#FFE27A", { luz: 1, r: .01, canto: 0 }), caja3(T0, 0, .27, .62, 2.06, .48, 1.3, "#B4784A", h), ...[-.72, .72].map(x => caja3(T0, x, .28, .63, .2, .58, 1.38, "#6A7492", h)), caja3(M, 0, -.12, .68, .36, .42, .12, q, { ...h, luz: .3 })]; },
  personaje: (M, q, t) => muneco(art(M, 0, -1.75, 0, 0, 0, 0, .82), { ropa: q, ropa2: "#F4F6FD", piel: PIEL[0], pelo: PELO[0], pant: PANT[0], tipo: 2 }, POSE.saluda(t, 0), t, 0),
};
const RAREZA = { comun: ["#8FA3C4", "#4A5A7C", "COMÚN", "cofre"], raro: ["#3D9BFF", "#1547B8", "RARO", "espada"], epico: ["#B45CFF", "#5A1FB8", "ÉPICO", "gema"], legendario: ["#FFB92E", "#C2570C", "LEGENDARIO", "corona"] };
const METAL = [["#FFD24A", "#B97908"], ["#DCE4F2", "#7D8AA6"], ["#E59A62", "#8F4B1E"]];

Object.assign(ESCENA3, {
  /** Un cubo que salta y enseña una idea en cada cara. */
  cubo(e, t, d) {
    const n = e.items.length, V = VIVOS(), t0 = .85, D = (d - t0 - .15) / n, pos0 = lim((t - t0) / D, 0, n - 1 + .001), i0 = Math.min(n - 1, Math.floor(pos0)), fr = pos0 - i0, giraS = Math.min(.5, D * .45), g = i0 < n - 1 ? P(t - t0 - i0 * D, D - giraS, D) : 0, pos = i0 + ambos(g), salto = Math.sin(Math.PI * g), cae = P(t, .12, .85), ult = t < t0 ? .5 : i0 && fr * D < .6 ? 0 : 9;
    const toca = t < t0 ? t - .4 : t - t0 - i0 * D, choque = i0 || t < t0 + .3 ? Math.exp(-Math.max(0, toca) * 9) * (toca > 0 && !g ? 1 : 0) : 0, col = V[i0 % 6], S = 5.7, Y = -3.1, z = guion.subs ? 890 : 1030;
    luces(LUZ_ESTUDIO()); camara([Math.sin(t * .45) * .8, 4.4 + Math.sin(t * 88) * .05 * choque, 16.5], [0, Math.cos(t * 79) * .06 * choque, 0], 1640, z);
    pisoEstudio(t, { a: col, b: tema.a, z: -9, alto: 8, luzY: 1 }, Y, col, .5);
    const y = (1 - bote(cae)) * 11 + salto * 1.5, sq = 1 - .13 * choque, A = giro(salto * -.12, -pos * Math.PI / 2 - .36 + (1 - sale(cae)) * -2.4 + Math.sin(t * 1.1) * .05, 0, 0, Y + S / 2 * sq + y, 0, 1 + (1 - sq) * .5, sq, 1 + (1 - sq) * .5);
    const caras = [FRENTE, DER, ATRAS, IZQ], cubo = caja3(A, 0, 0, 0, S, S, S, hex(mc(tema.fondo, col, .3)), { r: .16, canto: .5, cara: (s, f) => {
      const h = caras.indexOf(f); if (h < 0) { if (f === ARRIBA) { sobre(s, f, [[.06, .06, .94, .94, .07]], hex(mc(tema.fondo, col, .55))); sobre(s, f, [[.4, .4, .6, .6, .05]], col, { luz: .5 }); } return; }
      const j = h + 4 * Math.round((pos - h) / 4), M = deCara(s, f); if (j < 0 || j >= n) { sobre(s, f, [[.06, .06, .94, .94, .07]], hex(mc(tema.fondo, col, .5))); return; }
      const q = V[j % 6], it = /^(\w+)\s*:\s*(.+)$/.exec(e.items[j]), ic = it && ICONO[it[1].toLowerCase()] ? it[1].toLowerCase() : null, txt = ic ? it[2] : e.items[j], ti = tinta(q);
      sobre(s, f, [[.05, .05, .95, .95, .08]], hex(oscuro(rgb(q), .2)), { luz: .3 }); sobre(s, f, [[.065, .08, .935, .95, .075]], q, { luz: .35 });
      con(() => { c.beginPath(); traza([[.065, .52], [.935, .72], [.935, .95], [.065, .95]].map(k => enCara(s, f, ...k, .005))); c.fillStyle = "rgba(255,255,255,.09)"; c.fill(); });
      if (ic) { c.beginPath(); for (const l of figura(ic)) traza(l.map(([x, y]) => ap(M, .5 + x * .4, .66 + y * .4, 0))); c.fillStyle = ti; c.fill("evenodd"); }
      rotuloCara(M, txt, .5, ic ? .28 : .5, .78, ic ? .3 : .56, ti, { max: txt.length > 14 ? 11 : 9, tam: ic ? .17 : .24 });
      const nn = String(j + 1); rotuloCara(M, [nn], .13, .87, .1, .1, ti === "#FFFFFF" ? "rgba(255,255,255,.75)" : "rgba(20,14,40,.7)", { izq: 1, tam: .085, sombra: 0 });
    } });
    sombra([cubo], Y, .5, [4, 2, 14]); contacto(0, Y, 0, 4.6, .55 * (1 - lim(y / 6))); onda(Y, 0, 0, 3.4 + toca * 9, toca > 0 && !g ? .8 * (1 - toca * 1.9) : 0, col);
    const F = []; for (let i = 0; i < 9; i++) { const a = i / 9 * TAU + t * .22, r = 5.8 + azar(i) * 1.8, s = .3 + azar(i + 3) * .5; F.push(caja3(giro(t * .8 + i, t * .6 + i * 2, 0, Math.cos(a) * r, 1.9 + Math.sin(t * 1.1 + i * 2) * .8 + (azar(i + 6) - .4) * 5, Math.sin(a) * 1.4 - 5.6), 0, 0, 0, s, s, s, V[i % 6], { r: .05, luz: .25 })); }
    trozos(F, t - .42, 14, 0, 0, 2.9, V, .9); for (const s of F) if (s.o.canto === 0) { s.v.forEach(p => p[1] += Y); s.cen[1] += Y; s.d = s.n.map((k, i) => punto(k, s.v[s.caras[i][0]])); }
    dibuja([...F, cubo]); polvo(t, 24, [col, "#FFFFFF"], 400, 1450);
    encabeza(e, t); const yp = guion.subs ? 1420 : 1580, a = P(t, .8, 1.1); for (let i = 0; i < n; i++) { const on = 1 - lim(Math.abs(pos - i)), w = mez(18, 62, on); let x = CX; for (let j = 0; j < n; j++) { const wj = mez(18, 62, 1 - lim(Math.abs(pos - j))); if (j < i) x += wj + 16; x -= (wj + 16) / 2; } caja(x + 8, yp - 9, w, 18, 9); c.fillStyle = rgba(on > .5 ? V[i % 6] : "#FFFFFF", a * mez(.35, 1, on)); c.fill(); }
  },
  /** Podio para dos o tres; con cuatro o cinco, listones apilados. Entran del último al primero. */
  ranking3d(e, t, d) {
    const n = e.items.length, it = e.items.map(x => x.split("|").map(q => q.trim())), podio = n < 4, V = [tema.clave, tema.a, tema.b, "#FF5D73", "#2FC48D"], paso = Math.min(.42, (d - 1.7) / n), entra1 = i => .3 + (n - 1 - i) * paso, fin = entra1(0) + .45, golpe = [...Array(n).keys()].reduce((s, i) => s + (t > entra1(i) + .22 ? Math.exp(-(t - entra1(i) - .22) * 12) * (i ? .5 : 1.3) : 0), 0);
    const cy = podio ? (guion.subs ? 1010 : 1150) : guion.subs ? 960 : 1060, sw = Math.sin((t - .4) * .75), L0 = [], num = []; luces(LUZ_ESTUDIO());
    camara([sw * 2.6, podio ? 5.4 : 2.6, 17 + Math.sin(t * 90) * .05 * golpe], [0, (podio ? 3 : 0) + Math.cos(t * 83) * .06 * golpe, 0], podio ? 1760 : 1700, cy);
    const Y = podio ? 0 : -5.4; pisoEstudio(t, { a: tema.a, b: tema.clave, z: -9, alto: podio ? 7 : 8, luzY: podio ? 5 : 1 }, Y, tema.clave, .4 * P(t, fin - .4, fin)); for (const s of [-1, 1]) haz(s * 7, 15, -7, -s * .55 + Math.sin(t * .8 + s) * .18, -.95, 22, 2.6, s > 0 ? tema.b : tema.clave, .3 * P(t, .2, .8));
    if (podio) {
      const X = n === 2 ? [1.75, -1.75] : [0, -3.05, 3.05], H1 = [5.4, 4.1, 3.2];
      it.forEach(([nom, dato], i) => { const p = P(t, entra1(i), entra1(i) + .6), k = p <= 0 ? 0 : Math.max(0, mez(0, 1, muelle(p))); if (k <= .01) return; const h = H1[i] * k, w = 2.95, m = METAL[i], base = i ? hex(mc(tema.a, "#14102E", .45)) : hex(mc(tema.a, "#14102E", .15));
        L0.push(caja3(QUIETA, X[i], h / 2, i ? 0 : -.1, w, h, 2.7, base, { r: .09, tapa: m[0], g: .3, lustre: 0, cara: (s, f) => { if (f !== FRENTE) return; const as = w / Math.max(h, .1), M = deCara(s, f); sobre(s, f, [[0, 1 - .22 / h, 1, 1 - .1 / h]], m[0], { luz: .5 }); const a = P(t, entra1(i) + .3, entra1(i) + .55); if (a <= 0) return; con(() => { c.globalAlpha *= a; const nl = parte(nom, 9), alza = i ? 0 : .62, hn = ((dato ? .95 : 1.35) + alza) / h; rotuloCara(M, nl, .5, ((dato ? 1.16 : .86) + alza * .6) / h, .88, hn, "#FFFFFF", { as, tam: .66 / h }); if (dato) rotuloCara(M, [dato], .5, .38 / h, .86, .56 / h, m[0], { as, tam: .5 / h }); }); } }));
        { const z = i ? 1.62 : 2.2; num.push([String(i + 1), art(QUIETA, X[i], h - .36 - z * .8, (i ? 0 : -.1) + 1.35 + .16, 0, 0, 0, z), m]); }
        if (!i) { const q = muelle(P(t, fin - .1, fin + .45)); if (q > 0) corona(giro(.08, t * 1.1, 0, 0, h + .35 + (1 - q) * 3 + Math.sin(t * 2.2) * .08, -.1), 1.12 * Math.max(.01, q)).forEach(s => L0.push(s)); } });
      sombra(L0, 0, .45, [4, 2, 14]); dibuja(L0); for (const [ch, M, m] of num) { const a = reparte(ch).w; volumen(ch, art(M, -a / 2, 0, 0), .2, { ...MATERIA.oro(), ...(m === METAL[0] ? {} : { frente: [[0, "#FFFFFF"], [.45, m[0]], [.55, m[1]], [1, hex(aclara(rgb(m[0]), .3))]], lado: m[1], hondo: hex(oscuro(rgb(m[1]), .5)), bisel: [m[1], "#FFFFFF"] }) }); }
    } else {
      const sep = Math.min(1.95, 8.6 / n), G = giro(0, .3 - sw * .16, 0, 0, 0, 0), orden = [...Array(n).keys()].reverse();
      const pzs = orden.map(i => { const p = P(t, entra1(i), entra1(i) + .55); if (p <= 0) return null; const k = sale(p), ex = i ? 0 : 1, w = 8.1 - i * .5, y = ((n - 1) / 2 - i) * sep + (i ? 0 : .18), h = sep * .8 * (ex ? 1.14 : 1), m = art(G, (i % 2 ? 1 : -1) * (1 - k) * 13, y, ex * .5, (1 - k) * 1.6, 0, 0), q = i < 3 ? METAL[i] : [V[i], hex(oscuro(rgb(V[i]), .4))], x0 = -4.3, [nom, dato] = it[i];
        const cuerpo = i ? hex(mc(tema.a, "#120E2A", .42 + i * .05)) : tema.clave, ti = i ? "#FFFFFF" : tinta(tema.clave), li = caja3(m, x0 + h + .12 + (w - h) / 2, 0, 0, w - h, h * .9, 1.3, cuerpo, { r: .08, lustre: 1, cara: (s, f) => { if (f !== FRENTE) return; const as = (w - h) / (h * .9), M = deCara(s, f); if (i) sobre(s, f, [[0, 0, 1, .07]], q[0], { luz: .5 }); const wd = dato ? .3 : 0; rotuloCara(M, [nom], .045, .52, .91 - wd, .62, ti, { as, izq: 1, tam: .44 }); if (dato) rotuloCara(M, [dato], .955, .52, wd - .03, .5, i ? tema.clave : ti, { as, der: 1, tam: .36 }); } }), nu = caja3(m, x0 + h / 2, 0, .12, h, h, 1.5, q[0], { r: .1, lustre: 1, cara: (s, f) => { if (f === FRENTE) rotuloCara(deCara(s, f), [String(i + 1)], .5, .52, .8, .8, "#1A1230", { tam: .74 }); } });
        return [li, nu]; }).filter(Boolean); dibuja(pzs.flat());
      if (t > entra1(0)) { const q = muelle(P(t, fin - .1, fin + .4)); if (q > 0) { const y = ((n - 1) / 2) * sep + .18; dibuja(corona(art(G, 3.6, y + sep * .55 + (1 - q) * 3, .5, .1, t * 1.1, -.12), .8 * Math.max(.01, q))); } }
    }
    confeti(t - fin + .1, 80, 1 - P(t, d - .3, d) * .2); polvo(t, 20, [tema.clave, "#FFFFFF"], 400, 1450); encabeza(e, t);
  },
  /** Tarjeta de objeto que gira, con marco de su rareza y un destello que la cruza. */
  carta(e, t, d, papel) {
    const [q, os, rot, ob0] = RAREZA[e.rareza], ob = e.objeto ?? ob0, en = sale(P(t, 0, 1.25)), cy = guion.subs ? 800 : e.sub ? 880 : 940, w = 5.5, h = 7.9, lege = e.rareza === "legendario", sw = Math.sin((t - 1.2) * 1.25) * .32 * P(t, .9, 1.7), ry = (1 - en) * -8.2 + sw, op = P(t, .1, .7);
    luces({ ...LUZ_ESTUDIO(), n0: 40, n1: 90 }); camara([0, .5, 14.6], [0, 0, 0], 1700, cy); if (papel) { c.fillStyle = tema.fondo; c.fillRect(-60, -60, W + 120, H + 120); }
    con(() => { c.globalCompositeOperation = "lighter"; brillo(CX, cy, 1050, q, .5 * op); c.translate(CX, cy); c.rotate(t * .14); for (let i = 0; i < 18; i++) { const a = i / 18 * TAU, z = .06 + .05 * azar(i), g = c.createLinearGradient(0, 0, Math.cos(a) * 1250, Math.sin(a) * 1250); g.addColorStop(.1, rgba(q, 0)); g.addColorStop(.36, rgba(q, (lege ? .34 : .2) * op)); g.addColorStop(1, rgba(q, 0)); c.fillStyle = g; c.beginPath(); c.moveTo(0, 0); c.lineTo(Math.cos(a - z) * 1300, Math.sin(a - z) * 1300); c.lineTo(Math.cos(a + z) * 1300, Math.sin(a + z) * 1300); c.fill(); } });
    const F = [], A0 = []; for (let i = 0; i < 16; i++) { const a = i / 16 * TAU + t * (.16 + .1 * azar(i)), x = Math.cos(a) * (4.9 + azar(i + 3) * 2), r = 1, s = (.16 + azar(i + 5) * .4) * op, z = Math.sin(a) * 4 - .5; if (z > -.6 && Math.abs(x) < 3.9) continue; (z > 1.6 ? A0 : F).push(caja3(giro(t + i, t * .7 + i, 0, x, (azar(i + 8) - .5) * 13 + Math.sin(t + i) * .4, z), 0, 0, 0, s, s, s, i % 3 ? q : os, { r: .05, luz: .4 })); } dibuja(F);
    const G = giro(.02 + Math.sin(t * .9) * .05, ry, (1 - en) * .35, 0, (1 - en) * -7 + Math.sin(t * 1.5) * .12, 0, mez(.35, 1, en)), as = w / h, ma = "#140F2C";
    const placa = caja3(G, 0, 0, 0, w, h, .34, q, { r: .14, canto: .9, luz: .25, cara: (s, f) => {
      const R = (u0, v0, u1, v1, r, co, o) => sobre(s, f, [[u0, v0, u1, v1, r, r * as]], co, o);
      if (f === ATRAS) { R(.05, .035, .95, .965, .06, ma, { luz: .5 }); const k = []; for (let i = 0; i < 5; i++) for (let j = 0; j < 7; j++) if ((i + j) % 2 === 0) k.push([.14 + i * .15, .1 + j * .117, .26 + i * .15, .19 + j * .117, .02]); sobre(s, f, k, os, { luz: .5 }); return; } if (f !== FRENTE) return;
      const M = deCara(s, f); R(.045, .032, .955, .968, .06, ma, { luz: .6 }); // interior oscuro y ventana con luz
      const p0 = enPantalla(enCara(s, f, .5, .7)), pr = 380 * mez(.35, 1, en); con(() => { c.beginPath(); traza([[.085, .43], [.915, .43], [.915, .94], [.085, .94]].map(z => enCara(s, f, ...z, .004))); c.clip(); c.fillStyle = css(rgb(os)); c.fill(); const g = c.createRadialGradient(p0[0], p0[1], 10, p0[0], p0[1], pr); g.addColorStop(0, css(aclara(rgb(q), .55))); g.addColorStop(.5, css(rgb(q))); g.addColorStop(1, css(rgb(os))); c.fillStyle = g; c.fill(); c.fillStyle = "rgba(255,255,255,.12)"; for (let i = 0; i < 12; i++) { const a = i / 12 * TAU + t * .3; c.beginPath(); traza([[.5, .69], [.5 + Math.cos(a) * .8, .69 + Math.sin(a) * .8 * as], [.5 + Math.cos(a + .26) * .8, .69 + Math.sin(a + .26) * .8 * as]].map(z => enCara(s, f, ...z, .004))); c.fill(); } });
      R(.2, .385, .8, .465, .055, q, { luz: .7 }); rotuloCara(M, [rot], .5, .426, .52, .045, tinta(q), { as, sombra: 0, tam: .046 });
      const nl = parte(e.nombre, 11); rotuloCara(M, nl, .5, e.precio ? .285 : .21, .84, (nl.length > 1 ? .17 : .13) * (e.precio ? 1 : 1.35), "#FFFFFF", { as, tam: e.precio ? .1 : .13 });
      if (e.precio) { R(.17, .062, .83, .165, .06, tema.clave, { luz: .8 }); const L1 = reparte(e.precio).w * .058 / as, x = .5 - L1 / 2 + .05, cx = x - .075; const mon = (r, co) => { c.beginPath(); const z = []; for (let i = 0; i < 24; i++) z.push(enCara(s, f, cx + Math.cos(i / 24 * TAU) * r, .114 + Math.sin(i / 24 * TAU) * r * as, .01)); traza(z); c.fillStyle = co; c.fill(); }; mon(.047, "#7A3E00"); mon(.039, "#FFF1B8"); mon(.02, "#C77A0A"); rotuloCara(M, [e.precio], x, .114, .58, .07, "#1D1233", { as, izq: 1, sombra: 0, tam: .058 }); }
      const cr = P(t, 1.5, 2.3); for (const [x0, a] of [[cr, .3], [cr - .16, .13]]) if (cr > 0 && cr < 1) { const u = x0 * 1.6 - .3; con(() => { c.beginPath(); traza([[0, 0], [1, 0], [1, 1], [0, 1]].map(z => enCara(s, f, ...z, .01))); c.clip(); c.globalCompositeOperation = "lighter"; c.beginPath(); traza([[u, 0], [u + .13, 0], [u + .33, 1], [u + .2, 1]].map(z => enCara(s, f, ...z, .01))); c.fillStyle = `rgba(255,255,255,${a})`; c.fill(); }); }
    } }); dibuja([placa]);
    if (punto(placa.n[FRENTE], K.ojo) > placa.d[FRENTE] && en > .5) { const k = muelle(P(t, .7, 1.3)); if (k > 0) dibuja((ob === "personaje" ? l => [entero(l)] : l => l)(OBJETO[ob](art(G, 0, 1.58 + Math.sin(t * 2) * .07, 1.15, 0, ob === "personaje" ? -sw * .6 : ob === "espada" ? Math.sin(t * 1.4) * .5 : t * 1.1, 0, (ob === "personaje" ? .92 : 1.02) * Math.max(.01, k)), q === "#FFB92E" ? "#FF4D6A" : q, t))); }
    dibuja(A0); for (let i = 0; i < (lege ? 5 : 3); i++) { const T1 = 1.3 + i * .53, k = (t - T1) % 2.4; if (t > T1 && k < .55) { const p = enPantalla(ap(G, (azar(i + Math.floor((t - T1) / 2.4) * 5) - .5) * w, (azar(i + 9) - .1) * h * .45, .3)); if (p) chispa(p[0], p[1], 110 * Math.sin(k / .55 * Math.PI), Math.sin(k / .55 * Math.PI), q); } }
    polvo(t, 34, [q, "#FFFFFF"], 300, 1480); if (e.sub) texto(parte(e.sub, 28).join("\n"), cy + 610, 60, t - 1.1, { peso: 700, color: "#F1F2FB" });
  },
});
// Estas escenas traen su propio decorado oscuro o de color: los textos no se adaptan al fondo claro que tenga el vídeo.
for (const [k, f] of Object.entries(ESCENA3)) ESCENA[k] = (e, t, d) => { const antes = claro; claro = false; try { f(e, t, d, antes); } finally { claro = antes; } };
})();
