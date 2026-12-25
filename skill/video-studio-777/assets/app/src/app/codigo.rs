//! El plan escrito: lo mismo que enseñan los mandos y el vídeo, en texto. En vivo se comprueba con el motor antes de tocar nada.
use super::*;

#[derive(Default)]
pub struct Codigo { texto: String, clave: String, visto: V, sucio: Option<Instant>, error: Option<(usize, String)>, pub vivo: bool, n: u32, espera: Option<V>, todo: bool }

impl Codigo { pub fn nuevo(vivo: bool) -> Codigo { Codigo { vivo, ..Default::default() } } }

const TINTAS: [Color32; 4] = [Color32::from_rgb(130, 190, 255), Color32::from_rgb(255, 197, 110), Color32::from_rgb(120, 225, 170), Color32::from_rgb(255, 132, 190)]; // nombres, textos, números, sí o no

/// JSON legible: lo corto en una línea, lo largo repartido.
pub fn bonito(v: &V, sangria: usize) -> String {
    let una = |v: &V| match v {
        V::Array(l) => format!("[{}]", l.iter().map(|x| bonito(x, 0)).collect::<Vec<_>>().join(", ")),
        V::Object(o) => format!("{{ {} }}", o.iter().map(|(k, x)| format!("{}: {}", json!(k), bonito(x, 0))).collect::<Vec<_>>().join(", ")),
        x => x.to_string(),
    };
    let s = match v { V::Object(o) if o.is_empty() => "{}".into(), _ => una(v) };
    if s.chars().count() + sangria <= 44 || !v.is_array() && !v.is_object() || sangria > 60 { return s; }
    let (m, f) = (" ".repeat(sangria + 2), " ".repeat(sangria));
    match v {
        V::Array(l) => format!("[\n{}\n{f}]", l.iter().map(|x| format!("{m}{}", bonito(x, sangria + 2))).collect::<Vec<_>>().join(",\n")),
        V::Object(o) => format!("{{\n{}\n{f}}}", o.iter().map(|(k, x)| format!("{m}{}: {}", json!(k), bonito(x, sangria + 2))).collect::<Vec<_>>().join(",\n")),
        _ => s,
    }
}

fn tinta(s: &str, f: FontId) -> text::LayoutJob {
    let mut j = text::LayoutJob::default();
    j.wrap.max_width = f32::INFINITY;
    let mut pon = |t: &str, c: Color32| j.append(t, 0.0, TextFormat::simple(f.clone(), c));
    let b = s.as_bytes();
    let mut i = 0;
    while i < b.len() {
        let a = i;
        match b[i] {
            b'"' => {
                i += 1;
                while i < b.len() && b[i] != b'"' && b[i] != b'\n' { i += if b[i] == b'\\' { 2 } else { 1 }; }
                i = (i + 1).min(b.len());
                while !s.is_char_boundary(i) { i += 1; }
                pon(&s[a..i], TINTAS[if s[i..].trim_start().starts_with(':') { 0 } else { 1 }]);
            }
            b'-' | b'0'..=b'9' => { while i < b.len() && matches!(b[i], b'-' | b'+' | b'.' | b'e' | b'E' | b'0'..=b'9') { i += 1; } pon(&s[a..i], TINTAS[2]); }
            b't' | b'f' | b'n' => { while i < b.len() && b[i].is_ascii_alphabetic() { i += 1; } pon(&s[a..i], TINTAS[3]); }
            _ => { i += 1; while i < b.len() && (!s.is_char_boundary(i) || !matches!(b[i], b'"' | b'-' | b'0'..=b'9' | b't' | b'f' | b'n')) { i += 1; } pon(&s[a..i], SUAVE); }
        }
    }
    j
}

