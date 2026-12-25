//! La ventana: estado del editor, mensajes del motor y de la IA, y cursores de los agentes.
mod audio;
mod capas;
mod chat;
mod codigo;
mod cortes;
mod curvas;
mod cursores;
mod elementos;
mod extra;
mod galeria;
mod inicio;
mod marco;
mod paneles;
mod plantillas;
mod tiempo;

use crate::datos::*;
use crate::ia::{self, Charla, Ev, MARCAS};
use crate::lienzo::*;
use crate::motor::*;
use crate::video::Video;
use egui::*;
use self::capas::Agarre;
use self::codigo::Codigo;
use self::cortes::Cortes;
use self::cursores::Cursor;
use self::inicio::Tarjeta;
use self::marco::Exportar;
use self::tiempo::Arr;
use std::collections::{HashMap, VecDeque};
use std::path::PathBuf;
use std::sync::mpsc::{Receiver, channel};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

const IZQ: f32 = 78.0;

#[derive(Clone, Copy, PartialEq)]
enum Lugar { Inicio, Editor }
#[derive(Clone, Copy, PartialEq)]
enum Izq { Plantillas, Medios, Escenas, Texto, Audio, Fondos, Efectos, Voces, Estilo }
#[derive(Clone, Copy, PartialEq)]
enum Der { Chat, Props, Proceso }
#[derive(Clone, Copy, PartialEq)]
enum Modo { Nada, Vivo, Video, Foto }

struct Burbuja { quien: String, texto: String }

pub struct Estudio {
    m: Motor, rx: Receiver<Msg>,
    info: V, proyecto: String, vista: V,
    version: String, en_borrador: bool, plan: V, pist: Pistas, sel: usize,
    atras: Vec<V>, delante: Vec<V>, propio: String, tocado: Option<Instant>, foto_pedida: Option<Instant>, foto_en_curso: bool,
    trabajo: V, registro: Vec<V>, onda: Vec<f32>, onda_de: String, seguia: bool,
    modo: Modo, tex: Option<TextureHandle>, fotos: VecDeque<(f64, ColorImage)>, foto_hasta: Instant,
    video: Option<Video>, oye: Option<Video>, t: f64, meta: f64, pleno: bool,
    izq: Izq, der: Der, aviso: Option<(String, Instant)>, confirma: Option<String>, arr: Option<Arr>,
    chat: Vec<Burbuja>, texto: String, charla: Option<Charla>, sesion: String, marca: &'static str, pensando: Option<Instant>, ultima: Instant, cuentas: HashMap<String, (bool, String)>,
    cursores: HashMap<String, Cursor>, cola: VecDeque<V>, sitios: HashMap<String, Rect>,
    ram: (f32, f32), descarga: Option<V>, estilo: V, voz_prueba: String,
    lugar: Lugar, tarjetas: Vec<Tarjeta>, portadas: HashMap<String, Option<TextureHandle>>, idea: String, adjuntos: Vec<String>, espera: Option<String>, prefs: V, mira_cuenta: Option<Instant>,
    capa: Option<String>, agarre: Option<Agarre>, lleva: Option<String>, minis: HashMap<String, Option<TextureHandle>>, grandes: HashMap<String, Option<TextureHandle>>, rutas: HashMap<String, PathBuf>,
    zoom: f64, desp: f64, exporta: Option<Exportar>, hecho_en: Option<String>, bicho: Option<TextureHandle>, galeria: bool, sel_vista: usize, fondo_escena: bool, efecto_tab: u8, busca: String, buscando: bool, hallazgos: Vec<V>, portapapeles: Option<(String, &'static str, String, V)>, clave_luego: bool, curva: &'static str, punto: Option<usize>, guias: u8, marcas: Vec<f64>, ayuda: bool, tira: Option<(String, String)>,
    medios_tab: u8, antes_ia: Option<V>, abiertos: std::collections::HashSet<usize>, plantillas: Vec<V>, plantilla_espera: Option<V>, plantilla_nueva: Option<V>, canal: String, envia_luego: Option<Instant>, panel_ia: Instant,
    rapida: Option<(String, String, f64, f64)>, prox: Option<(String, String, f64, f64)>, pide_rapida: Option<Instant>, original: Option<String>, muestras: HashMap<String, Option<TextureHandle>>, ondas: HashMap<String, Option<Arc<Vec<f32>>>>, audio_tab: u8, filtra: String, elem_tab: u8, filtra_elem: String, cod: Codigo, cortes: Option<Cortes>, diario: Vec<V>, palabras: Vec<Dicha>, dichas: HashMap<String, Vec<Dicha>>, mov_tab: u8, capa_mov: bool, iman: bool, guion: crate::prueba::Guion,
}

impl Estudio {
    pub fn nuevo(cc: &eframe::CreationContext<'_>) -> Self {
        estilo(&cc.egui_ctx);
        let (tx, rx) = channel();
        let ram = memoria();
        let m = Motor { casa: Arc::new(Casa::busca()), tx, ctx: cc.egui_ctx.clone(), mira: Arc::new(Mutex::new(PathBuf::new())) };
        m.vigila(if ram.1 < 6.0 { 640 } else { 1080 });
        m.pide("info", vec!["info".into()]);
        for x in &MARCAS { ia::cuenta(&m, x.id); }
        let ahora = Instant::now();
        let mut e = Estudio {
            m, rx, info: V::Null, proyecto: String::new(), vista: V::Null, version: String::new(), en_borrador: false, plan: V::Null, pist: Pistas::default(), sel: 0,
            atras: vec![], delante: vec![], propio: String::new(), tocado: None, foto_pedida: None, foto_en_curso: false, trabajo: V::Null, registro: vec![], onda: vec![], onda_de: String::new(), seguia: false,
            modo: Modo::Nada, tex: None, fotos: VecDeque::new(), foto_hasta: ahora, video: None, oye: None, t: 0.0, meta: 0.0, pleno: false,
            izq: Izq::Escenas, der: Der::Chat, aviso: None, confirma: None, arr: None,
            chat: vec![], texto: String::new(), charla: None, sesion: String::new(), marca: "claude", pensando: None, ultima: ahora, cuentas: HashMap::new(),
            cursores: HashMap::new(), cola: VecDeque::new(), sitios: HashMap::new(), ram, descarga: None, estilo: V::Null, voz_prueba: "Hola. Así sueno en tus vídeos.".into(),
            lugar: Lugar::Inicio, tarjetas: vec![], portadas: HashMap::new(), idea: String::new(), adjuntos: vec![], espera: None, prefs: V::Null, mira_cuenta: None,
            capa: None, agarre: None, lleva: None, minis: HashMap::new(), grandes: HashMap::new(), rutas: HashMap::new(), zoom: 1.0, desp: 0.0, exporta: None, hecho_en: None, bicho: None, galeria: false, sel_vista: 0, fondo_escena: false, efecto_tab: 0, busca: String::new(), buscando: false, hallazgos: vec![], portapapeles: None, clave_luego: false, curva: "x", punto: None, guias: 0, marcas: vec![], ayuda: false, tira: None,
            medios_tab: 0, antes_ia: None, abiertos: Default::default(), plantillas: vec![], plantilla_espera: None, plantilla_nueva: None, canal: String::new(), envia_luego: None, panel_ia: ahora,
            rapida: None, prox: None, pide_rapida: None, original: None, muestras: HashMap::new(), ondas: HashMap::new(), audio_tab: 0, filtra: String::new(), elem_tab: 0, filtra_elem: String::new(), cod: Codigo::nuevo(true), cortes: None, diario: vec![], palabras: vec![], dichas: HashMap::new(), mov_tab: 0, capa_mov: false, iman: true, guion: crate::prueba::Guion::lee(),
        };
        e.prefs = lee(&e.m.casa.raiz.join("motor/app.json")).filter(V::is_object).unwrap_or(json!({}));
        if let Some(x) = MARCAS.iter().find(|x| x.id == e.prefs.s("marca")) { e.marca = x.id; }
        e.tarjetas = inicio::tarjetas(&e.m.casa);
        e.plantillas = plantillas::lee_plantillas(&e.m.casa);
        e.bicho = image::load_from_memory(include_bytes!("../../murcielago.png")).ok().map(|i| { let i = i.to_rgba8(); cc.egui_ctx.load_texture("bicho", ColorImage::from_rgba_unmultiplied([i.width() as usize, i.height() as usize], i.as_raw()), TextureOptions::LINEAR) });
        if let Some(p) = std::env::args().nth(1).filter(|a| e.m.casa.lista().contains(a)) { e.abre(&p); }
        if let Ok(t) = std::env::var("VS777_PRUEBA_CHAT") { e.texto = t; e.envia(); } // solo para las pruebas automáticas
        e
    }

