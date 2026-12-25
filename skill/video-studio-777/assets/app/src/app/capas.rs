//! Capas: fotos, vídeos, textos y sonidos encima de las escenas. Se mueven con el ratón sobre el vídeo.
use super::*;
use epaint::{RectShape, TextShape};

#[derive(Clone, Copy, PartialEq)]
pub enum Agarre { Mueve(Vec2), Escala(f32, f64), Gira }

pub fn base(k: &str) -> f64 { match k { "x" | "y" => 0.5, "ancho" => 0.6, "opacidad" => 1.0, "tam" => 90.0, _ => 0.0 } }

/// Valor de un campo en un instante de la capa, siguiendo sus fotogramas clave como el motor.
pub fn valor(c: &V, k: &str, t: f64) -> f64 {
    let quieto = c.get(k).and_then(V::as_f64).unwrap_or(base(k));
    let mut v: Vec<(f64, f64, Option<[f64; 4]>)> = c.l("claves").iter().filter_map(|q| Some((q.n("t"), q.get(k)?.as_f64()?, curvas::de(&q["curva"])))).collect();
    if v.is_empty() { return quieto; }
    v.sort_by(|a, b| a.0.total_cmp(&b.0));
    if t <= v[0].0 { return v[0].1; }
    for w in v.windows(2) {
        if t < w[1].0 {
            let q = (t - w[0].0) / (w[1].0 - w[0].0).max(1e-6);
            let e = if let Some(k) = w[0].2 { curvas::curva(q, k) } else if q < 0.5 { 4.0 * q * q * q } else { 1.0 - (-2.0 * q + 2.0).powi(3) / 2.0 };
            return w[0].1 + (w[1].1 - w[0].1) * e;
        }
    }
    v.last().unwrap().1
}

/// Un desenfoque barato para verlo mientras se edita: la misma imagen varias veces, muy clara. El de verdad lo hace el motor.
fn nube(b: f32) -> Vec<(Vec2, f32)> {
    if b < 0.4 { return vec![(Vec2::ZERO, 1.0)]; }
    (0..14).map(|i| { let (g, r) = (i as f32 * 2.4, b * 1.25 * ((i as f32 + 0.5) / 14.0).sqrt()); (vec2(g.cos(), g.sin()) * r, 0.17) }).collect()
}

pub fn color(s: &str, si_no: Color32) -> Color32 {
    let h = s.trim_start_matches('#');
    if h.len() != 6 { return si_no; }
    let n = |i: usize| u8::from_str_radix(&h[i..i + 2], 16).unwrap_or(0);
    Color32::from_rgb(n(0), n(2), n(4))
}

impl Estudio {
    pub fn lista_capas(&self) -> &[V] { self.plan["motion"].l("capas") }
    pub fn cual(&self) -> Option<usize> { let id = self.capa.as_ref()?; self.lista_capas().iter().position(|c| c.s("id") == id) }
    fn id_libre(&self) -> String { let mut n = 1; while self.lista_capas().iter().any(|c| c.s("id") == format!("c{n}")) { n += 1; } format!("c{n}") }
    pub fn medio(&self, id: &str) -> &V { self.vista.l("medios").iter().find(|m| m.s("id") == id).unwrap_or(&V::Null) }

