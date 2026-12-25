// Motor de motion graphics de Video Studio 777. Cada fotograma depende solo del tiempo: siempre sale igual.
"use strict";
const TAU = Math.PI * 2;
let W = 1080, H = 1920, CX = 540, CY = 960; // unidades del lienzo: el lado corto mide siempre 1080
let c, guion, tema, img = {};
const lim = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const P = (t, a, b) => lim((t - a) / (b - a));                       // progreso 0-1 entre dos instantes
const sale = x => 1 - (1 - x) ** 3, entra = x => x ** 3;
const ambos = x => x < .5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2;
const muelle = x => x <= 0 ? 0 : x >= 1 ? 1 : 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2;
const mez = (a, b, x) => a + (b - a) * x;
/** Curva con dos tiradores [x1, y1, x2, y2], como en los editores: una Bézier que va de (0, 0) a (1, 1). La aplicación hace la misma cuenta en curvas.rs. */
function curva(p, k) {
  if (p <= 0) return 0; if (p >= 1) return 1;
  const en = (a, b, u) => 3 * a * u * (1 - u) ** 2 + 3 * b * u * u * (1 - u) + u ** 3; let a = 0, b = 1, u = p;
  for (let i = 0; i < 26; i++) { if (en(k[0], k[2], u) < p) a = u; else b = u; u = (a + b) / 2; }
  return en(k[1], k[3], u);
}
const azar = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const rgba = (hex, a) => `rgba(${[1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)).join()},${lim(a)})`;
const fuente = (tam, peso = 800) => `${peso} ${tam}px VS, "Segoe UI", sans-serif`;
const serif = (tam, peso = 700, cursiva = false) => `${cursiva ? "italic " : ""}${peso} ${tam}px VSSerif, Georgia, "Noto Serif", "DejaVu Serif", "Liberation Serif", serif`;
const estrecha = (tam, peso = 700) => `${peso} ${tam}px VSCondensada, "Bahnschrift Condensed", "Roboto Condensed", "Arial Narrow", "Liberation Sans Narrow", "DejaVu Sans Condensed", Impact, sans-serif`;
const mono = (tam, peso = 600) => `${peso} ${tam}px VSMono, Consolas, monospace`;
let claro = false; // el fondo de la escena que se está dibujando es claro
const suma = () => claro ? "source-over" : "lighter", blanco = a => claro ? `rgba(27,20,54,${lim(a)})` : `rgba(255,255,255,${lim(a)})`;
const tinta = hex => !claro || luz(hex) < .5 ? hex : luz(hex) > .9 ? "#1B1436" : "#4F4868"; // color que se lee sobre el fondo de ahora
/** Pone las medidas del lienzo; se llama una vez, con el tamaño en píxeles. */
function formato(ancho, alto) { const k = 1080 / Math.min(ancho, alto); W = ancho * k; H = alto * k; CX = W / 2; CY = H / 2; escala = ancho / W; }
const vertical = () => H > W * 1.6, apaisado = () => W > H * 1.2;
const con = f => { c.save(); f(); c.restore(); };
function caja(x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, r); }
function brillo(x, y, r, color, a) {
  const g = c.createRadialGradient(x, y, 0, x, y, r);
  g.addColorStop(0, rgba(color, a)); g.addColorStop(.35, rgba(color, a * .35)); g.addColorStop(1, rgba(color, 0));
  c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r);
}
function oro(y0, y1) {
  if (luz(tema.clave) < .5) return tema.clave; // un acento oscuro, como el rojo editorial, va plano: el degradado es solo para dorados y claros
  const g = c.createLinearGradient(0, y0, 0, y1);
  if (claro) { g.addColorStop(0, mezcla(tema.a, "#000000", .08)); g.addColorStop(1, mezcla(tema.a, "#000000", .42)); return g; }
  g.addColorStop(0, "#FFF4C2"); g.addColorStop(.55, tema.clave); g.addColorStop(1, "#EE9F12"); return g;
}

/* ---- texto: palabra a palabra, de borrosa a nítida; **clave** en dorado ---- */
function lineas(txt) {
  let clave = false;
  return txt.split("\n").map(l => l.split(" ").map(p => {
    if (p.startsWith("**")) clave = true;
    const w = { t: p.replaceAll("**", ""), k: clave };
    if (/\*\*\S*$/.test(p.slice(p.startsWith("**") ? 2 : 0))) clave = false;
    return w;
  }));
}
function texto(txt, y, tam, t, o = {}) {
  const { paso = .085, peso = 800, color = "#FFFFFF", x = CX, ancho = 930, inter = 1.12 } = o;
  const ls = lineas(txt);
  c.font = fuente(tam, peso);
  const mayor = Math.max(...ls.map(l => c.measureText(l.map(w => w.t).join(" ")).width));
  if (mayor > ancho) tam *= ancho / mayor;
  c.font = fuente(tam, peso); c.textBaseline = "alphabetic"; c.textAlign = "left";
  const esp = c.measureText(" ").width;
  let n = 0;
  ls.forEach((l, i) => {
    let px = x - c.measureText(l.map(w => w.t).join(" ")).width / 2;
    const py = y + i * tam * inter;
    for (const w of l) {
      const e = sale(P(t, n * paso, n * paso + .38)); n++;
      const an = c.measureText(w.t).width;
      if (e > 0) con(() => {
        c.globalAlpha *= e;
        if (e < .97) c.filter = `blur(${((1 - e) * tam * .16 * escala).toFixed(1)}px)`;
        if (w.k && !claro) { c.shadowColor = rgba(tema.clave, .45); c.shadowBlur = 40 * escala; }
        c.fillStyle = w.k ? oro(py - tam * .75, py) : tinta(color);
        c.fillText(w.t, px, py + (1 - e) * tam * .35);
      });
      px += an + esp;
    }
  });
  return y + (ls.length - 1) * tam * inter;
}

/** Reparte un texto en líneas que quepan; baja el tamaño hasta que entren en 'alto'. Devuelve [líneas, tamaño]. */
function reparte(txt, ancho, alto, tam, min = 30, peso = 800) {
  for (;; tam -= 4) {
    c.font = fuente(tam, peso); const an = s => c.measureText(s.replaceAll("**", "")).width, ls = [];
    for (const l of txt.split("\n")) { let v = ""; for (const p of l.split(" ")) { if (v && an(v + " " + p) > ancho) { ls.push(v); v = p; } else v = v ? v + " " + p : p; } ls.push(v); }
    if (tam <= min || ls.length * tam * 1.18 <= alto && ls.every(l => an(l) <= ancho)) return [ls, tam];
  }
}
const cifra = v => { const [a, b] = (Math.abs(v) >= 100 || Number.isInteger(v) ? Math.round(v).toString() : (Math.round(v * 10) / 10).toString()).split("."); return (a.length > 4 ? a.replace(/\B(?=(\d{3})+$)/g, " ") : a) + (b ? "," + b : ""); };
/** Marca de visto que se dibuja sola con p de 0 a 1. */
function visto(x, y, s, p, color, g = 10) { if (p <= 0) return; con(() => { c.strokeStyle = color; c.lineWidth = g; c.lineCap = c.lineJoin = "round"; c.setLineDash([s * 2 * p, s * 3]); c.beginPath(); c.moveTo(x - s * .5, y + s * .04); c.lineTo(x - s * .12, y + s * .4); c.lineTo(x + s * .56, y - s * .42); c.stroke(); }); }

/* ---- formatos: cada escena está pensada en un vertical de 1080x1920; en los demás se recolocan sus partes ---- */
/** Dibuja f como si el lienzo fuera ese vertical, y lleva lo que ocupa 'de' [x0, y0, x1, y1] al centro del hueco 'a' sin ampliar más de 'max'. */
function encaja(de, a, max, f) {
  const z = Math.min(max, (a[2] - a[0]) / (de[2] - de[0]), (a[3] - a[1]) / (de[3] - de[1])), antes = [W, H, CX, CY, escala];
  con(() => { c.translate((a[0] + a[2]) / 2, (a[1] + a[3]) / 2); c.scale(z, z); c.translate(-(de[0] + de[2]) / 2, -(de[1] + de[3]) / 2); [W, H, CX, CY, escala] = [1080, 1920, 540, 960, escala * z]; try { f(); } finally { [W, H, CX, CY, escala] = antes; } });
}
const pie = () => H - (guion.subs ? H * .19 : 50); // hasta dónde se puede usar sin pisar los subtítulos
/** Dos partes: en horizontal van una al lado de otra; en cuadrado y 4:5, juntas y más compactas; en vertical, tal cual. */
function reparto(uno, otro, f1, f2) {
  if (vertical()) { f1(); f2(); } else if (apaisado()) { encaja(uno, [80, 60, W * .47, pie()], 1.15, f1); encaja(otro, [W * .5, 50, W - 70, pie()], 1.15, f2); }
  else encaja([Math.min(uno[0], otro[0]), Math.min(uno[1], otro[1]), Math.max(uno[2], otro[2]), Math.max(uno[3], otro[3])], [46, 44, W - 46, pie()], 1.1, () => { f1(); f2(); });
}
/** Para escenas que llenan el cuadro: conserva la altura de siempre, enseña de y0 a y1 y ensancha el lienzo (W y CX) lo que haga falta. */
function enAlto(y0, y1, f) {
  const z = H / (y1 - y0), antes = [W, H, CX, CY, escala];
  con(() => { c.scale(z, z); c.translate(0, -y0); [W, H, CX, CY, escala] = [W / z, 1920, CX / z, 960, escala * z]; try { f(); } finally { [W, H, CX, CY, escala] = antes; } });
}
const LLENAS = { texto3d: [330, 1530], cubo: [190, 1690], bloques: [110, 1670], mundo: [200, 1690], ranking3d: [190, 1690], carta: [200, 1690] }; // las de tresd.js
const solo = (de, max, f) => vertical() ? f() : encaja(de, [50, 44, W - 50, pie()], max, f);
/** Hueco que ocupa un título escrito con texto(txt, y, tam). */
const rotulado = (txt, y, tam) => [75, y - tam, 1005, y + (txt.split("\n").length - 1) * tam * 1.12 + tam * .3];
/** Título de siempre y, debajo o al lado, el cuerpo de la escena, que ocupa 'de'. */
const conTitulo = (e, y, tam, t, de, f) => reparto(rotulado(e.texto, y, tam), de, () => texto(e.texto, y, tam, t), f);