impl Estudio {
    /// Qué se está enseñando: su clave y su valor.
    fn trozo(&self) -> (String, V) {
        if self.cod.todo { return ("vídeo".into(), if self.animado() { self.plan["motion"].clone() } else { self.plan.clone() }); }
        if let Some(i) = self.cual() { return (format!("capa {}", self.capa.as_deref().unwrap_or("")), self.lista_capas()[i].clone()); }
        (format!("escena {}", self.sel + 1), escenas(&self.plan).get(self.sel).cloned().unwrap_or(V::Null))
    }
    fn con_trozo(&self, v: V) -> V {
        let mut p = self.plan.clone();
        let anim = self.animado();
        if self.cod.todo { if anim { p["motion"] = v } else { p = v } }
        else if let Some(i) = self.cual() { p["motion"]["capas"][i] = v; }
        else if anim { p["motion"]["escenas"][self.sel] = v; } else { p["segmentos"][self.sel] = v; }
        p
    }
    fn prueba_codigo(&mut self) {
        self.cod.sucio = None;
        let v: V = match serde_json::from_str(&self.cod.texto) {
            Ok(v) => v,
            Err(e) => { self.cod.error = Some((e.line(), "Falta o sobra una coma, unas comillas o una llave.".into())); return; }
        };
        if v == self.trozo().1 { self.cod.error = None; self.cod.visto = v; return; }
        if self.trabajando() { self.cod.error = Some((0, "Espera a que termine el trabajo en marcha.".into())); return; }
        let p = self.con_trozo(v);
        let f = self.raiz().join("vivo").join("codigo.json");
        let _ = std::fs::create_dir_all(self.raiz().join("vivo"));
        if let Err(e) = escribe(&f, &p) { self.cod.error = Some((0, format!("No se pudo comprobar: {e}"))); return; }
        self.cod.n += 1;
        self.cod.espera = Some(p);
        self.pide(&format!("codigo {}", self.cod.n), "draft", &["check", "--file", &f.to_string_lossy()]);
    }
    /// Respuesta del motor: si vale, entra como un cambio más (se puede deshacer); si no, el proyecto sigue igual.
    pub fn codigo_visto(&mut self, n: &str, r: &V) {
        if n != self.cod.n.to_string() { return; }
        let Some(p) = self.cod.espera.take() else { return };
        if !r.b("ok") { self.cod.error = Some((0, r.s("error").to_owned())); return; }
        self.cod.error = None;
        self.tocado = None;
        self.cambia(|q| *q = p);
        if self.cod.sucio.is_none() { self.cod.visto = self.trozo().1; }
    }