    pub fn pon_capa(&mut self, mut c: V, t: f64, xy: Option<(f64, f64)>) {
        if !self.animado() { self.avisa("Las capas son para vídeos animados. Crea uno desde Escenas."); return; }
        if self.lista_capas().len() >= 40 { self.avisa("Un vídeo admite 40 capas como mucho."); return; }
        let id = self.id_libre();
        let dur = c.n("fin");
        let t = (t * 10.0).round() / 10.0;
        c["id"] = json!(id);
        c["ini"] = json!(t.min((self.pist.dur - 0.5).max(0.0)));
        c["fin"] = json!(((c.n("ini") + dur).min(self.pist.dur.max(0.5)) * 100.0).round() / 100.0);
        if let Some((x, y)) = xy { c["x"] = json!(x); c["y"] = json!(y); }
        self.tocado = None;
        self.cambia(|p| { if !p["motion"]["capas"].is_array() { p["motion"]["capas"] = json!([]); } if let Some(l) = p["motion"]["capas"].as_array_mut() { l.push(c); } });
        self.capa = Some(id);
        self.der = Der::Props;
        if self.modo != Modo::Foto { self.modo = Modo::Foto; self.video = None; self.foto_pedida = Some(Instant::now()); }
    }
    pub fn pon_medio(&mut self, id: &str, t: f64, xy: Option<(f64, f64)>) {
        if let Some(s) = id.strip_prefix("s:") { let c = self.capa_sonido(s); if !self.wav_sonido(s).is_file() { self.m.pide("sonido", vec!["sound".into(), s.into()]); } self.pon_capa(c, t, None); return; }
        let m = self.medio(id).clone();
        let (clase, d) = (if m.s("clase").is_empty() { "video" } else { m.s("clase") }, m.n("duracion"));
        let c = match clase {
            "imagen" => json!({"tipo": "imagen", "medio": id, "fin": 4.0, "ancho": if m.n("alto") > m.n("ancho") * 1.3 { 0.5 } else { 0.7 }, "forma": "redondeada", "sombra": true, "entrada": "zoom", "salida": "aparece"}),
            "audio" => json!({"tipo": "audio", "medio": id, "fin": d.max(0.5), "volumen": 1.0}),
            _ => json!({"tipo": "video", "medio": id, "fin": d.clamp(0.5, 10.0), "ancho": 0.9, "forma": "redondeada", "volumen": 1.0}),
        };
        self.pon_capa(c, t, xy);
    }

    /// Cambia un valor de la capa. Si ese campo ya tiene animación, pone el fotograma clave en este instante.
    pub fn fija(c: &mut V, k: &str, v: f64, t: f64) {
        let v = (v * 1000.0).round() / 1000.0;
        let anima = c.l("claves").iter().any(|q| q.get(k).is_some());
        if !anima { c[k] = json!(v); return; }
        let t = (t * 100.0).round() / 100.0;
        if let Some(l) = c["claves"].as_array_mut() {
            if let Some(q) = l.iter_mut().find(|q| (q.n("t") - t).abs() < 0.08) { q[k] = json!(v); } else { l.push(json!({"t": t, k: v})); l.sort_by(|a, b| a.n("t").total_cmp(&b.n("t"))); }
        }
    }

    fn textura(&mut self, id: &str) -> Option<TextureHandle> {
        if let Some(t) = self.grandes.get(id) { if t.is_some() { return t.clone(); } } else {
            self.grandes.insert(id.into(), None);
            let (tx, ctx, k, f) = (self.m.tx.clone(), self.m.ctx.clone(), format!("g:{id}"), self.rutas.get(id).cloned().unwrap_or_default());
            if self.medio(id).s("clase") == "imagen" { std::thread::spawn(move || { if let Some(i) = std::fs::read(f).ok().and_then(|b| imagen_alfa(&b, 900)) { let _ = tx.send(Msg::Textura(k, i)); ctx.request_repaint(); } }); }
        }
        self.mini(id)
    }
    pub fn mini(&mut self, id: &str) -> Option<TextureHandle> {
        if let Some(t) = self.minis.get(id) { return t.clone(); }
        let m = self.medio(id).s("mini").to_owned();
        if m.is_empty() { return None; }
        let t = std::fs::read(self.raiz().join(&m)).ok().and_then(|b| imagen(&b, 240)).map(|i| self.m.ctx.load_texture(format!("mini{id}"), i, TextureOptions::LINEAR));
        if t.is_some() { self.minis.insert(id.into(), t.clone()); }
        t
    }

