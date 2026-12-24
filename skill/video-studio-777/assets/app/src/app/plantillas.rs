//! Plantillas: vídeos ya montados para cambiarles los textos.
use super::*;
use epaint::RectShape;

pub fn lee_plantillas(casa: &Casa) -> Vec<V> { lee(&casa.skill.join("assets/plantillas.json")).and_then(|v| v.as_array().cloned()).unwrap_or_default() }

impl Estudio {
    /// Tarjeta vertical con su muestra. Devuelve si se ha pulsado.
    pub fn tarjeta_plantilla(&mut self, ui: &mut Ui, p: &V, w: f32) -> bool {
        let h = w * 1.42;
        let (r, q) = ui.allocate_exact_size(vec2(w, h + 38.0), Sense::click());
        if !ui.is_rect_visible(r) { return false; }
        let c = Rect::from_min_size(r.min, vec2(w, h));
        let t = self.muestra("plantillas", p.s("id"));
        ui.painter().rect_filled(c, 10, PANEL2);
        if let Some(t) = t { let s = t.resolution_vec2(); let (a, b) = (s.x / s.y, w / h); let uv = if a > b { Rect::from_center_size(pos2(0.5, 0.5), vec2(b / a, 1.0)) } else { Rect::from_center_size(pos2(0.5, 0.5), vec2(1.0, a / b)) }; ui.painter().add(RectShape::filled(c, 10, Color32::WHITE).with_texture(t.id(), uv)); }
        else { ui.painter().text(c.center(), Align2::CENTER_CENTER, p.s("nombre").chars().next().unwrap_or('7'), fuerte(34.0), LINEA); }
        let on = q.hovered() || q.has_focus();
        ui.painter().rect_stroke(c, 10, Stroke::new(if on { 2.0 } else { 1.0 }, if on { ACENTO } else { LINEA }), StrokeKind::Inside);
        let d: f64 = p["motion"].l("escenas").iter().map(|e| e.n("dur")).sum();
        let g = ui.painter().layout_no_wrap(format!("{d:.0} s"), fuerte(11.0), TEXTO);
        let b = Rect::from_min_size(c.right_bottom() - g.size() - vec2(15.0, 11.0), g.size() + vec2(9.0, 4.0));
        ui.painter().rect_filled(b, 6, Color32::from_black_alpha(190));
        ui.painter().galley(b.min + vec2(4.5, 2.0), g, TEXTO);
        ui.painter().galley(pos2(r.left() + 2.0, c.bottom() + 4.0), corta(ui.painter(), p.s("nombre"), fuerte(12.5), TEXTO, w - 4.0), TEXTO);
        ui.painter().galley(pos2(r.left() + 2.0, c.bottom() + 20.0), corta(ui.painter(), p.s("descripcion"), normal(11.0), SUAVE, w - 4.0), SUAVE);
        q.on_hover_cursor(CursorIcon::PointingHand).on_hover_text(p.s("descripcion")).clicked()
    }
    /// Pone la plantilla en el borrador. Conserva tus archivos, tu voz y tus subtítulos.
    pub fn pon_plantilla(&mut self, t: &V) {
        if self.plan.is_null() { self.plantilla_espera = Some(t.clone()); self.pide("nada", "draft", &["start"]); return; }
        if !self.animado() { self.avisa("Las plantillas son para vídeos animados. Crea un proyecto nuevo."); return; }
        let n = t["motion"].clone();
        self.tocado = None; self.capa = None; self.sel = 0; self.t = 0.0; self.meta = 0.0;
        self.cambia(|p| { let m = &mut p["motion"]; for k in ["escenas", "musica", "tema", "fondo", "color"] { if n.get(k).is_some() { m[k] = n[k].clone(); } } m["capas"] = if n["capas"].is_array() { n["capas"].clone() } else { json!([]) }; });
        self.der = Der::Props; self.izq = Izq::Escenas;
        self.avisa(format!("Plantilla «{}» puesta. Cambia los textos, o pídeselo a la IA. Ctrl+Z la quita.", t.s("nombre")));
    }
    pub fn plantillas_ui(&mut self, ui: &mut Ui) {
        ui.add(Label::new(rt("Elige una y cambia los textos. Tus archivos y tu voz se conservan.", 12.5, SUAVE)).wrap());
        let l = self.plantillas.clone();
        let mut pon = None;
        ScrollArea::vertical().id_salt("plantillas").auto_shrink(false).show(ui, |ui| {
            let w = (ui.available_width() - 14.0) / 2.0;
            for fila in l.chunks(2) { ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 8.0; for p in fila { if self.tarjeta_plantilla(ui, p, w) { pon = Some(p.clone()); } } }); }
        });
        if let Some(p) = pon { self.pon_plantilla(&p); }
    }
}