    // ---------- proyecto ----------
    fn raiz(&self) -> PathBuf { self.m.casa.proyectos.join(&self.proyecto) }
    fn ruta(&self) -> String { self.raiz().to_string_lossy().into_owned() }
    fn avisa(&mut self, s: impl Into<String>) { self.aviso = Some((s.into(), Instant::now())); }
    fn abre(&mut self, p: &str) {
        self.video = None; self.charla = None; self.pensando = None;
        self.proyecto = p.into(); self.vista = V::Null; self.plan = V::Null; self.version.clear(); self.en_borrador = false; self.trabajo = V::Null; self.registro.clear(); self.onda.clear();
        self.atras.clear(); self.delante.clear(); self.modo = Modo::Nada; self.tex = None; self.sel = 0; self.t = 0.0; self.meta = 0.0; self.cursores.clear(); self.cola.clear();
        self.lugar = Lugar::Editor; self.capa = None; self.agarre = None; self.minis.clear(); self.grandes.clear(); self.ondas.retain(|k, _| k.starts_with("s:")); self.rutas.clear(); self.zoom = 1.0; self.desp = 0.0; self.rapida = None; self.prox = None; self.pide_rapida = None; self.original = None; self.hallazgos.clear(); self.buscando = false; self.medios_tab = 0; self.antes_ia = None; self.abiertos.clear(); self.galeria = false; self.izq = Izq::Escenas; self.der = Der::Chat;
        *self.m.mira.lock().unwrap() = self.raiz();
        self.lee_marcas();
        self.cod = Codigo::nuevo(self.cod.vivo); self.cortes = None; self.dichas.clear(); self.palabras.clear();
        self.diario = std::fs::read_to_string(self.raiz().join("vivo/ia.jsonl")).unwrap_or_default().lines().rev().take(80).filter_map(|l| serde_json::from_str(l).ok()).collect::<Vec<V>>().into_iter().rev().collect();
        let c = lee(&self.raiz().join("chat.json")).unwrap_or(V::Null);
        self.sesion = c.s("sesion").into();
        if let Some(x) = MARCAS.iter().find(|x| x.id == c.s("marca")) { self.marca = x.id; }
        self.chat = c.l("chat").iter().map(|b| Burbuja { quien: b.s("quien").into(), texto: b.s("texto").into() }).collect();
    }
    fn guarda_chat(&self) {
        let ult: Vec<V> = self.chat.iter().rev().take(120).rev().map(|b| json!({"quien": b.quien, "texto": b.texto})).collect();
        let _ = escribe(&self.raiz().join("chat.json"), &json!({"marca": self.marca, "sesion": self.sesion, "chat": ult}));
    }
    fn pide(&self, que: &str, orden: &str, resto: &[&str]) {
        let mut a = vec![orden.to_owned(), self.ruta()];
        a.extend(resto.iter().map(|s| s.to_string()));
        self.m.pide(que, a);
    }
    fn ficha_version(&self) -> &V { self.vista.l("planes").iter().find(|p| p.s("nombre") == self.version).unwrap_or(&V::Null) }
    fn elige_version(&mut self, n: &str) {
        self.version = n.into(); self.en_borrador = false;
        if let Some(p) = lee(&self.raiz().join("planes").join(format!("{n}.json"))) { self.pon_plan(p); } else { self.plan = V::Null; self.pist = Pistas::default(); }
    }
    fn pon_plan(&mut self, p: V) {
        self.plan = p;
        self.pist = pistas(&self.plan, &self.info["catalogo"]);
        self.sel = self.sel.min(escenas(&self.plan).len().saturating_sub(1));
        self.oye_palabras();
    }
    fn animado(&self) -> bool { self.plan.get("motion").is_some() }
    fn trabajando(&self) -> bool { activo(&self.trabajo) }

/// Guarda solo lo que decide la aplicación; las respuestas que dio la persona al instalar se releen y se respetan.
    fn guarda_prefs(&self) {
        let f = self.m.casa.raiz.join("motor/app.json");
        let _ = std::fs::create_dir_all(self.m.casa.raiz.join("motor"));
        let mut v = lee(&f).filter(V::is_object).unwrap_or(json!({}));
        for (k, x) in self.prefs.as_object().into_iter().flatten() { if !matches!(k.as_str(), "uso" | "nivel" | "formato") { v[k] = x.clone(); } }
        let _ = escribe(&f, &v);
    }
    /// Punto al que volver con Ctrl+Z antes de arrastrar algo.
    fn toma(&mut self) { self.atras.push(self.plan.clone()); self.delante.clear(); self.tocado = Some(Instant::now()); }