    fn parrafo(&self, p: &Painter, c: &V, k: f32) -> Arc<Galley> {
        let f = letra(c.s("letra"), (c.get("tam").and_then(V::as_f64).unwrap_or(90.0) as f32 * k).max(2.0));
        let mut j = text::LayoutJob { halign: Align::Center, ..Default::default() };
        for (i, s) in c.s("texto").split("**").enumerate() { j.append(s, 0.0, TextFormat::simple(f.clone(), if i % 2 == 1 { ORO } else { color(c.s("color"), Color32::WHITE) })); }
        j.wrap.max_width = f32::INFINITY;
        p.layout_job(j)
    }
    /// Rectángulo de la capa en pantalla, sin girar.
    fn hueco(&self, p: &Painter, r: Rect, c: &V, t: f64) -> Rect {
        let k = r.width().min(r.height()) / 1080.0;
        let en = r.min + vec2(valor(c, "x", t) as f32 * r.width(), valor(c, "y", t) as f32 * r.height());
        if c.s("tipo") == "texto" { return Rect::from_center_size(en, self.parrafo(p, c, k).size() + Vec2::splat(if c.s("fondo").is_empty() { 6.0 } else { 60.0 * k })); }
        if c.b("cubre") { return r; }
        let a = match c.s("tipo") {
            "forma" | "pegatina" => { let (k, i) = if c.s("tipo") == "forma" { ("formas", c.s("figura")) } else { ("pegatinas", c.s("pegatina")) }; c.get("alto").and_then(V::as_f64).unwrap_or_else(|| self.muestras.get(&format!("{k}-{i}.png")).and_then(|t| t.as_ref()).map_or(1.0, |t| { let s = t.resolution_vec2(); (s.y / s.x) as f64 })) }
            _ => { let m = self.medio(c.s("medio")); if m.n("ancho") > 0.0 { m.n("alto") / m.n("ancho") } else { 1.0 } }
        };
        let w = valor(c, "ancho", t) as f32 * r.width();
        Rect::from_center_size(en, vec2(w, if c.s("forma") == "circulo" { w } else { w * a as f32 }))
    }