/* ---- piezas ---- */
/** Capas que no cambian: se dibujan una vez al tamaño final y se pegan en píxeles enteros. */
const fijas = {};
function pega(nombre, w, h, dibuja, x, y) {
  const k = nombre + escala; if (!fijas[k]) { const o = fijas[k] = new OffscreenCanvas(Math.ceil(w * escala), Math.ceil(h * escala)), prev = c; c = o.getContext("2d"); c.scale(escala, escala); dibuja(); c = prev; }
  const m = c.getTransform(); c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(fijas[k], Math.round(x * escala), Math.round(y * escala)); c.setTransform(m);
}
/** Estela de luz sobre una elipse: cabeza blanca y cola que se apaga. */
function estela(x, y, rx, ry, giro, ang, largo, color, g = 7, a = 1) {
  con(() => {
    c.translate(x, y); c.rotate(giro); c.globalCompositeOperation = suma(); c.lineCap = "butt";
    const N = 40;
    for (let i = 0; i < N; i++) {
      const f = i / N, a0 = ang - largo * (1 - f), a1 = ang - largo * (1 - f - 1.02 / N);
      for (const [k, al] of [[1, .95], [3.4, .16]]) {
        c.strokeStyle = rgba(color, a * al * f * f); c.lineWidth = g * k * (.25 + .75 * f);
        c.beginPath(); c.ellipse(0, 0, rx, ry, 0, a0, a1, largo < 0); c.stroke();
      }
    }
    const hx = Math.cos(ang) * rx, hy = Math.sin(ang) * ry;
    brillo(hx, hy, g * 9, color, a * .9); c.fillStyle = `rgba(255,255,255,${a})`;
    c.beginPath(); c.arc(hx, hy, g * 1.25, 0, TAU); c.fill();
  });
}
/** Átomo de Quarki, dibujado aquí: tres órbitas con su electrón y un núcleo con aro. */
function atomo(x, y, r, T, a = 1, abre = 1) {
  con(() => {
    c.globalAlpha *= a;
    for (let i = 0; i < 3; i++) {
      const g = i * Math.PI / 3 + .3 + T * .12;
      con(() => { c.translate(x, y); c.rotate(g); c.strokeStyle = rgba(i % 2 ? tema.b : tema.a, .33); c.lineWidth = r * .022;
        c.beginPath(); c.ellipse(0, 0, r * abre, r * .38 * abre, 0, 0, TAU); c.stroke(); });
      estela(x, y, r * abre, r * .38 * abre, g, T * (2.3 + i * .35) + i * 2.1, 2.5, i % 2 ? tema.b : tema.a, r * .034);
    }
    brillo(x, y, r * .75, tema.a, .55);
    c.fillStyle = "#07050F"; c.beginPath(); c.arc(x, y, r * .2, 0, TAU); c.fill();
    c.lineWidth = r * .035; const g = c.createLinearGradient(x - r * .2, y, x + r * .2, y);
    g.addColorStop(0, tema.b); g.addColorStop(1, tema.a); c.strokeStyle = g; c.stroke();
  });
}
function rayos(T, a, y = CY, n = 90) {
  con(() => { c.globalCompositeOperation = suma(); c.lineCap = "round";
    for (let i = 0; i < n; i++) {
      const an = azar(i) * TAU, v = (azar(i + 7) + T * (.35 + azar(i + 3) * .5)) % 1, r0 = 150 + v * v * 1300, l = 20 + v * 170;
      c.strokeStyle = rgba([tema.a, tema.b, "#FFFFFF", tema.clave][i % 4], a * v * .8); c.lineWidth = 1 + v * 4;
      c.beginPath(); c.moveTo(CX + Math.cos(an) * r0, y + Math.sin(an) * r0);
      c.lineTo(CX + Math.cos(an) * (r0 + l), y + Math.sin(an) * (r0 + l)); c.stroke();
    } });
}
const ICONO = {
  enlace: "M42 58 L58 42 M46 34 L56 24 a14 14 0 0 1 20 20 L66 54 M54 66 L44 76 a14 14 0 0 1 -20 -20 L34 46",
  voz: "M50 18 a12 12 0 0 1 12 12 V48 a12 12 0 0 1 -24 0 V30 a12 12 0 0 1 12 -12 M26 46 a24 24 0 0 0 48 0 M50 70 V84",
  evento: "M22 28 H78 V80 H22 Z M22 44 H78 M36 18 V34 M64 18 V34 M40 62 L48 70 L62 54",
  escudo: "M50 16 L78 26 V50 C78 68 64 80 50 86 C36 80 22 68 22 50 V26 Z M38 50 L47 59 L63 41",
  idioma: "M50 18 a32 32 0 1 0 .1 0 M18 50 H82 M50 18 C34 34 34 66 50 82 M50 18 C66 34 66 66 50 82",
  lupa: "M44 20 a24 24 0 1 0 .1 0 M62 62 L82 82",
  aviso: "M50 18 a22 22 0 0 1 22 22 V56 L80 68 H20 L28 56 V40 a22 22 0 0 1 22 -22 M42 78 a8 8 0 0 0 16 0",
  corazon: "M50 80 C20 58 16 42 24 32 C34 20 46 26 50 36 C54 26 66 20 76 32 C84 42 80 58 50 80 Z",
};
function icono(n, x, y, s, color) {
  con(() => { c.translate(x - s / 2, y - s / 2); c.scale(s / 100, s / 100); c.strokeStyle = color; c.lineWidth = 7;
    c.lineCap = c.lineJoin = "round"; c.stroke(new Path2D(ICONO[n])); });
}
function globo(x, y, w, h, color, borde, a = 1) {
  con(() => { c.globalAlpha *= a; caja(x, y, w, h, 30); c.fillStyle = color; c.fill(); c.strokeStyle = borde; c.lineWidth = 2.5; c.stroke(); });
}

/* ---- panel de chat en un lienzo aparte, para poder inclinarlo en perspectiva ---- */
let hoja;
function panel(e, t) {
  const Z = 1.24, w = 770, alto = 64 + e.respuesta.length * 60 + (e.codigo ? 118 : 0), h = 376 + alto + 44, prev = c, k = escala * 1.15 * Z;
  const cabe = (txt, f, tam, max) => { c.font = f(tam); c.font = f(tam * Math.min(1, max / c.measureText(txt).width)); };
  hoja ??= new OffscreenCanvas(Math.round(w * k), Math.round(860 * k)); // 860: panel con 4 líneas y código
  c = hoja.getContext("2d"); c.setTransform(k, 0, 0, k, 0, 0); c.clearRect(0, 0, w, 860);
  c.textAlign = "left"; c.textBaseline = "alphabetic";
  caja(2, 2, w - 4, h - 4, 44); c.fillStyle = "#1C1D2B"; c.fill();
  c.strokeStyle = rgba(tema.a, .75); c.lineWidth = 3; c.stroke();
  c.fillStyle = "#8C90AC"; c.font = fuente(38, 700); c.fillText("#  " + e.canal, 48, 74);
  c.fillStyle = "rgba(255,255,255,.08)"; c.fillRect(0, 108, w, 2);
  const nombre = (y, n, color, bot) => {
    c.font = fuente(38, 800); c.fillStyle = color; c.fillText(n, 160, y);
    if (bot) { const x = 176 + c.measureText(n).width; caja(x, y - 31, 76, 38, 9); c.fillStyle = "#5865F2"; c.fill();
      c.fillStyle = "#FFF"; c.font = fuente(24, 800); c.fillText("BOT", x + 13, y - 3); }
  };
  const escribe = P(t, .35, 1.15), n = Math.ceil(e.pregunta.length * escribe);
  con(() => { c.beginPath(); c.arc(92, 196, 42, 0, TAU); c.clip();
    if (img.avatar) c.drawImage(img.avatar, 50, 154, 84, 84); else { c.fillStyle = tema.clave; c.fill(); } });
  nombre(186, e.usuario, tema.clave);
  c.fillStyle = "#F1F2F8"; cabe(e.pregunta, x => fuente(x, 600), 42, 560); c.fillText(e.pregunta.slice(0, n), 160, 240);
  if (escribe < 1 && t % .3 < .18) c.fillRect(166 + c.measureText(e.pregunta.slice(0, n)).width, 206, 4, 40);
  if (t > 1.3) {
    const a = sale(P(t, 1.3, 1.55));
    con(() => {
      c.globalAlpha = a; c.fillStyle = "#0B0914"; c.beginPath(); c.arc(92, 356, 42, 0, TAU); c.fill();
      atomo(92, 356, 36, t); nombre(346, e.bot, "#C4B5FD", true);
      if (t < 1.75) for (let i = 0; i < 3; i++) { c.fillStyle = `rgba(255,255,255,${.35 + .5 * Math.max(0, Math.sin(t * 11 - i))})`;
        c.beginPath(); c.arc(176 + i * 30, 392, 9, 0, TAU); c.fill(); }
    });
    if (t >= 1.75) {
      con(() => { c.globalAlpha = P(t, 1.75, 1.9); caja(160, 376, 570, alto, 20); c.fillStyle = "#11121D"; c.fill();
        c.fillStyle = tema.a; caja(160, 376, 9, alto, 5); c.fill(); });
      e.respuesta.forEach((l, i) => con(() => { const q = sale(P(t, 1.85 + i * .22, 2.15 + i * .22));
        c.globalAlpha = q; c.fillStyle = "#E4E6F2"; cabe(l, x => fuente(x, 600), 40, 510); c.fillText(l, 200, 444 + i * 60 + (1 - q) * 18); }));
      if (e.codigo) con(() => { const y = 404 + e.respuesta.length * 60, t0 = 1.95 + e.respuesta.length * .22;
        c.globalAlpha = P(t, t0, t0 + .15); caja(196, y, 510, 86, 16); c.fillStyle = "#05060C"; c.fill();
        c.fillStyle = "#5EEAD4"; cabe(e.codigo, x => mono(x), 40, 460); c.fillText(e.codigo.slice(0, Math.ceil(e.codigo.length * P(t, t0 + .1, t0 + .6))), 226, y + 56); });
    }
  }
  c = prev; return [w, h, k, Z];
}
/** Giro real en Y: columnas estrechas con su propia escala según la profundidad. */
function inclina(w, h, k, x, y, ang, s) {
  const foco = 1700, paso = 5, co = Math.cos(ang), se = Math.sin(ang);
  const X = u => { const z = (u - w / 2) * se; return [x + (u - w / 2) * co * s * foco / (foco + z), s * foco / (foco + z)]; };
  for (let u = 0; u < w; u += paso) {
    const [x0, e0] = X(u), [x1] = X(Math.min(w, u + paso));
    c.drawImage(hoja, u * k, 0, Math.min(paso, w - u) * k, h * k, x0, y - h / 2 * e0, x1 - x0 + .8, h * e0);
  }
}

