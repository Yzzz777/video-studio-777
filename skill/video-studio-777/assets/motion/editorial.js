// Escenas editoriales de Video Studio 777: papel, tinta y un solo acento. Se colocan con W y H, así que valen en cualquier formato.
// Con locución, cada palabra aparece cuando se dice: motion.page() deja en e.tiempos el segundo de cada una.
"use strict";
(() => {
const EXPO = [.16, 1, .3, 1], FRENTE = [.62, 0, .12, 1];
const LETRAS = { serif: s => serif(s, 700), condensada: s => estrecha(s, 700), normal: s => fuente(s, 800) };
const ancha = () => W > H * 1.2, pieDe = () => H * (guion.subs ? .775 : ancha() ? .9 : .86), margen = () => ancha() ? 110 : 84;
/** Tinta y acento que se leen sobre el papel de la escena. Sobre papel de acento, lo que resalta es el papel claro. */
function tonos(e) { const f = e.fondo ?? guion.fondo, t = claro ? oscura() : clara(); return { tinta: t, papel: claro ? clara() : oscura(), acento: f?.tipo === "acento" ? (claro ? oscura() : clara()) : tema.clave, rojo: f?.tipo === "acento" }; }
const raya = (x, y, w, p, color, g = 2.5) => { if (p > 0) { c.fillStyle = color; c.fillRect(x, y - g / 2, w * p, g); } };
/** Parte un texto en líneas de palabras con su clave, bajando el cuerpo hasta que quepa. */
function monta(txt, letra, ancho, alto, tam, min, inter) {
  for (;; tam -= 3) {
    c.font = letra(tam); c.letterSpacing = `${(-tam * .018).toFixed(2)}px`; const esp = c.measureText(" ").width, ls = [];
    for (const l of lineas(txt)) { let v = [], w = 0; for (const p of l) { const a = c.measureText(p.t).width; if (v.length && w + esp + a > ancho) { ls.push({ v, w }); v = []; w = 0; } v.push({ ...p, x: v.length ? w + esp : 0 }); w = v.at(-1).x + a; } ls.push({ v, w }); }
    if (tam <= min || ls.length * tam * inter <= alto && ls.every(l => l.w <= ancho)) return { ls, tam, letra, inter, alto: ls.length * tam * inter, w: Math.max(...ls.map(l => l.w)) };
  }
}
/** Escribe lo montado con la primera línea en y. La palabra que aún no toca se ve apenas, para que la página no baile. */
function escribe(m, x, y, t, e, d, { tinta, acento }, o = {}) {
  const total = m.ls.reduce((s, l) => s + l.v.length, 0), paso = Math.min(.15, d * .45 / total), { alinea = "izq", desde = .1, tiempos = e.tiempos, sombra = .1, orla } = o; let n = 0;
  con(() => { c.font = m.letra(m.tam); c.letterSpacing = `${(-m.tam * .018).toFixed(2)}px`; c.textAlign = "left"; c.textBaseline = "alphabetic";
    m.ls.forEach((l, i) => { const x0 = alinea === "izq" ? x : alinea === "der" ? x - l.w : x - l.w / 2, py = y + m.tam * .8 + i * m.tam * m.inter;
      for (const p of l.v) { const ini = tiempos?.[n] ?? desde + n * paso, q = curva(P(t, ini - .05, ini + .34), EXPO); n++;
        con(() => { const rotula = p.k && luz(acento) > .5 && luz(tinta) < .4; c.fillStyle = p.k && !rotula ? acento : tinta; if (q < 1 && sombra) con(() => { c.globalAlpha *= sombra * (1 - q) * P(t, 0, .2); c.fillText(p.t, x0 + p.x, py); });
          if (q <= 0) return; if (rotula) con(() => { c.fillStyle = acento; c.fillRect(x0 + p.x - m.tam * .05, py - m.tam * .62, (c.measureText(p.t).width + m.tam * .1) * q, m.tam * .74); }); c.globalAlpha *= q; if (q < .96) c.filter = `blur(${((1 - q) * 13 * escala).toFixed(1)}px)`; const yy = py + (1 - q) * m.tam * .26; if (orla && !rotula) { c.strokeStyle = orla; c.lineWidth = m.tam * .16; c.lineJoin = "round"; c.strokeText(p.t, x0 + p.x, yy); } c.fillText(p.t, x0 + p.x, yy); }); } }); });
}
/** Renglón pequeño en cursiva o en versalitas. */
function menudo(txt, x, y, tam, p, color, { alinea = "izq", versal = false, ancho = W } = {}) {
  if (p <= 0 || !txt) return; con(() => { c.globalAlpha *= p; c.font = versal ? estrecha(tam, 600) : serif(tam, 400, true); c.letterSpacing = versal ? `${tam * .14}px` : "0px"; const s = versal ? txt.toUpperCase() : txt, w = c.measureText(s).width; if (w > ancho) { c.font = versal ? estrecha(tam * ancho / w, 600) : serif(tam * ancho / w, 400, true); if (versal) c.letterSpacing = `${tam * ancho / w * .14}px`; }
    c.textAlign = alinea === "izq" ? "left" : alinea === "der" ? "right" : "center"; c.fillStyle = color; c.fillText(s, x + (1 - p) * (alinea === "der" ? 26 : -26), y); });
}
/** Marcas de imprenta en las esquinas: dicen dónde está el margen. */
function marcas(p, color) { if (p <= 0) return; const m = margen() * .52, l = 34 * p; con(() => { c.globalAlpha *= .55; c.strokeStyle = color; c.lineWidth = 2; c.beginPath(); for (const [x, y, a, b] of [[m, m, 1, 1], [W - m, m, -1, 1], [m, H - m, 1, -1], [W - m, H - m, -1, -1]]) { c.moveTo(x + a * l, y); c.lineTo(x, y); c.lineTo(x, y + b * l); } c.stroke(); }); }
const FORMA = {
  circulo: (w, h) => { const p = new Path2D(); p.arc(0, 0, Math.min(w, h) / 2, 0, TAU); return p; },
  arco: (w, h) => { const p = new Path2D(), r = w / 2; p.moveTo(-r, h / 2); p.lineTo(-r, -h / 2 + r); p.arc(0, -h / 2 + r, r, Math.PI, 0); p.lineTo(r, h / 2); p.closePath(); return p; },
  bloque: (w, h) => { const p = new Path2D(); p.rect(-w / 2, -h / 2, w, h); return p; },
  sesgo: (w, h) => { const p = new Path2D(), s = h * .1; p.moveTo(-w / 2, -h / 2 + s); p.lineTo(w / 2, -h / 2); p.lineTo(w / 2, h / 2 - s); p.lineTo(-w / 2, h / 2); p.closePath(); return p; },
};
/** La foto de una escena, en blanco y negro con grano o en su color. Se prepara una vez por tamaño. */
const reveladas = {};
function foto(e, w, h) {
  const b = retratos[e.medio]; if (!b) return null; const k = [e.medio, Math.round(w), Math.round(h), e.color ?? "bn"].join(); if (reveladas[k]) return reveladas[k];
  const o = new OffscreenCanvas(Math.ceil(w * 1.1 * escala), Math.ceil(h * 1.1 * escala)), x = o.getContext("2d"), s = Math.min(b.width / o.width, b.height / o.height), color = e.color === "natural"; x.imageSmoothingQuality = "high";
  x.filter = color ? "none" : "grayscale(1) contrast(1.22) brightness(1.04)"; x.drawImage(b, (b.width - o.width * s) / 2, (b.height - o.height * s) * .38, o.width * s, o.height * s, 0, 0, o.width, o.height); x.filter = "none";
  if (e.color === "tinta") { x.globalCompositeOperation = "lighten"; x.fillStyle = mezcla(tema.clave, "#000000", .35); x.fillRect(0, 0, o.width, o.height); x.globalCompositeOperation = "source-over"; }
  if (!color) { granula(0); x.globalAlpha = .2; x.globalCompositeOperation = "overlay"; x.fillStyle = x.createPattern(grano, "repeat"); x.fillRect(0, 0, o.width, o.height); }
  return reveladas[k] = o;
}
/** Foto dentro de una forma: se descubre de abajo arriba y sigue acercándose muy despacio. */
function ventana(e, x, y, w, h, t, d, forma) {
  const p = curva(P(t, .08, .72), FRENTE), o = foto(e, w, h); if (p <= 0 || !o) return;
  con(() => { c.translate(x, y); c.clip(FORMA[forma](w, h)); c.beginPath(); c.rect(-w / 2, h / 2 - h * p, w, h * p); c.clip(); const z = 1.08 - .08 * p + .045 * P(t, 0, d); c.scale(z, z); c.imageSmoothingQuality = "high"; c.drawImage(o, -w * .55, -h * .55, w * 1.1, h * 1.1); });
}
/** Figura de acento detrás del texto o de la foto. */
function figura(cual, x, y, r, t, color, tintaF) {
  const p = curva(P(t, 0, .6), EXPO); if (!cual || cual === "ninguna" || p <= 0) return;
  con(() => { c.translate(x, y);
    if (cual === "murcielago") { c.fillStyle = color; c.beginPath(); c.arc(0, 0, r * p, 0, TAU); c.fill(); if (p > .3) murcielago(0, r * .06, r * .0118 * p, Math.sin(t * 7) * (.25 + .75 * Math.exp(-t * 1.6)), oscura()); }
    else if (cual === "circulo") { c.fillStyle = color; c.beginPath(); c.arc(0, 0, r * p, 0, TAU); c.fill(); con(() => { c.globalAlpha = .5; c.strokeStyle = tintaF; c.lineWidth = 2; c.setLineDash([2, 13]); c.lineCap = "round"; c.rotate(t * .06); c.beginPath(); c.arc(0, 0, r * 1.13, 0, TAU * p); c.stroke(); }); }
    else if (cual === "bloque") { c.fillStyle = color; c.fillRect(-r + 2 * r * (1 - p), -r * 1.15, 2 * r * p, r * 2.3); }
    else if (cual === "arcos") { c.strokeStyle = color; for (let i = 0; i < 4; i++) { const q = curva(P(t, i * .07, .8 + i * .07), EXPO); c.lineWidth = i ? 2.5 : 16; c.beginPath(); c.arc(0, 0, r * (.62 + i * .15), Math.PI * .62, Math.PI * (.62 + 1.28 * q)); c.stroke(); } }
    else { c.strokeStyle = color; c.lineWidth = 9; const w = r * 1.75, h = r * 2.1, l = 2 * (w + h); c.setLineDash([l * p, l]); c.strokeRect(-w / 2, -h / 2, w, h); }
  });
}
Object.assign(ESCENA, {
  /** Línea pequeña arriba y una frase grande que se escribe palabra a palabra. */
  titular(e, t, d) {
    const k = tonos(e), M = margen(), alinea = e.alinea ?? "izq", conFoto = !!e.medio && !!retratos[e.medio], lado = conFoto && ancha(), maciza = !conFoto && ["circulo", "bloque", "murcielago"].includes(e.figura), fr = Math.min(W, H) * (alinea === "centro" ? maciza ? .26 : .4 : .3), an = lado ? W * .5 - M : maciza && ancha() && alinea !== "centro" ? W * .83 - fr - M - 40 : W - 2 * M, x = alinea === "izq" ? M : alinea === "der" ? (lado ? W * .5 : W - M) : lado ? M + an / 2 : CX, fy = maciza && ancha() && alinea === "centro" ? H * .02 : conFoto || alinea === "centro" && !maciza ? H * .3 : H * .2, tope = conFoto && !ancha() ? H * .5 : maciza && (!ancha() || alinea === "centro") ? fy + fr * (e.figura === "bloque" ? 1.15 : 1) + 26 : H * .1, pie = pieDe(); // sobre una figura maciza el texto no se lee: va debajo o al lado
    if (e.figura) figura(e.figura, alinea === "der" ? W * .17 : alinea === "centro" ? CX : W * .83, fy, fr, t, k.acento, k.tinta);
    if (conFoto) { if (ancha()) ventana(e, W * .76, H * .5, W * .36, H * .76, t, d, e.forma ?? "bloque"); else ventana(e, alinea === "der" ? W - M - W * .29 : M + W * .29, H * .29, W * .58, Math.min(H * .36, W * .8), t, d, e.forma ?? "bloque"); }
    const s = e.sobre ? 62 : 0, m = monta(e.texto, LETRAS[e.letra ?? "serif"], an, pie - tope - (s ? 130 : 0) - (e.pie ? 110 : 0), e.letra === "condensada" ? 236 : 168, 48, e.letra === "condensada" ? .98 : 1.06), alto = m.alto + (s ? 118 : 0) + (e.pie ? 100 : 0);
    let y = conFoto && !ancha() ? tope + (pie - tope - alto) * .35 : Math.max(tope, H * .47 - alto / 2); marcas(curva(P(t, .1, .6), EXPO), k.tinta);
    if (s) { menudo(e.sobre, x, y + 48, s, curva(P(t, 0, .4), EXPO), k.tinta, { alinea, ancho: an }); raya(alinea === "izq" ? x : alinea === "der" ? x - 130 : x - 65, y + 84, 130, curva(P(t, .12, .6), EXPO), k.acento, 7); y += 118; }
    escribe(m, x, y, t, e, d, k, { alinea }); if (e.pie) menudo(e.pie, x, y + m.alto + 78, 34, curva(P(t, d * .35, d * .35 + .4), EXPO), k.tinta, { alinea, versal: true, ancho: an });
  },
  /** Foto en blanco y negro recortada sobre una figura de acento, con su rótulo y una frase que la pisa. */
  recorte(e, t, d) {
    const k = tonos(e), M = margen(), forma = e.forma ?? "arco", a = ancha(), pie = pieDe(), w = a ? Math.min(W * .34, H * .72) : Math.min(W * .7, H * .5), h = forma === "circulo" ? w : a ? H * .78 : Math.min(H * .5, w * 1.28), x = a ? W * .73 : W * .57, y = a ? H * .5 : H * .1 + h / 2 + 20;
    const p = curva(P(t, 0, .62), EXPO), r = w * .56; marcas(p, k.tinta);
    con(() => { c.fillStyle = k.acento; c.beginPath(); c.arc(x - w * .34, y + h * .16, r * p, 0, TAU); c.fill(); });
    ventana(e, x, y, w, h, t, d, forma);
    if (e.etiqueta) con(() => { const q = curva(P(t, .45, .85), EXPO); if (q <= 0) return; c.font = estrecha(38, 600); c.letterSpacing = "5px"; const s = e.etiqueta.toUpperCase(), ew = c.measureText(s).width + 52, ex = Math.min(x + w / 2 - ew * .62, W - M * .6 - ew), ey = y - h * .3; c.beginPath(); c.rect(ex, ey - 36, ew * q, 72); c.clip(); c.fillStyle = k.tinta; c.fillRect(ex, ey - 36, ew, 72); c.fillStyle = k.papel; c.textAlign = "left"; c.fillText(s, ex + 28, ey + 14); });
    const y0 = a ? H * .2 : y + h / 2 - h * .05, m = monta(e.texto, LETRAS[e.letra ?? "serif"], a ? W * .46 - M : W - 2 * M, pie - y0 - (e.pie ? 90 : 0), a ? 150 : 158, 44, 1.04), yt = a ? H * .48 - m.alto / 2 : Math.max(y0, pie - m.alto - (e.pie ? 90 : 10));
    escribe(m, M, yt, t, e, d, k, { desde: .3, sombra: 0, orla: k.papel }); if (e.pie) { const q = curva(P(t, d * .4, d * .4 + .4), EXPO); raya(M, yt + m.alto + 38, 70, q, k.acento, 6); menudo(e.pie, M + 92, yt + m.alto + 50, 34, q, k.tinta, { versal: true, ancho: W - 2 * M - 92 }); }
  },
  /** Una palabra enorme que se sale del papel y, encima, lo que quieres decir. */
  fantasma(e, t, d) {
    const k = tonos(e), M = margen(), f = LETRAS[e.letra ?? "condensada"], alto = H * (ancha() ? .8 : .36), tam = alto * 1.28, p = curva(P(t, 0, .7), EXPO);
    con(() => { c.font = f(tam); c.letterSpacing = `${-tam * .03}px`; c.textAlign = "left"; const w = c.measureText(e.palabra).width, sobra = Math.max(w - W * .92, W * .16), x = -W * .03 - sobra * mez(.1, .62, P(t, 0, d)), y = ancha() ? H * .84 : H * .47; c.globalAlpha *= p * (k.rojo ? .2 : claro ? .1 : .13); c.fillStyle = k.tinta; c.fillText(e.palabra, x, y + (1 - p) * 90); });
    raya(M, H * (ancha() ? .3 : .5), W - 2 * M, curva(P(t, .1, .8), FRENTE), k.acento, 7); const y0 = H * (ancha() ? .34 : .53), m = monta(e.texto, serif, W - 2 * M, pieDe() - y0 - (e.pie ? 90 : 0), 132, 44, 1.08);
    escribe(m, M, y0, t, e, d, k, { desde: .25 }); if (e.pie) menudo(e.pie, M, y0 + m.alto + 70, 34, curva(P(t, d * .4, d * .4 + .4), EXPO), k.tinta, { versal: true, ancho: W - 2 * M });
  },
  /** Ficha con renglones numerados; «nombre|dato» pone el dato a la derecha. */
  ficha(e, t, d) {
    const k = tonos(e), M = margen(), n = e.items.length, y0 = H * (ancha() ? .12 : .17), m = monta(e.texto, serif, W - 2 * M, H * .22, 128, 48, 1.04), pie = pieDe(), y1 = y0 + m.alto + 70, h = Math.min(190, (pie - y1) / n), voz = e.tiempos ? Math.max(0, ...e.tiempos) + .25 : .35, cada = Math.min(.42, Math.max(.12, (d - voz - .6) / n));
    marcas(curva(P(t, .1, .6), EXPO), k.tinta); escribe(m, M, y0, t, e, d, k);
    e.items.forEach((it, i) => { const q = curva(P(t, voz + i * cada, voz + i * cada + .45), EXPO), y = y1 + i * h; if (q <= 0) return; const [a, b] = it.split("|"), s = Math.min(62, h * .42); raya(M, y, W - 2 * M, q, k.tinta, 2);
      con(() => { c.globalAlpha *= q; c.textBaseline = "alphabetic"; c.textAlign = "left"; const yt = y + h / 2 + s * .36 + (1 - q) * 24; c.font = estrecha(s * .62, 600); c.fillStyle = luz(k.acento) > .5 && claro ? k.tinta : k.acento; c.fillText(String(i + 1).padStart(2, "0"), M, yt); c.font = serif(s, 700); c.fillStyle = k.tinta; let bw = 0; if (b) { c.font = estrecha(s * 1.06, 700); bw = c.measureText(b).width; c.textAlign = "right"; c.fillText(b, W - M, yt, (W - 2 * M) * .4); c.textAlign = "left"; c.font = serif(s, 700); } c.fillText(a, M + 92, yt, W - 2 * M - 92 - Math.min(bw, (W - 2 * M) * .4) - (b ? 30 : 0)); }); });
    raya(M, y1 + n * h, W - 2 * M, curva(P(t, voz + n * cada, voz + n * cada + .5), EXPO), k.tinta, 2);
  },
  /** Página partida en dos: una idea arriba en claro y su contraria abajo en oscuro. */
  partida(e, t, d) {
    const a = ancha(), M = margen(), p = curva(P(t, 0, .55), FRENTE), cl = clara(), os = oscura(), corte = Math.min(d * .42, 1.4), q = curva(P(t, corte - .25, corte + .25), FRENTE), medio = a ? W / 2 : H * .47, dos = a ? W - medio : H - medio;
    con(() => { c.fillStyle = cl; if (a) c.fillRect(0, -H * (1 - p), medio, H); else c.fillRect(-W * (1 - p), 0, W, medio); c.fillStyle = os; if (a) c.fillRect(W - dos * q, 0, dos * q, H); else c.fillRect(0, H - dos * q, W, dos * q); if (q > 0) { c.fillStyle = tema.clave; if (a) c.fillRect(W - dos * q - 5, 0, 10, H); else c.fillRect(0, H - dos * q - 5, W, 10); } });
    const an = a ? W / 2 - 2 * M : W - 2 * M, f = LETRAS[e.letra ?? "serif"], pie = pieDe(), m1 = monta(e.texto, f, an, (a ? pie : medio) - H * .16, 150, 44, 1.06), m2 = monta(e.otro, f, an, (a ? pie - H * .16 : pie - medio - 90), 150, 44, 1.06);
    con(() => { if (a) { c.beginPath(); c.rect(0, 0, W - dos * q, H); c.clip(); } escribe(m1, M, a ? H * .48 - m1.alto / 2 : H * .1 + (medio - H * .1 - m1.alto) / 2, t, e, corte, { tinta: os, acento: tema.clave }); });
    if (t > corte - .1) con(() => escribe(m2, a ? medio + M : M, a ? H * .48 - m2.alto / 2 : medio + (pie - medio - m2.alto) / 2, t - corte, e, d - corte, { tinta: cl, acento: tema.clave }, { tiempos: null, desde: .08 }));
  },
});
})();
