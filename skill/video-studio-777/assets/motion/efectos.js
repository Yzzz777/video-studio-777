// Efectos por escena y transiciones de Video Studio 777. Trabajan sobre el cuadro ya dibujado, antes de los subtítulos.
"use strict";
const copias = {};
/** Copia del cuadro en píxeles, para poder moverlo, partirlo o teñirlo. */
function copia(o, n = 0) { const k = copias[n] ??= new OffscreenCanvas(o.width, o.height), x = k.getContext("2d", { alpha: false }); x.globalCompositeOperation = "copy"; x.drawImage(o, 0, 0); return k; }
function teñida(o, color, n) { const k = copia(o, n), x = k.getContext("2d"); x.globalCompositeOperation = "multiply"; x.fillStyle = color; x.fillRect(0, 0, k.width, k.height); return k; }
/** Segundos desde el último tiempo de la música; antes de que arranque el ritmo, desde que empezó la escena. */
function compas(T, t) { let a = 0; const E = guion.escenas, n = Math.min(guion.musica.arranca, E.length - 1); for (let i = 0; i < n; i++) a += E[i].dur; return T >= a - 1e-6 ? (T - a + 1e-6) % (60 / guion.musica.bpm) : t; }
/** Separa el rojo y el cian 'x' unidades a cada lado. */
function parte(lienzo, x, y = 0) { if (Math.abs(x) < 1) return; const r = teñida(lienzo, "#FF0000", 1), a = teñida(lienzo, "#00FFFF", 2); con(() => { c.globalCompositeOperation = "copy"; c.drawImage(r, x, y, W, H); c.globalCompositeOperation = "lighter"; c.drawImage(a, -x, -y, W, H); }); }
/** Tiras del cuadro 'o' desplazadas de lado. */
function tiras(o, n, semilla, fuerza, min = 18, max = 120) { for (let i = 0; i < n; i++) { const h = mez(min, max, azar(semilla + i * 3.1)), y = azar(semilla + i * 7.7) * (H - h), x = (azar(semilla + i * 5.3) - .5) * 2 * fuerza; c.drawImage(o, 0, y * escala, o.width, h * escala, x, y, W, h); } }
const estrella = (x, y, r, a, col) => con(() => { c.translate(x, y); c.globalAlpha = lim(a); for (const [g, k] of [[0, 1], [Math.PI / 2, 1], [Math.PI / 4, .42], [-Math.PI / 4, .42]]) con(() => { c.rotate(g); c.scale(1, .045); brillo(0, 0, r * k, "#FFFFFF", 1); }); brillo(0, 0, r * .5, col, .6); });

