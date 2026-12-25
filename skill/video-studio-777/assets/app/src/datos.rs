//! Carpetas, JSON y lectura del proyecto.
use egui::ColorImage;
pub use serde_json::{Value as V, json};
use std::path::{Path, PathBuf};
use std::{env, fs};

pub trait J {
    fn s(&self, k: &str) -> &str;
    fn n(&self, k: &str) -> f64;
    fn b(&self, k: &str) -> bool;
    fn l(&self, k: &str) -> &[V];
}
impl J for V {
    fn s(&self, k: &str) -> &str { self.get(k).and_then(V::as_str).unwrap_or("") }
    fn n(&self, k: &str) -> f64 { self.get(k).and_then(V::as_f64).unwrap_or(0.0) }
    fn b(&self, k: &str) -> bool { self.get(k).and_then(V::as_bool).unwrap_or(false) }
    fn l(&self, k: &str) -> &[V] { self.get(k).and_then(V::as_array).map_or(&[], |v| v.as_slice()) }
}

pub fn lee(p: &Path) -> Option<V> { serde_json::from_slice(&fs::read(p).ok()?).ok() }

pub fn escribe(p: &Path, v: &V) -> std::io::Result<()> {
    let t = p.with_extension("app.tmp");
    fs::write(&t, serde_json::to_vec_pretty(v)?)?;
    for _ in 0..8 {
        if fs::rename(&t, p).is_ok() { return Ok(()); }
        std::thread::sleep(std::time::Duration::from_millis(40)); // otro programa lo está leyendo
    }
    fs::rename(&t, p)
}

pub fn fecha(p: &Path) -> u128 {
    fs::metadata(p).and_then(|m| m.modified()).ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok()).map_or(0, |d| d.as_nanos())
}

pub fn reloj(s: f64) -> String { let s = s.max(0.0) as u64; format!("{}:{:02}", s / 60, s % 60) }

/// Quita marcas: **clave**, saltos y [mostrado|dicho].
pub fn limpio(s: &str) -> String {
    let mut o = String::new();
    let mut r = s;
    while let Some(i) = r.find('[') {
        o.push_str(&r[..i]);
        r = &r[i..];
        match (r.find('|'), r.find(']')) {
            (Some(a), Some(b)) if a < b => { o.push_str(&r[1..a]); r = &r[b + 1..]; }
            _ => { o.push('['); r = &r[1..]; }
        }
    }
    o.push_str(r);
    o.replace("**", "").replace('\n', " ")
}

pub struct Casa { pub raiz: PathBuf, pub skill: PathBuf, pub proyectos: PathBuf }

impl Casa {
    pub fn busca() -> Casa {
        let exe = env::current_exe().unwrap_or_default();
        let aqui = exe.parent().unwrap_or(Path::new(".")).to_path_buf();
        let (raiz, skill) = if aqui.join("skill/video-studio-777").is_dir() {
            (env::var_os("VS777_CASA").map_or(aqui.clone(), PathBuf::from), aqui.join("skill/video-studio-777")) // en Linux, los datos van en la carpeta de cada persona
        } else {
            // dentro de una skill instalada en Claude: carpeta.txt dice dónde está la aplicación completa
            let skill = aqui.parent().unwrap_or(&aqui).to_path_buf();
            let casa = fs::read_to_string(skill.join("carpeta.txt")).map(|s| PathBuf::from(s.trim())).ok().filter(|p| p.is_dir());
            (casa.unwrap_or_else(|| skill.clone()), skill)
        };
        let arriba = raiz.parent().unwrap_or(&raiz).join("proyectos");
        let suyo = raiz.join("proyectos");
        let proyectos = if suyo.is_dir() { suyo } else if arriba.is_dir() { arriba } else { let _ = fs::create_dir_all(&suyo); suyo };
        Casa { raiz, skill, proyectos }
    }
    pub fn python(&self) -> PathBuf { let p = self.raiz.join(if cfg!(windows) { "motor/python/python.exe" } else { "motor/python/bin/python3" }); if p.is_file() { p } else if cfg!(windows) { "py".into() } else { "python3".into() } }
    pub fn herramienta(&self, n: &str) -> PathBuf { let p = self.raiz.join("motor/ffmpeg").join(format!("{n}{}", crate::sistema::EXE)); if p.is_file() { p } else { n.into() } }
    pub fn lista(&self) -> Vec<String> {
        let mut v: Vec<_> = fs::read_dir(&self.proyectos).into_iter().flatten().flatten().filter(|d| d.path().join("proyecto.json").is_file())
            .map(|d| (fecha(&d.path().join("proyecto.json")), d.file_name().to_string_lossy().into_owned())).collect();
        v.sort_by(|a, b| b.0.cmp(&a.0));
        v.into_iter().map(|x| x.1).collect()
    }
}

/// Con transparencia, para las fotos que van en capas.
pub fn imagen_alfa(datos: &[u8], lado: u32) -> Option<ColorImage> {
    let i = image::load_from_memory(datos).ok()?;
    let i = if i.height().max(i.width()) > lado { i.thumbnail(lado, lado) } else { i }.to_rgba8();
    Some(ColorImage::from_rgba_unmultiplied([i.width() as usize, i.height() as usize], i.as_raw()))
}

pub fn imagen(datos: &[u8], alto: u32) -> Option<ColorImage> {
    let i = image::load_from_memory(datos).ok()?;
    let i = if i.height() > alto { i.thumbnail(u32::MAX, alto) } else { i }.to_rgb8();
    Some(ColorImage::from_rgb([i.width() as usize, i.height() as usize], i.as_raw()))
}