    /// Todo cambio hecho a mano pasa por aquí: abre borrador si hace falta, se puede deshacer y se guarda en el acto.
    fn cambia(&mut self, f: impl FnOnce(&mut V)) {
        if self.plan.is_null() { return; }
        if self.trabajando() { self.avisa("Espera a que termine el trabajo, o cancélalo, para editar."); return; }
        let recien = self.tocado.is_some_and(|t| t.elapsed() < Duration::from_millis(900));
        if !recien { self.atras.push(self.plan.clone()); if self.atras.len() > 80 { self.atras.remove(0); } }
        if !self.en_borrador { if let Some(b) = lee(&self.raiz().join("borrador.json")) { let n = self.atras.len(); self.atras.insert(n.saturating_sub(1), b["plan"].clone()); } } // un borrador anterior no se pierde: Ctrl+Z llega hasta él
        self.delante.clear();
        f(&mut self.plan);
        self.guarda_borrador();
    }
    fn guarda_borrador(&mut self) {
        if !self.animado() { self.guarda_montaje(); return; }
        self.en_borrador = true;
        self.pist = pistas(&self.plan, &self.info["catalogo"]);
        self.sel = self.sel.min(self.pist.escenas.len().saturating_sub(1));
        self.propio = format!("app{:?}", std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_nanos()).unwrap_or(0));
        let d = json!({"base": self.version, "plan": self.plan, "cambio": self.propio});
        if let Err(e) = escribe(&self.raiz().join("borrador.json"), &d) { self.avisa(format!("No se pudo guardar el borrador: {e}")); }
        self.tocado = Some(Instant::now());
        self.foto_pedida = Some(Instant::now());
        if self.modo != Modo::Foto { self.video = None; self.modo = Modo::Foto; }
    }
    /// Qué se dice y cuándo. En los animados lo deja escrito el motor al dibujar; en un montaje sale de la transcripción de cada vídeo.
    fn oye_palabras(&mut self) {
        if self.animado() { return; }
        let segs = self.plan.l("segmentos").to_vec();
        let (mut t, mut l) = (0.0, vec![]);
        for s in &segs {
            let id = s.s("medio").to_owned();
            let f = self.raiz().join("analisis").join(format!("{id}.palabras.json"));
            let w = self.dichas.entry(id).or_insert_with(|| lee(&f).map(|v| dichas(&v["palabras"])).unwrap_or_default());
            let (a, b) = (s.n("inicio"), s.n("fin"));
            l.extend(w.iter().filter(|w| w.0 >= a - 0.02 && w.0 < b).map(|w| (t + w.0 - a, t + w.1.min(b) - a, w.2.clone())));
            t += b - a;
        }
        self.palabras = l;
    }
    fn guarda_montaje(&mut self) { self.en_borrador = true; self.pist = pistas(&self.plan, &self.info["catalogo"]); self.oye_palabras(); self.tocado = Some(Instant::now()); }
    fn deshaz(&mut self, atras: bool) {
        let p = if atras { self.atras.pop() } else { self.delante.pop() };
        let Some(p) = p else { return };
        let ahora = std::mem::replace(&mut self.plan, p);
        if atras { self.delante.push(ahora) } else { self.atras.push(ahora) }
        self.tocado = None;
        self.guarda_borrador();
    }
    fn guarda_version(&mut self) {
        if self.animado() { self.pide("guardada", "draft", &["commit"]); } else {
            let f = self.raiz().join("vivo").join("montaje.json");
            let _ = std::fs::create_dir_all(self.raiz().join("vivo"));
            if escribe(&f, &self.plan).is_ok() { self.pide("guardada", "plan", &[&f.to_string_lossy()]); }
        }
    }
    fn prueba(&mut self) {
        if self.en_borrador { self.avisa("Guarda primero la versión para probarla."); return; }
        let (n, d) = (self.version.clone(), format!("{:.2}", (self.t - 0.5).max(0.0)));
        self.para(); self.der = Der::Proceso;
        self.pide("trabajo", "preview", &["--plan", &n, "--start", &d, "--duration", "12"]);
    }