let tramaL; // lienzo de paso y casilla de puntos de la trama
const EFECTO = {
  glitch(t, d, T, l) {
    const p = Math.floor(T * 14), viva = t < .16 || azar(p * 3.7) < .2 || azar(Math.floor(T * 1.7) * 9.1) < .3 && T * 1.7 % 1 < .16; if (!viva) return;
    parte(l, 6 + azar(p) * 7); tiras(copia(l), 7, p * 1.31, 95);
    con(() => { c.globalCompositeOperation = "lighter"; for (let i = 0; i < 4; i++) { c.fillStyle = rgba([tema.b, "#FF2E63", tema.a, "#FFFFFF"][i], .32); c.fillRect(azar(p + i * 2.2) * W * .7, azar(p + i * 4.4) * H, 120 + azar(p + i) * 420, 5 + azar(p + i * 6) * 12); } });
  },
  vhs(t, d, T, l) {
    const o = copia(l), p = Math.floor(T * 15), y = vuelta(T * .13) * (H + 500) - 250;
    con(() => { c.globalCompositeOperation = "lighter"; c.globalAlpha = .13; c.drawImage(o, 9, 0, W, H); c.globalCompositeOperation = "soft-light"; c.globalAlpha = .3; const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "#5A3BD8"); g.addColorStop(1, "#D8663B"); c.fillStyle = g; c.fillRect(0, 0, W, H); });
    for (let i = 0; i < 9; i++) { const v = y + i * 15, x = Math.sin(i * .9 + T * 30) * 26 * Math.sin((i + .5) / 9 * Math.PI); c.drawImage(o, 0, v * escala, o.width, 15 * escala, x, v, W, 15); }
    for (let i = 0; i < 26; i++) { c.fillStyle = `rgba(255,255,255,${.1 + azar(p + i) * .35})`; c.fillRect(azar(p * 1.3 + i) * W, y + azar(p + i * 2.7) * 135, 14 + azar(i + p * .7) * 90, 2.5); }
    for (let i = 0; i < 6; i++) { const v = H - 80 + i * 13; c.drawImage(o, 0, v * escala, o.width, 13 * escala, (azar(p + i) - .4) * 60, v, W, 13); }
    pega("vhs", W, H, () => { c.fillStyle = "rgba(0,0,0,.17)"; for (let v = 0; v < H; v += 6) c.fillRect(0, v, W, 2.6); }, 0, 0);
  },
  lluvia(t, d, T) { c.lineCap = "round"; for (const [k, m, v, l, g, a] of [[5, 34, 2.1, 90, 2, .2], [6, 14, 3.1, 170, 3.4, .22]]) { c.strokeStyle = claro ? `rgba(60,80,130,${a})` : `rgba(200,220,255,${a})`; c.lineWidth = g; c.beginPath(); for (let i = 0; i < m; i++) { const j = i + k * 100, y = vuelta(azar(j) + T * v * (.85 + .3 * azar(j + 7))) * (H + 400) - 250, x = azar(j + 40) * (W + 260) - y * .13; c.moveTo(x, y); c.lineTo(x - l * .13, y + l); } c.stroke(); } },
  chispas(t, d, T) {
    con(() => { c.globalCompositeOperation = suma(); for (let i = 0; i < 46; i++) { const u = vuelta(azar(i) + T * (.16 + .2 * azar(i + 3))), y = H + 40 - u * (900 + azar(i + 5) * 900), x = azar(i + 40) * W + Math.sin(T * (1.4 + azar(i)) + i * 2) * 46 * u, a = Math.sin(u * Math.PI) * (.55 + .45 * Math.sin(T * 13 + i * 5)), r = 10 + azar(i + 9) * 16;
      pegaLuz(a, "ascua" + (i % 2), 60, 60, () => { brillo(30, 30, 30, i % 2 ? "#FF7A1A" : "#FFB43A", 1); c.fillStyle = "#FFF1D0"; c.beginPath(); c.arc(30, 30, 4.5, 0, TAU); c.fill(); }, x - 30, y - 30); if (r > 20) { c.strokeStyle = `rgba(255,170,70,${a * .6})`; c.lineWidth = 3; c.beginPath(); c.moveTo(x, y); c.lineTo(x - Math.cos(T * 1.4 + i * 2) * 8, y + r); c.stroke(); } } });
  },
  humo(t, d, T) { const en = P(t, 0, .8); con(() => { for (let i = 0; i < 8; i++) { const x = (vuelta(azar(i) + T * (.02 + .02 * azar(i + 4)) * (i % 2 ? 1 : -1)) * 1.7 - .35) * W, y = H * 1560 / 1920 + azar(i + 9) * (H * 380 / 1920) + Math.sin(T * .5 + i) * 40; pegaLuz(en * (.5 + .3 * Math.sin(T * .6 + i * 2)), "humo", 1100, 760, () => { for (let j = 0; j < 7; j++) con(() => { c.translate(260 + azar(j) * 580, 260 + azar(j + 20) * 240); c.scale(1, .7); brillo(0, 0, 250, claro ? "#8A8FA6" : mezcla("#C4CCE6", tema.a, .2), .2); }); }, x - 550, y - 380); } }); },
  temblor(t, d, T, l) { const f = .3 + .9 * Math.exp(-compas(T, t) * 7) + 1.2 * Math.exp(-t * 6), x = (Math.sin(T * 61) + Math.sin(T * 97 + 1)) * 5 * f, y = (Math.cos(T * 73) + Math.sin(T * 111 + 2)) * 5 * f; con(() => { const o = copia(l); c.translate(CX + x, CY + y); c.rotate(Math.sin(T * 83) * .0022 * f); c.scale(1.022, 1.022); c.drawImage(o, -CX, -CY, W, H); }); },
  /** Blanco y negro impreso: cada zona se vuelve puntos más o menos gordos, y el papel coge el color claro del tema. */
  trama(t, d, T, l) {
    const w = Math.max(5, Math.round(9 * escala)), o = copia(l), m = tramaL ??= [new OffscreenCanvas(l.width, l.height), new OffscreenCanvas(w, w)], x = m[0].getContext("2d");
    if (!m[2]) { const g = m[1].getContext("2d"), D = g.createImageData(w, w); for (let i = 0; i < w * w; i++) { const v = 255 * (.5 + .25 * (Math.cos(i % w / w * TAU) + Math.cos(Math.floor(i / w) / w * TAU))); D.data.set([v, v, v, 255], i * 4); } g.putImageData(D, 0, 0); m[2] = x.createPattern(m[1], "repeat"); }
    x.globalAlpha = 1; x.globalCompositeOperation = "copy"; x.filter = `grayscale(1) contrast(1.25) blur(${(1.4 * escala).toFixed(2)}px)`; x.drawImage(o, 0, 0); x.filter = "none"; x.globalCompositeOperation = "source-over"; x.globalAlpha = .5; x.fillStyle = m[2]; x.fillRect(0, 0, l.width, l.height); x.globalAlpha = 1;
    con(() => { c.setTransform(1, 0, 0, 1, 0, 0); c.filter = "grayscale(1)"; c.drawImage(o, 0, 0); c.filter = "contrast(6)"; c.globalAlpha = .72; c.drawImage(m[0], 0, 0); }); con(() => { c.globalCompositeOperation = "multiply"; c.fillStyle = clara(); c.fillRect(0, 0, W, H); });
  },
  pulso(t, d, T, l) { const z = .042 * Math.exp(-compas(T, t) * 6.5); if (z < .002) return; con(() => { const o = copia(l); c.translate(CX, CY); c.scale(1 + z, 1 + z); c.drawImage(o, -CX, -CY, W, H); if (z > .02) { c.globalCompositeOperation = "lighter"; c.globalAlpha = (z - .02) * 6; c.scale(1 + z, 1 + z); c.drawImage(o, -CX, -CY, W, H); } }); },
  destellos(t, d, T) { con(() => { c.globalCompositeOperation = suma(); for (let i = 0; i < 13; i++) { const v = .5 + azar(i) * .45, m = Math.floor(T * v + azar(i + 5)), u = vuelta(T * v + azar(i + 5)), a = Math.sin(u * Math.PI) ** 3, s = i * 13 + m * 7.3; if (a > .03) estrella(azar(s) * W, azar(s + 1) ** 1 * H, 60 + azar(s + 2) * 130, a * .95, [tema.clave, tema.b, tema.a][i % 3]); } }); },
  confeti(t, d, T) {
    for (let i = 0; i < 84; i++) { const der = i % 2, r1 = azar(i), r2 = azar(i + 50), r3 = azar(i + 90), nace = i < 56 ? r3 * .12 : .3 + r3 * Math.max(.4, d - 1), u = t - nace; if (u < 0) continue; let x, y;
      if (i < 56) { const f = 1 - Math.exp(-u * 2.6); x = (der ? W + 20 : -20) + (der ? -1 : 1) * (120 + r1 * (W - 260)) * f; y = H * .8 - (420 + r2 * 1050) * (H / 1920) * f + 250 * u * u; } else { x = r1 * W + Math.sin(u * 2 + i) * 60; y = -40 + u * (380 + r2 * 260); }
      if (y > H + 40) continue; con(() => { c.translate(x + Math.sin(u * 5 + i) * 18, y); c.rotate(u * (3 + r1 * 5) * (der ? 1 : -1) + i); c.scale(1, Math.cos(u * (7 + r2 * 6) + i)); c.fillStyle = [tema.a, tema.b, tema.clave, "#F472B6", "#4ADE80"][i % 5]; if (i % 4) c.fillRect(-11, -7, 22, 14); else { c.beginPath(); c.arc(0, 0, 9, 0, TAU); c.fill(); } }); }
  },
  cine(t) { const h = Math.min(148, H * .125) * sale(P(t, 0, .5)); c.fillStyle = "#000"; c.fillRect(0, 0, W, h); c.fillRect(0, H - h, W, h); },
  aberracion(t, d, T, l) { parte(l, 10 * Math.exp(-compas(T, t) * 9) + 14 * Math.exp(-t * 7)); },
  foco(t, d, T) { con(() => { c.globalAlpha = .85 * P(t, 0, .5); pega("foco", W * 1.5, H * 1.4, () => { c.translate(W * .75, H * .7); c.scale(W / 1080, 1.35 * H / 1920); const g = c.createRadialGradient(0, 0, 330, 0, 0, 900); g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(.55, "rgba(0,0,0,.72)"); g.addColorStop(1, "rgba(0,0,0,.92)"); c.fillStyle = g; c.fillRect(-1080, -1920, 2160, 3840); }, -W * .25 + Math.sin(T * .8) * 90, -H * .22 + Math.sin(T * .57 + 1) * 110); }); },
};
const ORDEN = ["temblor", "pulso", "trama", "humo", "foco", "lluvia", "chispas", "destellos", "confeti", "aberracion", "glitch", "vhs", "cine"]; // primero lo que mueve la imagen; al final lo que imita a la cinta
function efectos(e, t, T, l) { for (const k of ORDEN) if (e.efectos?.includes(k)) con(() => { c.setTransform(escala, 0, 0, escala, 0, 0); EFECTO[k](t, e.dur, T, l); }); }

