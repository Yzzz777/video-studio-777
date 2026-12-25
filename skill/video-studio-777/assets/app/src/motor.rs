//! Órdenes al motor de la skill y seguimiento en directo de lo que escribe. Nunca se pasa texto por una consola.
use crate::datos::*;
use crate::ia;
use egui::{ColorImage, Context};
use std::io::{Read, Seek, SeekFrom};
use std::path::PathBuf;
use std::process::{Command, Stdio};
use std::sync::mpsc::Sender;
use std::sync::{Arc, Mutex};
use std::time::Duration;
use std::{fs, thread};

pub use crate::sistema::*;

pub enum Msg {
    Hecho { que: String, r: V },
    Lectura(Box<Lectura>),
    Ia(ia::Ev),
    Textura(String, ColorImage),
    Onda(String, Vec<f32>),
}

#[derive(Default)]
pub struct Lectura {
    pub raiz: PathBuf,
    pub trabajo: Option<V>,
    pub registro: Option<Vec<V>>,
    pub cuadro: Option<ColorImage>,
    pub onda: Option<V>,
    pub palabras: Option<V>,
    pub borrador: Option<Option<V>>,
    pub pasos: Vec<V>,
    pub fotos: Vec<(f64, ColorImage)>,
    pub cambia_proyecto: bool,
    pub ram: Option<(f32, f32)>,
    pub descarga: Option<Option<V>>,
    pub control: Vec<V>,
}
impl Lectura {
    fn vacia(&self) -> bool {
        self.trabajo.is_none() && self.registro.is_none() && self.cuadro.is_none() && self.onda.is_none() && self.palabras.is_none() && self.borrador.is_none() && self.pasos.is_empty() && self.fotos.is_empty() && !self.cambia_proyecto && self.ram.is_none() && self.descarga.is_none() && self.control.is_empty()
    }
}

#[derive(Clone)]
pub struct Motor { pub casa: Arc<Casa>, pub tx: Sender<Msg>, pub ctx: Context, pub mira: Arc<Mutex<PathBuf>> }

pub fn activo(t: &V) -> bool { matches!(t.s("estado"), "en curso" | "en pausa") }

impl Motor {
    pub fn corre(&self, args: &[String]) -> V {
        let mut c = Command::new(self.casa.python());
        c.arg(self.casa.skill.join("scripts/vs777.py")).args(args).current_dir(&self.casa.raiz).oculta().stdin(Stdio::null());
        match c.output() {
            Ok(o) => serde_json::from_slice(&o.stdout).unwrap_or_else(|_| {
                let t = String::from_utf8_lossy(&o.stderr);
                json!({"ok": false, "error": t.trim().lines().last().unwrap_or("El motor no ha respondido.")})
            }),
            Err(e) => json!({"ok": false, "error": format!("No se pudo arrancar el motor: {e}")}),
        }
    }
    /// Lanza una orden en segundo plano; la respuesta vuelve con la etiqueta 'que'.
    pub fn pide(&self, que: &str, args: Vec<String>) {
        let (m, que) = (self.clone(), que.to_owned());
        thread::spawn(move || { let r = m.corre(&args); let _ = m.tx.send(Msg::Hecho { que, r }); m.ctx.request_repaint(); });
    }

