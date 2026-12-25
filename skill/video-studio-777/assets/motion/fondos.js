// Fondos de Video Studio 777. Dependen solo del segundo T; lo que no cambia se dibuja una vez y se pega.
"use strict";
const fondoDe = k => guion.escenas[k].fondo ?? guion.fondo ?? { tipo: "aurora", intensidad: .6 };
const luz = hex => [1, 3, 5].reduce((s, i, n) => s + parseInt(hex.slice(i, i + 2), 16) / 255 * [.3, .59, .11][n], 0);
const mezcla = (a, b, x) => "#" + [1, 3, 5].map(i => Math.round(mez(parseInt(a.slice(i, i + 2), 16), parseInt(b.slice(i, i + 2), 16), lim(x))).toString(16).padStart(2, "0")).join("");
/* Los tres papeles editoriales salen del tema: su color claro, su color oscuro y su acento. */
const PLIEGOS = new Set(["crema", "carbon", "acento"]);
const clara = () => [tema.fondo, tema.a, tema.b].find(x => luz(x) > .72) ?? "#F3EBDD", oscura = () => [tema.a, tema.fondo, tema.b].find(x => luz(x) < .2) ?? "#161412";
const esClaro = f => f.tipo === "papel" || f.tipo === "crema" || (f.tipo === "acento" && luz(tema.clave) > .55) || (["aurora", "liso"].includes(f.tipo) && luz(tema.fondo) > .55);
const fondoFoto = {}; // foto ya reducida y desenfocada, por medio
/** Pega algo fijo con transparencia: hasta 1 tal cual; por encima, dos veces. */
function pegaLuz(a, ...x) { if (a <= .01) return; con(() => { c.globalAlpha = lim(a); pega(...x); if (a > 1.02) { c.globalAlpha = lim(a - 1); pega(...x); } }); }
function cielo(nombre, ...colores) { pega("cielo" + nombre, W, H, () => { const g = c.createLinearGradient(0, 0, 0, H); colores.forEach(([p, k]) => g.addColorStop(p, k)); c.fillStyle = g; c.fillRect(0, 0, W, H); }, 0, 0); }
const luces = (T, a, b = a * .75) => { pegaLuz(a, "luzA", 1800, 1800, () => brillo(900, 900, 900, tema.a, .24), W * 260 / 1080 + Math.sin(T * .35) * 120 - 900, H * 520 / 1920 + Math.cos(T * .3) * 140 - 900);
  pegaLuz(b, "luzB", 1800, 1800, () => brillo(900, 900, 900, tema.b, .17), W * 860 / 1080 + Math.cos(T * .28) * 130 - 900, H * 1430 / 1920 + Math.sin(T * .4) * 120 - 900); };
const vuelta = x => ((x % 1) + 1) % 1; // 0-1 que se repite

/** Murciélago propio: cuerpo, orejas y dos alas con tres puntas; 'aleteo' de -1 a 1. */
function murcielago(x, y, s, aleteo, color) {
  con(() => { c.translate(x, y); c.scale(s, s); c.fillStyle = color; c.beginPath(); c.ellipse(0, 4, 7, 15, 0, 0, TAU); c.fill();
    c.beginPath(); c.moveTo(-7, -4); c.lineTo(-6, -19); c.lineTo(-1, -10); c.lineTo(1, -10); c.lineTo(6, -19); c.lineTo(7, -4); c.closePath(); c.fill();
    for (const l of [-1, 1]) con(() => { c.scale(l, 1); c.beginPath(); c.moveTo(3, -4); c.quadraticCurveTo(28, -26 * aleteo - 8, 66, -20 * aleteo); c.quadraticCurveTo(58, 2 - 10 * aleteo, 50, 12 - 8 * aleteo); c.quadraticCurveTo(43, 0, 34, 14 - 4 * aleteo); c.quadraticCurveTo(26, 3, 17, 15); c.quadraticCurveTo(12, 6, 3, 10); c.closePath(); c.fill(); }); });
}
/** Hilera de edificios con ventanas, siempre los mismos para la misma semilla. */
function edificios(semilla, ancho, alto, min, max, color, ventana, luzV) {
  for (let x = -20, i = semilla; x < ancho; i++) {
    const w = 70 + azar(i) * 110, h = mez(min, max, azar(i + 31) ** 1.4), y = alto - h, forma = azar(i + 57); c.fillStyle = color;
    c.fillRect(x, y, w, h);
    if (forma > .66) { c.fillRect(x + w * .18, y - 34, w * .64, 36); c.fillRect(x + w * .34, y - 66, w * .32, 34); c.fillRect(x + w * .48, y - 150, w * .04 + 2, 90); } // rascacielos escalonado con aguja
    else if (forma > .4) { c.beginPath(); c.moveTo(x, y); c.lineTo(x + w / 2, y - 46); c.lineTo(x + w, y); c.fill(); }
    else if (forma > .22) { c.fillRect(x + w * .2, y - 30, 30, 30); c.fillRect(x + w * .7, y - 60, 4, 60); }
    if (luzV) for (let v = y + 22, n = 0; v < alto - 14; v += 27) for (let u = x + 13; u < x + w - 18; u += 21, n++) { const r = azar(i * 91 + n * 3.7); if (r < .34) { c.fillStyle = rgba(r < .05 ? tema.b : ventana, luzV * (.35 + r * 1.9)); c.fillRect(u, v, 10, 14); } }
    x += w + azar(i + 77) * 14 - 4;
  }
}

