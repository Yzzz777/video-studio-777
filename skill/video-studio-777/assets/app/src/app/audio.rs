//! Sonido: biblioteca de efectos y músicas propias, tus audios, y sus ondas en la línea de tiempo.
use super::*;
use std::io::Read;

/// Picos de cualquier audio o vídeo, sacados con FFmpeg a muy baja frecuencia.
fn picos(ff: PathBuf, f: &std::path::Path) -> Option<Vec<f32>> {
    let mut h = std::process::Command::new(ff).args(["-v", "error", "-nostdin", "-i"]).arg(f).args(["-vn", "-ac", "1", "-ar", "2000", "-f", "s16le", "pipe:1"]).stdout(std::process::Stdio::piped()).stderr(std::process::Stdio::null()).stdin(std::process::Stdio::null()).oculta().spawn().ok()?;
    let mut b = vec![];
    h.stdout.take()?.take(40_000_000).read_to_end(&mut b).ok()?;
    let _ = h.wait();
    // 40 valores por segundo: suficiente para verlo de cerca
    let v: Vec<f32> = b.chunks(100).map(|c| c.chunks_exact(2).map(|x| i16::from_le_bytes([x[0], x[1]]).unsigned_abs() as f32 / 32768.0).fold(0.0, f32::max)).collect();
    let m = v.iter().copied().fold(0.05, f32::max);
    (!v.is_empty()).then(|| v.iter().map(|x| x / m).collect())
}

impl Estudio {
    fn sonido(&self, id: &str) -> &V { self.info.l("sonidos").iter().find(|s| s.s("id") == id).unwrap_or(&V::Null) }
    pub fn wav_sonido(&self, id: &str) -> PathBuf { let a = self.sonido(id).s("archivo"); self.m.casa.raiz.join("motor/sonidos").join(if a.is_empty() { format!("{id}.wav") } else { a.to_owned() }) }
    /// Onda de una capa con sonido. La primera vez se calcula aparte y aparece sola.
    pub fn onda_de(&mut self, c: &V) -> Option<Arc<Vec<f32>>> {
        let s = c.s("sonido");
        let k = if s.is_empty() { c.s("medio").to_owned() } else { format!("s:{s}") };
        if let Some(o) = self.ondas.get(&k) { return o.clone(); }
        let f = if s.is_empty() { self.rutas.get(&k)?.clone() } else { self.wav_sonido(s) };
        if !f.is_file() { return None; }
        self.ondas.insert(k.clone(), None);
        let (tx, ctx, ff) = (self.m.tx.clone(), self.m.ctx.clone(), self.m.casa.herramienta("ffmpeg"));
        std::thread::spawn(move || if let Some(p) = picos(ff, &f) { let _ = tx.send(Msg::Onda(k, p)); ctx.request_repaint(); });
        None
    }
    fn oye_sonido(&mut self, id: &str) {
        let f = self.wav_sonido(id);
        if self.oye.as_ref().is_some_and(|o| o.ruta == f && !o.acabado()) { self.oye = None; return; }
        if f.is_file() { if self.original.is_some() { self.para(); } self.oye = Some(Video::abre(self.m.casa.herramienta("ffmpeg"), f, 0.0, 0.0, 0, false, true, self.m.ctx.clone())); }
        else { self.m.pide("sonido", vec!["sound".into(), id.into()]); }
    }

