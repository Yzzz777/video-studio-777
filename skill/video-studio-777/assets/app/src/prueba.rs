//! Pruebas automáticas de la ventana: lee pasos de un archivo (VS777_GUION) y los ejecuta como si fueran el ratón y el teclado.
use egui::*;
use std::collections::VecDeque;
use std::time::{Duration, Instant};

pub struct Guion { pasos: VecDeque<Vec<String>>, sig: Instant }

impl Guion {
    pub fn lee() -> Guion {
        let mut pasos = VecDeque::new();
        let mut mete = |s: String| pasos.push_back(s.split(' ').map(str::to_owned).collect::<Vec<_>>());
        for l in std::env::var("VS777_GUION").ok().and_then(|f| std::fs::read_to_string(f).ok()).unwrap_or_default().lines() {
            let p: Vec<&str> = l.split(' ').collect();
            let n = |i: usize| p.get(i).and_then(|x| x.parse::<f32>().ok()).unwrap_or(0.0);
            match p[0] {
                "clic" => for k in ["mueve", "pulsa", "suelta"] { mete(format!("{k} {} {}", n(1), n(2))); },
                "arrastra" => { mete(format!("mueve {} {}", n(1), n(2))); mete(format!("pulsa {} {}", n(1), n(2))); for i in 1..=10 { let k = i as f32 / 10.0; mete(format!("mueve {} {}", n(1) + (n(3) - n(1)) * k, n(2) + (n(4) - n(2)) * k)); } mete(format!("suelta {} {}", n(3), n(4))); }
                _ => mete(l.to_owned()),
            }
        }
        Guion { pasos, sig: Instant::now() + Duration::from_millis(500) }
    }
    pub fn aplica(&mut self, ctx: &Context, raw: &mut RawInput) {
        if self.pasos.is_empty() { return; }
        ctx.request_repaint_after(Duration::from_millis(30));
        ctx.send_viewport_cmd(ViewportCommand::RequestPaintWhileHidden); // también con la ventana tapada
        raw.events.retain(|e| !matches!(e, Event::PointerMoved(_) | Event::PointerGone | Event::PointerButton { .. })); // el ratón real no estorba
        if Instant::now() < self.sig { return; }
        let p = self.pasos.pop_front().unwrap();
        let n = |i: usize| p.get(i).and_then(|x| x.parse::<f32>().ok()).unwrap_or(0.0);
        let en = pos2(n(1), n(2));
        let resto = p[1..].join(" ");
        self.sig = Instant::now() + Duration::from_millis(60);
        match p[0].as_str() {
            "mueve" => raw.events.push(Event::PointerMoved(en)),
            "pulsa" | "suelta" => { raw.events.push(Event::PointerMoved(en)); raw.events.push(Event::PointerButton { pos: en, button: PointerButton::Primary, pressed: p[0] == "pulsa", modifiers: Modifiers::NONE }); }
            "texto" => raw.events.push(Event::Text(resto)),
            "tecla" => { let ctrl = p.get(2).is_some_and(|x| x == "ctrl"); if let Some(key) = Key::from_name(&p[1]) { let m = if ctrl { Modifiers::CTRL } else { Modifiers::NONE }; for pressed in [true, false] { raw.events.push(Event::Key { key, physical_key: None, pressed, repeat: false, modifiers: m }); } } }
            "espera" => self.sig = Instant::now() + Duration::from_millis(n(1) as u64),
            "foto" => ctx.send_viewport_cmd(ViewportCommand::Screenshot(ScreenshotCallback::new(move |i| { let b: Vec<u8> = i.pixels().iter().flat_map(|p| [p.r(), p.g(), p.b()]).collect(); if let Err(e) = image::save_buffer(&resto, &b, i.width() as u32, i.height() as u32, image::ColorType::Rgb8) { let _ = std::fs::write(format!("{resto}.txt"), e.to_string()); } }))),
            "cierra" => ctx.send_viewport_cmd(ViewportCommand::Close),
            _ => {}
        }
    }
}