    // ---------- reproducción ----------
    fn para(&mut self) { self.video = None; self.pide_rapida = None; self.original = None; if self.modo == Modo::Video { self.modo = Modo::Nada; } }
    fn reproduce(&mut self, rel: &str, desde: f64, ya: bool) { self.reproduce_en(rel, desde, desde, ya) }
    /// desde: segundo del vídeo completo en el que empieza el archivo. t: por dónde empezar a verlo.
    fn reproduce_en(&mut self, rel: &str, desde: f64, t: f64, ya: bool) {
        if self.trabajando() { self.avisa("Espera a que termine el trabajo para reproducir."); return; }
        let f = self.raiz().join(rel);
        if !f.is_file() { return; }
        self.oye = None; self.original = None;
        self.video = Some(Video::abre(self.m.casa.herramienta("ffmpeg"), f, desde, (t - desde).max(0.0), self.alto_video(), !ya, false, self.m.ctx.clone()));
        self.modo = Modo::Video; self.fotos.clear(); self.t = t; self.meta = t;
    }
    fn alto_video(&self) -> u32 { if self.ram.1 < 6.0 { 640 } else { 1080 } }
    /// Reproduce algo de Medios tal cual, sin tocar el proyecto.
    fn reproduce_medio(&mut self, id: &str) {
        let (Some(f), c) = (self.rutas.get(id).cloned(), self.medio(id).s("clase").to_owned()) else { return };
        if self.trabajando() { self.avisa("Espera a que termine el trabajo para reproducir."); return; }
        self.para();
        let ff = self.m.casa.herramienta("ffmpeg");
        if c == "audio" { let suena = self.oye.as_ref().is_some_and(|o| o.ruta == f); self.oye = (!suena).then(|| Video::abre(ff, f, 0.0, 0.0, 0, false, true, self.m.ctx.clone())); return; }
        self.oye = None;
        self.video = Some(Video::abre(ff, f, 0.0, 0.0, self.alto_video(), false, false, self.m.ctx.clone()));
        self.modo = Modo::Video; self.original = Some(id.into());
    }
    fn clave_rapida(&self) -> String { if self.en_borrador { self.propio.clone() } else { self.version.clone() } }
    fn pide_trozo(&mut self, desde: f64) {
        let n = if self.en_borrador { "borrador".to_owned() } else { self.version.clone() };
        let d = (self.pist.dur - desde).min(if self.ram.1 < 6.0 { 8.0 } else { 15.0 });
        self.pide(&format!("rapida {}", self.clave_rapida()), "quick", &["--plan", &n, "--start", &format!("{desde:.2}"), "--duration", &format!("{d:.2}")]);
    }
    /// El botón de reproducir: siempre hace algo útil con lo que tengas delante.
    fn dale(&mut self) {
        if let Some(v) = &self.video {
            if v.acabado() { if self.original.is_none() && self.t < self.pist.dur - 0.15 { let t = self.t; self.video = None; self.modo = Modo::Foto; self.t = t; } else { self.video = Some(v.salta(0.0, false)); if self.original.is_none() && v_desde(&self.video) > 0.05 { self.t = 0.0; self.video = None; } else { return; } } }
            else { v.pausa(v.suena()); return; }
        }
        if self.trabajando() { self.avisa("Espera a que termine el trabajo, o cancélalo, para reproducir."); return; }
        if self.pide_rapida.is_some() { self.pide_rapida = None; return; }
        if self.plan.is_null() { return; }
        if self.t > self.pist.dur - 0.15 { self.t = 0.0; }
        let t = self.t;
        if let Some((f, d)) = self.que_reproducir() {
            let largo = if d > 0.0 || f.starts_with("pruebas") { 10.0 } else { self.pist.dur };
            if t >= d - 0.01 && t < d + largo - 0.3 { self.reproduce_en(&f, d, t, true); return; }
        }
        if !self.animado() { if let Some((f, d)) = self.que_reproducir() { self.reproduce(&f, d, true); } else { self.avisa("Pulsa «Probar 12 s» para ver este montaje."); } return; }
        let k = self.clave_rapida();
        if let Some((_, f, d, _)) = self.rapida.clone().filter(|r| r.0 == k && t >= r.2 - 0.01 && t < r.2 + r.3 - 0.3) { self.reproduce_en(&f, d, t, true); self.prox = None; return; }
        self.pide_rapida = Some(Instant::now());
        self.prox = None;
        self.pide_trozo(t);
    }
    fn salta(&mut self, t: f64) {
        let t = t.clamp(0.0, (self.pist.dur - 0.03).max(0.0));
        self.t = t; self.meta = t; self.pide_rapida = None;
        if self.original.is_some() { self.video = None; self.original = None; self.modo = Modo::Foto; }
        if let Some(i) = self.pist.escenas.iter().position(|b| t < b.b) { self.sel = i; }
        if self.modo == Modo::Video { let dentro = self.video.as_ref().is_some_and(|v| t >= v.desde - 0.01 && t < v.desde + v.largo().unwrap_or(1e9)); if dentro { if let Some(v) = &self.video { self.video = Some(v.salta(t - v.desde, !v.suena())); } } else { self.video = None; self.modo = Modo::Foto; self.foto_pedida = Some(Instant::now()); } }
        else if !self.trabajando() && self.animado() { self.foto_pedida = Some(Instant::now()); }
    }
    fn pinta_tex(&mut self, i: ColorImage) {
        match &mut self.tex { Some(t) => t.set(i, TextureOptions::LINEAR), None => self.tex = Some(self.m.ctx.load_texture("escenario", i, TextureOptions::LINEAR)) }
    }

