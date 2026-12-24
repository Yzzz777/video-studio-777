//! Elementos: textos, pegatinas y formas para poner encima, y sus ajustes (máscara, mezcla, texto animado).
use super::*;
use epaint::RectShape;

impl Estudio {
    /// Dibujo con transparencia de una pegatina o una forma, hecho por el motor.
    pub fn dibujo(&mut self, k: &str, id: &str) -> Option<TextureHandle> {
        let n = format!("{k}-{id}.png");
        if let Some(t) = self.muestras.get(&n) { return t.clone(); }
        let t = std::fs::read(self.m.casa.skill.join("assets/muestras").join(&n)).ok().and_then(|b| imagen_alfa(&b, 320)).map(|i| self.m.ctx.load_texture(&n, i, TextureOptions::LINEAR));
        self.muestras.insert(n, t.clone());
        t
    }
    pub fn elementos_ui(&mut self, ui: &mut Ui) {
        ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 0.0; for (k, n) in [(0, "Textos"), (1, "Pegatinas"), (2, "Formas")] { if pestana(ui, n, self.elem_tab == k) { self.elem_tab = k; } } });
        if self.elem_tab == 0 { self.textos_ui(ui); return; }
        let (lista, tipo) = if self.elem_tab == 1 { ("pegatinas", "pegatina") } else { ("formas", "forma") };
        let l = self.info.l(lista).to_vec();
        if l.is_empty() { ui.add(Label::new(rt("Los elementos no están disponibles.", 13.0, SUAVE)).wrap()); return; }
        ui.add(TextEdit::singleline(&mut self.filtra_elem).hint_text("Buscar: fuego, flecha…").desired_width(f32::INFINITY));
        let f = self.filtra_elem.to_lowercase();
        let l: Vec<V> = l.into_iter().filter(|x| f.is_empty() || format!("{} {}", x.s("nombre"), x.s("descripcion")).to_lowercase().contains(&f)).collect();
        let mut pon = None;
        ScrollArea::vertical().id_salt(lista).auto_shrink(false).show(ui, |ui| {
            let w = (ui.available_width() - 22.0) / 3.0;
            for fila in l.chunks(3) { ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 7.0; for x in fila {
                let (r, q) = ui.allocate_exact_size(vec2(w, w + 15.0), Sense::click());
                if !ui.is_rect_visible(r) { continue; }
                let c = Rect::from_min_size(r.min, vec2(w, w));
                ui.painter().rect(c, 9, if q.hovered() { PANEL2 } else { PANEL }, Stroke::new(1.0, if q.hovered() { ACENTO } else { LINEA }), StrokeKind::Inside);
                if let Some(t) = self.dibujo(lista, x.s("id")) { let s = t.resolution_vec2(); let k = (w - 14.0) / s.x.max(s.y); ui.painter().add(RectShape::filled(Rect::from_center_size(c.center(), s * k), 0, Color32::WHITE).with_texture(t.id(), Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)))); }
                ui.painter().galley(pos2(r.left() + 2.0, c.bottom() + 1.0), corta(ui.painter(), x.s("nombre"), normal(11.0), SUAVE, w - 4.0), SUAVE);
                if q.on_hover_cursor(CursorIcon::PointingHand).on_hover_text(x.s("descripcion")).clicked() { pon = Some(x.s("id").to_owned()); }
            } }); }
        });
        if let Some(id) = pon {
            let mut c = json!({"tipo": tipo, "fin": 3.0, "ancho": 0.32, "y": 0.45, "entrada": "rebota"});
            c[if tipo == "forma" { "figura" } else { "pegatina" }] = json!(id);
            if tipo == "forma" { c["ancho"] = json!(0.45); c["trazo"] = json!(true); c["entrada"] = json!("ninguna"); } else if matches!(id.as_str(), "suscribete" | "directo" | "oferta") { c["ancho"] = json!(0.55); }
            let t = self.t;
            self.pon_capa(c, t, None);
        }
    }

    /// Menú desplegable con una lista {id, nombre} del motor.
    fn elige(&self, ui: &mut Ui, c: &mut V, k: &str, rotulo: &str, lista: &str, base: &str) {
        let l = self.info.l(lista);
        if l.is_empty() { return; }
        ui.horizontal(|ui| {
            ui.label(rt(rotulo, 12.5, SUAVE));
            let v = if c.s(k).is_empty() { base.to_owned() } else { c.s(k).to_owned() };
            let n = l.iter().find(|x| x.s("id") == v).map_or("Ninguna", |x| x.s("nombre")).to_owned();
            ComboBox::from_id_salt(k).selected_text(n).width(130.0).show_ui(ui, |ui| {
                if base.is_empty() && ui.selectable_label(v.is_empty(), "Ninguna").clicked() { if let Some(o) = c.as_object_mut() { o.remove(k); } }
                for x in l { if ui.selectable_label(x.s("id") == v, x.s("nombre")).on_hover_text(x.s("descripcion")).clicked() { c[k] = x["id"].clone(); } }
            });
        });
    }
    fn color_de_campo(ui: &mut Ui, c: &mut V, k: &str, rotulo: &str, base: Color32) {
        ui.label(rt(rotulo, 12.5, SUAVE));
        let x = capas::color(c.s(k), base);
        let mut rgb = [x.r(), x.g(), x.b()];
        if ui.color_edit_button_srgb(&mut rgb).changed() { c[k] = json!(format!("#{:02X}{:02X}{:02X}", rgb[0], rgb[1], rgb[2])); }
    }
    pub fn propiedades_elemento(&mut self, ui: &mut Ui, c: &mut V) {
        match c.s("tipo").to_owned().as_str() {
            "forma" => {
                self.elige(ui, c, "figura", "Figura", "formas", "rectangulo");
                let linea = matches!(c.s("figura"), "linea" | "flecha" | "marco" | "subrayado" | "corchetes" | "onda");
                ui.horizontal(|ui| {
                    Self::color_de_campo(ui, c, "color", "Color", ORO);
                    let mut t = c.b("trazo");
                    if ui.checkbox(&mut t, "se dibuja sola").changed() { c["trazo"] = json!(t); }
                    if linea { if let Some(o) = c.as_object_mut() { o.remove("relleno"); } }
                    else { let mut f = c.get("relleno").and_then(V::as_bool).unwrap_or(true); if ui.checkbox(&mut f, "rellena").changed() { c["relleno"] = json!(f); } }
                });
                if let Some(h) = c.get("alto").and_then(V::as_f64) { let mut h = h; if ui.add(Slider::new(&mut h, 0.02..=3.0).text("alto")).changed() { c["alto"] = json!((h * 100.0).round() / 100.0); } }
            }
            "pegatina" => {
                self.elige(ui, c, "pegatina", "Pegatina", "pegatinas", "fuego");
                let max = match c.s("pegatina") { "suscribete" | "nuevo" | "oferta" | "directo" => 16, "calendario" | "teclado" => 3, _ => 0 };
                if max > 0 { let mut t = c.s("texto").to_owned(); if ui.add(TextEdit::singleline(&mut t).char_limit(max).hint_text("Texto").desired_width(f32::INFINITY)).changed() { if t.is_empty() { if let Some(o) = c.as_object_mut() { o.remove("texto"); } } else { c["texto"] = json!(t); } } } else if let Some(o) = c.as_object_mut() { o.remove("texto"); }
                let mut a = c.get("anima").and_then(V::as_bool).unwrap_or(true);
                if ui.checkbox(&mut a, "con movimiento").changed() { c["anima"] = json!(a); }
            }
            "texto" => { self.elige(ui, c, "anima_texto", "Efecto", "textos_animados", "ninguna"); self.elige(ui, c, "letra", "Letra", "letras", "normal"); }
            "imagen" | "video" if !c.b("cubre") => {
                self.elige(ui, c, "mascara", "Máscara", "mascaras", "");
                if !c.s("mascara").is_empty() { let mut s = c.n("suave"); if ui.add(Slider::new(&mut s, 0.0..=1.0).step_by(0.05).text("borde suave")).changed() { c["suave"] = json!((s * 100.0).round() / 100.0); } } else if let Some(o) = c.as_object_mut() { o.remove("suave"); }
            }
            _ => {}
        }
        self.elige(ui, c, "mezcla", "Mezcla", "mezclas", "normal");
    }
}