/* ---- capas: fotos, vídeos y textos encima de la escena. salida.js deja en 'fotos' la imagen de cada instante ---- */
const CRECE = 1.08, MARGEN = 80, fotos = {}, hechas = {}; // hechas: lo que no cambia de cada capa, ya dibujado a su tamaño
const activa = (q, T) => T >= q.ini - 1e-6 && T < q.fin - 1e-6;
/** Qué fotograma extraído toca: por encima de velocidad 1 ya vienen saltados; por debajo se repiten. Igual que en layers.py. */
const cuadro = (q, T) => { const v = Math.min(1, q.velocidad ?? 1), n = Math.max(0, Math.floor((T - q.ini) * 30 * v + .01)); return q.alreves ? Math.max(0, Math.min(q.tope, Math.floor(q.largo * 30 * v + .01) - 1) - n) : Math.min(q.tope, n); };
const base = q => (q.cubre ? 1 : Math.max(...(q.claves.some(k => "ancho" in k) ? q.claves.filter(k => "ancho" in k).map(k => k.ancho) : [q.ancho]))) * W;
/** Valor de un campo en el segundo t de la capa: suave entre claves, y quieto antes de la primera y después de la última. */
function valor(q, campo, t) {
  const k = q.claves.filter(k => campo in k); if (!k.length) return q[campo]; if (t <= k[0].t) return k[0][campo];
  for (let i = 1; i < k.length; i++) if (t < k[i].t) { const p = P(t, k[i - 1].t, k[i].t); return mez(k[i - 1][campo], k[i][campo], k[i - 1].curva ? curva(p, k[i - 1].curva) : ambos(p)); }
  return k.at(-1)[campo];
}
/** Cómo entra o sale: p va de 0 (fuera) a 1 (en su sitio). */
const MUEVE = {
  ninguna: () => ({}), aparece: p => ({ a: sale(p) }), sube: p => ({ a: sale(p), y: (1 - sale(p)) * 170 }), zoom: p => ({ a: sale(p), z: mez(.55, 1, sale(p)) }),
  rebota: p => ({ a: lim(p * 4), z: Math.max(0, muelle(p)) }), gira: p => ({ a: sale(p), z: mez(.6, 1, sale(p)), g: (1 - sale(p)) * -.9 }),
  lateral: (p, x, w) => ({ x: (1 - sale(p)) * (x < W / 2 ? -x - w / 2 : W - x + w / 2) }),
};
/** Entrada o salida a medida: p de 0 (fuera) a 1 (en su sitio). Al salir sigue en el mismo sentido en vez de volver por donde vino. */
function aMedida(m, p, sale) { const e = curva(p, m.curva), r = 1 - e, s = sale ? -1 : 1; return { a: lim(e * 1.4), x: r * m.lado * s, y: r * m.sube * s, z: Math.max(0, mez(m.escala, 1, e)), b: Math.max(0, r) * m.desenfoque }; }
function silueta(q, w, h) { if (q.cubre || q.forma === "libre") { c.beginPath(); c.rect(-w / 2, -h / 2, w, h); } else caja(-w / 2, -h / 2, w, h, q.forma === "circulo" ? w / 2 : Math.min(36, w / 2, h / 2)); }
function rellena(b, w, h) { const k = Math.min(b.width / w, b.height / h); c.drawImage(b, (b.width - w * k) / 2, (b.height - h * k) / 2, w * k, h * k, -w / 2, -h / 2, w, h); }
/** Dibuja una vez, en su propio lienzo, un objeto de w x h centrado; 'nitidez' es lo máximo que llegará a crecer. */
function estampa(w, h, m, nitidez, dibuja) {
  const k = escala * nitidez, o = new OffscreenCanvas(Math.max(1, Math.ceil((w + 2 * m) * k)), Math.max(1, Math.ceil((h + 2 * m) * k))), prev = c;
  c = o.getContext("2d"); c.setTransform(k, 0, 0, k, o.width / 2, o.height / 2); dibuja(); c = prev; return { o, w, h, k };
}
function rotulo(q) { // texto con **clave** en dorado y caja opcional
  c.font = fuente(q.tam); const ls = lineas(q.texto), esp = c.measureText(" ").width, an = ls.map(l => c.measureText(l.map(p => p.t).join(" ")).width), pad = q.fondo ? 30 : 0;
  const alto = q.tam * 1.16, w = Math.max(...an, 1) + 2 * pad, h = ls.length * alto + 2 * pad;
  return estampa(w, h, MARGEN, q.movimiento ? CRECE : 1, () => {
    if (q.fondo) con(() => { if (q.sombra) { c.shadowColor = "rgba(0,0,0,.5)"; c.shadowBlur = 44 * escala; c.shadowOffsetY = 14 * escala; } caja(-w / 2, -h / 2, w, h, 18); c.fillStyle = q.fondo; c.fill(); });
    c.font = fuente(q.tam); c.textAlign = "left"; c.textBaseline = "alphabetic";
    ls.forEach((l, i) => { let x = -an[i] / 2; const y = -h / 2 + pad + (i + .5) * alto + q.tam * .36;
      for (const p of l) con(() => {
        if (!q.fondo && (p.k || q.sombra)) { c.shadowColor = q.sombra ? "rgba(0,0,0,.65)" : rgba(tema.clave, .45); c.shadowBlur = (q.sombra ? 24 : 40) * escala; c.shadowOffsetY = q.sombra ? 6 * escala : 0; }
        c.fillStyle = p.k ? oro(y - q.tam * .75, y) : q.color; c.fillText(p.t, x, y); x += c.measureText(p.t).width + esp; });
    });
  });
}
/** Borde blanco de pegatina alrededor de la silueta de lo que haya en 'o'. */
function troquela(o, w, h, t) {
  const s = new OffscreenCanvas(o.width, o.height), x = s.getContext("2d"); x.drawImage(o, 0, 0); x.globalCompositeOperation = "source-in"; x.fillStyle = "#FFFDF8"; x.fillRect(0, 0, s.width, s.height);
  const m = new OffscreenCanvas(Math.ceil((w + 2 * t) * escala), Math.ceil((h + 2 * t) * escala)), y = m.getContext("2d"); y.scale(escala, escala); y.translate(w / 2 + t, h / 2 + t);
  for (let i = 0; i < 32; i++) { const a = i / 32 * TAU, r = t * (.9 + .1 * azar(i)); y.drawImage(s, -w / 2 + Math.cos(a) * r, -h / 2 + Math.sin(a) * r, w, h); } y.drawImage(s, -w / 2, -h / 2, w, h);
  c.drawImage(m, -w / 2 - t, -h / 2 - t, w + 2 * t, h + 2 * t);
}
function lamina(q) { // foto entera, o solo la sombra si es un vídeo
  const b = fotos[q.id].b, w = base(q), h = q.cubre ? H : q.forma === "circulo" ? w : w * b.height / b.width, s = q.sombra && !q.cubre, foto = q.tipo === "imagen", suelto = foto && q.forma === "libre";
  if (!foto && !s) return { w, h };
  const r = estampa(w, h, s || q.troquel && foto ? MARGEN : 0, q.movimiento ? CRECE : 1, () => {
    const sombra = () => { if (s) { c.shadowColor = "rgba(0,0,0,.55)"; c.shadowBlur = 44 * escala; c.shadowOffsetY = 14 * escala; } };
    if (s && !suelto) { con(() => { sombra(); silueta(q, w, h); c.fillStyle = "#000"; c.fill(); });
      con(() => { c.globalCompositeOperation = "destination-out"; silueta(q, w - 3, h - 3); c.fill(); }); } // hueca: no oscurece lo que tenga transparencia
    if (foto && q.troquel && !q.cubre) con(() => { const o = new OffscreenCanvas(Math.ceil(w * escala), Math.ceil(h * escala)), p = c; c = o.getContext("2d"); c.setTransform(escala, 0, 0, escala, o.width / 2, o.height / 2); if (!suelto) { silueta(q, w, h); c.clip(); } rellena(b, w, h); c = p; if (suelto && s) { c.shadowColor = "rgba(0,0,0,.5)"; c.shadowBlur = 40 * escala; c.shadowOffsetY = 12 * escala; } troquela(o, w, h, q.troquel); });
    if (foto) con(() => { c.imageSmoothingQuality = "high"; if (suelto) { if (!q.troquel) sombra(); } else if (!q.cubre) { silueta(q, w, h); c.clip(); } rellena(b, w, h); }); // un logotipo sin fondo da sombra con su forma
  });
  if (foto) { b.close(); fotos[q.id].b = null; }
  return r;
}
function capas(T) {
  for (const q of guion.capas ?? []) {
    if (!activa(q, T)) continue;
    const t = T - q.ini, d = q.fin - q.ini, h = hechas[q.id] ??= hazElemento(q) ?? (q.tipo === "texto" ? rotulo(q) : lamina(q)), v = k => valor(q, k, t), x = q.cubre ? CX : v("x") * W, y = q.cubre ? CY : v("y") * H;
    const mide = (q.tipo === "texto" || q.cubre ? 1 : v("ancho") * W / h.w) * (q.movimiento ? mez(1, CRECE, t / d) : 1), me = q.entrada === "medida", ms = q.salida === "medida", en = Math.min(me ? q.entra_con.dur : .4, me ? d : d / 2), fu = Math.min(ms ? q.sale_con.dur : .3, ms ? d : d / 2);
    const E = t >= en ? {} : me ? aMedida(q.entra_con, t / en) : MUEVE[q.entrada](t / en, x, h.w * mide), S = t <= d - fu ? {} : ms ? aMedida(q.sale_con, P(d - t, 0, fu), true) : MUEVE[q.salida](P(d - t, 0, fu), x, h.w * mide), b = (v("desenfoque") ?? 0) + (E.b ?? 0) + (S.b ?? 0);
    const a = v("opacidad") * (E.a ?? 1) * (S.a ?? 1), z = mide * (E.z ?? 1) * (S.z ?? 1), g = v("giro") * Math.PI / 180 + (E.g ?? 0) - (S.g ?? 0), px = x + (E.x ?? 0) + (S.x ?? 0), py = y + (E.y ?? 0) + (S.y ?? 0);
    if (a <= 0 || z <= 0) continue;
    if (h.propio) { pintaElemento(q, h, { t, a, z, g, px, py, b }); continue; }
    con(() => {
      c.globalCompositeOperation = MEZCLA_CAPA[q.mezcla] ?? "source-over";
      c.globalAlpha *= a; c.imageSmoothingQuality = z < .5 ? "medium" : "low"; if (b > .2) c.filter = `blur(${(b * escala).toFixed(2)}px)`;
      if (h.o && !g && Math.abs(z * escala / h.k - 1) < 1e-4) { c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(h.o, Math.round(px * escala - h.o.width / 2), Math.round(py * escala - h.o.height / 2)); } // quieta: se pega en píxeles enteros
      else if (h.o) { c.translate(px, py); c.rotate(g); c.scale(z / h.k, z / h.k); c.drawImage(h.o, -h.o.width / 2, -h.o.height / 2); }
      if (q.tipo === "video") { c.setTransform(escala, 0, 0, escala, 0, 0); c.translate(px, py); c.rotate(g); c.scale(z, z); if (!q.cubre && q.forma !== "libre") { silueta(q, h.w, h.h); c.clip(); } rellena(fotos[q.id].b, h.w, h.h); }
    });
  }
}
/** Ajuste de color de todo el cuadro. Los subtítulos se dibujan después y conservan el suyo. */
let tono; // filtro SVG con las curvas de color y la nitidez; se crea una vez
function curvas(k) {
  const z = [["sombras", v => (1 - v) ** 2.2], ["medios", v => 4 * v * (1 - v) * .8], ["luces", v => v ** 2.2]].filter(([n]) => k[n]?.fuerza); if (!z.length && !k.nitidez) return "";
  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255), tabla = n => Array.from({ length: 33 }, (_, i) => { const v = i / 32; return lim(v + z.reduce((s, [q, peso]) => { const c3 = rgb(k[q].color), m = c3[0] * .3 + c3[1] * .59 + c3[2] * .11; return s + (c3[n] - m) * peso(v) * k[q].fuerza * .55; }, 0)).toFixed(4); }).join(" ");
  const a = (k.nitidez ?? 0) * .9, d = document.createElement("div"); d.style.cssText = "position:absolute;width:0;height:0;overflow:hidden";
  d.innerHTML = `<svg width="0" height="0"><filter id="tono" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">${z.length ? `<feComponentTransfer>${["R", "G", "B"].map((f, n) => `<feFunc${f} type="table" tableValues="${tabla(n)}"/>`).join("")}</feComponentTransfer>` : ""}${a ? `<feConvolveMatrix order="3" preserveAlpha="true" edgeMode="duplicate" kernelMatrix="0 ${-a} 0 ${-a} ${1 + 4 * a} ${-a} 0 ${-a} 0"/>` : ""}</filter></svg>`;
  document.body.append(d); return "url(#tono)";
}
function colorea(lienzo) {
  const k = guion.color; if (!k) return; tono ??= curvas(k);
  const f = (k.brillo || k.contraste || k.saturacion ? `brightness(${1 + k.brillo * .5}) contrast(${1 + k.contraste * .5}) saturate(${1 + k.saturacion}) ` : "") + tono;
  if (f) con(() => { c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = "copy"; c.filter = f.trim(); c.drawImage(lienzo, 0, 0); });
  if (k.temperatura) con(() => { c.globalCompositeOperation = "soft-light"; c.fillStyle = rgba(k.temperatura > 0 ? "#FF8A1E" : "#1E7BFF", Math.abs(k.temperatura) * .55); c.fillRect(0, 0, W, H); });
  if (k.vineta) con(() => { c.globalAlpha = k.vineta; pega("vinetaC", W, H, () => { c.translate(CX, CY); c.scale(W / 1080, H / 1080); const v = c.createRadialGradient(0, 0, 330, 0, 0, 770); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(.55, "rgba(0,0,0,.42)"); v.addColorStop(1, "rgba(0,0,0,.95)"); c.fillStyle = v; c.fillRect(-540, -540, 1080, 1080); }, 0, 0); });
}