    /// Dibuja las capas encima de la escena parada, para que moverlas sea instantáneo.
    pub fn pinta_capas(&mut self, ui: &mut Ui, r: Rect) {
        let t0 = self.t;
        let p = ui.painter_at(r);
        let capas: Vec<V> = self.lista_capas().iter().filter(|c| t0 >= c.n("ini") - 0.001 && t0 < c.n("fin") + 0.001 && c.s("tipo") != "audio").cloned().collect();
        for c in &capas {
            let t = t0 - c.n("ini");
            let q = self.hueco(&p, r, c, t);
            let (g, a) = (valor(c, "giro", t).to_radians() as f32, valor(c, "opacidad", t).clamp(0.0, 1.0) as f32);
            self.sitios.insert(format!("capa:{}", c.s("id")), q);
            if c.s("tipo") == "texto" {
                if !c.s("fondo").is_empty() { p.add(RectShape::filled(q, (18.0 * r.width().min(r.height()) / 1080.0) as u8, color(c.s("fondo"), PANEL2).gamma_multiply(a)).with_angle(g)); }
                let gal = self.parrafo(&p, c, r.width().min(r.height()) / 1080.0);
                let medio = gal.size() / 2.0;
                let rot = emath::Rot2::from_angle(g);
                for (d, z) in nube(curvas::nublado(c, t) as f32 * r.width().min(r.height()) / 1080.0) { let mut s = TextShape::new(q.center() + d - rot * vec2(0.0, medio.y), gal.clone(), Color32::WHITE).with_angle(g); s.opacity_factor = a * z; p.add(s); }
                continue;
            }
            let tx = match c.s("tipo") { "forma" => self.dibujo("formas", c.s("figura")), "pegatina" => self.dibujo("pegatinas", c.s("pegatina")), _ => self.textura(c.s("medio")) };
            let Some(tx) = tx else { p.rect(q, 6, PANEL2, Stroke::new(1.0, LINEA), StrokeKind::Inside); continue };
            let (s, mut uv) = (tx.resolution_vec2(), Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)));
            if c.b("cubre") || c.s("forma") == "circulo" { let (pa, pb) = (s.x / s.y, q.width() / q.height()); uv = if pa > pb { Rect::from_center_size(pos2(0.5, 0.5), vec2(pb / pa, 1.0)) } else { Rect::from_center_size(pos2(0.5, 0.5), vec2(1.0, pa / pb)) }; }
            let cr = match c.s("forma") { "circulo" => (q.width() / 2.0).min(255.0) as u8, "redondeada" if !c.b("cubre") => (36.0 * r.width().min(r.height()) / 1080.0) as u8, _ => 0 };
            if c.b("sombra") && !c.b("cubre") { p.add(RectShape::filled(q.translate(vec2(0.0, 5.0)), cr, Color32::from_black_alpha((120.0 * a) as u8)).with_blur_width(16.0).with_angle(g)); }
            for (d, z) in nube(curvas::nublado(c, t) as f32 * r.width().min(r.height()) / 1080.0) { p.add(RectShape::filled(q.translate(d), cr, Color32::WHITE.gamma_multiply(a * z)).with_texture(tx.id(), uv).with_angle(g)); }
        }
        // selección con tiradores
        if let Some(c) = capas.iter().find(|c| Some(c.s("id")) == self.capa.as_deref()) {
            let t = t0 - c.n("ini");
            let q = self.hueco(&p, r, c, t).expand(3.0);
            let rot = emath::Rot2::from_angle(valor(c, "giro", t).to_radians() as f32);
            let f = |x: Pos2| q.center() + rot * (x - q.center());
            let l = ui.painter();
            let e = [q.left_top(), q.right_top(), q.right_bottom(), q.left_bottom()].map(f);
            l.add(Shape::closed_line(e.to_vec(), Stroke::new(1.5, ACENTO)));
            if !c.b("cubre") {
                for x in e { l.circle(x, 5.0, Color32::WHITE, Stroke::new(1.5, ACENTO)); }
                let (m, g) = (f(q.center_top()), f(q.center_top() - vec2(0.0, 22.0)));
                l.line_segment([m, g], Stroke::new(1.2, ACENTO));
                l.circle(g, 5.0, ACENTO, Stroke::new(1.5, Color32::WHITE));
            }
            if matches!(self.agarre, Some(Agarre::Mueve(_))) {
                if (q.center().x - r.center().x).abs() < 1.0 { l.vline(r.center().x, r.y_range(), Stroke::new(1.0, ORO)); }
                if (q.center().y - r.center().y).abs() < 1.0 { l.hline(r.x_range(), r.center().y, Stroke::new(1.0, ORO)); }
            }
        }
    }

    /// Ratón sobre el vídeo: elegir, mover, agrandar y girar. Devuelve si lo ha usado.
    pub fn toca_capas(&mut self, ui: &Ui, r: Rect, q: &Response) -> bool {
        if self.modo != Modo::Foto || self.trabajando() || !self.animado() { return false; }
        let Some(raton) = ui.input(|i| i.pointer.latest_pos()) else { return false };
        let p = ui.painter().clone();
        let t0 = self.t;
        if q.drag_started() || q.clicked() {
            let desde = ui.input(|i| i.pointer.press_origin()).unwrap_or(raton);
            let mut nuevo = None;
            if let Some(c) = self.cual().and_then(|i| self.lista_capas().get(i)).filter(|c| t0 >= c.n("ini") && t0 < c.n("fin") && !c.b("cubre") && c.s("tipo") != "audio") {
                let t = t0 - c.n("ini");
                let h = self.hueco(&p, r, c, t).expand(3.0);
                let rot = emath::Rot2::from_angle(valor(c, "giro", t).to_radians() as f32);
                let f = |x: Pos2| h.center() + rot * (x - h.center());
                if f(h.center_top() - vec2(0.0, 22.0)).distance(desde) < 11.0 { nuevo = Some(Agarre::Gira); }
                else if [h.left_top(), h.right_top(), h.right_bottom(), h.left_bottom()].iter().any(|x| f(*x).distance(desde) < 11.0) { nuevo = Some(Agarre::Escala(desde.distance(h.center()).max(4.0), if c.s("tipo") == "texto" { c.get("tam").and_then(V::as_f64).unwrap_or(90.0) } else { valor(c, "ancho", t) })); }
            }
            if nuevo.is_none() {
                let toca = self.lista_capas().iter().rev().filter(|c| t0 >= c.n("ini") && t0 < c.n("fin") && c.s("tipo") != "audio").find(|c| { let h = self.hueco(&p, r, c, t0 - c.n("ini")); let g = emath::Rot2::from_angle(-valor(c, "giro", t0 - c.n("ini")).to_radians() as f32); h.contains(h.center() + g * (desde - h.center())) }).cloned();
                match toca { Some(c) => { nuevo = Some(Agarre::Mueve(desde - self.hueco(&p, r, &c, t0 - c.n("ini")).center())); self.capa = Some(c.s("id").into()); self.der = Der::Props; } None => { let habia = self.capa.take().is_some(); return habia; } }
            }
            if q.drag_started() && nuevo.is_some() { self.toma(); self.agarre = nuevo; }
            return true;
        }
        if let (Some(a), Some(i)) = (self.agarre, self.cual()) {
            let c = &self.lista_capas()[i];
            let t = t0 - c.n("ini");
            let h = self.hueco(&p, r, c, t);
            let texto = c.s("tipo") == "texto";
            let ima = |v: f32| if (v - 0.5).abs() < 0.012 { 0.5 } else { v };
            let mut c = c.clone();
            match a {
                Agarre::Mueve(d) => { let n = raton - d - r.min; Self::fija(&mut c, "x", ima(n.x / r.width()).clamp(-0.5, 1.5) as f64, t); Self::fija(&mut c, "y", ima(n.y / r.height()).clamp(-0.5, 1.5) as f64, t); }
                Agarre::Escala(d0, v0) => { let k = (raton.distance(h.center()) / d0) as f64; if texto { c["tam"] = json!((v0 * k).clamp(24.0, 240.0).round()); } else { Self::fija(&mut c, "ancho", (v0 * k).clamp(0.03, 3.0), t); } }
                Agarre::Gira => { let v = raton - h.center(); let g = (v.y.atan2(v.x).to_degrees() + 90.0 + 540.0).rem_euclid(360.0) - 180.0; let g = if (g / 45.0 - (g / 45.0).round()).abs() < 0.07 { (g / 45.0).round() * 45.0 } else { g }; Self::fija(&mut c, "giro", g.round() as f64, t); }
            }
            self.plan["motion"]["capas"][i] = c;
            if !ui.input(|i| i.pointer.any_down()) { self.agarre = None; self.guarda_borrador(); self.foto_pedida = None; }
            ui.ctx().request_repaint();
            return true;
        }
        false
    }

    pub fn capa_ui(&mut self, ui: &mut Ui) {
        let Some(i) = self.cual() else { return };
        let orig = self.lista_capas()[i].clone();
        let mut c = orig.clone();
        let (tipo, dur) = (c.s("tipo").to_owned(), c.n("fin") - c.n("ini"));
        let t = (self.t - c.n("ini")).clamp(0.0, dur);
        let mut ac = 0;
        ui.horizontal(|ui| {
            ui.label(rf(match tipo.as_str() { "imagen" => "Foto", "video" => "Vídeo", "texto" => "Texto", "forma" => "Forma", "pegatina" => "Pegatina", _ => "Audio" }, 17.0, TEXTO));
            ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                if boton(ui, "Quitar", Tono::Peligro).clicked() { ac = 1; }
                if boton(ui, "↓", Tono::Plano).on_hover_text("Enviar detrás").clicked() { ac = 2; }
                if boton(ui, "↑", Tono::Plano).on_hover_text("Traer delante").clicked() { ac = 3; }
            });
        });
        let entradas: Vec<String> = { let l = self.info["capas"].l("entradas"); if l.is_empty() { ["ninguna", "aparece", "sube", "zoom", "rebota", "gira", "lateral", "medida"].map(String::from).to_vec() } else { l.iter().filter_map(|x| x.as_str().map(String::from)).collect() } };
        if tipo != "audio" { ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 0.0; if pestana(ui, "Ajustes", !self.capa_mov) { self.capa_mov = false; } if pestana(ui, "Movimiento", self.capa_mov) { self.capa_mov = true; } }); }
        ScrollArea::vertical().id_salt(("capa", self.capa_mov)).auto_shrink(false).show(ui, |ui| {
            ui.set_width(ui.available_width() - 6.0);
            if self.capa_mov && tipo != "audio" { self.movimiento_ui(ui, &mut c, t, &entradas); return; }
            if !matches!(tipo.as_str(), "texto" | "forma" | "pegatina") { let n = if c.s("sonido").is_empty() { self.medio(c.s("medio")).s("archivo").to_owned() } else { self.nombre_sonido(c.s("sonido")) }; ui.add(Label::new(rt(n, 12.5, SUAVE)).truncate()); }
            if tipo == "texto" {
                let mut s = c.s("texto").to_owned();
                if ui.add(TextEdit::multiline(&mut s).desired_rows(3).char_limit(120).desired_width(f32::INFINITY)).on_hover_text("Rodea con ** lo que quieras en dorado").changed() && !s.is_empty() { c["texto"] = json!(s); }
                ui.horizontal(|ui| {
                    let k = color(c.s("color"), Color32::WHITE);
                    let mut rgb = [k.r(), k.g(), k.b()];
                    ui.label(rt("Color", 12.5, SUAVE));
                    if ui.color_edit_button_srgb(&mut rgb).changed() { c["color"] = json!(format!("#{:02X}{:02X}{:02X}", rgb[0], rgb[1], rgb[2])); }
                    let mut caja = !c.s("fondo").is_empty();
                    if ui.checkbox(&mut caja, "fondo").changed() { if caja { c["fondo"] = json!("#0B2A34"); } else if let Some(o) = c.as_object_mut() { o.remove("fondo"); } }
                    if caja { let k = color(c.s("fondo"), PANEL2); let mut rgb = [k.r(), k.g(), k.b()]; if ui.color_edit_button_srgb(&mut rgb).changed() { c["fondo"] = json!(format!("#{:02X}{:02X}{:02X}", rgb[0], rgb[1], rgb[2])); } }
                });
                let mut s = c.get("tam").and_then(V::as_f64).unwrap_or(90.0);
                if mueve(ui, &mut s, 24.0..=240.0, 1.0, "", "tamaño") { c["tam"] = json!(s); }
            }
            ui.horizontal(|ui| {
                ui.label(rt("Desde", 12.5, SUAVE));
                let (mut a, mut b) = (c.n("ini"), c.n("fin"));
                if ui.add(DragValue::new(&mut a).speed(0.05).range(0.0..=(b - 0.1)).suffix(" s").max_decimals(2)).changed() { c["ini"] = json!((a * 100.0).round() / 100.0); }
                ui.label(rt("hasta", 12.5, SUAVE));
                if ui.add(DragValue::new(&mut b).speed(0.05).range((a + 0.1)..=3600.0).suffix(" s").max_decimals(2)).changed() { c["fin"] = json!((b * 100.0).round() / 100.0); }
            });
            if matches!(tipo.as_str(), "video" | "audio") {
                let (mut d, mut v) = (c.n("desde"), c.get("volumen").and_then(V::as_f64).unwrap_or(1.0));
                if c.s("sonido").is_empty() { ui.horizontal(|ui| { ui.label(rt("Empieza en el original en", 12.5, SUAVE)); if ui.add(DragValue::new(&mut d).speed(0.05).range(0.0..=36000.0).suffix(" s").max_decimals(2)).changed() { c["desde"] = json!((d * 100.0).round() / 100.0); } }); }
                if mueve(ui, &mut v, 0.0..=1.5, 0.05, "", "volumen") { c["volumen"] = json!((v * 100.0).round() / 100.0); }
                self.efectos_sonido(ui, &mut c);
            }
            if tipo == "audio" { return; }
            self.propiedades_elemento(ui, &mut c);
            let cosa = matches!(tipo.as_str(), "forma" | "pegatina");
            if tipo != "texto" && !cosa { let mut b = c.b("cubre"); if ui.checkbox(&mut b, "Llenar toda la pantalla").changed() { c["cubre"] = json!(b); } let mut b = c.b("movimiento"); if ui.checkbox(&mut b, "Movimiento lento").changed() { c["movimiento"] = json!(b); } }
            self.alinea_ui(ui, &mut c, t);
            if !c.b("cubre") {
                for (k, n, a, b, m) in [("x", "horizontal", -50.0, 150.0, 100.0), ("y", "vertical", -50.0, 150.0, 100.0), ("ancho", "tamaño", 3.0, 300.0, 100.0), ("giro", "giro", -180.0, 180.0, 1.0)] {
                    if k == "ancho" && tipo == "texto" { continue; }
                    if let Some(v) = mando(ui, valor(&c, k, t) * m, a..=b, 1.0, if k == "giro" { "°" } else { " %" }, n) { Self::fija(&mut c, k, v / m, t); }
                }
            }
            if let Some(v) = mando(ui, valor(&c, "opacidad", t) * 100.0, 0.0..=100.0, 1.0, " %", "opacidad") { Self::fija(&mut c, "opacidad", v / 100.0, t); }
            if tipo != "texto" && !cosa && !c.b("cubre") && c.s("mascara").is_empty() { ui.horizontal(|ui| {
                let f = if c.s("forma").is_empty() { "libre".to_owned() } else { c.s("forma").to_owned() };
                ui.label(rt("Forma", 12.5, SUAVE));
                ComboBox::from_id_salt("forma").selected_text(f.clone()).width(104.0).show_ui(ui, |ui| for x in ["libre", "redondeada", "circulo"] { if ui.selectable_label(x == f, x).clicked() { c["forma"] = json!(x); } });
                let mut s = c.b("sombra");
                if ui.checkbox(&mut s, "sombra").changed() { c["sombra"] = json!(s); }
            }); }
            if let Some(v) = mando(ui, valor(&c, "desenfoque", t), 0.0..=60.0, 1.0, "", "desenfoque") { Self::fija(&mut c, "desenfoque", v, t); }
            if tipo == "imagen" && !c.b("cubre") { if let Some(v) = mando(ui, c.n("troquel"), 0.0..=40.0, 1.0, "", "borde de pegatina") { c["troquel"] = json!(v); } }
        });
        let clave = std::mem::take(&mut self.clave_luego);
        match ac {
            1 => { self.capa = None; self.tocado = None; self.cambia(|p| if let Some(l) = p["motion"]["capas"].as_array_mut() { l.remove(i); }); }
            2 | 3 => { let j = if ac == 2 { i.saturating_sub(1) } else { (i + 1).min(self.lista_capas().len() - 1) }; self.cambia(|p| if let Some(l) = p["motion"]["capas"].as_array_mut() { l.swap(i, j); }); }
            _ => if c != orig { self.cambia(|p| p["motion"]["capas"][i] = c); if self.modo == Modo::Foto { self.foto_pedida = None; } },
        }
        if clave { self.clave_aqui(); }
    }

    pub fn medios_ui(&mut self, ui: &mut Ui) {
        let (mut mete, mut sube, mut ve) = (None, false, None);
        ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 0.0; for (k, n) in [(0, "Tuyos"), (1, "Buscar"), (2, "Hechos")] { if pestana(ui, n, self.medios_tab == k) { self.medios_tab = k; } } });
        match self.medios_tab { 1 => { self.buscar_ui(ui); return; } 2 => { self.archivos_ui(ui); return; } _ => {} }
        ui.horizontal(|ui| { if boton(ui, "Subir fotos, vídeos o audio", Tono::Principal).on_hover_text("También puedes arrastrarlos a la ventana").clicked() { sube = true; } });
        let ms: Vec<(String, String, String, f64)> = self.vista.l("medios").iter().map(|m| (m.s("id").into(), m.s("archivo").into(), if m.s("clase").is_empty() { "video".into() } else { m.s("clase").into() }, m.n("duracion"))).collect();
        ScrollArea::vertical().id_salt("medios").auto_shrink(false).show(ui, |ui| {
            if ms.is_empty() { ui.add_space(8.0); ui.add(Label::new(rt("Sube lo que quieras usar y arrástralo a la línea de tiempo o encima del vídeo. La IA también puede colocarlo.", 13.0, SUAVE)).wrap()); }
            let w = (ui.available_width() - 16.0) / 2.0;
            for fila in ms.chunks(2) { ui.horizontal(|ui| for (id, n, clase, d) in fila {
                let (r, q) = ui.allocate_exact_size(vec2(w, w * 0.78 + 20.0), Sense::click_and_drag());
                self.sitios.insert(format!("medio:{id}"), r);
                let cu = Rect::from_min_size(r.min, vec2(w, w * 0.78));
                let tx = self.mini(id);
                let p = ui.painter();
                p.rect_filled(cu, 8, Color32::from_rgb(4, 5, 8));
                if let Some(t) = tx { let s = t.resolution_vec2(); let k = (cu.width() / s.x).min(cu.height() / s.y); p.add(RectShape::filled(Rect::from_center_size(cu.center(), s * k), 6, Color32::WHITE).with_texture(t.id(), Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)))); }
                else { p.text(cu.center(), Align2::CENTER_CENTER, if clase == "audio" { "♪" } else { "…" }, normal(26.0), SUAVE); }
                p.rect_stroke(cu, 8, Stroke::new(1.0, if q.hovered() { ACENTO } else { LINEA }), StrokeKind::Inside);
                if clase != "imagen" { let g = p.layout_no_wrap(reloj(*d), fuerte(11.0), TEXTO); let b = Rect::from_min_size(cu.right_bottom() - g.size() - vec2(14.0, 9.0), g.size() + vec2(9.0, 4.0)); p.rect_filled(b, 6, Color32::from_black_alpha(190)); p.galley(b.min + vec2(4.5, 2.0), g, TEXTO); }
                p.galley(pos2(r.left() + 2.0, cu.bottom() + 3.0), corta(p, n, normal(12.0), SUAVE, w - 4.0), SUAVE);
                if clase != "imagen" { // reproducir sin meterlo en el vídeo
                    let b = Rect::from_center_size(cu.center(), vec2(30.0, 30.0));
                    let z = ui.interact(b, Id::unique(("ver", id)), Sense::click()).on_hover_text("Reproducir");
                    let suena = self.original.as_deref() == Some(id.as_str()) && self.video.as_ref().is_some_and(|v| v.suena()) || self.oye.as_ref().is_some_and(|o| self.rutas.get(id) == Some(&o.ruta));
                    ui.painter().circle_filled(b.center(), 15.0, if z.hovered() { ACENTO } else { Color32::from_black_alpha(170) });
                    ui.painter().text(b.center(), Align2::CENTER_CENTER, if suena { "\u{E769}" } else { "\u{E768}" }, iconos(12.0), if z.hovered() { FONDO } else { TEXTO });
                    if z.clicked() { ve = Some(id.clone()); }
                }
                let q = q.on_hover_cursor(CursorIcon::Grab);
                if q.drag_started() { self.lleva = Some(id.clone()); }
                if q.on_hover_text("Arrástralo al vídeo, o haz clic para ponerlo en el cabezal").clicked() { mete = Some(id.clone()); }
            }); }
        });
        if let Some(id) = ve { self.reproduce_medio(&id); }
        if sube { for f in elige_archivos() { self.importa(&f); } }
        if let Some(id) = mete { let t = self.t; self.pon_medio(&id, t, None); }
    }
    pub fn textos_ui(&mut self, ui: &mut Ui) {
        ui.add(Label::new(rt("Añade un texto encima del vídeo, donde esté el cabezal.", 12.5, SUAVE)).wrap());
        let mut pon = None;
        for (n, t, c) in [("Título", 26.0, json!({"texto": "Tu **título**", "tam": 130, "y": 0.3, "entrada": "sube"})), ("Texto", 17.0, json!({"texto": "Escribe aquí", "tam": 72, "y": 0.5})), ("Etiqueta", 16.0, json!({"texto": "Nuevo", "tam": 60, "y": 0.72, "fondo": "#00E5FF", "color": "#02141A", "entrada": "rebota"})), ("Dato grande", 30.0, json!({"texto": "**100 %**", "tam": 220, "y": 0.45, "entrada": "zoom"}))] {
            if ui.add(Button::new(rf(n, t, if n == "Dato grande" { ORO } else { TEXTO })).min_size(vec2(ui.available_width(), 52.0))).clicked() { pon = Some(c); }
        }
        if let Some(mut c) = pon { c["tipo"] = json!("texto"); c["fin"] = json!(3.0); let t = self.t; self.pon_capa(c, t, None); }
    }
    /// Lo que se está arrastrando desde Medios: se suelta sobre el vídeo o la línea de tiempo.
    pub fn suelta(&mut self, ctx: &Context) {
        let Some(id) = self.lleva.clone() else { return };
        let Some(p) = ctx.input(|i| i.pointer.latest_pos()) else { return };
        let l = ctx.layer_painter(LayerId::new(Order::Tooltip, Id::unique("lleva")));
        let q = Rect::from_center_size(p, vec2(74.0, 58.0));
        if let Some(t) = self.mini(&id) { l.add(RectShape::filled(q, 8, Color32::WHITE.gamma_multiply(0.85)).with_texture(t.id(), Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)))); } else { l.rect_filled(q, 8, PANEL2); let n = id.strip_prefix("s:").map_or("♪".to_owned(), |s| self.nombre_sonido(s)); l.text(q.center(), Align2::CENTER_CENTER, n, fuerte(11.0), TEXTO); }
        l.rect_stroke(q, 8, Stroke::new(1.5, ACENTO), StrokeKind::Inside);
        if !ctx.input(|i| i.pointer.any_down()) {
            self.lleva = None;
            let (e, z) = (self.sitios.get("escenario").copied(), self.sitios.get("pistas").copied());
            if let Some(r) = e.filter(|r| r.contains(p)) { let t = self.t; self.pon_medio(&id, t, Some((((p.x - r.left()) / r.width()) as f64, ((p.y - r.top()) / r.height()) as f64))); }
            else if let Some(r) = z.filter(|r| r.contains(p)) { let t = self.tiempo_en(r, p.x); self.pon_medio(&id, t, None); }
        }
        ctx.request_repaint();
    }
}
