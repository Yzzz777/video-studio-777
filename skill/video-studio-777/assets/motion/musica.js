// Música y efectos sintetizados aquí mismo: originales, sin muestras ni canciones de terceros.
"use strict";
/** Compone la música del guion. Con 'tramo' [desde, segundos] solo hace ese trozo: sirve para reproducir un borrador al momento. */
async function musica(guion, avisa = () => {}, tramo) {
  const total = guion.escenas.reduce((s, e) => s + e.dur, 0), FS = 48000, [D, L] = tramo ?? [0, total], ac = new OfflineAudioContext(2, Math.ceil((L + .1) * FS), FS);
  const bpm = guion.musica.bpm, B = 60 / bpm, salida = ac.createDynamicsCompressor(); salida.threshold.value = -14; salida.ratio.value = 5; salida.connect(ac.destination);
  const ruido = ac.createBuffer(1, FS * 2, FS); { const d = ruido.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = azar(i * .731) * 2 - 1; }
  const eco = ac.createConvolver(); { const b = ac.createBuffer(2, FS * 2.2, FS); for (let k = 0; k < 2; k++) { const d = b.getChannelData(k); for (let i = 0; i < d.length; i++) d[i] = (azar(i * 1.37 + k * 9) * 2 - 1) * (1 - i / d.length) ** 3.2; } eco.buffer = b; }
  const ecoG = ac.createGain(); ecoG.gain.value = .3; eco.connect(ecoG).connect(salida);
  const bus = ac.createGain(); bus.connect(salida); bus.connect(eco);           // acordes: se apartan con cada bombo
  const seco = ac.createGain(); seco.connect(salida); const env = (g, t, v, a, d) => { g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + a); g.gain.exponentialRampToValueAtTime(.0001, t + a + d); };
  // Cada sonido se crea justo antes de sonar y se suelta al terminar: así el coste no crece con la duración del vídeo.
  const TRAMO = 2, cola = [], pon = (t, f) => (cola[Math.floor(Math.max(0, t - .02) / TRAMO)] ??= []).push(f), fuera = (t, d) => t >= Math.min(total, D + L) || tramo && t + d <= D, soltar = (s, ...n) => s.onended = () => n.forEach(x => x.disconnect());
  const nota = (tipo, f, t, v, a, d, dst, corte, tras) => { if (t < 0 || fuera(t, a + d)) return; t = Math.max(0, t - D); pon(t, () => { const o = ac.createOscillator(), g = ac.createGain(); o.type = tipo; o.frequency.value = f; env(g, t, v, a, d);
    let s = o; if (corte) { const q = ac.createBiquadFilter(); q.type = "lowpass"; q.frequency.automationRate = q.Q.automationRate = "k-rate"; q.frequency.setValueAtTime(corte, t); q.frequency.exponentialRampToValueAtTime(corte * .35, t + a + d); s = o.connect(q); } s.connect(g).connect(dst); o.start(t); o.stop(t + a + d + .02); soltar(o, g); tras?.(o, t); }); };
  const soplo = (t, dur, f0, f1, v, tipo = "bandpass", sube = true) => { if (t < 0) { dur += t; t = 0; } if (dur <= .01 || fuera(t, dur)) return; t -= D; if (t < 0) { dur += t; t = 0; if (dur <= .01) return; } pon(t, () => { const s = ac.createBufferSource(), q = ac.createBiquadFilter(), g = ac.createGain(); s.buffer = ruido; s.loop = true; q.type = tipo; q.frequency.automationRate = q.Q.automationRate = "k-rate"; q.Q.value = .9;
    q.frequency.setValueAtTime(f0, t); q.frequency.exponentialRampToValueAtTime(f1, t + dur); if (sube) { g.gain.setValueAtTime(.0001, t); g.gain.exponentialRampToValueAtTime(v, t + dur * .9); g.gain.linearRampToValueAtTime(0, t + dur); } else env(g, t, v, .002, dur); s.connect(q).connect(g); g.connect(seco); g.connect(eco); s.start(t); s.stop(t + dur + .05); soltar(s, g); }); };
  const golpe = (t, v) => { v *= pegada; nota("sine", 120, t, v, .002, .9, seco, 0, (o, t) => o.frequency.exponentialRampToValueAtTime(32, t + .5)); soplo(t, .7, 5000, 300, v * .35, "lowpass", false); };

  const cortes = [0]; for (const e of guion.escenas) cortes.push(cortes.at(-1) + e.dur);
  const arranca = cortes[Math.min(guion.musica.arranca, guion.escenas.length - 1)], fin = cortes.at(-2);
  const acordes = [[57, 60, 64, 71], [53, 57, 60, 67], [48, 55, 64, 71], [55, 59, 62, 69]], hz = m => 440 * 2 ** ((m - 69) / 12);
  const { toca, golpes: pegada = 1 } = globalThis.ESTILOS_MUSICA?.[guion.musica.estilo] ?? {}; // sin 'toca' suena el estilo de siempre
  if (!toca) for (let k = 0, t = 0; t < total; k++, t += B * 4) {
    const a = acordes[k % 4], fuerte = t >= arranca - .01;
    for (const m of a) for (const de of [-.07, .07]) nota("sawtooth", hz(m + de), t, fuerte ? .035 : .024, .12, B * 4.1, bus, fuerte ? 1700 : 620);
    if (fuerte) for (let j = 0; j < 8; j++) nota("triangle", hz(a[0] - 24 + (j === 7 ? 12 : 0)), t + j * B / 2, .3, .008, B * .42, seco, 420);
    for (let j = 0; j < 16; j++) if (fuerte || j % 4 === 0) nota("square", hz(a[[0, 2, 1, 3, 2, 3, 1, 2][j % 8]] + 12), t + j * B / 4, fuerte ? .026 : .018, .003, .16, bus, 2600);
  }
  const calma = guion.escenas.map((e, i) => ["frase", "aro", "cita"].includes(e.tipo) ? [cortes[i], cortes[i + 1]] : null).filter(Boolean), enCalma = t => calma.some(([a, b]) => t >= a - .01 && t < b - .01);
  const mitad = arranca + (fin - arranca) * .45, melodia = [76, 74, 72, 74, 76, 79, 76, 72, 71, 72, 74, 71, 67, 69, 71, 74]; // en la segunda mitad entra una melodía
  if (!toca) for (let k = 0, t = Math.ceil(mitad / (B * 4)) * B * 4; t < total - 2; k++, t += B) if (!enCalma(t)) { nota("triangle", hz(melodia[k % 16] + 12), t, .085, .01, B * .9, bus, 3600); nota("sine", hz(melodia[k % 16]), t, .06, .01, B * .8, bus); }
  if (!toca) for (let k = 0, t = arranca; t < total - .6; k++, t = arranca + k * B) {
    if (enCalma(t)) continue;
    nota("sine", 150, t, .75, .002, .26, seco, 0, (o, t) => o.frequency.exponentialRampToValueAtTime(44, t + .11));
    if (t >= D && t < D + L) { bus.gain.setValueAtTime(.35, t - D); bus.gain.linearRampToValueAtTime(1, t - D + B * .7); }
    if (t < fin) { if (k % 2) soplo(t, .16, 2400, 1500, .3, "bandpass", false); soplo(t + B / 2, .05, 9000, 8000, .16, "highpass", false); soplo(t + B * .75, .03, 9500, 9000, .07, "highpass", false); }
  }
  toca?.({ ac, guion, total, bpm, B, cortes, arranca, fin, enCalma, nota, soplo, golpe, bus, seco, hz, azar, pon, soltar, fuera, ruido, salida, D, L });
  guion.escenas.forEach((e, i) => { const t = cortes[i];
    if (i) { const x = e.transicion;
      if (x === "disolver") { soplo(t - .1, .9, 400, 2600, .1); nota("sine", hz(84), t, .06, .3, .8, bus); } else if (x === "corte") { soplo(t, .03, 2600, 1500, .16, "bandpass", false); if (e.destello) golpe(t, .7); } else { soplo(t - .45, .47, 300, 5200, x === "barrido" || x === "giro" ? .34 : .22); golpe(t, e.destello ? .85 : .4); }
      if (x === "glitch") for (let j = 0; j < 9; j++) nota("square", 180 + azar(i * 9 + j) * 2400, t + j * .035, .07, .002, .028, seco, 5000);
      if (x === "persiana") for (let j = 0; j < 9; j++) soplo(t + .03 + j * .026, .022, 5200 - j * 300, 3200, .2, "bandpass", false);
      if (x === "cortina") soplo(t, .6, 1400, 260, .2, "lowpass", false);
      if (x === "rasgado") for (let j = 0; j < 16; j++) soplo(t + j * .032, .045, 2600 + azar(i * 7 + j) * 5200, 1500, .2 - j * .008, "bandpass", false);
      if (x === "giro") soplo(t - .2, .5, 900, 7000, .22, "highpass");
      if (x === "fogonazo") { soplo(t - .12, .14, 1200, 9000, .3, "highpass"); nota("sine", 2093, t, .09, .002, .7, bus); }
      if (e.destello) soplo(t - 1.9, 1.9, 500, 9000, .16, "highpass"); }
    if (e.tipo === "bandas") for (let j = 1, D = (e.dur - .15) / e.palabras.length; j < e.palabras.length; j++) golpe(t + j * D, .5);
    if (e.tipo === "particulas") { for (let j = 0; j < 14; j++) nota("sine", hz(72 + [0, 4, 7, 11, 14][j % 5]), t + j * .07, .045, .01, .5, bus); golpe(t + 1.1, .6); }
    if (e.tipo === "terminal") { for (let j = 0; j < 12; j++) soplo(t + .4 + j * .07, .018, 3000 + azar(j) * 1600, 2400, .17, "bandpass", false); e.resultados.forEach((_, j) => nota("sine", hz(76 + j * 3), t + 1.5 + j * .16, .12, .004, .25, bus)); if (e.boton) { soplo(t + 3.05, .03, 2500, 1800, .35, "bandpass", false); nota("sine", 1046, t + 3.08, .16, .004, .3, bus); nota("sine", 1568, t + 3.17, .16, .004, .5, bus); } }
    if (e.tipo === "enlace") { nota("sawtooth", 300, t + .6, .05, .9, .2, bus, 2500); golpe(t + 1.75, .6); for (const j of [0, 1, 2]) nota("square", j % 2 ? 392 : 523, t + 1.85 + j * .16, .09, .004, .15, bus, 2400); golpe(t + 2.35, .5); }
    if (e.tipo === "voz") e.personas.forEach((_, j) => nota("sine", hz(69 + [0, 3, 7, 10, 12, 15][j]), t + .47 + j * .22, .17, .005, .3, bus));
    if (e.tipo === "perdidas") for (let j = 0; j < e.total - 1; j++) nota("sine", 520 - j * 45, t + 1.35 + j * .09, .12, .004, .22, bus);
    if (e.tipo === "chat") { for (let j = 0; j < 12; j++) soplo(t + .35 + j * .066, .018, 3200 + azar(j) * 1500, 2500, .16, "bandpass", false); nota("sine", 880, t + 1.75, .16, .004, .25, bus); nota("sine", 1318, t + 1.84, .16, .004, .4, bus); }
    if (e.tipo === "reloj") for (let j = 0; j < (e.dur - .8) * 8; j++) soplo(t + .1 + j / 8, .014, 5200, 4200, .1, "bandpass", false);
    if (e.tipo === "numero") golpe(t + 1.22, .7);
    if (e.tipo === "lista") for (let j = 0, n = e.items.length, p = Math.max(.25, (e.dur - 1.5) / n); j < n; j++) { soplo(t + .15 + j * .09, .12, 900, 2600, .1); nota("sine", hz(76 + [0, 3, 7, 10, 12, 15][j]), t + .92 + j * p, .15, .004, .3, bus); soplo(t + .9 + j * p, .02, 3000, 2000, .22, "bandpass", false); }
    if (e.tipo === "comparacion") { nota("sawtooth", 150, t + .3, .07, .01, .35, bus, 900); golpe(t + 1.3, .5); for (const j of [0, 4, 7]) nota("sine", hz(76 + j), t + 1.35 + j * .02, .09, .005, .7, bus); }
    if (e.tipo === "cuenta") { const p = (e.dur - 1.1) / e.desde; for (let j = 0; j < e.desde; j++) nota("square", j === e.desde - 1 ? 988 : 659, t + j * p, .11, .003, .16, bus, 3200); golpe(t + e.desde * p, .9); soplo(t + e.desde * p - .3, .32, 500, 8000, .2, "highpass"); }
    if (e.tipo === "grafico") { const n = e.datos.length; soplo(t + .35, 1.1, 300, 2200, .1); for (let j = 0; j < n; j++) nota("triangle", hz(64 + j * 3), t + 1.3 + j * .12, .13, .005, .3, bus); }
  });
  cola[0]?.forEach(f => f());
  for (let b = 1; b * TRAMO < L; b++) ac.suspend(b * TRAMO).then(() => { cola[b]?.forEach(f => f()); avisa(b * TRAMO / L); return ac.resume(); });
  return ac.startRendering();
}
function wav(buf, desde, n) { // PCM de 16 bits estéreo
  const v = new DataView(new ArrayBuffer(44 + n * 4)), s = (o, x) => [...x].forEach((l, i) => v.setUint8(o + i, l.charCodeAt()));
  s(0, "RIFF"); v.setUint32(4, 36 + n * 4, true); s(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 2, true);
  v.setUint32(24, 48000, true); v.setUint32(28, 192000, true); v.setUint16(32, 4, true); v.setUint16(34, 16, true); s(36, "data"); v.setUint32(40, n * 4, true);
  const a = buf.getChannelData(0), b = buf.getChannelData(1);
  for (let i = 0; i < n; i++) { v.setInt16(44 + i * 4, lim(a[desde + i] ?? 0, -1, 1) * 32767, true); v.setInt16(46 + i * 4, lim(b[desde + i] ?? 0, -1, 1) * 32767, true); }
  return v.buffer;
}