#[derive(Clone, Default)]
pub struct Bloque { pub a: f64, pub b: f64, pub nombre: String }

/// Una palabra dicha: desde, hasta y cuál es.
pub type Dicha = (f64, f64, String);
pub fn dichas(v: &V) -> Vec<Dicha> { v.as_array().into_iter().flatten().filter_map(|w| Some((w.get(0)?.as_f64()?, w.get(1)?.as_f64()?, w.get(2)?.as_str()?.to_owned()))).collect() }

#[derive(Default)]
pub struct Capa { pub i: usize, pub id: String, pub tipo: String, pub nombre: String, pub a: f64, pub b: f64, pub fila: usize, pub grupo: usize, pub claves: Vec<f64> }

#[derive(Default)]
pub struct Pistas { pub capas: Vec<Capa>, pub dur: f64, pub escenas: Vec<Bloque>, pub voz: Vec<Bloque>, pub efectos: Vec<Bloque>, pub musica: Vec<Bloque>, pub golpes: Vec<f64> }

pub fn titulo(e: &V) -> String {
    for k in ["texto", "nombre", "motivo"] { if !e.s(k).is_empty() { return limpio(e.s(k)); } }
    let p: Vec<_> = e.l("palabras").iter().filter_map(V::as_str).collect();
    if !p.is_empty() { return p.join(" · "); }
    if e.s("tipo").is_empty() { e.s("medio").to_owned() } else { e.s("tipo").to_owned() }
}

pub fn escenas(plan: &V) -> &[V] { if plan.get("motion").is_some() { plan["motion"].l("escenas") } else { plan.l("segmentos") } }
pub fn dura(e: &V) -> f64 { if e.get("dur").is_some() { e.n("dur") } else { e.n("fin") - e.n("inicio") } }

pub fn pistas(plan: &V, catalogo: &V) -> Pistas {
    let mut p = Pistas::default();
    let es = escenas(plan);
    let mut t = 0.0;
    for (i, e) in es.iter().enumerate() {
        let d = dura(e);
        p.escenas.push(Bloque { a: t, b: t + d, nombre: titulo(e) });
        if !e.s("locucion").is_empty() { p.voz.push(Bloque { a: t, b: t + d, nombre: limpio(e.s("locucion")) }); }
        if i > 0 { p.golpes.push(t); }
        if e.get("tipo").is_some() {
            if i > 0 {
                let tr = if e.s("transicion").is_empty() { "zoom" } else { e.s("transicion") };
                p.efectos.push(Bloque { a: if tr == "apertura" { t } else { t - 0.28 }, b: t + 0.4, nombre: format!("transición {tr}") });
            }
            if e.b("destello") { p.efectos.push(Bloque { a: t, b: t + 0.5, nombre: "destello".into() }); }
            for f in catalogo.get(e.s("tipo")).map_or(&[][..], |c| c.l("efectos")) {
                let (a, b) = (f[1].as_f64().unwrap_or(0.0), f[2].as_f64().unwrap_or(0.0));
                let a = if a >= 0.0 { a } else { d + a };
                let b = if b > 0.0 { b.min(d) } else { d };
                if a < d { p.efectos.push(Bloque { a: t + a, b: t + b, nombre: f[0].as_str().unwrap_or("").into() }); }
            }
        }
        t += d;
    }
    p.efectos.sort_by(|x, y| x.a.total_cmp(&y.a));
    p.dur = t.max(0.1);
    // lo que se ve y lo que suena van en pistas distintas, como en cualquier editor
    let mut filas: [Vec<f64>; 3] = [vec![], vec![], vec![]]; // gráficos, fotos y vídeo, sonido
    for (i, c) in plan["motion"].l("capas").iter().enumerate() {
        let (a, b, grupo) = (c.n("ini"), c.n("fin"), match c.s("tipo") { "audio" => 2, "imagen" | "video" => 1, _ => 0 });
        let f = &mut filas[grupo];
        let fila = f.iter().position(|f| *f <= a + 0.01).unwrap_or_else(|| { f.push(0.0); f.len() - 1 });
        f[fila] = b;
        let nombre = match c.s("tipo") { "texto" => limpio(c.s("texto")), "forma" => c.s("figura").replace('_', " "), "pegatina" => c.s("pegatina").replace('_', " "), t => { let n = match t { "imagen" => "Foto", "video" => "Vídeo", _ => "Audio" }; if c.s("sonido").is_empty() { format!("{n} {}", c.s("medio")) } else { c.s("sonido").replace('_', " ") } } };
        p.capas.push(Capa { i, id: c.s("id").into(), tipo: c.s("tipo").into(), nombre, a, b, fila, grupo, claves: c.l("claves").iter().map(|k| k.n("t")).collect() });
    }
    if plan.get("motion").is_some() {
        let k = (plan["motion"]["musica"].n("arranca") as usize).min(es.len().saturating_sub(1));
        for (i, e) in es.iter().enumerate() {
            let n = if i < k { "intro" } else if matches!(e.s("tipo"), "frase" | "aro") { "calma" } else { "ritmo" };
            let (a, b) = (p.escenas[i].a, p.escenas[i].b);
            match p.musica.last_mut() { Some(m) if m.nombre == n => m.b = b, _ => p.musica.push(Bloque { a, b, nombre: n.into() }) }
        }
    }
    p
}