/* ---- subtítulos palabra a palabra ---- */
function subtitulos(T) {
  const s = guion.subs, g = s?.grupos.find(g => T >= g.a && T < g.b); if (!g) return;
  con(() => {
    let tam = s.tam; c.font = fuente(tam); const an = w => c.measureText(w).width, hueco = () => tam * .36, total = () => g.p.reduce((n, p) => n + an(p[2]) + hueco(), -hueco());
    if (total() > W - 140) { tam *= (W - 140) / total(); c.font = fuente(tam); }
    const w = total(), y = H * s.y, en = sale(P(T, g.a, g.a + .12)); let x = CX - w / 2, act = 0; g.p.forEach((p, i) => { if (T >= p[0]) act = i; });
    c.globalAlpha *= en; c.textAlign = "left"; c.textBaseline = "middle"; c.lineJoin = "round"; c.translate(0, (1 - en) * 24);
    if (s.estilo === "caja") { caja(x - 34, y - tam * .85, w + 68, tam * 1.7, tam * .4); c.fillStyle = "rgba(8,6,18,.84)"; c.fill(); }
    g.p.forEach((p, i) => { const a = an(p[2]), on = i === act && s.estilo !== "limpio", z = on ? 1 + .07 * Math.exp(-Math.max(0, T - p[0]) * 9) : 1;
      con(() => { c.translate(x + a / 2, y); c.scale(z, z);
        if (on && s.estilo === "caja") { caja(-a / 2 - tam * .16, -tam * .62, a + tam * .32, tam * 1.24, tam * .26); c.fillStyle = tema.a; c.fill(); }
        if (s.estilo !== "caja") { c.lineWidth = tam * .24; c.strokeStyle = "rgba(4,3,10,.88)"; c.strokeText(p[2], -a / 2, 0); }
        c.fillStyle = on && s.estilo === "karaoke" ? tema.clave : "#FFF"; c.fillText(p[2], -a / 2, 0); });
      x += a + hueco(); });
  });
}

/* ---- palabra convertida en puntos ---- */
const TP = { tam(txt) { c.font = fuente(460); return Math.min(460, 460 * 940 / c.measureText(txt).width); } }, memo = {};
function puntos(txt) {
  if (memo[txt]) return memo[txt]; const k = new OffscreenCanvas(1080, 540), prev = c; c = k.getContext("2d", { willReadFrequently: true }); const tam = TP.tam(txt); c.font = fuente(tam); c.textAlign = "center"; c.fillText(txt, CX, 430);
  const d = c.getImageData(0, 0, W, 540).data, r = []; for (let y = 0; y < 540; y += 9) for (let x = 0; x < W; x += 9) if (d[(y * W + x) * 4 + 3] > 120) r.push([x, y]); c = prev; return memo[txt] = r;
}