    // ---------- mensajes ----------
    fn recibe(&mut self) {
        while let Ok(x) = self.rx.try_recv() {
            match x {
                Msg::Hecho { que, r } => self.hecho(&que, r),
                Msg::Lectura(l) => { if let Some(r) = l.ram { self.ram = r; } if let Some(d) = &l.descarga { self.descarga = d.clone(); } for o in &l.control { self.manda(o); } if l.raiz == self.raiz() { self.lectura(*l); } }
                Msg::Ia(e) => self.oye_ia(e),
                Msg::Onda(k, v) => { self.ondas.insert(k, Some(Arc::new(v))); }
                Msg::Textura(k, i) => { let t = self.m.ctx.load_texture(&k, i, TextureOptions::LINEAR); match k.split_once(':') { Some(("g", id)) => { self.grandes.insert(id.into(), Some(t)); } Some((_, id)) => { self.portadas.insert(id.into(), Some(t)); } None => {} } }
            }
        }
    }
    fn hecho(&mut self, que: &str, r: V) {
        if que == "foto" { self.foto_en_curso = false; }
        if que == "busqueda" { self.buscando = false; }
        if let Some(n) = que.strip_prefix("codigo ") { self.codigo_visto(n, &r); return; }
        if let Some(k) = que.strip_prefix("rapida ") {
            let espera = self.pide_rapida.take().is_some();
            if !r.b("ok") { if espera { self.avisa(r.s("error").to_owned()); } return; }
            if k != self.clave_rapida() { return; } // has seguido editando: ese trozo ya no vale
            let x = (k.to_owned(), r.s("archivo").to_owned(), r.n("desde"), r.n("duracion"));
            if espera { self.rapida = Some(x.clone()); self.reproduce_en(&x.1, x.2, self.t.max(x.2), true); if !r.b("musica") { self.avisa("La música se está preparando. Mientras, suena la voz."); } } else { self.prox = Some(x); }
            return;
        }
        if !r.b("ok") {
            if que == "foto" { if r.s("error").contains("en marcha") { self.foto_pedida = Some(Instant::now() + Duration::from_millis(1500)); } else { self.avisa(r.s("error").to_owned()); } return; } // si el motor está ocupado, se reintenta
            if que == "trabajo" && self.trabajo.s("estado") == "cancelado" { return; }
            self.avisa(r.s("error").to_owned());
            return;
        }
        match que {
            "info" => { self.estilo = r["perfiles"].as_array().and_then(|p| p.iter().find(|x| x.s("id") == r.s("activo"))).cloned().unwrap_or(V::Null); self.info = r; let p = std::mem::take(&mut self.plan); if !p.is_null() { self.pon_plan(p); } }
            "vista" => {
                if r.s("carpeta") != self.ruta() { return; }
                self.vista = r;
                if let Some(o) = lee(&self.raiz().join("proyecto.json")).and_then(|p| p["medios"].as_object().cloned()) { self.rutas = o.iter().map(|(k, m)| (k.clone(), PathBuf::from(m.s("ruta")))).collect(); }
                self.minis.retain(|_, t| t.is_some());
                if !self.en_borrador {
                    let n = self.vista.l("planes").iter().find(|p| p.s("nombre") == self.version).or(self.vista.l("planes").last()).map(|p| p.s("nombre").to_owned());
                    if let Some(n) = n { self.elige_version(&n); }
                }
                if self.modo == Modo::Nada && !self.trabajando() && !self.en_borrador {
                    let v = self.ficha_version();
                    let (pr, de) = (v.s("prueba").to_owned(), v.n("prueba_desde"));
                    if let Some(f) = self.vista.l("archivos").iter().find(|f| f.s("tipo") == "salidas" && f.s("ruta").contains(&format!("_{}_", self.version))).map(|f| f.s("ruta").to_owned()) { self.reproduce(&f, 0.0, false); }
                    else if !pr.is_empty() { self.reproduce(&pr, de, false); }
                    else if self.animado() { self.foto_pedida = Some(Instant::now()); }
                }
            }
            "montada" => { self.capa = None; self.sel = 0; self.t = 0.0; self.meta = 0.0; self.zoom = 1.0; self.desp = 0.0; self.foto_pedida = Some(Instant::now()); self.hecho("guardada", r); self.modo = Modo::Foto; self.tex = None; self.pide("vista", "view", &[]); }
            "guardada" => { self.version = r.s("plan").into(); self.en_borrador = false; self.atras.clear(); self.delante.clear(); let v = self.version.clone(); self.elige_version(&v); self.avisa(format!("Guardado como {v}. Las versiones anteriores siguen ahí.")); }
            "aprobado" => self.avisa("Aprobado. Ya puedes exportar."),
            "voz" => { let f = self.raiz().join(r.s("wav")); self.oye = Some(Video::abre(self.m.casa.herramienta("ffmpeg"), f, 0.0, 0.0, 0, false, true, self.m.ctx.clone())); }
            "sonido" => { let f = PathBuf::from(r.s("wav")); self.ondas.retain(|_, o| o.is_some()); self.oye = Some(Video::abre(self.m.casa.herramienta("ffmpeg"), f, 0.0, 0.0, 0, false, true, self.m.ctx.clone())); }
            "recurso" => { self.avisa("Listo. Ya puedes usarlo."); self.m.pide("info", vec!["info".into()]); }
            "estilo" => { self.avisa("Estilo guardado. Se aplica a los vídeos nuevos."); self.m.pide("info", vec!["info".into()]); }
            "ajuste" => { let n = r["alargadas"].as_object().map_or(0, |o| o.len()); self.avisa(if n == 0 { "La voz cabe en todas las escenas.".to_owned() } else { format!("{n} escenas alargadas para que quepa la voz.") }); }
            "nuevo" => { let n = r.s("carpeta").rsplit(['\\', '/']).next().unwrap_or("").to_owned(); if !n.is_empty() { self.abre(&n); self.plantilla_espera = self.plantilla_nueva.take(); if let Some(i) = self.espera.take() { self.texto = i; self.envia(); } else { self.izq = Izq::Medios; self.der = Der::Props; } } }
            "exportado" => { let c = r.s("copiado_a").to_owned(); if !c.is_empty() { self.hecho_en = Some(c); } self.pide("vista", "view", &[]); }
            "cortes" => { self.dichas.clear(); self.abre_cortes(r); }
            "analisis" => { self.dichas.clear();  self.avisa(format!("{} palabras transcritas. Ya puedes activar los subtítulos.", r.n("palabras"))); self.pide("vista", "view", &[]); }
            "busqueda" => { self.hallazgos = r.l("imagenes").to_vec(); if self.hallazgos.is_empty() { self.avisa("No he encontrado nada con eso. Prueba en inglés o con menos palabras."); } }
            "imagen" => { self.medios_tab = 0; self.izq = Izq::Medios; self.avisa("Imagen añadida a tus medios. Arrástrala al vídeo."); }
            "proyectos" => { self.tarjetas = inicio::tarjetas(&self.m.casa); self.avisa(r.s("aviso").to_owned()); }
            "hecho" => self.avisa("Hecho."),
            _ => {}
        }
    }
    fn lectura(&mut self, mut l: Lectura) {
        if l.cambia_proyecto { self.pide("vista", "view", &[]); }
        if let Some(r) = l.registro { self.registro = r; }
        if let Some(o) = l.onda { self.onda = o.l("picos").iter().map(|x| x.as_f64().unwrap_or(0.0) as f32).collect(); self.onda_de = o.s("plan").into(); }
        if let Some(b) = l.borrador {
            match b {
                Some(b) => {
                    let c = b["cambio"].to_string();
                    if c.trim_matches('"') != self.propio {
                        self.propio = c;
                        if !self.plan.is_null() && self.en_borrador { self.atras.push(self.plan.clone()); }
                        self.delante.clear();
                        if !b.s("base").is_empty() { self.version = b.s("base").into(); }
                        self.en_borrador = true;
                        self.pon_plan(b["plan"].clone());
                        if let Some(t) = self.plantilla_espera.take() { self.pon_plantilla(&t); }
                        if self.modo == Modo::Video { self.video = None; self.modo = Modo::Foto; }
                        if self.pensando.is_none() { self.foto_pedida = Some(Instant::now()); }
                    }
                }
                None => if self.en_borrador && self.animado() { self.en_borrador = false; self.pide("vista", "view", &[]); },
            }
        }
        if let Some(w) = l.palabras { if self.animado() || self.plan.is_null() { self.palabras = dichas(&w); } }
        self.diario.extend(l.pasos.iter().cloned());
        if self.diario.len() > 300 { let n = self.diario.len() - 240; self.diario.drain(..n); }
        self.cola.extend(l.pasos);
        if !l.fotos.is_empty() && !self.trabajando() { self.video = None; self.modo = Modo::Foto; self.fotos = std::mem::take(&mut l.fotos).into(); self.foto_hasta = Instant::now(); }
        if let Some(t) = l.trabajo { self.trabajo = t; }
        let vivo = self.trabajando();
        if vivo && !self.seguia { self.video = None; self.modo = Modo::Vivo; self.tex = None; let p = self.trabajo.s("plan").to_owned(); if !p.is_empty() && !self.en_borrador { self.elige_version(&p); } }
        if vivo { if self.trabajo.get("tiempo").is_some() { self.meta = self.trabajo.n("tiempo"); } if let Some(c) = l.cuadro { self.modo = Modo::Vivo; self.pinta_tex(c); } }
        if !vivo && self.seguia {
            self.modo = Modo::Nada;
            let r = self.trabajo["resultado"].clone();
            self.pide("vista", "view", &[]);
            if self.trabajo.s("estado") == "terminado" && !r.s("archivo").is_empty() { let d = self.trabajo.n("desde"); self.reproduce(&r.s("archivo").to_owned(), d, true); }
        }
        self.seguia = vivo;
    }
    fn oye_ia(&mut self, e: Ev) {
        self.ultima = Instant::now();
        match e {
            Ev::Texto(t) => match self.chat.last_mut() { Some(b) if b.quien == "ia" => b.texto.push_str(&t), _ => if !t.trim().is_empty() { self.chat.push(Burbuja { quien: "ia".into(), texto: t }) } },
            Ev::Paso { quien, que } => { if self.chat.last().is_none_or(|b| b.texto != que) { self.chat.push(Burbuja { quien: format!("paso:{quien}"), texto: que }); } }
            Ev::Agente(n) => self.nace(&n, "Voy"),
            Ev::Sesion(s) => self.sesion = s,
            Ev::Cuenta { id, dentro, detalle } => { self.cuentas.insert(id, (dentro, detalle)); }
            Ev::Fin { error } => {
                self.pensando = None;
                if let Some(e) = error { self.sesion.clear(); self.charla = None; self.chat.push(Burbuja { quien: "error".into(), texto: e }); }
                self.foto_pedida = self.en_borrador.then(Instant::now);
                self.m.pide("info", vec!["info".into()]); // puede haber cambiado tu estilo
                self.guarda_chat();
            }
        }
    }
    fn envia(&mut self) {
        let t = self.texto.trim().to_owned();
        if t.is_empty() || self.pensando.is_some() || self.proyecto.is_empty() { return; }
        self.texto.clear();
        self.chat.push(Burbuja { quien: "yo".into(), texto: t.clone() });
        let que = if self.en_borrador { "el borrador".to_owned() } else if self.version.is_empty() { "un proyecto vacío".into() } else { format!("la versión {}", self.version) };
        let ctx = format!("[Proyecto: {}. La persona está viendo {que}, segundo {:.1}, escena {} seleccionada.]\n{t}", self.proyecto, self.t, self.sel + 1);
        let r = match &mut self.charla { Some(c) if c.marca == self.marca && self.marca == "claude" => c.dice(&ctx), _ => Err(String::new()) };
        if r.is_err() {
            self.charla = None;
            match Charla::abre(&self.m, self.marca, self.prefs.s("modelo"), &self.raiz(), &self.sesion, &ctx) { Ok(c) => self.charla = Some(c), Err(e) => { self.chat.push(Burbuja { quien: "error".into(), texto: e }); return; } }
        }
        self.antes_ia = (!self.plan.is_null()).then(|| self.plan.clone());
        self.pensando = Some(Instant::now());
        self.nace("director", "Leyendo lo que pides");
        self.ultima = Instant::now();
    }

