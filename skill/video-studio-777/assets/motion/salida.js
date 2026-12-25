"use strict";
const envia = async (ruta, body) => { const r = await fetch(ruta, { method: "POST", body }); if (!r.ok) throw new Error("detenido"); };
/* Imágenes de las capas: en memoria solo está lo que hace falta en cada instante. */
const trae = async (ruta, o) => { const r = await fetch(ruta); if (!r.ok) throw new Error(`no se puede leer ${ruta}`); return createImageBitmap(await r.blob(), o); };
const antes = {}; // fotograma siguiente de cada vídeo, pedido por adelantado
function suelta(id) { fotos[id]?.b?.close(); antes[id]?.p.then(b => b.close(), () => {}); delete fotos[id]; delete antes[id]; delete hechas[id]; }
const retratos = {}, reteniendo = {}; // fotos de las escenas editoriales, mientras hagan falta
const pedidas = {}; // fotos de fondo, una vez cada una
async function prepara(T, sigue) {
  for (let i = 0, a = 0; i < guion.escenas.length; a += guion.escenas[i++].dur) { // la escena de ahora y sus vecinas: una transición enseña dos
    const f = fondoDe(i); if (f.tipo === "foto" && T > a - 1 && T < a + guion.escenas[i].dur + 1) await (pedidas[f.medio] ??= trae(`medio/${f.medio}`, { resizeHeight: Math.ceil(H * escala / 2), resizeQuality: "medium" }).then(b => guardaFoto(f.medio, b)));
  }
  for (const [i, e] of guion.escenas.entries()) if (e.medio) { const a = guion.escenas.slice(0, i).reduce((s, x) => s + x.dur, 0); if (T > a - 1 && T < a + e.dur + 1) await (reteniendo[e.medio] ??= trae(`medio/${e.medio}`).then(async b => { // entera ocuparía mucho: se queda al tamaño del cuadro
    const k = Math.min(1, Math.max(W * escala / b.width, H * escala * .85 / b.height)); if (k === 1) { retratos[e.medio] = b; return; } retratos[e.medio] = await createImageBitmap(b, { resizeWidth: Math.max(1, Math.round(b.width * k)), resizeQuality: "high" }); b.close(); })); }
  for (const q of guion.capas ?? []) {
    if (!activa(q, T)) { if (T >= q.fin - 1e-6) suelta(q.id); continue; }
    if (q.tipo === "imagen" && !fotos[q.id]) { // se reduce al leerla: una foto de móvil entera ocuparía 50 MB
      const w = base(q) * escala * (q.movimiento ? CRECE : 1), h = q.cubre ? w * H / W : q.forma === "circulo" ? w : 0, n = Math.ceil(Math.max(w, h * q.an / q.al));
      fotos[q.id] = { b: await trae(`medio/${q.medio}`, n < q.an ? { resizeWidth: n, resizeQuality: "high" } : {}) };
    }
    if (q.tipo !== "video") continue;
    const n = cuadro(q, T), id = q.id;
    if (fotos[id]?.n !== n) {
      const b = await (antes[id]?.n === n ? antes[id].p : trae(`capa/${id}/${n}`));
      if (antes[id]?.n === n) delete antes[id];
      fotos[id]?.b.close(); fotos[id] = { n, b };
    }
    if (sigue !== undefined && activa(q, sigue)) { const m = cuadro(q, sigue); if (m !== n && antes[id]?.n !== m) { antes[id] = { n: m, p: trae(`capa/${id}/${m}`) }; antes[id].p.catch(() => {}); } }
  }
}
setInterval(() => fetch("vivo", { method: "POST" }).catch(() => {}), 4000); // señal de vida: en un equipo cargado un paso puede tardar
(async () => {
  try {
    const j = await (await fetch("trabajo")).json(), llega = performance.now(); guion = j.guion; tema = guion.tema;
    for (const [n, u] of Object.entries(j.fuentes)) { const f = new FontFace(n, `url(${u})`, { weight: "200 800" }); await f.load(); document.fonts.add(f); }
    for (const [n, u] of Object.entries(j.imagenes)) { img[n] = new Image(); img[n].src = u; await img[n].decode(); }
    const l = document.getElementById("lienzo"); l.width = j.ancho; l.height = j.alto; formato(j.ancho, j.alto);
    if (j.fotos) {
      for (const [i, t] of j.fotos.entries()) { await prepara(t); pinta(t, l); await envia(`fotograma/0/${i}`, await new Promise(r => l.toBlob(r, "image/jpeg", .9))); }
      return await envia("fin", "");
    }
    let son = null, listo = false; // reproducir al momento: la música de ese trozo se compone a la vez que se dibuja, y si tarda no se la espera
    if (j.tramo) son = musica(guion, undefined, j.tramo).then(b => envia("audio", wav(b, 0, Math.round(j.tramo[1] * 48000)))).then(() => { listo = true; }, () => {});
    if (j.audio) await envia("audio", wav(await musica(guion, p => fetch(`latido/${Math.round(p * 100)}`, { method: "POST" }).catch(() => {})), 0, Math.round(guion.escenas.reduce((s, e) => s + e.dur, 0) * 48000)));
    let previo = Promise.resolve(); // un envío en vuelo mientras se dibuja el siguiente
    for (const [k, [ini, n]] of j.fragmentos.entries()) for (let i = 0; i < n; i++) {
      await prepara((ini + i) / j.fps, i + 1 < n ? (ini + i + 1) / j.fps : undefined); pinta((ini + i) / j.fps, l);
      const b = await new Promise(r => l.toBlob(r, "image/jpeg", .94));
      await previo; previo = envia(`fotograma/${k}/${i}`, b); previo.catch(() => {});
    }
    await previo; if (son && !listo) await Promise.race([son, new Promise(r => setTimeout(r, Math.max(0, llega + j.espera - performance.now())))]);
    await envia("fin", "");
  } catch (e) { if (e.message !== "detenido") await fetch("error", { method: "POST", body: String(e.stack ?? e).slice(0, 2000) }).catch(() => {}); }
})();
