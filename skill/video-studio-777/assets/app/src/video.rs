//! Reproductor: FFmpeg descodifica y el sonido marca el tiempo, así la imagen nunca se adelanta ni se retrasa.
use crate::sistema::{Altavoz, HZ, Oculta};
use egui::{ColorImage, Context};
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering::Relaxed};
use std::sync::mpsc::{Receiver, sync_channel};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

#[derive(Default)]
struct Comun { largo: AtomicU64, muestras: AtomicU64, pausa: AtomicBool, fin: AtomicBool, sonado: AtomicBool, hijos: Mutex<Vec<Child>> }

pub struct Video {
    pub ruta: PathBuf,
    pub desde: f64,
    pub es_audio: bool,
    ffmpeg: PathBuf,
    ctx: Context,
    alto: u32,
    ini: f64,
    c: Arc<Comun>,
    rx: Receiver<(f64, ColorImage)>,
    sig: Option<(f64, ColorImage)>,
}

fn abre(ff: &Path, args: &[&str], c: &Comun) -> Option<impl Read + use<>> {
    let mut h = Command::new(ff).args(["-v", "error", "-nostdin"]).args(args).stdout(Stdio::piped()).stderr(Stdio::null()).stdin(Stdio::null()).oculta().spawn().ok()?;
    let s = h.stdout.take();
    c.hijos.lock().unwrap().push(h);
    s
}

fn llena(r: &mut impl Read, b: &mut [u8]) -> usize {
    let mut n = 0;
    while n < b.len() { match r.read(&mut b[n..]) { Ok(0) | Err(_) => break, Ok(k) => n += k } }
    n
}

fn sonido(ff: PathBuf, ruta: String, t: String, c: Arc<Comun>, ctx: Context) {
    let hz = HZ.to_string();
    let mut src = abre(&ff, &["-ss", &t, "-i", &ruta, "-vn", "-f", "s16le", "-ar", &hz, "-ac", "2", "pipe:1"], &c);
    let mut alt = Altavoz::abre();
    let (mut pausado, mut acabo, mut base, mut desde, mut hubo) = (false, false, 0u64, Instant::now(), false);
    while !c.fin.load(Relaxed) {
        let p = c.pausa.load(Relaxed);
        if p != pausado {
            pausado = p;
            if let Some(a) = &mut alt { a.pausa(p); }
            if p { base += (desde.elapsed().as_secs_f64() * HZ as f64) as u64; }
            desde = Instant::now();
        }
        let pend = alt.as_mut().map_or(0, |a| a.llena(|b| {
            if acabo { return 0; }
            let n = src.as_mut().map_or(0, |s| llena(s, b));
            if n < b.len() { acabo = true; }
            if n > 0 { hubo = true; }
            n
        }));
        if hubo {
            if let Some(n) = alt.as_ref().and_then(|a| a.sonadas()) { c.muestras.store(n, Relaxed); }
            if acabo && pend == 0 { c.sonado.store(true, Relaxed); ctx.request_repaint(); break; }
        } else if !pausado { c.muestras.store(base + (desde.elapsed().as_secs_f64() * HZ as f64) as u64, Relaxed); } // sin sonido
        thread::sleep(Duration::from_millis(6));
    }
}

impl Video {
    pub fn abre(ffmpeg: PathBuf, ruta: PathBuf, desde: f64, t: f64, alto: u32, pausa: bool, es_audio: bool, ctx: Context) -> Video {
        let c = Arc::new(Comun::default());
        c.pausa.store(pausa, Relaxed);
        let (tx, rx) = sync_channel(4);
        let (f, ts) = (ruta.to_string_lossy().into_owned(), format!("{t:.3}"));
        { let (ff, f, ts, c, ctx) = (ffmpeg.clone(), f.clone(), ts.clone(), c.clone(), ctx.clone()); thread::spawn(move || sonido(ff, f, ts, c, ctx)); }
        { let (p, f, c) = (ffmpeg.with_file_name(format!("ffprobe{}", crate::sistema::EXE)), f.clone(), c.clone()); thread::spawn(move || if let Ok(o) = Command::new(p).args(["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", &f]).oculta().stdin(Stdio::null()).output() { if let Ok(d) = String::from_utf8_lossy(&o.stdout).trim().parse::<f64>() { c.largo.store((d * 1000.0) as u64, Relaxed); } }); }
        if !es_audio {
            let (ff, c, ctx) = (ffmpeg.clone(), c.clone(), ctx.clone());
            thread::spawn(move || {
                // PPM lleva el tamaño en cada imagen: no hace falta preguntarlo antes
                let vf = format!("scale=-2:'min({alto},ih)':flags=fast_bilinear,fps=30");
                let Some(mut r) = abre(&ff, &["-ss", &ts, "-i", &f, "-an", "-vf", &vf, "-c:v", "ppm", "-f", "image2pipe", "pipe:1"], &c) else { return };
                let mut n = 0u32;
                while !c.fin.load(Relaxed) {
                    let mut cab = Vec::with_capacity(20);
                    let mut b = [0u8; 1];
                    while cab.iter().filter(|x| **x == b'\n').count() < 3 { if r.read_exact(&mut b).is_err() || cab.len() > 40 { return; } cab.push(b[0]); }
                    let s = String::from_utf8_lossy(&cab);
                    let v: Vec<usize> = s.split_whitespace().skip(1).filter_map(|x| x.parse().ok()).collect();
                    if v.len() < 3 || v[0] * v[1] > 9_000_000 { return; }
                    let mut px = vec![0u8; v[0] * v[1] * 3];
                    if r.read_exact(&mut px).is_err() { return; }
                    if tx.send((t + n as f64 / 30.0, ColorImage::from_rgb([v[0], v[1]], &px))).is_err() { return; }
                    if n == 0 { ctx.request_repaint(); }
                    n += 1;
                }
            });
        }
        Video { ruta, desde, es_audio, ffmpeg, ctx, alto, ini: t, c, rx, sig: None }
    }
    /// Segundo del archivo que suena ahora mismo.
    pub fn t(&self) -> f64 { self.ini + self.c.muestras.load(Relaxed) as f64 / HZ as f64 }
    /// Duración del archivo en segundos, cuando FFmpeg la ha dicho.
    pub fn largo(&self) -> Option<f64> { let n = self.c.largo.load(Relaxed); (n > 0).then(|| n as f64 / 1000.0) }
    pub fn suena(&self) -> bool { !self.c.pausa.load(Relaxed) && !self.acabado() }
    pub fn acabado(&self) -> bool { self.c.sonado.load(Relaxed) }
    pub fn pausa(&self, p: bool) { self.c.pausa.store(p, Relaxed); }
    /// La imagen que toca, si ha cambiado.
    pub fn cuadro(&mut self) -> Option<ColorImage> {
        let (t, mut sale) = (self.t() + 0.02, None);
        loop {
            if self.sig.is_none() { self.sig = self.rx.try_recv().ok(); }
            match &self.sig { Some((p, _)) if *p <= t || (*p - self.ini).abs() < 0.001 => sale = self.sig.take().map(|x| x.1), _ => return sale }
        }
    }
    pub fn salta(&self, t: f64, pausa: bool) -> Video { Video::abre(self.ffmpeg.clone(), self.ruta.clone(), self.desde, t.max(0.0), self.alto, pausa, self.es_audio, self.ctx.clone()) }
}

impl Drop for Video {
    fn drop(&mut self) {
        self.c.fin.store(true, Relaxed);
        for h in self.c.hijos.lock().unwrap().iter_mut() { let _ = h.kill(); let _ = h.wait(); }
    }
}