/* ---- escenas ---- */
const ESCENA = {
  perdidas(e, t) {
    conTitulo(e, 470, 118, t, [200, 740, 880, 800 + e.total * 104], () => {
    for (let i = 0; i < e.total; i++) {
      const en = sale(P(t, .1 + i * .07, .5 + i * .07)), viva = i === Math.floor(e.total / 2);
      const cae = viva ? 0 : entra(P(t, 1.35 + azar(i + 3) * .45, 2.35 + azar(i + 3) * .45));
      const gris = viva ? 0 : P(t, 1.0, 1.35), y = 800 + i * 104, w = 560 + azar(i + 11) * 200;
      if (en <= 0 || cae >= 1) continue;
      con(() => {
        const der = i % 2; c.translate(CX + (der ? 45 : -45) + (1 - en) * (der ? 400 : -400), y + cae * 1300);
        c.rotate(cae * (azar(i) - .5) * 1.9); c.globalAlpha = en * (1 - cae * .8);
        if (viva) { const p = sale(P(t, 1.5, 2)); c.scale(1 + p * .1, 1 + p * .1); brillo(0, 0, 480, tema.clave, .5 * p); }
        const p = viva ? P(t, 1.5, 1.8) : 0;
        globo(-w / 2, -42, w, 84, gris ? `rgba(${mez(58, 40, gris)},${mez(48, 40, gris)},${mez(110, 46, gris)},1)` : "#3A306E",
          p ? rgba(tema.clave, p) : rgba(tema.a, .7 * (1 - gris)));
        c.fillStyle = `rgba(255,255,255,${mez(.75, .22, gris)})`;
        for (let j = 0, x = -w / 2 + 40; x < w / 2 - 80; j++) { const l = Math.min(40 + azar(i * 9 + j) * 110, w / 2 - 40 - x); caja(x, -8, l, 16, 8); c.fill(); x += l + 20; }
      });
    }
    });
  },
  aro(e, t, d) {
    const r = 400, g = ambos(P(t, 0, .75)), fuera = entra(P(t, d - .4, d)), R = r * (1 + fuera * 2.2);
    con(() => { c.globalCompositeOperation = suma(); c.lineCap = "round";
      for (const [an, al] of [[9, 1], [30, .22], [80, .08]]) { c.lineWidth = an; c.strokeStyle = al === 1 ? blanco(1 - fuera) : rgba(tema.clave, al * (1 - fuera));
        c.beginPath(); c.arc(CX, CY - 60, R, -Math.PI / 2, -Math.PI / 2 + TAU * g); c.stroke(); }
      const a = -Math.PI / 2 + TAU * g; if (g < 1) brillo(CX + Math.cos(a) * R, CY - 60 + Math.sin(a) * R, 170, "#FFFFFF", .9);
      brillo(CX, CY - 60, 900, tema.clave, .5 * (1 - P(t, .75, 1.3)) * (t > .75)); });
    texto(e.texto, CY - 5, e.tam ?? 170, t - .5, { ancho: 680 });
  },
  logo(e, t) {
    const y = 760, rayo = sale(P(t, 0, .35)), abre = muelle(P(t, .35, 1.05));
    reparto([130, 390, 950, 1130], [70, 1090, 1010, e.sub ? 1440 : 1350], () => {
    con(() => { c.globalCompositeOperation = suma(); const a = 1 - P(t, .35, .8);
      brillo(CX, y, 260 * rayo + 40, "#FFFFFF", a); const g = c.createLinearGradient(CX - 700 * rayo, 0, CX + 700 * rayo, 0);
      g.addColorStop(0, blanco(0)); g.addColorStop(.5, blanco(a)); g.addColorStop(1, blanco(0));
      c.fillStyle = g; c.fillRect(0, y - 4, W, 8); });
    if (abre > 0) atomo(CX, y, 330, t + 1, lim(abre), abre);
    }, () => {
    const tam = 190; c.font = fuente(tam); c.textAlign = "left"; const an = c.measureText(e.nombre).width, s = Math.min(1, 940 / an);
    let x = CX - an * s / 2; c.font = fuente(tam * s);
    [...e.nombre].forEach((l, i) => { const q = sale(P(t, .75 + i * .045, 1.15 + i * .045)), lw = c.measureText(l).width;
      if (q > 0) con(() => { c.globalAlpha *= q; if (q < .97) c.filter = `blur(${((1 - q) * 26 * escala).toFixed(1)}px)`; c.fillStyle = oro(1140, 1290);
        c.fillText(l, x + (1 - q) * 90, 1290); }); x += lw; });
    const b = P(t, 1.5, 2.1);
    if (b > 0 && b < 1) con(() => { const bx = mez(CX - 700, CX + 700, b), g = c.createLinearGradient(bx - 130, 0, bx + 130, 60);
      g.addColorStop(0, "rgba(255,255,255,0)"); g.addColorStop(.5, "rgba(255,255,255,.95)"); g.addColorStop(1, "rgba(255,255,255,0)");
      c.fillStyle = g; c.fillText(e.nombre, CX - an * s / 2, 1290); });
    if (e.sub) texto(e.sub, 1400, 60, t - 1.3, { peso: 600, color: "#C9CBE0" });
    });
  },
  chat(e, t, d) {
    if (guion.subs && vertical()) c.translate(0, -95);
    conTitulo(e, 400, 124, t, [60, 630, 1020, 1630], () => {
    const en = sale(P(t, .05, .9)), lado = e.lado === "der" ? -1 : 1, [w, h, k, Z] = panel(e, t);
    con(() => { c.globalAlpha *= P(t, .05, .4); brillo(CX, 1130, 760, tema.a, .4);
      inclina(w, h, k, CX + lado * mez(520, 6, en), 1130 + Math.sin(t * 1.3) * 10, lado * (mez(1.15, .36, en) - P(t, .9, d) * .3), mez(.8, 1, en) * Z); });
    });
  },
  rueda(e, t, d) {
    conTitulo(e, 430, 128, t, [80, 690, 1000, 1490], () => {
    const n = e.items.length, tramo = (d - .7) / n, q = lim((t - .45) / tramo, 0, n - 1 + .001), i0 = Math.floor(q), pos = Math.min(n - 1, i0 + ambos(P(q - i0, .62, 1)));
    con(() => { c.globalAlpha *= P(t, .2, .5); const y = 1090; brillo(CX, y, 560, tema.clave, .28);
      caja(100, y - 92, 880, 184, 92); c.fillStyle = blanco(.05); c.fill(); c.strokeStyle = rgba(tema.clave, .8); c.lineWidth = 4; c.stroke(); });
    e.items.forEach((it, i) => { const z = i - pos + (1 - sale(P(t, .2, .7))) * 2.5, a = Math.abs(z); if (a > 2.6) return;
      con(() => { c.globalAlpha *= P(t, .2, .5) * lim(1 - a * .36); const s = 1 - a * .17; c.translate(CX, 1090 + Math.sin(z * .55) * 390); c.scale(s, s * lim(1 - a * .07));
        if (a > .5) c.filter = `blur(${(a * 3.2 * escala).toFixed(1)}px)`; c.font = fuente(104); c.textAlign = "center"; c.textBaseline = "middle";
        c.fillStyle = a < .5 ? oro(-50, 50) : tinta("#A9ACC8"); c.fillText(it, 0, 6); }); });
    });
  },
  reloj(e, t, d) {
    if (guion.subs && vertical()) c.translate(0, -150); // deja sitio a los subtítulos; el lienzo se restaura al acabar la escena
    const y = 900, r = 420, g = ambos(P(t, .1, d - .7));
    reparto([50, 410, 1030, 1390], rotulado(e.texto, 1540, 84), () => {
    con(() => { c.translate(CX, y); c.lineCap = "round"; const en = sale(P(t, 0, .5)); c.rotate((1 - en) * -.8);
      for (let i = 0; i < 60; i++) { const on = i / 60 <= g, a = i / 60 * TAU - Math.PI / 2, l = i % 5 ? 26 : 52;
        c.globalAlpha = en; c.strokeStyle = on ? tema.b : blanco(.2); c.lineWidth = i % 5 ? 5 : 9;
        c.beginPath(); c.moveTo(Math.cos(a) * r, Math.sin(a) * r); c.lineTo(Math.cos(a) * (r + l * (on ? 1.15 : 1)), Math.sin(a) * (r + l * (on ? 1.15 : 1))); c.stroke(); } });
    estela(CX, y, r - 30, r - 30, 0, -Math.PI / 2 + TAU * g, 1.5, tema.b, 8, P(t, .1, .4));
    texto(e.centro, y + 20, 190, t - .15, { ancho: 640 });
    if (e.unidad) texto(e.unidad, y + 120, 66, t - .3, { color: "#C9CBE0", peso: 600 });
    }, () => texto(e.texto, 1540, 84, t - .45));
  },
  orbita(e, t, d) {
    if (guion.subs && vertical()) c.translate(0, -120);
    conTitulo(e, 400, 124, t, [30, 640, 1050, 1550], () => {
    const n = e.items.length, y = 1010, giro = Math.PI / 2 - .35 + t * TAU / (d + .3), en = i => muelle(P(t, .15 + i * .07, .75 + i * .07));
    con(() => { c.translate(CX, y); c.rotate(-.1); c.strokeStyle = rgba(tema.a, .28); c.lineWidth = 3; c.beginPath(); c.ellipse(0, 0, 410, 250, 0, 0, TAU); c.stroke(); });
    const L = e.items.map((it, i) => ({ it, i, a: giro + i / n * TAU })).map(o => ({ ...o, z: Math.sin(o.a) })).sort((p, q) => p.z - q.z);
    const pinta = o => { const s = mez(.62, 1.12, (o.z + 1) / 2) * en(o.i), x = CX + Math.cos(o.a) * 410 - o.z * 25, py = y + o.z * 250 - Math.cos(o.a) * 41, b = 176;
      if (s <= 0) return; con(() => { c.translate(x, py); c.scale(s, s); c.globalAlpha *= mez(.45, 1, (o.z + 1) / 2);
        const col = [tema.a, tema.b, tema.clave, "#F472B6", "#4ADE80", "#FB923C"][o.i % 6]; if (o.z > .5) brillo(0, 0, 230, col, .45);
        caja(-b / 2, -b / 2, b, b, 46); const g = c.createLinearGradient(0, -b / 2, 0, b / 2); g.addColorStop(0, col); g.addColorStop(1, rgba(col, .72)); c.fillStyle = "#0B0A16"; c.fill(); c.fillStyle = g; c.fill();
        icono(o.it.icono, 0, 0, 118, "#0B0A16"); }); };
    L.filter(o => o.z < 0).forEach(pinta); atomo(CX, y, 135, t, P(t, .1, .5)); L.filter(o => o.z >= 0).forEach(pinta);
    const f = L[n - 1]; con(() => { c.globalAlpha *= lim((f.z - .85) * 9) * P(t, .6, .9); c.textAlign = "center"; c.font = fuente(74); c.fillStyle = tinta("#FFFFFF"); c.fillText(f.it.nombre, CX, 1520); });
    });
  },
  numero(e, t) {
    rayos(t * 1.3, P(t, 0, .4) * (1 - P(t, 1.2, 2) * .6), CY - 40);
    const q = sale(P(t, .1, 1.25)), v = String(Math.round(mez(e.desde ?? 0, e.hasta, q))), g = 1 + .16 * Math.exp(-Math.max(0, t - 1.2) * 7) * (t > 1.2);
    reparto([40, e.antes ? 520 : 680, 1040, 1130], rotulado(e.texto, 1290, 104), () => {
    if (e.antes) texto(e.antes, 620, 92, t);
    con(() => { c.translate(CX, CY + 60); c.scale(g, g); brillo(0, -90, 620, tema.clave, .3 * q); c.textAlign = "center"; c.font = fuente(430); c.globalAlpha *= P(t, .05, .3); c.fillStyle = oro(-310, 0); c.fillText(v, 0, 50); });
    }, () => texto(e.texto, 1290, 104, t - .8));
  },
  /** Palabras que golpean sobre franjas en diagonal, una por tramo. */
  bandas(e, t, d) {
    const n = e.palabras.length, D = (d - .15) / n, k = Math.min(n - 1, Math.floor(t / D)), u = t - k * D, w = e.palabras[k].toUpperCase(), s = k % 2 ? -1 : 1;
    const col = [tema.clave, tema.a, tema.b][k % 3], q = sale(P(u, 0, .2)), R = Math.max(900, W * .66), v0 = H < 1300 ? .62 : 1; // R: media franja; v0: junta las líneas si hay poco alto
    con(() => { c.translate(CX, CY); c.rotate(-.2); c.textBaseline = "middle"; c.textAlign = "left";
      for (const [y, v, a] of [[-640, 260, .16], [-400, -340, .3], [400, 340, .3], [640, -260, .16]]) {
        c.font = fuente(170); const an = c.measureText(w + "  ").width; let x = ((t * v * s) % an) - an - R;
        c.lineWidth = 3; c.strokeStyle = rgba(col, a + .25 * Math.exp(-u * 6)); for (; x < R; x += an) c.strokeText(w, x, y * v0); }
      c.save(); c.beginPath(); c.rect(s > 0 ? -R : R - 2 * R * q, -170, 2 * R * q, 340); c.clip(); c.fillStyle = col; c.fillRect(-R, -170, 2 * R, 340);
      c.textAlign = "center"; let tam = 250; c.font = fuente(tam); tam *= Math.min(1, (W - 240) / c.measureText(w).width); const z = 1 + .55 * Math.exp(-u * 13);
      c.scale(z, z); c.font = fuente(tam); c.fillStyle = k % 3 === 1 ? "#FFF" : "#07050F"; c.fillText(w, 0, tam * .04); c.restore(); });
  },
  /** Miles de puntos que vuelan hasta formar la palabra y al final estallan. */
  particulas(e, t, d) {
    solo([50, 640, 1030, e.sub ? 1330 : 1180], 1.25, () => {
    const pts = puntos(e.texto), y0 = 640, sol = P(t, 1.05, 1.35) * (1 - P(t, d - .5, d - .38)), boom = entra(P(t, d - .5, d + .1));
    brillo(CX, y0 + 270, 620, tema.clave, .28 * P(t, .5, 1.3)); rayos(t, .5 * P(t, .9, 1.3), y0 + 270, 50);
    con(() => { c.globalCompositeOperation = suma(); pts.forEach(([x, y], i) => { const r = azar(i), r2 = azar(i + 5000), m = ambos(P(t, r * .35, .75 + r2 * .4)), a = P(t, 0, .3) * (1 - sol) * (1 - boom);
      if (a < .02) return; const an = r * TAU + (1 - m) * 2.6, l = (1 - m) * (500 + r2 * 900) + boom * (200 + r2 * 1300);
      c.fillStyle = rgba(i % 5 ? (i % 3 ? tema.clave : "#FFF4C2") : (i % 2 ? tema.a : tema.b), a * (.55 + .45 * r2)); const s = 5 + r2 * 4; c.fillRect(x + Math.cos(an) * l, y0 + y + Math.sin(an) * l, s, s); }); });
    if (sol > 0) con(() => { c.globalAlpha *= sol; c.font = fuente(TP.tam(e.texto)); c.textAlign = "center"; c.textBaseline = "alphabetic"; c.shadowColor = rgba(tema.clave, .6); c.shadowBlur = 60 * escala; c.fillStyle = oro(y0 + 80, y0 + 430); c.fillText(e.texto, CX, y0 + 430); });
    if (e.sub) texto(e.sub, 1290, 84, t - 1.1);
    });
  },
  /** Comando escrito en grande y resultados que entran uno a uno; un puntero pulsa el botón. */
  terminal(e, t) {
    conTitulo(e, 440, 124, t, [60, 690, 1020, (e.boton ? 1130 : 910) + e.resultados.length * 170], () => {
    const q = P(t, .4, 1.25), txt = e.comando.slice(0, Math.ceil(e.comando.length * q)), y = 790, en = muelle(P(t, .1, .55));
    con(() => { c.translate(CX, y); c.scale(en, en); brillo(0, 0, 560, tema.b, .22); caja(-470, -80, 940, 160, 40); c.fillStyle = "#0A0C16"; c.fill(); c.strokeStyle = tema.b; c.lineWidth = 4; c.stroke();
      let s = 62; c.font = mono(s); s *= Math.min(1, 820 / c.measureText(e.comando).width); c.font = mono(s); c.textAlign = "left"; c.textBaseline = "middle"; const i = e.comando.indexOf(" "), a = i < 0 ? txt : txt.slice(0, i), b = i < 0 ? "" : txt.slice(i);
      c.fillStyle = tema.b; c.fillText(a, -420, 4); c.fillStyle = "#FFF"; c.fillText(b, -420 + c.measureText(a).width, 4); if (q < 1 || t % .6 < .35) c.fillRect(-412 + c.measureText(txt).width, -34, 6, 68); });
    e.resultados.forEach((r, i) => { const p = sale(P(t, 1.45 + i * .16, 1.9 + i * .16)); if (p <= 0) return; con(() => { c.globalAlpha *= p; c.translate(CX + (1 - p) * 500, 1000 + i * 170); caja(-470, -68, 940, 136, 34); c.fillStyle = "#191A2A"; c.fill(); c.strokeStyle = rgba(tema.a, .55); c.lineWidth = 3; c.stroke();
      icono("lupa", -400, 0, 84, tema.a); c.textAlign = "left"; c.textBaseline = "middle"; let s = 50; c.font = fuente(s, 700); s *= Math.min(1, 760 / c.measureText(r).width); c.font = fuente(s, 700); c.fillStyle = "#F1F2F8"; c.fillText(r, -330, 4); }); });
    if (e.boton) { const y1 = 1000 + e.resultados.length * 170 + 40, t1 = 2.1, clic = t1 + .95, p = muelle(P(t, t1, t1 + .4)), h = Math.exp(-Math.max(0, t - clic) * 9) * (t > clic); if (p <= 0) return;
      con(() => { c.translate(CX, y1); c.scale(p * (1 - h * .1), p * (1 - h * .1)); c.font = fuente(58); const w = c.measureText(e.boton).width + 130; if (t > clic) brillo(0, 0, 480, "#5865F2", .6 * Math.exp(-(t - clic) * 2) + .2); caja(-w / 2, -66, w, 132, 32); c.fillStyle = t > clic ? "#3BA55D" : "#5865F2"; c.fill(); c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = "#FFF"; c.fillText((t > clic ? "✓ " : "") + e.boton, 0, 4); });
      const m = ambos(P(t, t1 + .2, clic - .05)); con(() => { c.globalAlpha *= P(t, t1 + .2, t1 + .4); c.translate(mez(980, CX + 170, m), mez(1880, y1 + 20, m)); c.scale(1.9 - h * .4, 1.9 - h * .4); c.fillStyle = "#FFF"; c.strokeStyle = "#07050F"; c.lineWidth = 4; c.beginPath(); c.moveTo(0, 0); c.lineTo(0, 46); c.lineTo(12, 36); c.lineTo(20, 54); c.lineTo(29, 50); c.lineTo(21, 32); c.lineTo(37, 32); c.closePath(); c.fill(); c.stroke(); }); }
    });
  },
  /** Un escáner recorre el enlace y descubre a dónde lleva de verdad. */
  enlace(e, t) {
    if (guion.subs && vertical()) c.translate(0, -70);
    conTitulo(e, 400, 124, t, [60, 650, 1020, 1530], () => { const R = "#FF4D5E", ver = P(t, 1.75, 1.95), tiembla = Math.exp(-Math.max(0, t - 1.75) * 7) * (t > 1.75) * 16;
    const pildora = (y, txt, col, a, ic) => con(() => { c.globalAlpha *= a; c.translate(CX + Math.sin(t * 90) * tiembla, y); caja(-470, -88, 940, 176, 88); c.fillStyle = "#0D0E19"; c.fill(); c.strokeStyle = col; c.lineWidth = 5; c.stroke(); icono(ic, -376, 0, 104, col);
      let s = 54; c.font = mono(s); s *= Math.min(1, 730 / c.measureText(txt).width); c.font = mono(s); c.textAlign = "left"; c.textBaseline = "middle"; c.fillStyle = "#FFF"; c.fillText(txt, -300, 4); });
    pildora(760, e.url, ver ? "#6B7090" : tema.b, sale(P(t, .15, .5)), "enlace");
    const s = P(t, .6, 1.7); if (s > 0 && s < 1) con(() => { const x = CX - 470 + 940 * (s < .5 ? s * 2 : 2 - s * 2); c.globalCompositeOperation = suma(); brillo(x, 760, 240, tema.b, .85); c.fillStyle = "#FFF"; c.fillRect(x - 3, 650, 6, 220); });
    if (ver > 0) { con(() => { c.globalAlpha *= ver; c.strokeStyle = R; c.lineWidth = 9; c.lineCap = c.lineJoin = "round"; const h = 150 * sale(P(t, 1.75, 2.05)); c.beginPath(); c.moveTo(CX, 880); c.lineTo(CX, 880 + h); c.moveTo(CX - 30, 850 + h); c.lineTo(CX, 880 + h); c.lineTo(CX + 30, 850 + h); c.stroke(); brillo(CX, 1150, 680, R, .34 * ver); });
      pildora(1160, e.destino, R, P(t, 1.95, 2.15), "aviso"); const z = P(t, 2.35, 2.55); if (z > 0) con(() => { const g = 1 + (1 - sale(z)) * 1.2; c.globalAlpha *= z; c.translate(CX, 1430); c.rotate(-.05); c.scale(g, g); c.font = fuente(92); const w = Math.min(900, c.measureText(e.aviso).width) + 90; caja(-w / 2, -82, w, 164, 26); c.fillStyle = R; c.fill(); c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = "#FFF"; c.fillText(e.aviso, 0, 6, 900); }); }
    });
  },
  /** Sala de voz: entran personas, hablan por turnos y se ve la onda de sonido. */
  voz(e, t) {
    if (guion.subs && vertical()) c.translate(0, -70);
    conTitulo(e, 400, 124, t, [70, 590, 1010, e.ajustes ? 1550 : 1390], () => { const n = e.personas.length, col = [tema.clave, tema.a, tema.b, "#F472B6", "#4ADE80", "#FB923C"], hab = Math.floor(t / .55) % n;
    con(() => { const p = sale(P(t, .1, .5)); c.globalAlpha *= p; caja(80, 600, 920, 780, 60); c.fillStyle = "rgba(20,21,36,.92)"; c.fill(); c.strokeStyle = rgba(tema.a, .7); c.lineWidth = 4; c.stroke(); icono("voz", 160, 690, 80, "#4ADE80"); c.font = fuente(54); c.textAlign = "left"; c.fillStyle = "#FFF"; c.fillText(e.sala, 215, 708, 740); });
    e.personas.forEach((nom, i) => { const f = n > 3 ? Math.floor(i / 3) : 0, en = n > 3 ? Math.min(3, n - f * 3) : n, x = CX + ((n > 3 ? i % 3 : i) - (en - 1) / 2) * 290, y = (n > 3 ? 870 : 960) + f * 235, p = muelle(P(t, .45 + i * .22, .9 + i * .22)); if (p <= 0) return;
      con(() => { c.translate(x, y); c.scale(p, p); if (i === hab && t > 1) { const o = .5 + .5 * Math.sin(t * 22); c.strokeStyle = "#4ADE80"; c.lineWidth = 9 + o * 5; c.beginPath(); c.arc(0, 0, 88 + o * 6, 0, TAU); c.stroke(); brillo(0, 0, 190, "#4ADE80", .35); }
        c.beginPath(); c.arc(0, 0, 80, 0, TAU); if (nom === e.anfitrion && img.avatar) con(() => { c.clip(); c.drawImage(img.avatar, -80, -80, 160, 160); }); else { c.fillStyle = col[i % 6]; c.fill(); c.font = fuente(72); c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = "#0B0A16"; c.fillText(nom[0].toUpperCase(), 0, 6); }
        c.font = fuente(34, 700); c.textAlign = "center"; c.textBaseline = "alphabetic"; c.fillStyle = "#D7D9EA"; c.fillText(nom, 0, 130, 270); }); });
    con(() => { c.globalAlpha *= P(t, 1, 1.4); for (let i = 0; i < 44; i++) { const h = 10 + 58 * Math.abs(Math.sin(t * 9 + i * .7) * Math.sin(t * 3.1 + i * .23)); caja(140 + i * 18.4, 1312 - h / 2, 9, h, 5); c.fillStyle = rgba("#4ADE80", .85); c.fill(); } });
    (e.ajustes ?? []).forEach((a, i, L) => { const p = muelle(P(t, 1.7 + i * .16, 2.1 + i * .16)); if (p <= 0) return; con(() => { c.translate(CX + (i - (L.length - 1) / 2) * 236, 1490); c.scale(p, p); caja(-108, -48, 216, 96, 48); c.fillStyle = rgba(col[i % 6], .2); c.fill(); c.strokeStyle = col[i % 6]; c.lineWidth = 4; c.stroke(); c.font = fuente(42); c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = "#FFF"; c.fillText(a, 0, 4, 190); }); });
    });
  },
  /** Tarjetas que entran una a una y se van marcando durante la escena. */
  lista(e, t, d) {
    conTitulo(e, 430, 116, t, [70, 1050 - Math.min(168, 930 / e.items.length) * e.items.length / 2, 1010, 1050 + Math.min(168, 930 / e.items.length) * e.items.length / 2], () => { const n = e.items.length, h = Math.min(168, 930 / n), y0 = 1050 - n * h / 2 + h / 2, paso = Math.max(.25, (d - 1.5) / n);
    e.items.forEach((it, i) => { const p = sale(P(t, .15 + i * .09, .65 + i * .09)), q = P(t, .9 + i * paso, 1.15 + i * paso), y = y0 + i * h; if (p <= 0) return;
      con(() => { c.globalAlpha *= p; c.translate(CX + (1 - p) * (i % 2 ? 420 : -420), y); const z = 1 + .035 * Math.sin(q * Math.PI); c.scale(z, z); if (q > 0 && q < 1) brillo(-380, 0, 260, tema.clave, .5 * Math.sin(q * Math.PI));
        caja(-460, -h * .42, 920, h * .84, 34); c.fillStyle = "rgba(20,21,36,.93)"; c.fill(); c.strokeStyle = q ? rgba(tema.clave, .35 + .5 * q) : "rgba(255,255,255,.14)"; c.lineWidth = 3.5; c.stroke();
        const r = Math.min(40, h * .27); caja(-420, -r, r * 2, r * 2, r * .5); c.fillStyle = q ? rgba(tema.clave, q) : "rgba(255,255,255,.07)"; c.fill(); c.strokeStyle = rgba(tema.clave, .9); c.lineWidth = 4; c.stroke(); visto(-420 + r, 0, r * .95, q, "#14152A", r * .24);
        let s = Math.min(58, h * .4); c.font = fuente(s, 700); s *= Math.min(1, 740 / c.measureText(it).width); c.font = fuente(s, 700); c.textAlign = "left"; c.textBaseline = "middle"; c.fillStyle = q ? "#FFFFFF" : "#C4C7DA"; c.fillText(it, -420 + r * 2 + 34, 3); }); });
    });
  },
  /** Dos paneles: el de antes se apaga y el de después se enciende. */
  comparacion(e, t) {
    conTitulo(e, 400, 112, t, [60, 565, 1020, 1485], () => { const [A, B] = e.etiquetas ?? ["Antes", "Después"], q = sale(P(t, 1.25, 1.75));
    const panel = (y, et, txt, p, on) => { if (p <= 0) return; con(() => { c.globalAlpha *= p; c.translate(CX + (1 - p) * (on ? 520 : -520), y); const z = on ? 1 + .035 * q : 1 - .03 * q; c.scale(z, z); if (on) brillo(0, 0, 640, tema.a, .5 * q);
      caja(-460, -205, 920, 410, 52); c.fillStyle = on ? "#17182B" : "#1B1B22"; c.fill(); c.strokeStyle = on ? tema.b : "rgba(255,120,130,.45)"; c.lineWidth = on ? 6 : 4; c.stroke();
      c.font = fuente(38, 800); const w = c.measureText(et).width + 116; caja(-420, -168, w, 72, 36); c.fillStyle = on ? tema.b : "#4A2B33"; c.fill(); c.textAlign = "left"; c.textBaseline = "middle"; const k = on ? "#07131A" : "#FF9AA5"; c.fillStyle = k; c.fillText(et, -340, -130);
      if (on) visto(-380, -132, 26, P(t, 1.3, 1.6), k, 8); else con(() => { c.strokeStyle = k; c.lineWidth = 8; c.lineCap = "round"; c.beginPath(); c.moveTo(-392, -143); c.lineTo(-368, -119); c.moveTo(-368, -143); c.lineTo(-392, -119); c.stroke(); });
      const [ls, s] = reparte(txt, 830, 240, 78, 40); c.font = fuente(s); lineas(ls.join("\n")).forEach((l, i) => { let x = -420; const h = 62 + (i - (ls.length - 1) / 2) * s * 1.16; for (const w of l) { c.fillStyle = on ? w.k ? tema.clave : "#FFFFFF" : "#A9A9B8"; c.fillText(w.t, x, h); x += c.measureText(w.t + " ").width; } });
      if (!on && q) { caja(-463, -208, 926, 416, 54); c.fillStyle = `rgba(14,14,22,${.5 * q})`; c.fill(); }
      const b = P(t, 1.35, 2); if (on && b > 0 && b < 1) { caja(-460, -205, 920, 410, 52); c.clip(); const x = mez(-700, 700, b), g = c.createLinearGradient(x - 160, 0, x + 160, 90); g.addColorStop(0, "rgba(255,255,255,0)"); g.addColorStop(.5, "rgba(255,255,255,.3)"); g.addColorStop(1, "rgba(255,255,255,0)"); c.fillStyle = g; c.fillRect(-460, -205, 920, 410); } }); };
    panel(790, A, e.antes, sale(P(t, .15, .7)), false); panel(1260, B, e.despues, sale(P(t, .85, 1.4)), true);
    });
  },
  /** Frase de alguien, con comillas grandes y su autor. */
  cita(e, t) {
    const [ls, s] = reparte(e.texto, Math.min(1500, W - 180), H / 3, 100, 52), alto = ls.length * s * 1.18, y0 = CY - (guion.subs && !vertical() ? H * .07 : 0) - alto / 2 + s * .75, q = muelle(P(t, 0, .6));
    con(() => { c.globalAlpha *= lim(q); c.translate(Math.max(150, CX - 740), y0 - s * 1.05); c.scale(q, q); brillo(40, -30, 300, tema.a, .45); c.fillStyle = oro(-150, 20); c.font = `800 360px Georgia, serif`; c.textAlign = "center"; c.fillText("\u201C", 30, 150); });
    texto(ls.join("\n"), y0, s, t - .25, { ancho: W - 140, inter: 1.18, paso: Math.min(.085, 1.6 / Math.max(1, e.texto.split(" ").length)) });
    const p = sale(P(t, .9, 1.4)), y = y0 + alto + 40; if (p > 0) con(() => { c.globalAlpha *= p; c.fillStyle = tema.clave; caja(CX - 60 * p, y - 40, 120 * p, 7, 3.5); c.fill(); c.font = fuente(52, 700); c.textAlign = "center"; c.fillStyle = tinta("#C9CBE0"); c.fillText(e.autor, CX, y + 40 + (1 - p) * 24, 900); });
  },
  /** Cuenta atrás: cada número golpea y se vacía su aro; al final estalla el texto. */
  cuenta(e, t, d) {
    const D = (d - 1.1) / e.desde, k = Math.floor(t / D), u = t - k * D, y = CY - 30;
    if (k < e.desde) {
      const g = P(u, 0, D), z = 1 + .5 * Math.exp(-u * 11), col = [tema.b, tema.a, tema.clave][(e.desde - k) % 3];
      con(() => { c.globalCompositeOperation = suma(); c.lineCap = "round"; for (const [l, a] of [[16, .95], [54, .2]]) { c.lineWidth = l; c.strokeStyle = rgba(col, a); c.beginPath(); c.arc(CX, y, 380, -Math.PI / 2, -Math.PI / 2 + TAU * (1 - g)); c.stroke(); } c.lineWidth = 5; c.strokeStyle = rgba(col, .8 * (1 - P(u, 0, .45))); c.beginPath(); c.arc(CX, y, 380 + 420 * sale(P(u, 0, .45)), 0, TAU); c.stroke(); });
      con(() => { c.translate(CX, y); c.scale(z, z); c.font = fuente(520); c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = k === e.desde - 1 ? oro(-200, 200) : tinta("#FFFFFF"); c.fillText(String(e.desde - k), 0, 30); });
    } else { const v = t - e.desde * D; rayos(t * 1.4, 1 - P(v, .3, 1.1) * .5, y); con(() => { c.globalCompositeOperation = suma(); brillo(CX, y, 900, tema.clave, .9 * Math.exp(-v * 4)); });
      const [ls, s] = reparte(e.texto, W - 160, 520, 230, 90), z = 1 + .6 * Math.exp(-v * 10); con(() => { c.translate(CX, y); c.scale(z, z); c.font = fuente(s); c.textAlign = "center"; c.textBaseline = "middle"; ls.forEach((l, i) => { const h = (i - (ls.length - 1) / 2) * s * 1.1; c.fillStyle = oro(h - s * .5, h + s * .4); c.fillText(l.replaceAll("**", ""), 0, h); }); }); }
  },
  /** Barras que crecen con su valor; la mayor se queda encendida. */
  grafico(e, t) {
    conTitulo(e, 400, 112, t, [80, 1050 - Math.min(190, 960 / e.datos.length) * e.datos.length / 2, 1000, 1050 + Math.min(190, 960 / e.datos.length) * e.datos.length / 2], () => { const n = e.datos.length, max = Math.max(...e.datos.map(x => x.valor), 1e-9), h = Math.min(190, 960 / n), y0 = 1050 - n * h / 2;
    e.datos.forEach((x, i) => { const p = sale(P(t, .35 + i * .12, 1.5 + i * .12)), en = sale(P(t, .2 + i * .1, .5 + i * .1)), y = y0 + i * h, mayor = x.valor === max, col = mayor ? tema.clave : i % 2 ? tema.b : tema.a, g = Math.min(62, h * .36), w = Math.max(g, 900 * x.valor / max * p); if (en <= 0) return;
      con(() => { c.globalAlpha *= en; const s = Math.min(46, h * .27), yt = y + s; c.font = fuente(s, 700); c.textBaseline = "alphabetic"; c.textAlign = "left"; c.fillStyle = tinta("#E4E6F2"); c.fillText(x.nombre, 90, yt, 560);
        c.textAlign = "right"; c.font = fuente(s * 1.12); c.fillStyle = mayor ? oro(yt - s, yt) : tinta("#FFFFFF"); c.fillText(cifra(x.valor * p) + (e.unidad ? " " + e.unidad : ""), 990, yt, 330);
        const yb = yt + h * .1; caja(90, yb, 900, g, g / 2); c.fillStyle = blanco(.1); c.fill(); if (mayor) brillo(90 + w, yb + g / 2, 190, col, .55 * P(t, 1.3 + i * .12, 1.7 + i * .12)); caja(90, yb, w, g, g / 2); const gr = c.createLinearGradient(90, 0, 90 + w, 0); gr.addColorStop(0, rgba(col, .55)); gr.addColorStop(1, col); c.fillStyle = gr; c.fill(); }); });
    });
  },
  /** Solo el fondo: lo que se ve son las capas. */
  lienzo() {},
  frase(e, t, d) {
    const a = P(t, 0, .4);
    estela(CX, CY, 620, 330, -.7, t * 1.9 + 2.2, 2.4, tema.a, 11, a); estela(CX, CY, 760, 420, .6, -t * 1.5 + 5, -2, tema.b, 9, a * .8);
    if (!claro) con(() => { c.globalAlpha = .5; brillo(CX, CY, 520, "#000000", .9); });
    const n = e.texto.split("\n").length; const y = texto(e.texto, CY - (n - 1) * 78 + 30, 138, t, { ancho: W - 150 });
    if (e.sub) texto(e.sub, y + 130, 62, t - .7, { peso: 600, color: "#C9CBE0", ancho: W - 150 });
  },
  cierre(e, t, d) {
    reparto([90, 160, 990, 1070], [60, 1010, 1020, e.firma ? 1710 : e.enlace ? 1500 : 1330], () => {
    con(() => { c.translate(CX, 620); c.rotate(t * .1); c.globalCompositeOperation = suma(); const a = sale(P(t, 0, .7));
      for (let i = 0; i < 48; i++) { const q = i / 48 * TAU, r = 400 + 40 * Math.sin(t * 3 + i * 1.7); c.strokeStyle = rgba(i % 2 ? tema.a : tema.clave, .4 * a); c.lineWidth = 4;
        c.beginPath(); c.moveTo(Math.cos(q) * r, Math.sin(q) * r); c.lineTo(Math.cos(q) * (r + 50 * a), Math.sin(q) * (r + 50 * a)); c.stroke(); } });
    const m = muelle(P(t, 0, .7)); atomo(CX, 620, 300, t + 2, lim(m), m);
    }, () => {
    texto(e.nombre, 1180, 176, t - .3); if (e.sub) texto(e.sub, 1290, 62, t - .7, { peso: 600, color: "#DDDFF0" });
    if (e.enlace) con(() => { const q = muelle(P(t, 1.1, 1.6)); if (q <= 0) return; c.translate(CX, 1440); c.scale(q, q); c.font = fuente(46, 800); const w = c.measureText(e.enlace).width + 90;
      caja(-w / 2, -46, w, 92, 46); c.fillStyle = tema.b; c.fill(); c.textAlign = "center"; c.fillStyle = "#05121A"; c.fillText(e.enlace, 0, 16); });
    if (e.firma) con(() => { const q = muelle(P(t, 1.5, 2.1)); if (q <= 0) return; c.translate(CX, 1620); c.scale(q, q); c.font = fuente(62);
      const w = Math.max(c.measureText(e.firma).width, 200) + 250; caja(-w / 2, -76, w, 152, 76); c.fillStyle = "rgba(10,8,20,.75)"; c.fill(); c.strokeStyle = tema.clave; c.lineWidth = 4; c.stroke();
      con(() => { c.beginPath(); c.arc(-w / 2 + 80, 0, 58, 0, TAU); c.clip(); if (img.avatar) c.drawImage(img.avatar, -w / 2 + 22, -58, 116, 116); else { c.fillStyle = tema.clave; c.fill(); } });
      c.fillStyle = "#C9CBE0"; c.font = fuente(34, 600); c.fillText(e.credito ?? "Creado por", -w / 2 + 164, -20); c.fillStyle = oro(0, 50); c.font = fuente(62); c.fillText(e.firma, -w / 2 + 164, 44); });
    });
  },
};