    // ---------- cursores: cada paso real de un agente ----------
    // ---------- ventana ----------


    fn importa(&mut self, f: &str) { self.avisa("Importando…"); self.pide("hecho", "import", &[f]); }
    fn recurso(&self, id: &str) -> &V { self.info.l("recursos").iter().find(|r| r.s("id") == id).unwrap_or(&V::Null) }



    // ---------- derecha ----------



    // ---------- centro ----------



    fn mueve(&mut self, ctx: &Context) {
        if let Some(v) = &mut self.video {
            let c = v.cuadro();
            let (t, s, d) = (v.t(), v.suena(), v.desde);
            if let Some(c) = c { self.pinta_tex(c); }
            if self.original.is_some() { if s { ctx.request_repaint_after(Duration::from_millis(if self.ram.1 < 6.0 { 28 } else { 14 })); } }
            else if s { self.t = d + t; self.meta = self.t; if let Some(i) = self.pist.escenas.iter().position(|b| self.t < b.b) { self.sel = i; } ctx.request_repaint_after(Duration::from_millis(if self.ram.1 < 6.0 { 28 } else { 14 })); }
        } else if (self.meta - self.t).abs() > 0.002 { let d = self.meta - self.t; self.t = if d.abs() > 4.0 { self.meta } else { self.t + d * 0.25 }; ctx.request_repaint_after(Duration::from_millis(16)); }
        if self.trabajando() { if let Some(i) = self.pist.escenas.iter().position(|b| self.t < b.b) { self.sel = i; } } // la lista sigue lo que se está dibujando
        // al acabar un trozo rápido sigue con el siguiente, que se va preparando antes
        if self.modo == Modo::Video && self.original.is_none() { if let Some((k, _, d, l)) = self.rapida.clone() { if self.video.as_ref().is_some_and(|v| (v.desde - d).abs() < 0.01 && v.ruta.to_string_lossy().contains("rapida")) {
            let sigue = d + l;
            if sigue < self.pist.dur - 0.2 {
                if self.prox.is_none() && self.video.as_ref().is_some_and(|v| v.suena()) && self.t > d + l * 0.25 { self.prox = Some((String::new(), String::new(), 0.0, 0.0)); self.pide_trozo(sigue); }
                if self.video.as_ref().is_some_and(|v| v.acabado()) { if let Some(x) = self.prox.clone().filter(|x| x.0 == k) { self.rapida = Some(x.clone()); self.prox = None; self.reproduce_en(&x.1, x.2, x.2, true); } else { ctx.request_repaint_after(Duration::from_millis(120)); } }
            }
        } } }
        if self.envia_luego.is_some_and(|t| Instant::now() >= t) { self.envia_luego = None; self.envia(); } else if self.envia_luego.is_some() { ctx.request_repaint_after(Duration::from_millis(200)); }
        if self.oye.as_ref().is_some_and(|v| v.acabado()) { self.oye = None; }
        if self.modo == Modo::Foto && Instant::now() >= self.foto_hasta { if let Some((t, i)) = self.fotos.pop_front() { self.pinta_tex(i); self.t = t; self.meta = t; self.foto_hasta = Instant::now() + Duration::from_millis(1300); } }
        if !self.fotos.is_empty() { ctx.request_repaint_after(Duration::from_millis(100)); }
        // ver la escena editada cuando paras de tocar
        if let Some(q) = self.foto_pedida {
            if self.foto_en_curso { ctx.request_repaint_after(Duration::from_millis(300)); } // hay otra a medias: espera su turno, no se pierde
            else if q.elapsed() > Duration::from_millis(1100) {
                self.foto_pedida = None;
                if self.animado() && !self.trabajando() && !self.foto_en_curso && self.pensando.is_none() && self.video.is_none() {
                    let b = self.pist.escenas.get(self.sel).cloned().unwrap_or_default();
                    let t = if self.t > b.a + 0.4 && self.t < b.b { self.t } else { b.a + (b.b - b.a) * 0.62 };
                    let (n, s) = (if self.en_borrador { "borrador".to_owned() } else { self.version.clone() }, format!("{t:.2}"));
                    self.foto_en_curso = true; self.modo = Modo::Foto;
                    let mut a = vec!["--plan", n.as_str(), "--at", s.as_str()]; if !self.lista_capas().is_empty() { a.push("--no-layers"); } self.pide("foto", "still", &a);
                }
            } else { ctx.request_repaint_after(Duration::from_millis(200)); }
        }
        if self.charla.is_some() && self.pensando.is_none() && self.ultima.elapsed() > Duration::from_secs(if self.ram.1 < 6.0 { 60 } else { 300 }) { self.charla = None; } // libera su memoria; la conversación se retoma sola
        if !self.cola.is_empty() { ctx.request_repaint_after(Duration::from_millis(60)); }
    }

}