    /// Vigila los archivos del proyecto y avisa solo cuando algo cambia.
    pub fn vigila(&self, alto: u32) {
        let m = self.clone();
        thread::spawn(move || {
            let (mut raiz, mut f) = (PathBuf::new(), [0u128; 10]);
            let mando = m.casa.raiz.join("motor/control.jsonl");
            let mut leido = fs::metadata(&mando).map_or(0, |x| x.len());
            let (mut paso, mut ram, mut vuelta, mut cortado) = (0u64, (0f32, 0f32), 0u32, false);
            loop {
                let ahora = m.mira.lock().unwrap().clone();
                let mut l = Lectura { raiz: ahora.clone(), ..Default::default() };
                let vivo_dir = ahora.join("vivo");
                if ahora != raiz {
                    raiz = ahora.clone();
                    f = [0; 10];
                    f[8] = fecha(&vivo_dir.join("fotos.json"));
                    paso = fs::metadata(vivo_dir.join("ia.jsonl")).map_or(0, |x| x.len()); // los pasos antiguos no se repiten
                }
                let mut nuevo = |i: usize, p: PathBuf| { let x = fecha(&p); let c = x != f[i]; f[i] = x; (c, p) };
                let mut trabajando = false;
                if !ahora.as_os_str().is_empty() {
                    let (c, p) = nuevo(0, ahora.join("estado.json"));
                    if let Some(mut t) = lee(&p) {
                        if activo(&t) {
                            if vivo(t.n("pid") as u32) { trabajando = true; } else {
                                t["estado"] = json!("interrumpido");
                                t["error"] = json!("El trabajo se cortó. Vuelve a lanzarlo: se reutiliza lo ya hecho.");
                            }
                        }
                        let corte = t.s("estado") == "interrumpido";
                        if c || corte && !cortado { l.trabajo = Some(t); }
                        cortado = corte;
                    }
                    let (c, p) = nuevo(1, vivo_dir.join("registro.jsonl"));
                    if c { l.registro = fs::read_to_string(p).ok().map(|s| s.lines().filter_map(|x| serde_json::from_str(x).ok()).collect()); }
                    if trabajando {
                        let (c, p) = nuevo(2, vivo_dir.join("fotograma.jpg"));
                        if c { l.cuadro = fs::read(p).ok().and_then(|b| imagen(&b, alto)); }
                    }
                    let (c, p) = nuevo(3, vivo_dir.join("onda.json"));
                    if c { l.onda = lee(&p); }
                    let (c, p) = nuevo(9, vivo_dir.join("palabras.json"));
                    if c { l.palabras = Some(lee(&p).unwrap_or(V::Null)); }
                    let (c, p) = nuevo(4, ahora.join("borrador.json"));
                    if c { if p.is_file() { l.borrador = lee(&p).or_else(|| { thread::sleep(Duration::from_millis(60)); lee(&p) }).map(Some); } else { l.borrador = Some(None); } }
                    let (c, _) = nuevo(5, ahora.join("proyecto.json"));
                    let (d, _) = nuevo(6, ahora.join("planes"));
                    l.cambia_proyecto = c || d;
                    let (c, p) = nuevo(8, vivo_dir.join("fotos.json"));
                    if c { if let Some(v) = lee(&p) {
                        l.fotos = v.l("tiempos").iter().enumerate().filter_map(|(i, t)| Some((t.as_f64()?, imagen(&fs::read(vivo_dir.join(format!("foto{}.jpg", i + 1))).ok()?, alto)?))).collect();
                    } }
                    let ia = vivo_dir.join("ia.jsonl");
                    let n = fs::metadata(&ia).map_or(0, |x| x.len());
                    if n < paso { paso = 0; }
                    if n > paso {
                        let mut s = String::new();
                        if let Ok(mut h) = fs::File::open(&ia) { if h.seek(SeekFrom::Start(paso)).is_ok() && h.read_to_string(&mut s).is_ok() {
                            if let Some(k) = s.rfind('\n') { paso += k as u64 + 1; l.pasos = s[..k].lines().filter_map(|x| serde_json::from_str(x).ok()).collect(); }
                        } }
                    }
                }
                let (c, p) = nuevo(7, m.casa.raiz.join("motor/instalado/progreso.txt"));
                if c { l.descarga = Some(lee(&p)); }
                let n = fs::metadata(&mando).map_or(0, |x| x.len());
                if n < leido { leido = 0; }
                if n > leido { if let Ok(s) = fs::read(&mando) { let t = String::from_utf8_lossy(&s[(leido as usize).min(s.len())..]).into_owned(); if t.ends_with('\n') { leido = s.len() as u64; l.control = t.lines().filter_map(|x| serde_json::from_str(x).ok()).collect(); } } }
                if vuelta % 4 == 0 { let r = memoria(); if (r.0 - ram.0).abs() > 0.04 { ram = r; l.ram = Some(r); } }
                vuelta = vuelta.wrapping_add(1);
                if !l.vacia() { if m.tx.send(Msg::Lectura(Box::new(l))).is_err() { return; } m.ctx.request_repaint(); }
                thread::sleep(Duration::from_millis(if trabajando { 180 } else { 300 }));
            }
        });
    }
}