let escala = 1, capa, mini, grano;
function granula(T) { // grano fino: evita las bandas de los degradados oscuros al comprimir
  if (!grano) { grano = new OffscreenCanvas(256, 256); const g = grano.getContext("2d"), d = g.createImageData(256, 256); for (let i = 0; i < 65536; i++) { d.data[i * 4] = d.data[i * 4 + 1] = d.data[i * 4 + 2] = azar(i * 1.13) * 255; d.data[i * 4 + 3] = 255; } g.putImageData(d, 0, 0); }
  const f = Math.round(T * 60);
  con(() => { c.globalAlpha = .024 + (guion.color?.grano ?? 0) * .15; if (guion.color?.grano) c.globalCompositeOperation = "overlay"; pega("grano", W + 256 / escala, H + 256 / escala, () => { c.setTransform(1, 0, 0, 1, 0, 0); c.fillStyle = c.createPattern(grano, "repeat"); c.fillRect(0, 0, W * escala + 256, H * escala + 256); }, -azar(f) * 256 / escala, -azar(f + 9) * 256 / escala); });
}
const partes = []; // cuadros enteros de las dos escenas durante una transición
function pinta(T, lienzo) {
  let i = 0, t0 = 0;
  while (i < guion.escenas.length - 1 && T >= t0 + guion.escenas[i].dur - 1e-6) t0 += guion.escenas[i++].dur;
  const E = guion.escenas, e = E[i], t = T - t0, d = e.dur, x = lienzo.getContext("2d", { alpha: false });
  const limpia = q => { c = q; c.setTransform(escala, 0, 0, escala, 0, 0); c.globalAlpha = 1; c.filter = "none"; c.globalCompositeOperation = "source-over"; };
  const entrada = i ? e.transicion ?? "zoom" : "", salida = i < E.length - 1 ? E[i + 1].transicion ?? "zoom" : "", otro = i > 0 && JSON.stringify(fondoDe(i)) !== JSON.stringify(fondoDe(i - 1));
  const escena = (k, tk) => con(() => { claro = esClaro(fondoDe(k)); const q = E[k], g = k && (q.transicion ?? "zoom") === "zoom" ? Math.exp(-tk * 9) : 0, z = 1 + .035 * tk / q.dur + (g ? .1 * Math.exp(-tk * 7) : 0);
    c.translate(CX + Math.sin(T * 71) * 9 * g, CY + Math.cos(T * 83) * 9 * g); c.scale(z, z); c.translate(-CX, -CY); const v = !vertical() && LLENAS[q.tipo], f = () => ESCENA[q.tipo](q, tk, q.dur); v ? enAlto(v[0], v[1] + (guion.subs ? 230 : 0), f) : f(); });
  const aparte = () => { capa ??= new OffscreenCanvas(lienzo.width, lienzo.height); limpia(capa.getContext("2d")); c.clearRect(0, 0, W, H); escena(i, t); c = x; };
  const entero = (k, tk, n, dibuja = true) => { const o = partes[n] ??= new OffscreenCanvas(lienzo.width, lienzo.height); limpia(o.getContext("2d", { alpha: false })); fondo(T, k); if (dibuja) escena(k, tk); c = x; return o; };
  const desliza = (dx, v) => { for (let k = 0; k < 6; k++) con(() => { c.globalAlpha = 1 / (k + 1); c.drawImage(capa, dx + k * v, 0, W, H); }); }; // barrido con estela de movimiento
  const fin = entra(P(t, d - .28, d)), mz = MEZCLA[entrada];
  limpia(x);
  if (mz && t < mz[0]) { const a = entero(i - 1, E[i - 1].dur + t, 0), b = entero(i, t, 1); mz[1](t / mz[0], a, b, T); claro = esClaro(fondoDe(i)); }
  else if (entrada === "giro" && t < .3) latigo(entero(i, t, 1), 1 - sale(t / .3), -1);
  else if (salida === "giro" && t > d - .22) latigo(entero(i, t, 1), entra(P(t, d - .22, d)), 1);
  else {
    if (otro && t < .35 && entrada !== "fogonazo" && entrada !== "corte") { // cambio de fondo: se funden
      const b = entero(i, t, 1, false); fondo(T, i - 1); if (entrada !== "apertura") con(() => { c.globalAlpha = P(t, 0, .35); c.drawImage(b, 0, 0, W, H); });
    } else fondo(T, entrada === "apertura" && t < .6 ? i - 1 : i);
    if (entrada === "apertura" && t < .6) { // la escena nueva se abre en círculo sobre la anterior
      escena(i - 1, E[i - 1].dur + t); const r = ambos(P(t, 0, .6)) * 1250;
      con(() => { c.beginPath(); c.arc(CX, CY, r, 0, TAU); c.clip(); fondo(T, i); escena(i, t); });
      con(() => { c.globalCompositeOperation = suma(); for (const [l, a] of [[10, 1], [44, .25], [110, .1]]) { c.lineWidth = l; c.strokeStyle = rgba(tema.clave, a); c.beginPath(); c.arc(CX, CY, r, 0, TAU); c.stroke(); } });
    } else if (entrada === "barrido" && t < .34) { const q = 1 - sale(t / .34); aparte(); desliza(q * W * 1.05, q * 46); }
    else if (fin > 0 && salida === "barrido") { aparte(); desliza(-fin * W * 1.05, -fin * 46); }
    else if (fin > 0 && salida === "zoom") { // se acerca, se desenfoca y se apaga; el desenfoque va a un cuarto de tamaño: igual a la vista y mucho más rápido
      aparte(); mini ??= new OffscreenCanvas(Math.ceil(lienzo.width / 4), Math.ceil(lienzo.height / 4)); const m = mini.getContext("2d"); m.clearRect(0, 0, mini.width, mini.height); m.filter = `blur(${(fin * 5.5 * escala).toFixed(2)}px)`; m.drawImage(capa, 0, 0, mini.width, mini.height); m.filter = "none";
      con(() => { c.globalAlpha = 1 - fin; const z = 1 + fin * .22; c.translate(CX, CY); c.scale(z, z); c.translate(-CX, -CY); c.drawImage(fin < .06 ? capa : mini, 0, 0, W, H); });
    } else escena(i, t);
  }
  const blanca = Math.max(e.destello && t < .8 ? .85 * Math.exp(-t * 8) : 0, entrada === "fogonazo" && t < .6 ? Math.exp(-t * 9) : 0, salida === "fogonazo" ? P(t, d - .12, d) ** 2 : 0);
  if (blanca > .004) { c.fillStyle = `rgba(255,255,255,${blanca})`; c.fillRect(0, 0, W, H); }
  con(() => { c.globalAlpha = (claro ? .22 : PLIEGOS.has(fondoDe(i).tipo) ? .3 : 1) * (vertical() ? 1 : .6); pega("vineta", W, H, () => { const m = Math.max(W, H) / 1920, v = c.createRadialGradient(CX, CY, 700 * m, CX, CY, 1250 * m); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,.6)"); c.fillStyle = v; c.fillRect(0, 0, W, H); }, 0, 0); });
  capas(T);
  efectos(e, t, T, lienzo);
  colorea(lienzo);
  subtitulos(T);
  granula(T);
  if (i === E.length - 1) { c.fillStyle = `rgba(0,0,0,${P(t, d - .5, d)})`; c.fillRect(0, 0, W, H); }
}