const FONDO = {
  aurora(T, f) {
    c.fillStyle = tema.fondo; c.fillRect(0, 0, W, H);
    c.globalCompositeOperation = suma(); luces(T, f, f);
    for (let i = 0; i < 70; i++) {
      const z = .3 + azar(i) * .7, y = (azar(i + 90) * H + H - (T * 26 * z) % H) % H;
      c.fillStyle = blanco((.12 + .4 * z * (.5 + .5 * Math.sin(T * 2 + i))) * .8 * lim(f));
      c.beginPath(); c.arc(azar(i + 40) * W, y, 1 + 2.2 * z, 0, TAU); c.fill();
    }
  },
  estrellas(T, f) {
    c.fillStyle = mezcla(tema.fondo, "#000000", .35); c.fillRect(0, 0, W, H); c.globalCompositeOperation = "lighter"; luces(T, f * .75, f * .6); c.lineCap = "round";
    for (let i = 0; i < 230; i++) {
      const z = 1 - vuelta(azar(i + 3) + T * (.13 + .06 * azar(i + 9))), an = azar(i) * TAU, r = 30 + azar(i + 50) * 560, d = z + .05, cy = H * 880 / 1920, d2 = d + .02 + .05 * f * (1 - z), a = lim((1 - z) * 2.2) * (.5 + .5 * azar(i + 70)) * lim(.4 + f * .6);
      const x = CX + Math.cos(an) * r / d, y = cy + Math.sin(an) * r / d; if (x < -40 || x > W + 40 || y < -40 || y > H + 40) continue;
      c.strokeStyle = rgba(i % 7 ? "#FFFFFF" : i % 2 ? tema.a : tema.b, a); c.lineWidth = 1.6 + 4.4 * (1 - z) ** 2; c.beginPath(); c.moveTo(CX + Math.cos(an) * r / d2, cy + Math.sin(an) * r / d2); c.lineTo(x, y); c.stroke();
    }
  },
  rejilla(T, f) {
    const hz = H * 1400 / 1920, z0 = Math.min(1, H / 1500), vivo = lim(.35 + f * .5); cielo("rejilla", [0, mezcla(tema.fondo, "#000000", .3)], [.48, mezcla(tema.fondo, tema.a, .16)], [.729, mezcla(tema.fondo, tema.a, .55)], [.7292, mezcla(tema.fondo, "#000000", .45)], [1, mezcla(tema.fondo, "#000000", .1)]);
    for (let i = 0; i < 46; i++) { c.fillStyle = `rgba(255,255,255,${.1 + .4 * azar(i) * (.6 + .4 * Math.sin(T * 2 + i))})`; c.fillRect(azar(i + 40) * W, azar(i + 90) * (H * 760 / 1920), 3, 3); }
    con(() => { c.beginPath(); c.rect(0, 0, W, hz); c.clip(); c.globalAlpha = lim(.35 + f * .4); pega("sol", 760, 760, () => { brillo(380, 380, 380, tema.a, .5); c.beginPath(); c.arc(380, 380, 230, 0, TAU); c.clip(); const g = c.createLinearGradient(0, 150, 0, 610); g.addColorStop(0, mezcla(tema.a, "#FF3D9A", .55)); g.addColorStop(1, mezcla(tema.a, tema.b, .35)); c.fillStyle = g; c.fillRect(150, 150, 460, 460); c.globalCompositeOperation = "destination-out"; for (let i = 0; i < 8; i++) c.fillRect(150, 372 + i * 31, 460, 4 + i * 2.6); }, CX - 380, hz - (300 + 160 * z0)); });
    con(() => { c.beginPath(); c.rect(0, hz, W, H - hz); c.clip(); c.lineCap = "butt"; // las líneas del suelo avanzan hacia la cámara
      for (const [g, a] of [[9, .16], [2.4, .9]]) { c.strokeStyle = rgba(tema.b, a * vivo); c.lineWidth = g; c.beginPath();
        const m = W > 1200 ? 22 : 12; for (let i = -m; i <= m; i++) { c.moveTo(CX + i * 34, hz); c.lineTo(CX + i * 330, H); }
        for (let i = 0; i < 13; i++) { const z = (i + 1 - vuelta(T * .9)) / 13, y = hz + (H - hz) * (1 / (z * 6 + .14) - .16) * .165; if (y > hz && y < H) { c.moveTo(0, y); c.lineTo(W, y); } } c.stroke(); }
      pega("niebla", W, 260, () => { const g = c.createLinearGradient(0, 0, 0, 260); g.addColorStop(0, rgba(mezcla(tema.fondo, tema.a, .55), 1)); g.addColorStop(1, rgba(tema.fondo, 0)); c.fillStyle = g; c.fillRect(0, 0, W, 260); }, 0, hz); });
  },
  ciudad(T, f) {
    const noche = mezcla(tema.fondo, "#050814", .5), v = lim(.35 + f * .65, 0, 1.3), q = Math.min(1, H / 1600); // q: en un cuadro bajo, edificios más bajos
    cielo("ciudad", [0, mezcla(noche, "#1A2450", .45)], [.3, mezcla(noche, mezcla("#2A3A78", tema.a, .3), .5)], [.8, mezcla(noche, tema.a, .42)], [1, noche]);
    for (let i = 0; i < 40; i++) { c.fillStyle = `rgba(255,255,255,${.08 + .3 * azar(i) * (.6 + .4 * Math.sin(T * 1.6 + i))})`; c.fillRect(azar(i + 40) * W, azar(i + 90) * (H * 900 / 1920), 2.6, 2.6); }
    con(() => { c.globalAlpha = lim(.45 + f * .4); pega("luna", 700, 700, () => { brillo(350, 350, 350, "#C9D4FF", .42); c.fillStyle = "#DDE3F7"; c.beginPath(); c.arc(350, 350, 118, 0, TAU); c.fill(); c.clip(); for (const [x, y, r] of [[310, 310, 30], [392, 336, 20], [350, 402, 36], [292, 392, 14], [410, 412, 16]]) { c.fillStyle = "rgba(150,162,200,.5)"; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); } const g = c.createRadialGradient(310, 300, 40, 350, 350, 125); g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(20,26,60,.5)"); c.fillStyle = g; c.fillRect(200, 200, 300, 300); }, W - 280 - 350 + Math.sin(T * .05) * 8, Math.max(150, H * 205 / 1920) - 350); });
    con(() => { c.globalAlpha = .5; for (const [n, y] of [[1, 250], [2, 420]]) pega("nube" + n, 900, 220, () => { for (let i = 0; i < 9; i++) con(() => { c.translate(110 + i * 85, 110 + (azar(i + n * 9) - .5) * 50); c.scale(1, .34); brillo(0, 0, 160, mezcla(noche, "#8FA0D8", .3), .34); }); }, 300 - n * 120 + Math.sin(T * .07 * n + n) * 200, y - 110); });
    pega("edif3", W + 160, 1100 * q, () => edificios(300, W + 160, 1100 * q, 420 * q, 860 * q, mezcla(noche, tema.a, .24), tema.clave, .22), -80 + Math.sin(T * .06) * 26, H - 1100 * q);
    for (let i = 0; i < 6; i++) { const u = vuelta(azar(i + 5) + T * (.035 + .02 * azar(i))), s = .7 + azar(i + 8) * 1.2, x = mez(-140, W + 140, i % 2 ? 1 - u : u), y = (300 + azar(i + 21) * 480) * q + Math.sin(T * 1.2 + i * 2) * 46; murcielago(x, y, s, Math.sin(T * (9 + i % 3 * 2) + i), "#020208"); }
    pega("edif2", W + 200, 900 * q, () => edificios(200, W + 200, 900 * q, 260 * q, 640 * q, mezcla(noche, tema.a, .1), tema.clave, .42 * v), -100 + Math.sin(T * .06) * 48, H - 900 * q);
    pega("edif1", W + 260, 620 * q, () => edificios(100, W + 260, 620 * q, 120 * q, 380 * q, mezcla(noche, "#000000", .6), tema.clave, .62 * v), -130 + Math.sin(T * .06) * 84, H - 620 * q);
    pega("bruma", W, 700, () => { const g = c.createLinearGradient(0, 0, 0, 700); g.addColorStop(0, rgba(tema.a, 0)); g.addColorStop(1, rgba(tema.a, .22)); c.fillStyle = g; c.fillRect(0, 0, W, 700); }, 0, H - 700);
  },
  lluvia(T, f) {
    const n = mezcla(tema.fondo, "#081428", .6); cielo("lluvia", [0, mezcla(n, "#3A5A8C", .2)], [.55, n], [.8, mezcla(n, "#000000", .3)], [1, mezcla(n, "#4A78B0", .26)]);
    const u = (T + 2.4) % 7.3, r = u < .5 ? Math.exp(-u * 9) + .6 * Math.exp(-Math.max(0, u - .16) * 12) * (u > .16) : 0;
    if (r > .02) con(() => { c.globalCompositeOperation = "lighter"; pegaLuz(r * .7 * f, "relampago", 1600, 1000, () => brillo(800, 500, 500, "#9DB8FF", .55), azar(Math.floor((T + 2.4) / 7.3)) * W - 800, -560); });
    con(() => { c.transform(1, 0, -.1, 1, 0, 0); // las gotas son rectángulos inclinados: mucho más rápido que trazar líneas
      for (const [k, m, v, l, g, a] of [[0, 60, 1.25, 46, 1.8, .2], [1, 48, 1.8, 84, 2.6, .27], [2, 24, 2.6, 150, 3.6, .3]]) { c.fillStyle = `rgba(176,206,255,${a * lim(.4 + f * .6)})`; for (let i = 0; i < m; i++) { const j = i + k * 100, y = vuelta(azar(j) + T * v * (.85 + .3 * azar(j + 7))) * (H + 300) - 200; c.fillRect(azar(j + 40) * (W + 200), y, g, l); } } });
    c.lineWidth = 2.5; for (let i = 0; i < 11; i++) { const p = vuelta(azar(i + 11) + T * (.9 + .4 * azar(i + 4))), m = Math.floor(azar(i + 11) + T * (.9 + .4 * azar(i + 4))), y0 = H * 1640 / 1920, y = y0 + azar(i * 7 + m) * (H * 270 / 1920), r = p * (50 + (y - y0) * .25); c.strokeStyle = `rgba(190,214,255,${(1 - p) * .38})`; c.beginPath(); c.ellipse(azar(i * 3 + m * 1.7) * W, y, r, r * .28, 0, 0, TAU); c.stroke(); }
  },
  ondas(T, f) {
    cielo("ondas", [0, mezcla(tema.fondo, tema.a, .13)], [.5, tema.fondo], [1, tema.fondo]);
    const q = Math.min(1, H / 1600), y = (k, x) => H * 1190 / 1920 + (k * 96 + Math.sin(x * .0042 + T * (.55 + k * .07) + k * 1.3) * (92 - k * 6) + Math.sin(x * .0091 - T * .4 + k * 2.1) * 34) * q;
    for (let k = 0; k < 6; k++) { const col = [tema.a, tema.b, mezcla(tema.a, tema.b, .5)][k % 3]; const suelo = k < 5 ? H * 1190 / 1920 + (k * 96 + 330) * q : H; c.beginPath(); c.moveTo(0, suelo); for (let x = 0; x < W + 36; x += 36) c.lineTo(x, y(k, x)); c.lineTo(W, suelo); c.closePath(); c.fillStyle = mezcla(tema.fondo, col, lim((.1 + k * .055) * (.35 + f * .65), 0, .6)); c.fill();
      c.strokeStyle = rgba(col, lim(.5 * f)); c.lineWidth = 3; c.beginPath(); for (let x = 0; x < W + 36; x += 36) c.lineTo(x, y(k, x)); c.stroke(); }
  },
  particulas(T, f) {
    c.fillStyle = tema.fondo; c.fillRect(0, 0, W, H); c.globalCompositeOperation = "lighter"; luces(T, f * .7);
    for (let i = 0; i < 58; i++) { const z = azar(i), col = i % 3, r = [16, 34, 74][z < .5 ? 0 : z < .85 ? 1 : 2], sp = r > 50 ? "g" : "p";
      const x = azar(i + 40) * (W + 200) - 100 + Math.sin(T * (.25 + z * .3) + i) * (30 + z * 70), y = vuelta(azar(i + 90) - T * (.012 + z * .035)) * (H + 200) - 100, a = (r > 50 ? .32 : .8) * (.45 + .55 * Math.sin(T * (.7 + azar(i + 5)) + i)) * f;
      if (a > .02) pegaLuz(a, `mota${sp}${r}${col}`, r * 2, r * 2, () => { const k = [tema.a, tema.b, tema.clave][col]; if (r > 50) { c.fillStyle = rgba(k, .5); c.beginPath(); c.arc(r, r, r - 3, 0, TAU); c.fill(); c.strokeStyle = rgba(k, .8); c.lineWidth = 3; c.stroke(); } else { brillo(r, r, r, k, .9); c.fillStyle = "rgba(255,255,255,.7)"; c.beginPath(); c.arc(r, r, r * .16, 0, TAU); c.fill(); } }, x - r, y - r); }
  },
  rayos(T, f) { // se dibuja pequeño y se amplía: los bordes quedan suaves y cuesta muy poco
    const o = fijas.rayos ??= new OffscreenCanvas(Math.round(W / 10), Math.round(H / 10)), k = c, x = W / 20, y = H * 88 / 1920, R = 140 * Math.max(W, H) / 1920; c = o.getContext("2d"); c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.globalCompositeOperation = "source-over"; c.fillStyle = tema.fondo; c.fillRect(0, 0, o.width, o.height); c.globalCompositeOperation = "lighter";
    for (const [n, v, col, a] of [[9, .1, tema.a, .32], [7, -.07, tema.b, .2]]) { const g = c.createRadialGradient(x, y, 4, x, y, R); g.addColorStop(0, rgba(col, a * f)); g.addColorStop(.5, rgba(col, a * f * .5)); g.addColorStop(1, rgba(col, .02)); c.fillStyle = g;
      for (const q of [1, .55]) { c.beginPath(); for (let i = 0; i < n; i++) { const an = i / n * TAU + T * v, w = (.15 + .06 * Math.sin(T * .7 + i * 2)) * q; c.moveTo(x, y); c.lineTo(x + Math.cos(an - w) * R, y + Math.sin(an - w) * R); c.lineTo(x + Math.cos(an + w) * R, y + Math.sin(an + w) * R); c.closePath(); } c.fill(); } }
    c.globalCompositeOperation = "source-over"; con(() => { c.translate(x, H * 93 / 1920); c.scale(1, .72); brillo(0, 0, 52, tema.fondo, .85); }); // detrás del texto queda oscuro
    c = k; con(() => { c.imageSmoothingEnabled = true; c.imageSmoothingQuality = "high"; c.drawImage(o, 0, 0, W, H); });
  },
  degradado(T, f) {
    const o = fijas.degradado ??= new OffscreenCanvas(Math.round(W / 20), Math.round(H / 20)), k = c, u = o.width / 54, v = o.height / 96; c = o.getContext("2d"); c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.fillStyle = mezcla(tema.fondo, tema.a, .16); c.fillRect(0, 0, o.width, o.height);
    for (const [col, x, y, r, a] of [[tema.a, 14 + Math.sin(T * .31) * 14, 22 + Math.cos(T * .27) * 18, 52, .62], [tema.b, 42 + Math.cos(T * .23) * 14, 70 + Math.sin(T * .29) * 18, 50, .46], [mezcla(tema.a, tema.clave, .45), 30 + Math.sin(T * .19 + 2) * 22, 48 + Math.sin(T * .37 + 1) * 26, 34, .3], [tema.fondo, 27 + Math.cos(T * .21 + 1) * 16, 46 + Math.cos(T * .17) * 20, 34, .7]]) brillo(x * u, y * v, r * Math.max(u, v), col, lim(a * (.4 + f * .6)));
    c = k; con(() => { c.imageSmoothingEnabled = true; c.imageSmoothingQuality = "high"; c.drawImage(o, 1, 1, o.width - 2, o.height - 2, 0, 0, W, H); });
  },
  papel(T, f) {
    pega("papel", W, H, () => { c.fillStyle = "#F3ECDF"; c.fillRect(0, 0, W, H); for (let i = 0; i < 26; i++) brillo(azar(i) * W, azar(i + 60) * H, 200 + azar(i + 9) * 260, i % 2 ? "#E2D3B8" : "#FFFDF6", .32 * lim(f, .2, 1.4));
      c.lineCap = "round"; for (let i = 0; i < 2600; i++) { const x = azar(i + 3) * W, y = azar(i + 300) * H, an = azar(i + 700) * TAU, l = 5 + azar(i + 900) * 26; c.strokeStyle = i % 3 ? `rgba(140,112,72,${.13 * lim(f, .2, 1.5)})` : `rgba(255,255,255,${.4 * lim(f, .2, 1.5)})`; c.lineWidth = .8 + azar(i) * 1.2; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + Math.cos(an) * l * .5 + 4, y + Math.sin(an) * l * .5 - 4, x + Math.cos(an) * l, y + Math.sin(an) * l); c.stroke(); } }, 0, 0);
    con(() => { c.globalAlpha = .5; pega("sombraP", 1500, 1500, () => brillo(750, 750, 750, "#B79A6A", .3), 200 + Math.sin(T * .3) * 160 - 750, H * 1700 / 1920 + Math.cos(T * .23) * 120 - 750); pega("sombraA", 1500, 1500, () => brillo(750, 750, 750, tema.a, .16), W * 950 / 1080 + Math.cos(T * .26) * 120 - 750, 260 + Math.sin(T * .21) * 120 - 750); });
  },
  crema(T, f) { pliego("crema", clara(), "#5B4630", "#FFFFFF", f); },
  carbon(T, f) { pliego("carbon", oscura(), "#000000", "#FFFFFF", f); },
  acento(T, f) { pliego("acento", tema.clave, "#000000", "#FFFFFF", f); },
  liso() { c.fillStyle = tema.fondo; c.fillRect(0, 0, W, H); },
  foto(T, f, k) {
    c.fillStyle = tema.fondo; c.fillRect(0, 0, W, H); const o = fondoFoto[fondoDe(k).medio]; if (!o) return;
    const z = 1.06 + .05 * Math.sin(T * .16); con(() => { c.translate(CX + Math.sin(T * .13) * 22, CY + Math.cos(T * .11) * 30); c.scale(z, z); c.imageSmoothingQuality = "medium"; c.drawImage(o, -W / 2, -H / 2, W, H); });
    c.fillStyle = rgba(mezcla(tema.fondo, "#000000", .3), mez(.88, .4, f * .6)); c.fillRect(0, 0, W, H); // más intensidad: se ve más la foto
  },
};
/** Papel de imprenta: un color plano con mota y fibra muy finas. Se dibuja una vez. */
function pliego(n, color, sombra, luzca, f) {
  pega(n, W, H, () => { c.fillStyle = color; c.fillRect(0, 0, W, H); const k = lim(f, .1, 1.6);
    for (let i = 0; i < 12; i++) brillo(azar(i + 21) * W, azar(i + 81) * H, 380 + azar(i + 5) * 420, i % 2 ? sombra : luzca, .05 * k);
    for (let i = 0; i < 5200; i++) { const s = .8 + azar(i + 900) * 1.7; c.fillStyle = rgba(i % 2 ? sombra : luzca, (.05 + azar(i + 40) * .13) * k); c.fillRect(azar(i + 7) * W, azar(i + 507) * H, s, s); }
  }, 0, 0);
}
/** Reduce la foto a un tercio y la desenfoca una vez; al ampliarla no se nota y cuesta muy poco. */
function guardaFoto(medio, b) {
  const w = Math.round(W * escala / 3), h = Math.round(H * escala / 3), k = Math.max(w / b.width, h / b.height), o = fondoFoto[medio] = new OffscreenCanvas(w, h), x = o.getContext("2d");
  x.filter = `blur(${(7 * escala).toFixed(1)}px)`; x.drawImage(b, (w - b.width * k * 1.08) / 2, (h - b.height * k * 1.08) / 2, b.width * k * 1.08, b.height * k * 1.08); b.close();
}
/** Dibuja el fondo que le toca a la escena k. */
function fondo(T, k = 0) { const f = fondoDe(k); con(() => { c.imageSmoothingEnabled = true; claro = esClaro(f); FONDO[f.tipo](T, f.intensidad / .6, k); }); }