impl eframe::App for Estudio {
    fn raw_input_hook(&mut self, ctx: &Context, raw: &mut RawInput) { self.guion.aplica(ctx, raw); }
    fn ui(&mut self, ui: &mut Ui, _: &mut eframe::Frame) {
        let ctx = ui.ctx().clone();
        self.recibe();
        self.atajos(&ctx);
        let marco = |c: Color32, m: Margin| Frame::new().fill(c).inner_margin(m);
        if self.lugar == Lugar::Inicio { CentralPanel::default().frame(marco(FONDO, Margin::symmetric(24, 14))).show(ui, |ui| self.inicio(ui)); self.ventanas(&ctx); return; }
        self.pasos();
        self.mueve(&ctx);
        self.sitios.retain(|k, _| k.starts_with("rail") || k == "chat"); // los demás se vuelven a apuntar al dibujar
        if self.pleno { CentralPanel::default().frame(marco(FONDO, Margin::ZERO)).show(ui, |ui| self.escenario(ui)); self.ventanas(&ctx); return; }
        Panel::top("barra").exact_size(46.0).frame(marco(FONDO, Margin::symmetric(8, 0))).show(ui, |ui| self.barra(ui));
        Panel::bottom("tiempo").exact_size(if ctx.content_rect().height() > 840.0 { 300.0 } else { 262.0 }).frame(marco(PANEL, Margin::ZERO)).show(ui, |ui| self.tiempo(ui));
        Panel::left("raíl").exact_size(74.0).frame(marco(FONDO, Margin::symmetric(5, 8))).show(ui, |ui| {
            ui.spacing_mut().item_spacing.y = 3.0;
            for (k, i, n) in [(Izq::Plantillas, "\u{ECA5}", "Plantillas"), (Izq::Medios, "\u{E8B9}", "Medios"), (Izq::Escenas, "\u{E8B2}", "Escenas"), (Izq::Texto, "\u{E8D2}", "Elementos"), (Izq::Audio, "\u{E8D6}", "Audio"), (Izq::Fondos, "\u{E91B}", "Fondos"), (Izq::Efectos, "\u{E790}", "Efectos"), (Izq::Voces, "\u{E720}", "Voces"), (Izq::Estilo, "\u{E771}", "Estilo")] { let (r, si) = rail(ui, i, n, self.izq == k); self.sitios.insert(format!("rail:{}", k as u8), r); if si { self.izq = k; } }
        });
        Panel::left("izquierda").exact_size(246.0).frame(marco(FONDO, Margin::same(10))).show(ui, |ui| match self.izq { Izq::Plantillas => self.plantillas_ui(ui), Izq::Medios => self.medios_ui(ui), Izq::Escenas => self.escenas_ui(ui), Izq::Texto => self.elementos_ui(ui), Izq::Audio => self.audio_ui(ui), Izq::Fondos => self.fondos_ui(ui), Izq::Efectos => self.efectos_ui(ui), Izq::Voces => self.voces_ui(ui), Izq::Estilo => self.estilo_ui(ui) });
        if self.taller(&ctx) { Panel::left("taller").exact_size(if ctx.content_rect().width() > 1500.0 { 380.0 } else { 306.0 }).frame(Frame::new().fill(PANEL).inner_margin(Margin::same(9))).show(ui, |ui| {
            let alto = ui.available_height();
            ui.allocate_ui(vec2(ui.available_width(), alto * 0.7), |ui| { ui.set_min_height(alto * 0.7); self.codigo_ui(ui); });
            ui.separator();
            self.diario_ui(ui);
        }); }
        Panel::right("derecha").exact_size(344.0).frame(marco(FONDO, Margin::same(12))).show(ui, |ui| {
            ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 4.0; for (k, n) in [(Der::Props, "Propiedades"), (Der::Chat, "Chat con la IA"), (Der::Proceso, "Proceso")] { let y = ui.next_widget_position(); if pestana(ui, n, self.der == k) { self.der = k; } if k == Der::Chat { self.sitios.insert("chat".into(), Rect::from_min_size(y, vec2(90.0, 30.0))); } } });
            ui.add_space(4.0);
            match self.der { Der::Chat => self.chat_ui(ui), Der::Props => if self.cual().is_some() { self.capa_ui(ui) } else { self.escena_ui(ui) }, Der::Proceso => self.proceso_ui(ui) }
        });
        CentralPanel::default().frame(marco(FONDO, Margin::ZERO)).show(ui, |ui| self.escenario(ui));
        self.suelta(&ctx);
        self.ventanas(&ctx);
        self.dibuja_cursores(&ctx);
    }
}

fn v_desde(v: &Option<Video>) -> f64 { v.as_ref().map_or(0.0, |v| v.desde) }