/* ---- transiciones que mezclan el cuadro anterior (a) y el nuevo (b); q va de 0 a 1 ---- */
const MEZCLA = {
  glitch: [.36, (q, a, b, T) => { const p = Math.floor(T * 30); c.drawImage(q < .35 ? a : b, 0, 0, W, H); tiras(q < .35 ? b : a, Math.round(16 * (1 - q)), p * 2.3, 130 * (1 - q), 24, 170);
    con(() => { c.globalCompositeOperation = "lighter"; for (let i = 0; i < 6 * (1 - q); i++) { c.fillStyle = rgba([tema.b, "#FF2E63", tema.a][i % 3], .45); c.fillRect(azar(p + i * 3) * W * .8, azar(p + i * 5) * H, 160 + azar(p + i) * 600, 8 + azar(p + i * 7) * 26); } }); }],
  cortina: [.62, (q, a, b) => { const x = ambos(q) * (W / 2 + 40); c.drawImage(b, 0, 0, W, H); for (const s of [0, 1]) { c.drawImage(a, s * a.width / 2, 0, a.width / 2, a.height, s * W / 2 + (s ? x : -x), 0, W / 2, H);
    const e = CX + (s ? x : -x), g = c.createLinearGradient(e, 0, e + (s ? -70 : 70), 0); g.addColorStop(0, "rgba(0,0,0,.55)"); g.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = g; c.fillRect(s ? e - 70 : e, 0, 70, H); c.fillStyle = tema.clave; c.fillRect(e - 3, 0, 6, H); } }],
  persiana: [.55, (q, a, b) => { const n = 9, h = H / n; c.drawImage(a, 0, 0, W, H); con(() => { c.beginPath(); for (let i = 0; i < n; i++) { const p = ambos(P(q, i * .045, .6 + i * .045)); if (p > 0) c.rect(0, i * h, W, h * p + .5); } c.clip(); c.drawImage(b, 0, 0, W, H); });
    for (let i = 0; i < n; i++) { const p = ambos(P(q, i * .045, .6 + i * .045)); if (p > 0 && p < 1) { c.fillStyle = rgba(tema.clave, .9); c.fillRect(0, i * h + h * p - 3, W, 5); } } }],
  empuje: [.36, (q, a, b) => { const p = curva(q, [.62, 0, .12, 1]), v = curva(Math.min(1, q + .06), [.62, 0, .12, 1]) - p, n = v > .004 ? 18 : 1; for (let k = 0; k < n; k++) con(() => { c.globalAlpha = 1 / (k + 1); const y = (p + v * k / n) * H; c.drawImage(a, 0, -y, W, H); c.drawImage(b, 0, H - y, W, H); }); }],
  rasgado: [.74, (q, a, b) => { const p = curva(q, [.55, 0, .15, 1]), n = 46, borde = Array.from({ length: n + 1 }, (_, i) => [CX + (azar(i * 1.7) - .5) * 34 + Math.sin(i * .55) * 38, i / n * (H + 120) - 60]); c.drawImage(b, 0, 0, W, H);
    for (const s of [-1, 1]) con(() => { c.translate(CX + s * p * (W * .6 + 90), H + p * 60); c.rotate(s * p * .09); c.translate(-CX, -H); const lado = f => { c.beginPath(); borde.forEach(([x, y], i) => c.lineTo(x - s * f(i), y)); c.lineTo(CX + s * W * 1.2, H + 60); c.lineTo(CX + s * W * 1.2, -60); c.closePath(); };
      con(() => { c.shadowColor = "rgba(0,0,0,.55)"; c.shadowBlur = 46 * escala; lado(i => 7 + azar(i * 3.3 + s) * 24); c.fillStyle = "#FBF7EE"; c.fill(); }); lado(() => 0); c.clip(); c.drawImage(a, 0, 0, W, H); }); }],
  disolver: [.6, (q, a, b) => { c.drawImage(a, 0, 0, W, H); con(() => { c.globalAlpha = ambos(q); const z = 1.05 - .05 * sale(q); c.translate(CX, CY); c.scale(z, z); c.drawImage(b, -CX, -CY, W, H); }); }],
};
/** Latigazo: el cuadro gira con estela. p: 0 quieto, 1 fuera. */
function latigo(o, p, lado) { c.fillStyle = "#000"; c.fillRect(0, 0, W, H); const n = p > .04 ? 7 : 1; for (let k = 0; k < n; k++) con(() => { c.globalAlpha = 1 / (k + 1); c.translate(CX, CY); c.rotate(lado * (p * 1.5 + k * p * .05)); const z = 1 + p * 1.1 + k * p * .03; c.scale(z, z); c.drawImage(o, -CX, -CY, W, H); }); }
