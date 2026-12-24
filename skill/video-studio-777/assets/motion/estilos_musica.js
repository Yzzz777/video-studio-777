// Estilos de música: composiciones propias, sintetizadas aquí mismo. musica.js pone los sonidos de cada escena; aquí solo va el acompañamiento.
"use strict";
{
  // Todo está en la menor o do mayor: así casa con las notas de los sonidos de escena.
  const cada = (p, f) => [...p].forEach((s, i) => s !== "." && f(i, s)); // patrones: X fuerte, x normal, o flojo
  const fuerza = { X: 1, x: .75, o: .4 };

  /* Instrumentos y partes comunes. Nada suena antes de 0 ni después del final, y todo se apaga al terminar.
     Los tiempos son siempre los del vídeo completo; D y L (desde, segundos) dicen qué trozo se está componiendo. */
  function taller(c, nivel) {
    const { ac, total, B, arranca, enCalma, hz, azar, pon, soltar, fuera, ruido, D, L } = c, C = B * 4, tope = total - .06, remata = c.fin > arranca + B, fin = remata ? c.fin : total; // con una sola escena no hay remate: se toca hasta el final
    if (c.salida) { // los golpes de los cortes pueden pasar de 0 dB: hasta -2.5 dB no toca nada y a partir de ahí redondea sin recortar
      const w = ac.createWaveShaper(), g = ac.createGain(), n = 4097, y = new Float32Array(n); g.gain.value = .4;
      for (let i = 0; i < n; i++) { const v = (i * 2 / (n - 1) - 1) / .4, a = Math.abs(v); y[i] = a < .75 ? v : Math.sign(v) * (.75 + .22 * Math.tanh((a - .75) / .22)); }
      w.curve = y; c.salida.disconnect(); c.salida.connect(g).connect(w).connect(ac.destination);
    }
    const cadena = dst => { const g = ac.createGain(), a = total - 1.1 - D; g.gain.setValueAtTime(nivel * Math.min(1, (tope - D) / 1.04), 0); if (a > 0) g.gain.setValueAtTime(nivel, a); g.gain.linearRampToValueAtTime(0, Math.max(.01, tope - D)); g.connect(dst); return g; };
    const seco = cadena(c.seco), aire = cadena(c.bus), bomba = ac.createGain(); bomba.connect(aire); // seco: sin sala; aire: con sala; bomba: con sala y se aparta con el bombo
    const cabe = (t, d = .05) => t >= 0 && t < tope && !fuera(t, d);
    const env = (g, t, v, a, d) => { g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + a); g.gain.exponentialRampToValueAtTime(.0001, t + a + d); };
    const t = {
      C, seco, aire, bomba, cabe, fin, remata,
      nota: (tipo, m, x, v, a, d, dst, corte, tras) => cabe(x, a + d) && c.nota(tipo, hz(m), x, v, a, d, dst ?? aire, corte ?? 0, tras),
      /* Acorde sostenido: muchas voces y un solo filtro, que es lo que cuesta. */
      colchon(notas, x, dur, v, { tipo = "sawtooth", corte = 900, hasta = corte, desafina = .06, sube = .3, baja = .5, dst = aire, tiembla = 0 } = {}) {
        if (x < 0) { dur += x; x = 0; } dur = Math.min(dur, tope - x); if (dur < .15 || !cabe(x, dur)) return;
        if (x < D) { const h = (D - x) / dur; corte += (hasta - corte) * h; sube = Math.max(.02, sube - D + x); dur -= D - x; x = D; if (dur < .05) return; } // a mitad de acorde
        sube = Math.min(sube, dur * .45); baja = Math.min(baja, dur * .5); x -= D;
        pon(x, () => {
          const q = ac.createBiquadFilter(), g = ac.createGain(), voces = []; q.type = "lowpass"; q.frequency.automationRate = q.Q.automationRate = "k-rate";
          q.frequency.setValueAtTime(corte, x); q.frequency.linearRampToValueAtTime(hasta, x + dur);
          g.gain.setValueAtTime(0, x); g.gain.linearRampToValueAtTime(v, x + sube); g.gain.setValueAtTime(v, x + dur - baja); g.gain.linearRampToValueAtTime(0, x + dur);
          for (const m of notas) for (const de of desafina ? [-desafina, desafina] : [0]) { const o = ac.createOscillator(); o.type = tipo; o.frequency.value = hz(m + de); o.connect(q); o.start(x); o.stop(x + dur + .02); voces.push(o); }
          let fin_ = g; if (tiembla) { fin_ = ac.createGain(); const lfo = ac.createOscillator(), p = ac.createGain(); lfo.frequency.value = tiembla; p.gain.value = .45; fin_.gain.value = .55; lfo.connect(p).connect(fin_.gain); g.connect(fin_); lfo.start(x); lfo.stop(x + dur + .02); soltar(lfo, p); }
          q.connect(g); fin_.connect(dst); soltar(voces[0], ...voces, q, g, fin_);
        });
      },
      aire_: (X, d, v, tipo, f, q = .8, dst = seco, x = X - D) => cabe(X, d) && x >= 0 && pon(x, () => { // golpe de ruido: platos, cajas, roces
        const s = ac.createBufferSource(), b = ac.createBiquadFilter(), g = ac.createGain(); s.buffer = ruido; s.loop = true; b.type = tipo; b.frequency.automationRate = b.Q.automationRate = "k-rate"; b.frequency.value = f; b.Q.value = q;
        env(g, x, v, .001, d); s.connect(b).connect(g).connect(dst); s.start(x, azar(X * 13.7) * 1.9); s.stop(x + d + .03); soltar(s, b, g); }),
      bombo: (x, v, f0 = 150, f1 = 46, d = .28, cae = .1) => cabe(x, d) && c.nota("sine", f0, x, v, .002, d, seco, 0, (o, x) => o.frequency.exponentialRampToValueAtTime(f1, x + cae)),
      caja: (x, v, { f = 1900, d = .16, cuerpo = 190, dst = seco } = {}) => { t.aire_(x, d, v, "bandpass", f, .6, dst); cuerpo && cabe(x) && c.nota("triangle", cuerpo, x, v * .8, .001, .1, dst, 0, (o, x) => o.frequency.exponentialRampToValueAtTime(cuerpo * .7, x + .08)); },
      plato: (x, v, d = .045, f = 8500) => t.aire_(x, d, v, "highpass", f),
      tambor: (x, v, m = 38, d = .5, dst = aire) => { if (!cabe(x, d)) return; const f = hz(m); c.nota("sine", f * 1.8, x, v, .002, d, dst, 0, (o, x) => o.frequency.exponentialRampToValueAtTime(f, x + .07)); t.aire_(x, .06, v * .35, "lowpass", 900, .7, dst); },
      aparta: (x, hondo = .6, dura = .7) => { if (!cabe(x) || x < D) return; x -= D; bomba.gain.setValueAtTime(1 - hondo, x); bomba.gain.linearRampToValueAtTime(1, x + B * dura); },
      repite: (retardo, vuelve = .35, dst = aire, corte = 2600) => { // eco a tiempo, para melodías
        const e = ac.createGain(), d = ac.createDelay(2), f = ac.createGain(), q = ac.createBiquadFilter(); q.type = "lowpass"; q.frequency.value = corte; d.delayTime.value = retardo; f.gain.value = vuelve; e.connect(dst); e.connect(d); d.connect(q).connect(f); f.connect(d); f.connect(dst); return e; },
      ensucia: (k, dst = seco) => { const w = ac.createWaveShaper(), n = 1024, y = new Float32Array(n); for (let i = 0; i < n; i++) y[i] = Math.tanh(k * (i * 2 / (n - 1) - 1)) / Math.tanh(k); w.curve = y; w.connect(dst); return w; },
      /* Compases alineados con la entrada del ritmo. p: intro, cuerpo o final; k cuenta desde la entrada; alto: segunda mitad, con melodía. */
      compases(f) {
        const media = arranca + (fin - arranca) * .45;
        for (let k = -Math.ceil((arranca - .01) / C); ; k++) {
          const x = arranca + k * C; if (x >= tope) break;
          const p = x < arranca - .01 ? "intro" : x < fin - .01 ? "cuerpo" : "final";
          f(x, k, { p, alto: p === "cuerpo" && x >= media - .01, relleno: p === "cuerpo" && x + C >= fin - .01 || p === "intro" && k === -1 });
        }
      },
      /* Percusión: solo entre la entrada y la última escena, y nunca en las escenas de calma. */
      toca: x => x >= arranca - .01 && x < (remata ? fin - .01 : total - .5) && !enCalma(x),
      remate(notas, v = .05, opc = {}) { // último acorde: cae con el corte de la última escena y se queda sonando
        if (!remata) return;
        t.bombo(fin, .8, 120, 34, 1.1, .4); t.aire_(fin, 1.8, .11, "highpass", 5200, .6, aire); t.colchon(notas, fin, Math.max(2, total - fin), v, { corte: 2600, hasta: 500, sube: .02, baja: 1.2, ...opc });
      },
    };
    return t;
  }
  const mira = (a, k) => a[(k % a.length + a.length) % a.length];

  const ESTILOS = {
    ritmo: { nombre: "Ritmo", descripcion: "El de siempre: pop electrónico con bombo a cada tiempo. Vale para casi todo", bpm: 120 }, // lo toca musica.js

    epica: { nombre: "Épica", descripcion: "Cuerdas insistentes, tambores grandes y metales. Tráileres, retos y grandes anuncios", bpm: 100, golpes: 1,
      toca(c) {
        const { B } = c, i = taller(c, .92), S = B / 4, acordes = [[45, 52, 57, 60, 64], [41, 48, 57, 60, 65], [48, 55, 60, 64, 67], [43, 50, 59, 62, 67]];
        const tema = [[0, 69, 2], [2, 72, 1], [3, 71, 1], [4, 72, 3], [7, 69, 1], [8, 76, 2], [10, 74, 1], [11, 72, 1], [12, 71, 3], [15, 67, 1]]; // [tiempo, nota, tiempos]
        i.compases((x, k, { p, alto, relleno }) => {
          const a = mira(acordes, k), final = p === "final";
          if (final) return;
          i.colchon(a, x, i.C + .15, p === "intro" ? .022 : .036, { corte: p === "intro" ? 380 : 700, hasta: p === "intro" ? 700 : alto ? 1700 : 1100, sube: .35 });
          i.nota("sine", a[0] - 12, x, p === "intro" ? .12 : .2, .05, i.C, i.seco);
          if (p === "cuerpo" && k % 4 === 0) i.aire_(x, 1.9, .07, "highpass", 5200, .6, i.aire); // plato de entrada
          for (let j = 0; j < 16; j++) { const t = x + j * S, m = [a[2], a[3], a[4], a[3]][j % 4] + (alto && j % 8 > 5 ? 12 : 0); // cuerdas cortas
            if (p !== "intro" || j % 2 === 0) i.nota("sawtooth", m, t, (j % 4 ? .036 : .06) * (p === "intro" ? .6 : 1), .006, .16, i.aire, 2300); }
          cada(relleno ? "X..x..X.X.x.XxXx" : "X..x..x.X..x....", (j, s) => i.toca(x + j * S) && i.tambor(x + j * S, .5 * fuerza[s], s === "X" ? 33 : 38, .55));
          if (alto) cada("..o.x.o...o.x.oo", (j, s) => i.toca(x + j * S) && i.caja(x + j * S, .15 * fuerza[s], { f: 1500, d: .2, cuerpo: 0, dst: i.aire }));
          if (alto && k % 4 === 0) for (const [t, m, d] of tema) if (x + t * B < i.fin - .1) { i.colchon([m, m - 12], x + t * B, Math.min(d * B, i.fin - x - t * B), .05, { corte: 1300, hasta: 2100, sube: .07, baja: .12, desafina: .05 }); }
        });
        i.remate([33, 45, 52, 57, 64, 69, 76], .045);
      } },

    noche: { nombre: "Noche", descripcion: "Oscura, con bajo que late y notas sueltas con eco. Ciudad de noche, misterio y ambiente Gotham", bpm: 90, golpes: .9,
      toca(c) {
        const { B, azar } = c, i = taller(c, 1.12), S = B / 4, acordes = [[45, 57, 60, 64, 71], [41, 57, 60, 64, 69], [38, 57, 62, 65, 69], [40, 55, 59, 62, 67]], eco = i.repite(B * .75, .42);
        const tema = [[0, 76], [1.5, 72], [3, 71], [4, 69], [6.5, 72], [8, 74], [9.5, 69], [11, 65], [12, 67], [14, 71]], grave = i.ensucia(1.8, i.seco);
        i.compases((x, k, { p, alto, relleno }) => {
          const a = mira(acordes, k), b = a[0] - 12;
          i.colchon(a.slice(1), x, i.C + .4, p === "final" ? .03 : .034, { corte: 260, hasta: k % 2 ? 420 : 760, sube: .9, baja: .8, desafina: .08 });
          i.colchon([b, b + 12], x, i.C, p === "intro" ? .05 : .075, { corte: 110, hasta: 190, sube: .2, baja: .3, desafina: .04, dst: i.seco });
          if (p === "final") return;
          if (p === "cuerpo") for (let j = 0; j < 8; j++) { const t = x + j * B / 2; if (i.cabe(t) && t < i.fin) i.nota("sawtooth", b + 12 + (j === 7 ? 7 : 0), t, c.enCalma(t) ? .07 : j % 2 ? .13 : .2, .005, B * .38, grave, 330); }
          cada("X.....o...x.....", (j, s) => i.toca(x + j * S) && (i.bombo(x + j * S, .72 * fuerza[s], 110, 40, .42, .12), i.aparta(x + j * S, .3)));
          cada(relleno ? "....X.......X.xx" : "....X.......X...", (j, s) => i.toca(x + j * S) && i.caja(x + j * S, .2 * fuerza[s], { f: 1300, d: .22, cuerpo: 165, dst: i.aire }));
          if (p === "cuerpo") for (let j = 0; j < 8; j++) i.toca(x + (j + .5) * B / 2) && i.plato(x + (j + .5) * B / 2, .035 + .03 * azar(k * 8 + j), .03, 9500);
          for (const [t, m] of tema) if (Math.floor(t / 4) === (k % 4 + 4) % 4 && (alto || t % 4 < 1)) { const s = x + t % 4 * B; if (s < i.fin) { i.nota("triangle", m, s, .1, .006, 1.1, eco); i.nota("sine", m + 12, s, .035, .004, .5, eco); } }
        });
        i.remate([33, 45, 52, 57, 60, 71], .034, { hasta: 220 });
      } },

    calma: { nombre: "Calma", descripcion: "Acordes cálidos y notas suaves, casi sin percusión. Explicaciones, naturaleza y mensajes personales", bpm: 80, golpes: .3,
      toca(c) {
        const { B, azar } = c, i = taller(c, 1), S = B / 2, acordes = [[41, 57, 60, 64, 67], [48, 55, 60, 64, 71], [43, 55, 59, 62, 69], [45, 57, 60, 64, 67]], eco = i.repite(B * .75, .3);
        const tema = [79, 0, 76, 0, 74, 72, 0, 0, 76, 0, 74, 0, 71, 0, 0, 0];
        i.compases((x, k, { p, alto }) => {
          const a = mira(acordes, k);
          i.colchon(a.slice(1), x, i.C + .9, p === "intro" ? .03 : .036, { tipo: "triangle", corte: 900, hasta: 1500, sube: 1, baja: .9, desafina: .05 });
          i.colchon(a.slice(1, 4), x, i.C + .6, .011, { corte: 500, hasta: 900, sube: 1.1, baja: .9 });
          i.nota("sine", a[0], x, .2, .08, i.C * 1.1, i.seco); i.nota("sine", a[0] + 12, x + B * 2, .06, .06, B * 2, i.seco);
          for (let j = 0; j < 8; j++) { const t = x + j * S + azar(k * 8 + j) * .012; if (p === "final" && j > 4) break; // arpa
            if (p !== "intro" || j % 2 === 0) { const m = [a[1], a[3], a[4], a[2] + 12, a[4], a[3], a[2] + 12, a[4]][j]; i.nota("sine", m + 12, t, .12 - (j % 2) * .035, .004, .9, eco); i.nota("triangle", m + 24, t, .012, .003, .25, eco); } }
          if (alto) for (let j = 0; j < 4; j++) { const m = tema[((k % 4 + 4) % 4) * 4 + j]; if (m && x + j * B < i.fin) i.nota("triangle", m, x + j * B, .12, .03, B * 1.6, eco, 1800); }
          if (p === "cuerpo") { i.toca(x) && i.bombo(x, .3, 90, 45, .3); i.toca(x + 2 * B) && i.bombo(x + 2 * B, .22, 90, 45, .3); for (let j = 1; j < 8; j += 2) i.toca(x + j * S) && i.plato(x + j * S, .022, .06, 7000); }
        });
        i.remate([36, 48, 55, 60, 64, 67, 74], .03, { tipo: "triangle", sube: .25 });
      } },

    lofi: { nombre: "Lo-fi", descripcion: "Piano eléctrico, ritmo con balanceo y chasquidos de vinilo. Tutoriales, estudio y vídeos tranquilos", bpm: 80, golpes: .35,
      toca(c) {
        const { B, azar, total } = c, i = taller(c, 1.25), S = B / 4, acordes = [[41, 57, 60, 64, 67], [40, 55, 59, 62, 67], [38, 53, 57, 60, 64], [36, 52, 55, 59, 62]];
        const cinta = c.ac.createBiquadFilter(); cinta.type = "lowpass"; cinta.frequency.value = 2100; cinta.connect(i.bomba);
        const tema = [[2, 76], [2.67, 74], [3, 72], [5, 71], [6.67, 69], [7, 67], [9, 72], [10, 69], [10.67, 67], [13, 64], [14, 67], [14.67, 69]];
        const piano = (m, x, v, d) => { i.nota("sine", m, x, v, .004, d, cinta); i.nota("sine", m + 12, x, v * .3, .003, d * .5, cinta); i.nota("triangle", m + 28, x, v * .05, .002, .12, cinta); };
        const cae = j => (j % 2 ? .3 * S : 0); // balanceo de semicorcheas
        i.compases((x, k, { p, alto, relleno }) => {
          const a = mira(acordes, k);
          a.slice(1).forEach((m, j) => { piano(m, x + j * .018, .105, B * 2.6); if (p !== "final") piano(m, x + B * 2.5 + cae(1) + j * .014, .07, B * 1.4); });
          if (p !== "intro") [[0, 0, 1.6], [1.75, 0, .5], [2.5, 7, 1.2]].forEach(([t, s, d], j) => { if (p !== "final" || !j) i.nota("triangle", a[0] + s - (a[0] + s > 45 ? 12 : 0), x + t * B, .32, .012, B * d, i.seco, 480); });
          if (p === "final") return;
          cada("X......o.xX.....", (j, s) => { const t = x + j * S + cae(j); if (i.toca(t)) { i.bombo(t, .62 * fuerza[s], 120, 48, .24, .07); i.aparta(t, .22, .5); } });
          cada(relleno ? "....X.......X.oX" : "....X..o....X...", (j, s) => { const t = x + j * S + cae(j) + .012; i.toca(t) && i.caja(t, .24 * fuerza[s], { f: 1500, d: .13, cuerpo: 210 }); });
          for (let j = 0; j < 8; j++) { const t = x + j * B / 2 + (j % 2 ? .12 * B : 0); i.toca(t) && i.plato(t, (j % 2 ? .06 : .09) * (.8 + .4 * azar(k * 9 + j)), .035, 7200); }
          if (alto || p === "intro" && k % 2) for (const [t, m] of tema) if (Math.floor(t / 4) === (k % 4 + 4) % 4 && x + t % 4 * B < i.fin) piano(m, x + t % 4 * B, .1, B * .9);
        });
        for (let j = 0; j < total * 5; j++) i.aire_(azar(j + .3) * total, .004, .02 + .07 * azar(j * 3.1) ** 3, "bandpass", 2200 + 2500 * azar(j * 7.7), 1.2); // vinilo
        i.remate([36, 52, 55, 59, 62], .02, { tipo: "triangle", corte: 1400 });
      } },

    trap: { nombre: "Trap", descripcion: "Graves largos que se deslizan, platillos rápidos y campanas. Deportes, moda y vídeos con actitud", bpm: 140, golpes: .8,
      toca(c) {
        const { B, hz } = c, i = taller(c, .8), S = B / 4, acordes = [[45, 57, 60, 64], [45, 57, 60, 64], [41, 57, 60, 65], [40, 55, 59, 64]], sub = i.ensucia(2.4, i.seco), eco = i.repite(B * .75, .3);
        const tema = [81, 0, 0, 84, 0, 0, 83, 0, 76, 0, 0, 0, 79, 0, 76, 0], golpes = ["X.....x...x.....", "X..x......X..x.."];
        i.compases((x, k, { p, alto, relleno }) => {
          const a = mira(acordes, k);
          i.colchon(a.slice(1), x, i.C + .2, .026, { corte: p === "intro" ? 420 : 620, hasta: 900, sube: .5, dst: i.bomba, desafina: .09 });
          for (let j = 0; j < 16; j++) { const m = tema[j]; if (m && (p !== "final" || j < 1) && x + j * S < i.fin + .1) { const n = m + (a[0] === 41 && m === 83 ? -2 : 0) - (k % 2 && j > 7 ? 12 : 0); i.nota("sine", n, x + j * S, .085, .002, .55, eco); i.nota("triangle", n + 12, x + j * S, .022, .002, .18, eco); } }
          if (p === "final") return;
          const compas = mira(golpes, k), sigue = j => { const n = [...compas].findIndex((q, m) => m > j && q !== "."); return (n < 0 ? 16 : n) - j; };
          cada(compas, (j, s) => { const t = x + j * S; if (!i.toca(t)) return;
            const m = a[0] - 12 + (j === 13 ? 7 : 0), dura = Math.min(i.fin - t, S * sigue(j));
            i.nota("sine", m, t, .6 * fuerza[s], .004, dura * 1.25, sub, 0, (o, t) => { o.frequency.setValueAtTime(hz(m) * 2.6, t); o.frequency.exponentialRampToValueAtTime(hz(m), t + .045); if (j === 10 && alto) o.frequency.exponentialRampToValueAtTime(hz(m + 5), t + dura * .9); });
            i.aire_(t, .02, .16, "lowpass", 2600); i.aparta(t, .45, .6); });
          i.toca(x + 2 * B) && (i.caja(x + 2 * B, .4, { f: 2100, d: .17, cuerpo: 200 }), i.aire_(x + 2 * B, .2, .12, "bandpass", 1500, .7, i.aire));
          if (relleno) for (const j of [13, 14, 15]) i.toca(x + j * S) && i.caja(x + j * S, .14 + .06 * (j - 12), { f: 2100, d: .1, cuerpo: 200 });
          for (let j = 0; j < 8; j++) { const t = x + j * B / 2, red = alto && (j === 3 || j === 7 && k % 2) ? 4 : !alto && k % 2 && j === 7 ? 3 : 1; // redobles de platillo
            for (let q = 0; q < red; q++) i.toca(t) && i.plato(t + q * B / 2 / red, (j % 2 ? .085 : .12) * (1 - q * .12), .028, 8800); }
          if (alto && k % 2) i.toca(x + 1.5 * B) && i.plato(x + 1.5 * B, .08, .22, 7800);
        });
        i.remate([33, 45, 57, 60, 64, 71], .03, { hasta: 300 });
      } },

    retro: { nombre: "Retro", descripcion: "Sintetizadores de los ochenta, bajo que galopa y caja con sala cortada. Coches, neones y nostalgia", bpm: 110, golpes: .7,
      toca(c) {
        const { B } = c, i = taller(c, 1.05), S = B / 4, acordes = [[45, 57, 60, 64, 69], [41, 57, 60, 65, 69], [48, 55, 60, 64, 67], [43, 55, 59, 62, 67]], eco = i.repite(B * .75, .34, i.aire, 3200);
        const tema = [[0, 76, 1.5], [1.5, 79, .5], [2, 81, 2], [4, 79, 1], [5, 76, 1], [6, 72, 2], [8, 76, 1.5], [9.5, 74, .5], [10, 72, 2], [12, 74, 1.5], [13.5, 71, .5], [14, 67, 2]];
        i.compases((x, k, { p, alto, relleno }) => {
          const a = mira(acordes, k);
          i.colchon(a.slice(1), x, i.C + .1, .03, { corte: p === "intro" ? 500 : 900, hasta: p === "intro" ? 1300 : 1900, sube: .12, baja: .25, dst: i.bomba, desafina: .1 });
          for (let j = 0; j < 16; j++) { const t = x + j * S; if (t >= i.fin - .01) break; // arpegio
            if (p === "cuerpo" || j % 2 === 0) i.nota("square", [a[1], a[2], a[3], a[4]][[0, 1, 2, 3, 2, 1, 3, 2][j % 8]] + 12, t, p === "intro" ? .014 : .02, .003, .15, eco, 2800);
            if (p === "cuerpo") i.nota("sawtooth", a[0] - 12 + (j % 4 === 2 ? 12 : 0), t, c.enCalma(t) ? .09 : j % 4 ? .17 : .22, .004, S * .85, i.seco, 700); }
          if (p !== "cuerpo") return;
          for (let j = 0; j < 4; j++) { const t = x + j * B; if (!i.toca(t)) continue;
            i.bombo(t, .68, 150, 48, .24, .08); i.aparta(t, .45, .6);
            if (j % 2) { i.caja(t, .34, { f: 1700, d: .14, cuerpo: 185 }); i.aire_(t + .01, .19, .15, "bandpass", 1100, .5); } // sala cortada
            i.plato(t + B / 2, .085, .09, 7600); i.plato(t + B / 4, .035); i.plato(t + B * .75, .035); }
          if (relleno) [50, 50, 45, 45, 41, 38].forEach((m, j) => i.toca(x + (10 + j) * S) && i.tambor(x + (10 + j) * S, .36, m, .3, i.seco));
          if (alto) for (const [t, m, d] of tema) if (Math.floor(t / 4) === (k % 4 + 4) % 4) { const s = x + t % 4 * B; if (s < i.fin) i.colchon([m], s, Math.min(d * B + .05, i.fin - s + .1), .05, { corte: 3200, hasta: 1600, sube: .02, baja: .09, desafina: .09, dst: eco }); }
        });
        i.remate([33, 45, 57, 60, 64, 69, 76], .034);
      } },

    ocho_bits: { nombre: "8 bits", descripcion: "Consola antigua: ondas cuadradas y arpegios. Videojuegos, Roblox y retos", bpm: 150, golpes: .45,
      toca(c) {
        const { B } = c, i = taller(c, 1), S = B / 4, acordes = [[48, 60, 64, 67], [43, 59, 62, 67], [45, 60, 64, 69], [41, 60, 65, 69]];
        const tema = [[76, 0, 79, 0, 84, 0, 83, 84, 0, 0, 79, 0, 76, 0, 0, 0], [74, 0, 79, 0, 83, 0, 81, 83, 0, 0, 79, 0, 74, 0, 0, 0], [72, 0, 76, 0, 81, 0, 79, 81, 0, 0, 76, 0, 72, 0, 74, 0], [77, 0, 76, 0, 74, 0, 72, 74, 0, 0, 77, 0, 81, 0, 83, 0]];
        const chip = (m, x, v, d, tipo = "square") => i.nota(tipo, m, x, v, .001, d, i.seco);
        i.compases((x, k, { p, alto, relleno }) => {
          const a = mira(acordes, k), t = mira(tema, k);
          for (let j = 0; j < 16; j++) { const s = x + j * S; if (s >= i.fin - .01) break;
            chip(a[1 + j % 3] + 12, s, p === "intro" ? .065 : .07, S * 1.3); // arpegio
            if (p === "cuerpo" && j % 2 === 0) chip(a[0] - (j % 8 === 6 ? 5 : 0) - (a[0] > 45 ? 12 : 0) + (j % 4 === 2 ? 12 : 0), s, .3, S * 2.2, "triangle");
            if (t[j] && (alto || p === "cuerpo" && k % 2 || p === "intro" && j < 1)) { chip(t[j], s, .125, S * 2.4); chip(t[j] + .08, s + S * 1.5, .035, S * 2); } }
          if (p !== "cuerpo") return;
          cada(relleno ? "X...X...X.X.X.X." : "X.....x.X.......", (j, s) => i.toca(x + j * S) && i.bombo(x + j * S, .5 * fuerza[s], 190, 55, .12, .06));
          cada(relleno ? "....X..xX.xxXxXx" : "....X.......X..o", (j, s) => i.toca(x + j * S) && i.aire_(x + j * S, .09, .2 * fuerza[s], "highpass", 1800, .5));
          cada("x.o.x.o.x.o.x.oo", (j, s) => i.toca(x + j * S) && i.plato(x + j * S, .07 * fuerza[s], .02, 9000));
        });
        if (i.remata) { [60, 64, 67, 72, 76, 79, 84].forEach((m, j) => chip(m + 12, i.fin + j * S * .7, .08, .5)); i.remate([48, 60, 64, 67], .02, { tipo: "square", corte: 3000 }); }
      } },

    electronica: { nombre: "Electrónica", descripcion: "De pista de baile: bombo constante, bajo a contratiempo y acordes que respiran. Tecnología y lanzamientos", bpm: 125, golpes: .8,
      toca(c) {
        const { B, arranca } = c, i = taller(c, .92), S = B / 4, acordes = [[45, 57, 60, 64, 67], [41, 57, 60, 64, 65], [48, 55, 60, 64, 67], [43, 55, 59, 62, 69]], eco = i.repite(B * .75, .36, i.bomba, 3500);
        if (arranca > 2) c.soplo(arranca - B * 4, B * 4, 400, 9000, .13, "highpass");
        i.compases((x, k, { p, alto, relleno }) => {
          const a = mira(acordes, k);
          i.colchon(a.slice(1), x, i.C + .1, p === "cuerpo" ? .03 : .026, { corte: p === "intro" ? 350 + 200 * Math.max(0, 4 + k) : 800, hasta: p === "intro" ? 550 + 200 * Math.max(0, 4 + k) : alto ? 2800 : 1500, sube: .05, baja: .15, dst: i.bomba, desafina: .11 });
          if (p === "final") return;
          cada(p === "intro" ? "x...o...x...o..." : "x..x..x..x..x.x.", (j, s) => { const t = x + j * S; if (t < i.fin) i.nota("sawtooth", a[1 + j % 4] + 12, t, (alto ? .05 : .036) * fuerza[s], .003, .17, eco, 3400); });
          if (alto) cada("X.x..x.xX.x..x.x", (j, s) => { const t = x + j * S; if (t < i.fin) i.nota("square", [81, 0, 79, 0, 0, 76, 0, 79, 81, 0, 84, 0, 0, 83, 0, 79][j] - (a[0] === 43 && j === 10 ? 1 : 0), t, .032 * fuerza[s], .003, .22, eco, 4000); });
          for (let j = 0; j < 4; j++) { const t = x + j * B; if (p !== "cuerpo") break;
            if (t < i.fin) for (const [q, v] of [[.5, .3], [.75, .2]]) i.nota("sawtooth", a[0] - 12, t + q * B, c.enCalma(t) ? v * .4 : v, .004, B * .24, i.seco, 520);
            if (!i.toca(t)) continue;
            i.bombo(t, .8, 160, 45, .26, .09); i.aire_(t, .012, .1, "highpass", 3000); i.aparta(t, .72, .75);
            if (j % 2) { i.caja(t, .24, { f: 1500, d: .15, cuerpo: 0 }); i.aire_(t + .012, .1, .1, "bandpass", 1900, .7, i.aire); }
            i.plato(t + B / 2, .13, .11, 7800); i.plato(t + B / 4, .04); i.plato(t + B * .75, .05); }
          if (relleno && p === "cuerpo") for (let j = 8; j < 16; j++) i.toca(x + j * S) && i.caja(x + j * S, .06 + .02 * (j - 8), { f: 2000, d: .07, cuerpo: 220 });
        });
        i.remate([33, 45, 57, 60, 64, 67, 72], .036);
      } },

    suspense: { nombre: "Suspense", descripcion: "Zumbido grave, tictac y cuerdas que tiemblan, sin melodía. Misterios, cuentas atrás y revelaciones", bpm: 80, golpes: .85,
      toca(c) {
        const { B, arranca, total } = c, i = taller(c, 1.1), fin = i.fin, eco = i.repite(B * .75, .4), tension = [[64, 65, 71], [64, 65, 72], [62, 65, 71], [64, 67, 71]];
        for (let x = 0; x < total; x += 8) i.colchon([33, 40, 45], x, 8.8, .04, { corte: 130, hasta: 210, sube: 1, baja: .8, desafina: .09, dst: i.seco }); // zumbido
        i.compases((x, k, { p, alto }) => {
          const q = Math.min(1, Math.max(0, (x - arranca) / Math.max(1, fin - arranca))); // la tensión crece hasta la última escena
          if (p === "final") return;
          if (k % 2 === 0) i.colchon(mira(tension, k / 2).map(m => m + (alto ? 12 : 0)), x + B, B * 6.5, .026 + .022 * q, { corte: 900, hasta: 1500 + 1700 * q, sube: B * 3, baja: B * 1.5, tiembla: 5.5 + 4 * q, desafina: .1 });
          for (let j = 0; j < (q > .6 ? 8 : 4); j++) { const t = x + j * i.C / (q > .6 ? 8 : 4); if (t < fin - .01 && t >= 0) { i.aire_(t, .022, p === "intro" ? .2 : .26 - (j % 2) * .08, "bandpass", j % 2 ? 3100 : 3900, 2.5); i.nota("sine", j % 2 ? 93 : 98, t, .035, .001, .05, eco); } } // tictac
          for (const t of [0, .33, 2, 2.33]) i.toca(x + t * B) && i.bombo(x + t * B, (t % 1 ? .4 : .62) * (.75 + .25 * q), 80, 42, .26, .08); // latido
          if (p === "cuerpo") for (let j = 0; j < 8; j++) { const t = x + j * B / 2; if (t < fin && (q > .3 || j % 4 === 0)) i.nota("sawtooth", 33 + (j % 8 === 7 ? 1 : 0), t, .1 + .1 * q, .01, B * .42, i.seco, 260 + 320 * q); }
          if (k % 2) { i.nota("sine", mira([88, 89, 84, 83], (k - 1) / 2), x + 2.5 * B, .045, .004, 1.5, eco); i.nota("triangle", mira([76, 77, 72, 71], (k - 1) / 2), x + 2.5 * B, .03, .004, .9, eco); }
                  });
        if (i.remata) c.soplo(fin - 1.6, 1.6, 300, 6000, .11, "highpass");
        i.remate([33, 40, 45, 52, 57, 64], .04, { hasta: 160 });
      } },
  };
  globalThis.ESTILOS_MUSICA = ESTILOS;
}