    pub fn audio_ui(&mut self, ui: &mut Ui) {
        ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 0.0; for (k, n) in [(0, "Sonidos"), (1, "Música"), (2, "Tuyos")] { if pestana(ui, n, self.audio_tab == k) { self.audio_tab = k; } } });
        match self.audio_tab { 0 => self.sonidos_ui(ui), 1 => self.musica_ui(ui), _ => self.tuyos_ui(ui) }
    }
    /// Fila arrastrable con su botón de escuchar.
    fn fila(&mut self, ui: &mut Ui, id: &str, n: &str, d: f64, ayuda: &str) -> (bool, bool) {
        let (r, q) = ui.allocate_exact_size(vec2(ui.available_width(), 36.0), Sense::click_and_drag());
        self.sitios.insert(format!("medio:{id}"), r);
        let suena = self.oye.as_ref().is_some_and(|o| !o.acabado() && if let Some(s) = id.strip_prefix("s:") { o.ruta == self.wav_sonido(s) } else { self.rutas.get(id) == Some(&o.ruta) });
        let p = ui.painter();
        p.rect(r, 8, if q.hovered() || suena { PANEL2 } else { PANEL }, Stroke::new(1.0, if suena { ACENTO } else { LINEA }), StrokeKind::Inside);
        let b = Rect::from_center_size(r.left_center() + vec2(19.0, 0.0), vec2(26.0, 26.0));
        let z = ui.interact(b, Id::unique(("oye", id)), Sense::click()).on_hover_cursor(CursorIcon::PointingHand);
        ui.painter().circle_filled(b.center(), 12.0, if z.hovered() || suena { ACENTO } else { LINEA });
        ui.painter().text(b.center(), Align2::CENTER_CENTER, if suena { "\u{E71A}" } else { "\u{E768}" }, iconos(9.5), if z.hovered() || suena { FONDO } else { TEXTO });
        let g = corta(ui.painter(), n, normal(13.0), TEXTO, r.width() - 82.0);
        ui.painter().galley(r.left_center() + vec2(38.0, -9.0), g, TEXTO);
        ui.painter().text(r.right_center() - vec2(10.0, 0.0), Align2::RIGHT_CENTER, if d < 10.0 { format!("{d:.1} s") } else { reloj(d) }, normal(11.5), SUAVE);
        if q.drag_started() { self.lleva = Some(id.into()); }
        let q = q.on_hover_cursor(CursorIcon::Grab).on_hover_text(if ayuda.is_empty() { "Arrástralo a la línea de tiempo, o haz clic para ponerlo en el cabezal".to_owned() } else { format!("{ayuda}\nArrástralo a la línea de tiempo, o haz clic para ponerlo en el cabezal") });
        (z.clicked(), q.clicked() && !z.clicked())
    }
    fn sonidos_ui(&mut self, ui: &mut Ui) {
        let l = self.info.l("sonidos").to_vec();
        if l.is_empty() { ui.add(Label::new(rt("La biblioteca de sonidos no está disponible.", 13.0, SUAVE)).wrap()); return; }
        ui.add(TextEdit::singleline(&mut self.filtra).hint_text("Filtrar: golpe, lluvia, clic…").desired_width(f32::INFINITY));
        let f = self.filtra.to_lowercase();
        let (mut oye, mut mete) = (None, None);
        ScrollArea::vertical().id_salt("sonidos").auto_shrink(false).show(ui, |ui| {
            ui.spacing_mut().item_spacing.y = 4.0;
            let mut cat = String::new();
            for s in l.iter().filter(|s| f.is_empty() || format!("{} {} {}", s.s("nombre"), s.s("categoria"), s.s("descripcion")).to_lowercase().contains(&f)) {
                if s.s("categoria") != cat { cat = s.s("categoria").to_owned(); ui.add_space(5.0); let mut c = cat.chars(); ui.label(rf(c.next().map_or(String::new(), |x| x.to_uppercase().collect::<String>() + c.as_str()), 13.0, TEXTO)); }
                let (a, b) = self.fila(ui, &format!("s:{}", s.s("id")), s.s("nombre"), s.n("duracion"), s.s("descripcion"));
                if a { oye = Some(s.s("id").to_owned()); }
                if b { mete = Some(format!("s:{}", s.s("id"))); }
            }
        });
        if let Some(i) = oye { self.oye_sonido(&i); }
        if let Some(i) = mete { let t = self.t; self.pon_medio(&i, t, None); }
    }
    fn musica_ui(&mut self, ui: &mut Ui) {
        if !self.animado() { ui.add(Label::new(rt("La música propia es para vídeos animados.", 13.0, SUAVE)).wrap()); return; }
        let m = self.plan["motion"]["musica"].clone();
        let actual = if m.s("estilo").is_empty() { "ritmo" } else { m.s("estilo") };
        let l = self.info.l("musicas").to_vec();
        let mut pon = None;
        ScrollArea::vertical().id_salt("musica").auto_shrink(false).show(ui, |ui| {
            ui.add(Label::new(rt("Compuesta para tu vídeo, con los golpes en cada corte. Es tuya: sin derechos de nadie.", 12.5, SUAVE)).wrap());
            for x in &l {
                let (r, q) = ui.allocate_exact_size(vec2(ui.available_width(), 46.0), Sense::click());
                let on = x.s("id") == actual;
                ui.painter().rect(r, 9, if on || q.hovered() { PANEL2 } else { PANEL }, Stroke::new(1.0, if on { ACENTO } else { LINEA }), StrokeKind::Inside);
                ui.painter().text(r.min + vec2(12.0, 6.0), Align2::LEFT_TOP, x.s("nombre"), fuerte(13.5), TEXTO);
                let g = corta(ui.painter(), x.s("descripcion"), normal(11.5), SUAVE, r.width() - 24.0);
                ui.painter().galley(r.min + vec2(12.0, 25.0), g, SUAVE);
                if q.on_hover_cursor(CursorIcon::PointingHand).clicked() { pon = Some(x.s("id").to_owned()); }
            }
            ui.add_space(6.0);
            let mut v = m.get("volumen").and_then(V::as_f64).unwrap_or(1.0);
            if ui.add(Slider::new(&mut v, 0.0..=1.5).step_by(0.05).text("volumen")).changed() { let v = (v * 100.0).round() / 100.0; self.cambia(|p| p["motion"]["musica"]["volumen"] = json!(v)); }
            let mut b = m.n("bpm");
            if ui.add(Slider::new(&mut b, 70.0..=180.0).step_by(1.0).text("ritmo (ppm)")).changed() { self.cambia(|p| p["motion"]["musica"]["bpm"] = json!(b)); }
            let mut a = m.n("arranca") as usize + 1;
            if ui.add(Slider::new(&mut a, 1..=self.pist.escenas.len().max(2)).text("escena donde arranca")).changed() { self.cambia(|p| p["motion"]["musica"]["arranca"] = json!(a - 1)); }
            if v < 0.01 { ui.label(rt("Sin música: pon la tuya en la pestaña Tuyos.", 12.5, ORO)); }
        });
        if let Some(k) = pon { self.cambia(|p| p["motion"]["musica"]["estilo"] = json!(k)); }
    }
    fn tuyos_ui(&mut self, ui: &mut Ui) {
        let mut sube = false;
        if boton(ui, "Subir audio", Tono::Principal).clicked() { sube = true; }
        let l: Vec<(String, String, f64)> = self.vista.l("medios").iter().filter(|m| m.s("clase") == "audio").map(|m| (m.s("id").into(), m.s("archivo").into(), m.n("duracion"))).collect();
        let (mut oye, mut mete) = (None, None);
        ScrollArea::vertical().id_salt("tuyos").auto_shrink(false).show(ui, |ui| {
            if l.is_empty() { ui.add(Label::new(rt("Sube canciones, grabaciones o efectos y arrástralos a la línea de tiempo. Usa solo lo que tengas permiso para publicar.", 13.0, SUAVE)).wrap()); }
            for (id, n, d) in &l { let (a, b) = self.fila(ui, id, n, *d, ""); if a { oye = Some(id.clone()); } if b { mete = Some(id.clone()); } }
        });
        if sube { for f in elige_archivos() { self.importa(&f); } }
        if let Some(i) = oye { self.reproduce_medio(&i); }
        if let Some(i) = mete { let t = self.t; self.pon_medio(&i, t, None); }
    }

    /// Capa nueva a partir de un sonido de la biblioteca.
    pub fn capa_sonido(&self, id: &str) -> V { let s = self.sonido(id); let d = s.n("duracion").max(0.2); json!({"tipo": "audio", "sonido": id, "fin": d, "volumen": 0.9, "entrada": "ninguna", "salida": "ninguna"}) }
    pub fn nombre_sonido(&self, id: &str) -> String { let n = self.sonido(id).s("nombre"); if n.is_empty() { id.to_owned() } else { n.to_owned() } }

    /// Efectos, velocidad y fundidos de una capa con sonido.
    pub fn efectos_sonido(&mut self, ui: &mut Ui, c: &mut V) {
        ui.add_space(4.0);
        ui.label(rf("Ajustes de sonido", 14.0, TEXTO));
        let mut v = c.get("velocidad").and_then(V::as_f64).unwrap_or(1.0);
        if c.s("tipo") == "audio" && ui.add(Slider::new(&mut v, 0.5..=2.0).step_by(0.05).suffix("×").text("velocidad")).changed() { c["velocidad"] = json!((v * 100.0).round() / 100.0); }
        for (k, n) in [("entra", "sube poco a poco"), ("sale", "baja poco a poco")] { let mut x = c.n(k); if ui.add(Slider::new(&mut x, 0.0..=5.0).step_by(0.1).suffix(" s").text(n)).changed() { c[k] = json!((x * 10.0).round() / 10.0); } }
        let l = self.info.l("efectos_audio").to_vec();
        if l.is_empty() { return; }
        ui.label(rt("Efectos, hasta tres", 12.5, SUAVE));
        let mut e: Vec<V> = c.l("efectos_audio").to_vec();
        let antes = e.clone();
        ui.horizontal_wrapped(|ui| { ui.spacing_mut().item_spacing = vec2(5.0, 5.0); for x in &l {
            let i = e.iter().position(|y| y.as_str() == Some(x.s("id")));
            let b = Button::new(rt(x.s("nombre"), 12.0, if i.is_some() { FONDO } else { TEXTO })).corner_radius(12).fill(if i.is_some() { ACENTO } else { PANEL2 });
            if ui.add(b).on_hover_text(x.s("descripcion")).on_hover_cursor(CursorIcon::PointingHand).clicked() { match i { Some(i) => { e.remove(i); } None if e.len() < 3 => e.push(x["id"].clone()), None => self.avisa("Tres efectos como mucho. Quita uno antes.") } }
        } });
        if e != antes { if e.is_empty() { if let Some(o) = c.as_object_mut() { o.remove("efectos_audio"); } } else { c["efectos_audio"] = json!(e); } }
    }
}
