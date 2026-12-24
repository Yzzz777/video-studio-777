//! Línea de tiempo: capas, escenas, voz, efectos y música, con zoom.
use super::*;

const PIE: f32 = 32.0;

#[derive(Clone, Copy, PartialEq)]
pub enum Arr { Borde(usize, f32, f64), Mueve(usize, f32), Capa(usize, u8, f32, f64, f64), Cabezal }

impl Estudio {
    fn ventana(&self) -> f64 { self.pist.dur / self.zoom }
    pub fn tiempo_en(&self, r: Rect, x: f32) -> f64 { (self.desp + ((x - r.left()) / r.width()) as f64 * self.ventana()).clamp(0.0, self.pist.dur) }

    fn herramientas(&mut self, ui: &mut Ui) {
        let puede = !self.trabajando() && !self.plan.is_null();
        let mut ac = 0;
        ui.horizontal_centered(|ui| {
            ui.add_space(6.0);
            ui.add_enabled_ui(puede, |ui| {
                for (i, (n, s)) in [("\u{E8C6}", "Dividir por el cabezal (S)"), ("\u{E8C8}", "Duplicar (Ctrl+D)"), ("\u{E74D}", "Borrar (Supr)")].iter().enumerate() { if icono(ui, n, s) { ac = i + 1; } }
                ui.add_space(6.0);
                if icono(ui, "\u{E7C1}", "Poner o quitar un marcador (M)") { ac = 8; }
                ui.add_space(6.0);
                if icono(ui, "\u{E8D2}", "Añadir texto") { ac = 4; }
                if icono(ui, "\u{E8B9}", "Añadir foto, vídeo o audio") { ac = 5; }
                if icono(ui, "\u{E8D6}", "Añadir sonido o música") { ac = 7; }
                if icono(ui, "\u{E720}", "Voz y subtítulos") { ac = 6; }
            });
            ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                ui.add_space(8.0);
                let mut z = self.zoom.ln();
                ui.spacing_mut().slider_width = 110.0;
                if ui.add(Slider::new(&mut z, 0.0..=(20f64).ln()).show_value(false)).on_hover_text("Acercar la línea de tiempo (Ctrl y rueda)").changed() { self.acerca(z.exp(), self.t); }
                if icono(ui, "\u{E71E}", "Ver todo el vídeo") { self.zoom = 1.0; self.desp = 0.0; }
            });
        });
        match ac { 1 => self.divide(), 2 => self.duplica(), 3 => self.borra(), 4 => { let t = self.t; self.pon_capa(json!({"tipo": "texto", "texto": "Escribe aquí", "tam": 90, "y": 0.4, "fin": 3.0}), t, None); } 5 => self.izq = Izq::Medios, 6 => self.izq = Izq::Voces, 7 => self.izq = Izq::Audio, 8 => self.marca_aqui(), _ => {} }
    }
    fn acerca(&mut self, z: f64, t: f64) { let k = (t - self.desp) / self.ventana(); self.zoom = z.clamp(1.0, 20.0); self.desp = (t - k * self.ventana()).clamp(0.0, (self.pist.dur - self.ventana()).max(0.0)); }

    pub fn divide(&mut self) {
        if self.trabajando() || self.plan.is_null() { return; }
        let t = (self.t * 100.0).round() / 100.0;
        self.tocado = None;
        if let Some(i) = self.cual() {
            let c = self.lista_capas()[i].clone();
            if t - c.n("ini") < 0.1 || c.n("fin") - t < 0.1 { self.avisa("Pon el cabezal dentro de la capa para dividirla."); return; }
            let mut b = c.clone();
            let mut n = 1; while self.lista_capas().iter().any(|c| c.s("id") == format!("c{n}")) { n += 1; }
            b["id"] = json!(format!("c{n}")); b["ini"] = json!(t); b["entrada"] = json!("ninguna");
            if b.get("desde").is_some() { b["desde"] = json!(c.n("desde") + t - c.n("ini")); }
            let k = t - c.n("ini");
            if let Some(l) = b["claves"].as_array_mut() { l.retain(|q| q.n("t") >= k); for q in l.iter_mut() { q["t"] = json!(((q.n("t") - k) * 100.0).round() / 100.0); } }
            self.cambia(|p| { p["motion"]["capas"][i]["fin"] = json!(t); p["motion"]["capas"][i]["salida"] = json!("ninguna"); if let Some(l) = p["motion"]["capas"].as_array_mut() { l.insert(i + 1, b); } });
            return;
        }
        let Some(b) = self.pist.escenas.get(self.sel).cloned() else { return };
        let (i, k) = (self.sel, t - b.a);
        if self.animado() { let k = (k * 2.0).round() / 2.0; let d = b.b - b.a; if k < 1.0 || d - k < 1.0 { self.avisa("Para dividir una escena tiene que quedar al menos 1 segundo a cada lado."); return; } self.cambia(|p| if let Some(l) = p["motion"]["escenas"].as_array_mut() { let mut e = l[i].clone(); l[i]["dur"] = json!(k); e["dur"] = json!(d - k); if let Some(o) = e.as_object_mut() { o.remove("locucion"); } l.insert(i + 1, e); }); }
        else { if k < 0.1 || b.b - t < 0.1 { return; } self.cambia(|p| if let Some(l) = p["segmentos"].as_array_mut() { let m = l[i].n("inicio") + k; let mut e = l[i].clone(); l[i]["fin"] = json!(m); e["inicio"] = json!(m); l.insert(i + 1, e); }); }
        self.sel = i + 1;
    }
    pub fn duplica(&mut self) {
        if self.trabajando() || self.plan.is_null() { return; }
        self.tocado = None;
        if let Some(i) = self.cual() { let mut c = self.lista_capas()[i].clone(); let d = c.n("fin") - c.n("ini"); if let Some(o) = c.as_object_mut() { o.remove("id"); } let t = c.n("fin").min((self.pist.dur - 0.5).max(0.0)); c["fin"] = json!(d); self.pon_capa(c, t, None); return; }
        let (i, a) = (self.sel, self.animado());
        self.cambia(|p| { let l = if a { p["motion"]["escenas"].as_array_mut() } else { p["segmentos"].as_array_mut() }; if let Some(l) = l { if i < l.len() { let e = l[i].clone(); l.insert(i + 1, e); } } });
        self.sel = i + 1;
    }
    pub fn borra(&mut self) {
        if self.trabajando() || self.plan.is_null() { return; }
        self.tocado = None;
        if let Some(i) = self.cual() { self.capa = None; self.cambia(|p| if let Some(l) = p["motion"]["capas"].as_array_mut() { l.remove(i); }); return; }
        if self.pist.escenas.len() < 2 { self.avisa("Tiene que quedar al menos una escena."); return; }
        let (i, a) = (self.sel, self.animado());
        self.cambia(|p| { let l = if a { p["motion"]["escenas"].as_array_mut() } else { p["segmentos"].as_array_mut() }; if let Some(l) = l { l.remove(i); } });
    }

    pub fn tiempo(&mut self, ui: &mut Ui) {
        let todo = ui.available_rect_before_wrap();
        ui.scope_builder(UiBuilder::new().max_rect(Rect::from_min_size(todo.min, vec2(todo.width(), PIE))), |ui| self.herramientas(ui));
        ui.painter().hline(todo.x_range(), todo.top() + PIE, Stroke::new(1.0, LINEA));
        let r = Rect::from_min_max(todo.min + vec2(0.0, PIE), todo.max);
        let z = Rect::from_min_max(pos2(r.left() + IZQ, r.top()), pos2(r.right() - 10.0, r.bottom()));
        self.sitios.insert("pistas".into(), z);
        let dur = self.pist.dur;
        self.desp = self.desp.clamp(0.0, (dur - self.ventana()).max(0.0));
        // rueda: desplazar; con Ctrl, acercar
        let (raton, rueda, ctrl) = ui.input(|i| (i.pointer.latest_pos().unwrap_or_default(), i.smooth_scroll_delta(), i.zoom_delta()));
        if z.contains(raton) { if (ctrl - 1.0).abs() > 0.001 { let t = self.tiempo_en(z, raton.x); self.acerca(self.zoom * ctrl as f64, t); } else if rueda != Vec2::ZERO { self.desp -= ((rueda.x + rueda.y) / z.width()) as f64 * self.ventana(); } }
        self.desp = self.desp.clamp(0.0, (dur - self.ventana()).max(0.0));
        if (self.video.as_ref().is_some_and(|v| v.suena()) || self.trabajando()) && self.zoom > 1.01 { if self.t > self.desp + self.ventana() * 0.92 || self.t < self.desp { self.desp = (self.t - self.ventana() * 0.1).clamp(0.0, (dur - self.ventana()).max(0.0)); } }
        let (desp, ven) = (self.desp, self.ventana());
        let x = |t: f64| z.left() + ((t - desp) / ven) as f32 * z.width();
        let tt = |p: f32| desp + ((p - z.left()) / z.width()) as f64 * ven;
        let p = ui.painter_at(z.expand2(vec2(1.0, 0.0)));
        let l = ui.painter_at(r);
        let paso = [0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, 300.0].into_iter().find(|s| ven / s <= 16.0).unwrap_or(600.0);
        let mut t = (desp / paso).floor() * paso;
        while t < (desp + ven).min(dur) { p.vline(x(t), r.top()..=r.top() + 17.0, Stroke::new(1.0, LINEA)); p.text(pos2(x(t) + 4.0, r.top() + 1.0), Align2::LEFT_TOP, if paso < 1.0 { format!("{t:.1}") } else { reloj(t) }, normal(10.5), SUAVE); t += paso; }
        let regla = ui.interact(Rect::from_min_max(pos2(z.left(), r.top()), pos2(z.right(), r.top() + 19.0)), Id::unique("regla"), Sense::click_and_drag());
        // reparto de alturas: las capas usan lo que necesiten y el resto se ajusta
        let cuenta = |son: bool| self.pist.capas.iter().filter(|c| (c.tipo == "audio") == son).map(|c| c.fila + 1).max().unwrap_or(0).max(1);
        let (filas, sones) = (cuenta(false), cuenta(true));
        let queda = r.height() - 19.0;
        let (hv, he, hf) = (if self.pist.voz.is_empty() { 0.0 } else { 23.0 }, 38.0, 35.0);
        let libre = (queda - hv - he - hf - 24.0).max(50.0); // para capas y audio
        let (qc, qa) = (filas as f32 * 25.0 + 3.0, sones as f32 * 25.0 + 3.0);
        let k = (libre / (qc + qa)).min(1.0);
        let (hc, ha) = (qc * k, qa * k);
        let (una, son) = ((hc - 3.0) / filas as f32, (ha - 3.0) / sones as f32);
        let hm = (queda - hc - ha - he - hv - hf).max(18.0);
        let mut y = r.top() + 19.0;
        let mut ys = [0.0; 5];
        let mut ya = 0.0;
        for (i, (n, h)) in [("Capas", hc), ("Escenas", he), ("Voz", hv), ("Audio", ha), ("Efectos", hf), ("Música", hm)].iter().enumerate() { match i { 3 => ya = y, 0..=2 => ys[i] = y, _ => ys[i - 1] = y } if *h > 0.0 { l.hline(r.x_range(), y, Stroke::new(1.0, LINEA)); l.text(pos2(r.left() + 14.0, y + h / 2.0), Align2::LEFT_CENTER, *n, normal(12.0), SUAVE); } y += h; }
        self.sitios.insert("audio".into(), Rect::from_min_max(pos2(z.left(), ya), pos2(z.right(), ya + ha)));
        self.sitios.insert("musica".into(), Rect::from_min_size(pos2(x(self.t), ys[4]), vec2(120.0, hm)));
        self.sitios.insert("voz".into(), Rect::from_min_size(pos2(x(self.t), ys[2]), vec2(120.0, 23.0)));
        // música
        let n = self.onda.len();
        if n > 0 && (self.onda_de == self.version && !self.en_borrador || self.trabajando()) { let mut q = z.left(); while q < x(dur).min(z.right()) { let v = self.onda[((tt(q) / dur * n as f64).max(0.0) as usize).min(n - 1)] * (hm - 8.0); p.rect_filled(Rect::from_center_size(pos2(q, ys[4] + hm / 2.0), vec2(1.4, v.max(1.0))), 0, Color32::from_rgb(120, 132, 176)); q += 2.0; } }
        for b in &self.pist.musica { p.text(pos2(x(b.a) + 5.0, ys[4] + 1.0), Align2::LEFT_TOP, &b.nombre, normal(10.5), TEXTO); }
        // la música compuesta también se toca: clic para cambiarla, arrastrar para elegir dónde arranca el ritmo
        if self.animado() && !self.trabajando() {
            let q = ui.interact(Rect::from_min_max(pos2(z.left(), ys[4]), pos2(z.right(), ys[4] + hm)), Id::unique("musica"), Sense::click_and_drag()).on_hover_text("Clic para cambiar la música. Arrastra para mover el momento en que arranca");
            if q.hovered() { ui.ctx().set_cursor_icon(CursorIcon::PointingHand); }
            if q.clicked() { self.izq = Izq::Audio; self.audio_tab = 1; }
            if let Some(m) = q.interact_pointer_pos().filter(|_| q.dragged() || q.drag_stopped()) {
                let t = tt(m.x);
                let i = self.pist.escenas.iter().position(|b| t < b.b).unwrap_or(self.pist.escenas.len().saturating_sub(1));
                if let Some(b) = self.pist.escenas.get(i) { p.vline(x(b.a), ys[4]..=ys[4] + hm, Stroke::new(3.0, ACENTO)); p.text(pos2(x(b.a) + 6.0, ys[4] + hm / 2.0), Align2::LEFT_CENTER, "arranca aquí", fuerte(11.0), ACENTO); }
                if q.drag_stopped() { self.tocado = None; self.cambia(|p| p["motion"]["musica"]["arranca"] = json!(i)); }
            }
        }
        for g in &self.pist.golpes { p.rect_filled(Rect::from_min_size(pos2(x(*g), ys[4] + hm - 7.0), vec2(2.0, 7.0)), 0, ORO); }
        let mut libre = [-1.0f64; 2];
        for b in &self.pist.efectos { let Some(f) = libre.iter().position(|l| *l <= b.a + 0.01) else { continue }; libre[f] = b.b; let q = Rect::from_min_max(pos2(x(b.a), ys[3] + 2.0 + f as f32 * 16.5), pos2((x(b.b) - 1.5).max(x(b.a) + 2.0), ys[3] + 16.5 + f as f32 * 16.5)); p.rect(q, 4, Color32::from_rgb(56, 36, 111), Stroke::new(1.0, Color32::from_rgb(109, 73, 201)), StrokeKind::Inside); if q.width() > 26.0 { p.galley(q.min + vec2(5.0, 0.0), corta(&p, &b.nombre, normal(10.0), TEXTO, q.width() - 9.0), TEXTO); } }
        for b in &self.pist.voz { let q = Rect::from_min_max(pos2(x(b.a), ys[2] + 2.0), pos2(x(b.b) - 1.5, ys[2] + 21.0)); p.rect(q, 5, Color32::from_rgb(18, 78, 58), Stroke::new(1.0, Color32::from_rgb(46, 160, 112)), StrokeKind::Inside); if q.width() > 20.0 { p.galley(q.min + vec2(6.0, 1.5), corta(&p, &b.nombre, normal(11.0), TEXTO, q.width() - 10.0), TEXTO); } }
        let edita = !self.trabajando();
        // capas
        let mut toca_capa = None;
        let ondas: HashMap<usize, Arc<Vec<f32>>> = { let cs: Vec<(usize, V)> = self.lista_capas().iter().enumerate().filter(|(_, c)| matches!(c.s("tipo"), "audio" | "video")).map(|(i, c)| (i, c.clone())).collect(); cs.into_iter().filter_map(|(i, c)| self.onda_de(&c).map(|o| (i, o))).collect() };
        let minis: HashMap<String, TextureHandle> = { let ids: Vec<String> = self.lista_capas().iter().filter(|c| !c.s("medio").is_empty()).map(|c| c.s("medio").to_owned()).collect(); ids.into_iter().filter_map(|i| self.mini(&i).map(|t| (i, t))).collect() };
        for c in &self.pist.capas {
            let suena = c.tipo == "audio";
            let nombre = { let d = &self.plan["motion"]["capas"][c.i]; if !d.s("sonido").is_empty() { self.nombre_sonido(d.s("sonido")) } else if !d.s("medio").is_empty() && !self.medio(d.s("medio")).s("archivo").is_empty() { let a = self.medio(d.s("medio")).s("archivo"); a.rsplit_once('.').map_or(a, |x| x.0).to_owned() } else { c.nombre.clone() } };
            let (y0, n, u) = if suena { (ya, sones, son) } else { (ys[0], filas, una) };
            let q = Rect::from_min_max(pos2(x(c.a), y0 + 2.0 + (n - 1 - c.fila) as f32 * u), pos2(x(c.b).max(x(c.a) + 5.0) - 1.0, y0 + (n - c.fila) as f32 * u));
            let v = q.intersect(z);
            if v.width() < 1.0 { continue; }
            self.sitios.insert(format!("pista:{}", c.id), v);
            let (f, b) = match c.tipo.as_str() { "imagen" => (Color32::from_rgb(105, 52, 20), Color32::from_rgb(230, 126, 60)), "video" => (Color32::from_rgb(28, 58, 120), Color32::from_rgb(86, 140, 245)), "audio" => (Color32::from_rgb(22, 84, 60), VERDE), _ => (Color32::from_rgb(92, 71, 18), Color32::from_rgb(190, 146, 34)) };
            let on = self.capa.as_deref() == Some(&c.id);
            let r = ui.interact(v, Id::unique(("capa", c.i)), Sense::click_and_drag()).on_hover_text(format!("{nombre}\n{:.1} – {:.1} s", c.a, c.b));
            let modo = if raton.x < q.left() + 7.0 { 1 } else if raton.x > q.right() - 7.0 { 2 } else { 0 };
            if r.hovered() && edita { ui.ctx().set_cursor_icon(if modo > 0 { CursorIcon::ResizeHorizontal } else { CursorIcon::Grab }); }
            if edita && r.drag_started() { self.arr = Some(Arr::Capa(c.i, modo, raton.x, c.a, c.b)); toca_capa = Some((c.id.clone(), None)); }
            if r.clicked() { toca_capa = Some((c.id.clone(), Some(tt(raton.x)))); }
            p.rect(q, 5, f, Stroke::new(if on { 1.8 } else { 1.0 }, if on { Color32::WHITE } else { b }), StrokeKind::Inside);
            if let Some(o) = ondas.get(&c.i) { // la onda, desde el segundo del original que toca
                let d = &self.plan["motion"]["capas"][c.i];
                let (de, ve) = (d.n("desde"), d.get("velocidad").and_then(V::as_f64).unwrap_or(1.0));
                let color = if suena { Color32::from_rgb(110, 235, 180) } else { Color32::from_rgb(150, 185, 255) }.gamma_multiply(0.75);
                let mut px = v.left().max(q.left() + 1.0);
                while px < v.right() - 1.0 { let i = ((de + (tt(px) - c.a) * ve) * 40.0).max(0.0) as usize; if let Some(a) = o.get(i) { let h = a * (q.height() - 5.0) * if suena { 0.9 } else { 0.5 }; p.rect_filled(Rect::from_center_size(pos2(px, if suena { q.center().y } else { q.bottom() - 2.0 - h / 2.0 }), vec2(1.3, h.max(0.8))), 0, color); } px += 2.0; }
            }
            let mut hueco = 7.0;
            if let Some(t) = minis.get(self.plan["motion"]["capas"][c.i].s("medio")) { if q.height() > 13.0 && q.width() > 40.0 { let s = t.resolution_vec2(); let a = (q.height() - 4.0) * (s.x / s.y).min(1.8); p.add(epaint::RectShape::filled(Rect::from_min_size(q.min + vec2(3.0, 2.0), vec2(a, q.height() - 4.0)), 3, Color32::WHITE).with_texture(t.id(), Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)))); hueco = a + 8.0; } }
            if q.width() > 18.0 + hueco { p.galley(q.min + vec2(hueco, (q.height() - 15.0) / 2.0), corta(&p, &nombre, fuerte(11.0), TEXTO, q.width() - hueco - 5.0), TEXTO); }
            for k in &c.claves { let m = pos2(x(c.a + k), q.bottom() - 5.0); p.add(Shape::convex_polygon(vec![m - vec2(4.0, 0.0), m - vec2(0.0, 4.0), m + vec2(4.0, 0.0), m + vec2(0.0, 4.0)], ORO, Stroke::NONE)); }
        }
        if self.animado() { for (son, y, h, t) in [(false, ys[0], hc, "Arrastra aquí fotos, vídeos y textos"), (true, ya, ha, "Arrastra aquí sonidos y canciones")] { if !self.pist.capas.iter().any(|c| (c.tipo == "audio") == son) { l.text(pos2(z.left() + 6.0, y + h / 2.0), Align2::LEFT_CENTER, t, normal(12.0), SUAVE.gamma_multiply(0.7)); } } }
        // escenas
        let (mut hecho, mut toque) = (None, None);
        for (i, b) in self.pist.escenas.iter().enumerate() {
            let mut q = Rect::from_min_max(pos2(x(b.a), ys[1] + 2.0), pos2(x(b.b) - 1.5, ys[1] + he - 3.0));
            let v = q.intersect(z);
            if v.width() < 1.0 { continue; }
            self.sitios.insert(format!("escena{i}"), v);
            if hv > 0.0 { self.sitios.insert(format!("voz{i}"), v.translate(vec2(0.0, he))); }
            let c = ui.interact(v, Id::unique(("esc", i)), Sense::click_and_drag()).on_hover_text(format!("{}\n{:.1} s", b.nombre, b.b - b.a));
            let d = ui.interact(Rect::from_min_max(pos2(q.right() - 7.0, q.top()), q.max + vec2(3.0, 0.0)).intersect(z), Id::unique(("borde", i)), Sense::drag()).on_hover_cursor(CursorIcon::ResizeHorizontal);
            if edita && d.drag_started() { self.arr = Some(Arr::Borde(i, raton.x, b.b - b.a)); } else if edita && c.drag_started() { self.arr = Some(Arr::Mueve(i, raton.x)); }
            if c.clicked() { toque = Some((i, tt(raton.x))); }
            let on = i == self.sel && self.capa.is_none();
            if let Some(Arr::Mueve(j, x0)) = self.arr { if j == i && (raton.x - x0).abs() > 4.0 { q = q.translate(vec2(raton.x - x0, -3.0)); } }
            p.rect(q, 6, if on { Color32::from_rgb(62, 70, 106) } else { Color32::from_rgb(40, 45, 68) }, Stroke::new(if on { 1.8 } else { 1.0 }, if on { Color32::WHITE } else { Color32::from_rgb(96, 108, 156) }), StrokeKind::Inside);
            if q.width() > 16.0 { p.galley(q.min + vec2(7.0, 8.0), corta(&p, &b.nombre, fuerte(12.0), TEXTO, q.width() - 12.0), TEXTO); }
        }
        let fin = ui.input(|k| !k.pointer.any_down());
        let seg = ven / z.width() as f64;
        if let Some(a) = self.arr {
            match a {
                Arr::Borde(i, x0, d0) => {
                    let d = d0 + (raton.x - x0) as f64 * seg;
                    let d = if self.animado() { let d = d.clamp(1.0, 12.0); if ui.input(|k| k.modifiers.shift) { (d * 10.0).round() / 10.0 } else { (d * 2.0).round() / 2.0 } } else { (d.max(0.1) * 100.0).round() / 100.0 };
                    if let Some(b) = self.pist.escenas.get(i) { p.vline(x(b.a + d), z.y_range(), Stroke::new(1.5, ACENTO)); p.text(pos2(x(b.a + d) + 6.0, ys[1] - 2.0), Align2::LEFT_BOTTOM, format!("{d:.1} s"), fuerte(12.0), ACENTO); }
                    if fin { hecho = Some((i, usize::MAX, d)); }
                }
                Arr::Mueve(i, x0) => {
                    let t = tt(raton.x);
                    let j = self.pist.escenas.iter().position(|b| t < b.b).unwrap_or(self.pist.escenas.len().saturating_sub(1));
                    if (raton.x - x0).abs() > 4.0 && j != i { let b = &self.pist.escenas[j]; p.vline(x(if j > i { b.b } else { b.a }), ys[1]..=ys[1] + he, Stroke::new(3.0, ACENTO)); }
                    if fin { if (raton.x - x0).abs() > 4.0 && j != i { hecho = Some((i, j, 0.0)); } self.arr = None; }
                }
                Arr::Capa(i, m, x0, a0, b0) => {
                    let d = (raton.x - x0) as f64 * seg;
                    // se pega a los cortes de escena y al cabezal
                    let iman = |v: f64| self.pist.golpes.iter().copied().chain(self.marcas.iter().copied()).chain([0.0, dur, self.t]).find(|g| ((v - g) / seg).abs() < 7.0).unwrap_or((v * 20.0).round() / 20.0);
                    let (na, nb) = match m { 1 => (iman(a0 + d).clamp(0.0, b0 - 0.1), b0), 2 => (a0, iman(b0 + d).max(a0 + 0.1)), _ => { let a = iman(a0 + d).max(0.0); let b = iman(b0 + d); if (b - (b0 + d)).abs() < 1e-9 || (a - (a0 + d)).abs() <= (b - (b0 + d)).abs() { (a, a + b0 - a0) } else { ((b - b0 + a0).max(0.0), (b - b0 + a0).max(0.0) + b0 - a0) } } };
                    if (raton.x - x0).abs() > 3.0 { let (ya, yb) = if self.pist.capas.iter().any(|c| c.i == i && c.tipo == "audio") { (ya, ya + ha) } else { (ys[0], ys[0] + hc) }; p.rect_stroke(Rect::from_min_max(pos2(x(na), ya + 1.0), pos2(x(nb), yb - 1.0)), 5, Stroke::new(1.5, ACENTO), StrokeKind::Inside); p.text(pos2(x(na) + 5.0, ya - 1.0), Align2::LEFT_BOTTOM, format!("{na:.2} – {nb:.2} s"), fuerte(11.0), ACENTO); }
                    if fin {
                        self.arr = None;
                        if (raton.x - x0).abs() > 3.0 { let r2 = |v: f64| (v * 100.0).round() / 100.0; self.tocado = None; self.cambia(|p| { let c = &mut p["motion"]["capas"][i]; if m == 1 && c.get("desde").is_some() { let d = (c.n("desde") + na - a0).max(0.0); c["desde"] = json!(r2(d)); } c["ini"] = json!(r2(na)); c["fin"] = json!(r2(nb)); }); }
                    }
                }
                Arr::Cabezal => { self.meta = tt(raton.x).clamp(0.0, dur); self.t = self.meta; if fin { self.arr = None; let t = self.t; self.salta(t); } }
            }
            ui.ctx().request_repaint();
        }
        if let Some((i, j, d)) = hecho {
            self.arr = None;
            let anim = self.animado();
            self.tocado = None;
            self.cambia(|p| { let l = if anim { p["motion"]["escenas"].as_array_mut() } else { p["segmentos"].as_array_mut() }; if let Some(l) = l { if j == usize::MAX { if anim { l[i]["dur"] = json!(d); } else { let a = l[i].n("inicio"); l[i]["fin"] = json!(a + d); } } else { let e = l.remove(i); l.insert(j, e); } } });
            self.sel = if j == usize::MAX { i } else { j };
        }
        if let Some((id, t)) = toca_capa { self.capa = Some(id); self.der = Der::Props; if let Some(t) = t { self.salta(t); } }
        if let Some((i, t)) = toque { self.capa = None; self.salta(t); self.sel = i; if self.der == Der::Proceso { self.der = Der::Props; } }
        if !self.trabajando() && (regla.drag_started() || regla.clicked()) { if let Some(q) = regla.interact_pointer_pos() { let t = tt(q.x); if regla.clicked() { self.salta(t); } else { self.arr = Some(Arr::Cabezal); } } }
        for m in &self.marcas { let q = x(*m); p.vline(q, z.y_range(), Stroke::new(1.0, VERDE.gamma_multiply(0.55))); p.add(Shape::convex_polygon(vec![pos2(q - 4.5, r.top()), pos2(q + 4.5, r.top()), pos2(q + 4.5, r.top() + 7.0), pos2(q, r.top() + 11.0), pos2(q - 4.5, r.top() + 7.0)], VERDE, Stroke::NONE)); }
        if !self.pist.escenas.is_empty() { let q = x(self.t.min(dur)); p.vline(q, z.y_range(), Stroke::new(2.0, ACENTO)); p.add(Shape::convex_polygon(vec![pos2(q - 6.0, r.top()), pos2(q + 6.0, r.top()), pos2(q, r.top() + 9.0)], ACENTO, Stroke::NONE)); }
        if self.zoom > 1.01 { let q = Rect::from_min_max(pos2(z.left() + (desp / dur) as f32 * z.width(), r.bottom() - 4.0), pos2(z.left() + ((desp + ven) / dur) as f32 * z.width(), r.bottom() - 1.0)); l.rect_filled(q, 2, SUAVE.gamma_multiply(0.6)); }
    }
}