    pub fn codigo_ui(&mut self, ui: &mut Ui) {
        let (clave, v) = self.trozo();
        ui.horizontal(|ui| {
            ui.spacing_mut().item_spacing.x = 0.0;
            if pestana(ui, "Código", !self.cod.todo) { self.cod.todo = false; }
            if pestana(ui, "Todo el vídeo", self.cod.todo) { self.cod.todo = true; }
            ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                let on = self.cod.vivo;
                let (r, q) = ui.allocate_exact_size(vec2(66.0, 22.0), Sense::click());
                ui.painter().rect(r, 11, if on { Color32::from_rgb(66, 20, 24) } else { PANEL2 }, Stroke::new(1.0, if on { ROJO } else { LINEA }), StrokeKind::Inside);
                ui.painter().circle_filled(r.left_center() + vec2(12.0, 0.0), 3.5, if on { ROJO } else { SUAVE });
                ui.painter().text(r.left_center() + vec2(21.0, 0.0), Align2::LEFT_CENTER, "EN VIVO", fuerte(9.5), if on { TEXTO } else { SUAVE });
                if q.on_hover_cursor(CursorIcon::PointingHand).on_hover_text(if on { "Lo que escribas se comprueba y se aplica solo. Clic para aplicar a mano" } else { "Se aplica cuando pulses Aplicar. Clic para que sea al momento" }).clicked() { self.cod.vivo = !on; }
            });
        });
        if v.is_null() { ui.label(rt("Elige una escena o una capa.", 12.5, SUAVE)); return; }
        if clave != self.cod.clave || self.cod.sucio.is_none() && self.cod.espera.is_none() && self.cod.error.is_none() && v != self.cod.visto {
            self.cod.texto = bonito(&v, 0); self.cod.visto = v.clone(); self.cod.clave = clave.clone(); self.cod.error = None; self.cod.sucio = None; self.cod.espera = None;
        }
        let pie = 34.0;
        let alto = (ui.available_height() - pie).max(60.0);
        let mal = self.cod.error.as_ref().map(|e| e.0).unwrap_or(0);
        let mut cambia = false;
        Frame::new().fill(Color32::from_rgb(4, 5, 8)).stroke(Stroke::new(1.0, LINEA)).corner_radius(8).inner_margin(Margin::symmetric(4, 6)).show(ui, |ui| {
            ui.set_width(ui.available_width());
            ScrollArea::both().id_salt("codigo").auto_shrink(false).max_height(alto - 14.0).show(ui, |ui| {
                let f = FontId::monospace(11.5);
                let hueco = ui.painter().add(Shape::Noop);
                let mut pinta = |ui: &Ui, s: &dyn TextBuffer, _: f32| ui.fonts_mut(|x| x.layout_job(tinta(s.as_str(), f.clone())));
                let o = TextEdit::multiline(&mut self.cod.texto).id(Id::unique("codigo")).code_editor().frame(Frame::NONE.inner_margin(Margin { left: 30, right: 4, top: 0, bottom: 0 })).desired_width(f32::INFINITY).layouter(&mut pinta).show(ui);
                cambia = o.response.response.changed();
                let linea = o.cursor_range.filter(|_| o.response.response.has_focus()).map(|c| self.cod.texto.chars().take(c.primary.index.0).filter(|c| *c == '\n').count());
                let p = ui.painter();
                for (i, fila) in o.galley.rows.iter().enumerate() {
                    let r = fila.rect().translate(o.galley_pos.to_vec2());
                    let (on, m) = (linea == Some(i), mal == i + 1);
                    if on || m { p.set(hueco, epaint::RectShape::filled(Rect::from_min_max(pos2(o.galley_pos.x - 30.0, r.top()), pos2(ui.clip_rect().right(), r.bottom())), 2, if m { ROJO.gamma_multiply(0.22) } else { ACENTO.gamma_multiply(0.14) })); }
                    p.text(pos2(o.galley_pos.x - 8.0, r.top()), Align2::RIGHT_TOP, (i + 1).to_string(), FontId::monospace(10.5), if m { ROJO } else if on { ACENTO } else { SUAVE.gamma_multiply(0.55) });
                }
            });
        });
        if cambia { self.cod.sucio = Some(Instant::now()); self.cod.error = None; self.cod.espera = None; self.cod.n += 1; }
        if let Some(t) = self.cod.sucio { if self.cod.vivo { if t.elapsed() > Duration::from_millis(650) { self.prueba_codigo(); } else { ui.ctx().request_repaint_after(Duration::from_millis(200)); } } }
        ui.horizontal(|ui| {
            let (s, c) = match &self.cod.error { Some((0, e)) => (e.clone(), ROJO), Some((n, e)) => (format!("Línea {n}: {e}"), ROJO), None if self.cod.espera.is_some() => ("Comprobando…".into(), SUAVE), None if self.cod.sucio.is_some() => (if self.cod.vivo { "Escribiendo…" } else { "Sin aplicar" }.into(), ORO), None => (format!("{} · al día", self.cod.clave), VERDE) };
            let puede = !self.cod.vivo && self.cod.sucio.is_some();
            let w = ui.available_width() - if puede || self.cod.error.is_some() { 84.0 } else { 0.0 };
            ui.allocate_ui_with_layout(vec2(w, 22.0), Layout::left_to_right(Align::Center), |ui| { ui.set_width(w); ui.add(Label::new(rt(&s, 11.5, c)).truncate()).on_hover_text(&s); });
            if puede { if boton(ui, "Aplicar", Tono::Principal).clicked() { self.prueba_codigo(); } }
            else if self.cod.error.is_some() && boton(ui, "Volver", Tono::Normal).on_hover_text("Deja el texto como está en el proyecto").clicked() { self.cod.clave.clear(); }
        });
    }

    /// Lo que ha hecho cada agente, con su color.
    pub fn diario_ui(&mut self, ui: &mut Ui) {
        ui.horizontal(|ui| { ui.label(rf("Registro de agentes", 12.5, TEXTO)); ui.with_layout(Layout::right_to_left(Align::Center), |ui| ui.label(rt(format!("{} acciones", self.diario.len()), 11.5, SUAVE))); });
        ScrollArea::vertical().id_salt("diario").auto_shrink(false).stick_to_bottom(true).show(ui, |ui| {
            ui.spacing_mut().item_spacing.y = 1.0;
            if self.diario.is_empty() { ui.add(Label::new(rt("Cuando la IA trabaje, aquí verás cada cosa que hace.", 12.0, SUAVE)).wrap()); }
            for l in &self.diario {
                let (q, valor) = (l.s("agente"), limpio(l.s("valor")));
                let mut j = text::LayoutJob::default();
                let f = FontId::monospace(11.0);
                j.append(&format!("{:<10}", nombre_agente(q).to_lowercase()), 0.0, TextFormat::simple(f.clone(), color_agente(q)));
                j.append(&[l.s("accion"), l.s("campo"), &valor].iter().filter(|x| !x.is_empty()).copied().collect::<Vec<_>>().join(" "), 0.0, TextFormat::simple(f, TEXTO.gamma_multiply(0.85)));
                ui.add(Label::new(j).truncate());
            }
        });
    }
}

#[cfg(test)]
mod pruebas {
    use super::*;
    #[test]
    fn el_codigo_va_y_vuelve() {
        let v = json!({"tipo": "titular", "dur": 3, "texto": "Hola **ñandú** «ya»\n2", "claves": [{"t": 0.0, "x": 0.25, "curva": [0.2, 0.8, 0.2, 1.0]}, {"t": 1.0, "x": 0.5}], "vacio": {}, "no": null, "si": true});
        let s = bonito(&v, 0);
        assert_eq!(serde_json::from_str::<V>(&s).unwrap(), v);
        assert!(s.lines().count() > 6 && s.lines().all(|l| l.chars().count() < 90), "{s}");
        for t in [s.as_str(), "", "{\"a", "{\"é\\", "tr", "ñ\"ñ\" -", "\"\\ñ\""] { assert_eq!(tinta(t, FontId::monospace(11.0)).text, t); } // colorear no cambia ni rompe el texto
    }
}
