//! La curva de tiempo: dos tiradores que dicen cómo se reparte un movimiento, y los mandos de la entrada y la salida.
use super::*;
use super::capas::valor;

/// Las curvas con nombre, por si el motor todavía no ha mandado las suyas. Mismos números que layers.CURVES.
const CURVAS: [(&str, &str, [f64; 4]); 8] = [("suave", "Suave", [0.2, 0.8, 0.2, 1.0]), ("expo", "Expo", [0.16, 1.0, 0.3, 1.0]), ("ambas", "Seno", [0.65, 0.0, 0.35, 1.0]), ("rebasa", "Rebasa", [0.3, 1.6, 0.5, 1.0]),
    ("coge_impulso", "Impulso", [0.5, -0.4, 0.3, 1.3]), ("frena", "Frena", [0.0, 0.0, 0.2, 1.0]), ("arranca", "Arranca", [0.6, 0.0, 1.0, 0.4]), ("lineal", "Lineal", [0.0, 0.0, 1.0, 1.0])];
/// (campo, nombre, mínimo, máximo, valor de siempre, paso, unidad)
const MANDOS: [(&str, &str, f64, f64, f64, f64, &str); 5] = [("dur", "duración", 0.05, 3.0, 0.5, 0.05, " s"), ("desenfoque", "desenfoque", 0.0, 60.0, 14.0, 1.0, ""), ("sube", "sube", -600.0, 600.0, 60.0, 5.0, " px"), ("lado", "de lado", -1080.0, 1080.0, 0.0, 5.0, " px"), ("escala", "escala", 0.1, 3.0, 1.0, 0.01, " ×")];

fn nombre_entrada(s: &str) -> &str { match s { "ninguna" => "Ninguna", "aparece" => "Aparece", "sube" => "Sube", "zoom" => "Zoom", "rebota" => "Rebota", "gira" => "Gira", "lateral" => "De lado", "medida" => "A medida", o => o } }

/// La misma cuenta que curva() en motor.js: una Bézier de (0, 0) a (1, 1).
pub fn curva(p: f64, k: [f64; 4]) -> f64 {
    if p <= 0.0 { return 0.0; }
    if p >= 1.0 { return 1.0; }
    let en = |a: f64, b: f64, u: f64| 3.0 * a * u * (1.0 - u).powi(2) + 3.0 * b * u * u * (1.0 - u) + u.powi(3);
    let (mut a, mut b, mut u) = (0.0, 1.0, p);
    for _ in 0..26 { if en(k[0], k[2], u) < p { a = u } else { b = u } u = (a + b) / 2.0; }
    en(k[1], k[3], u)
}
pub fn de(v: &V) -> Option<[f64; 4]> { let l = v.as_array().filter(|l| l.len() == 4)?; let mut k = [0.0; 4]; for (i, x) in l.iter().enumerate() { k[i] = x.as_f64()?; } Some(k) }
fn json(k: [f64; 4]) -> V { json!(k.map(|x| (x * 1000.0).round() / 1000.0)) }

/// Recuadro con la curva y sus dos tiradores. El murciélago recorre la pista de abajo con ese mismo movimiento.
fn editor(ui: &mut Ui, id: &str, k: &mut [f64; 4], bicho: Option<TextureId>) -> bool {
    let ancho = ui.available_width();
    let (r, q) = ui.allocate_exact_size(vec2(ancho, 150.0), Sense::hover());
    let p = ui.painter_at(r.expand(2.0));
    p.rect(r, 8, Color32::from_rgb(4, 5, 8), Stroke::new(1.0, LINEA), StrokeKind::Inside);
    let z = Rect::from_min_max(r.min + vec2(14.0, 10.0), r.max - vec2(14.0, 34.0));
    let (y0, y1) = (-0.45, 1.45); // se ve algo más que de 0 a 1 para poder rebasar
    let en = |x: f64, y: f64| pos2(z.left() + x as f32 * z.width(), z.bottom() - ((y - y0) / (y1 - y0)) as f32 * z.height());
    for i in 0..=4 { p.vline(en(i as f64 / 4.0, 0.0).x, z.y_range(), Stroke::new(0.6, PANEL2)); }
    for y in [0.0, 1.0] { p.hline(z.x_range(), en(0.0, y).y, Stroke::new(1.0, LINEA)); }
    let mut cambio = false;
    for (i, a) in [(0usize, (0.0, 0.0)), (1, (1.0, 1.0))] {
        let h = en(k[i * 2], k[i * 2 + 1].clamp(y0, y1));
        let t = ui.interact(Rect::from_center_size(h, vec2(24.0, 24.0)), ui.scope_id().with((id, i)), Sense::drag()).on_hover_cursor(CursorIcon::Grab);
        if t.dragged() { if let Some(m) = t.interact_pointer_pos() { k[i * 2] = (((m.x - z.left()) / z.width()) as f64).clamp(0.0, 1.0); k[i * 2 + 1] = (y0 + ((z.bottom() - m.y) / z.height()) as f64 * (y1 - y0)).clamp(-0.45, 1.45); cambio = true; } }
        let h = en(k[i * 2], k[i * 2 + 1].clamp(y0, y1));
        p.line_segment([en(a.0, a.1), h], Stroke::new(1.4, SUAVE));
        p.circle_filled(en(a.0, a.1), 3.0, SUAVE);
        p.circle(h, if t.hovered() || t.dragged() { 7.5 } else { 6.0 }, if t.dragged() { Color32::WHITE } else { ACENTO }, Stroke::new(1.5, FONDO));
    }
    p.add(Shape::line((0..=64).map(|i| { let x = i as f64 / 64.0; en(x, curva(x, *k)) }).collect(), Stroke::new(2.4, ACENTO)));
    // pista: solo se mueve con el ratón encima, para no gastar
    let y = r.bottom() - 16.0;
    p.hline(z.x_range(), y, Stroke::new(1.0, LINEA));
    let v = if q.contains_pointer() || cambio { ui.ctx().request_repaint_after(Duration::from_millis(33)); (ui.input(|i| i.time) % 1.7 / 1.1).min(1.0) } else { 1.0 };
    let x = z.left() + 16.0 + curva(v, *k) as f32 * (z.width() - 32.0);
    if let Some(b) = bicho { p.image(b, Rect::from_center_size(pos2(x, y), vec2(34.0, 17.0)), Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), ACENTO); } else { p.circle_filled(pos2(x, y), 5.0, ACENTO); }
    cambio
}
/// Las curvas con nombre. Devuelve la elegida.
fn hechas(ui: &mut Ui, info: &V, k: [f64; 4]) -> Option<[f64; 4]> {
    let mut sale = None;
    ui.horizontal_wrapped(|ui| {
        ui.spacing_mut().item_spacing = vec2(4.0, 4.0);
        for (id, n, x) in CURVAS {
            let x = de(&info["capas"]["curvas"][id]).unwrap_or(x);
            let on = x.iter().zip(k).all(|(a, b)| (a - b).abs() < 0.004);
            if ui.add(Button::new(rt(n, 11.5, if on { FONDO } else { TEXTO })).fill(if on { ACENTO } else { PANEL2 }).corner_radius(6)).on_hover_cursor(CursorIcon::PointingHand).clicked() { sale = Some(x); }
        }
    });
    sale
}

impl Estudio {
    fn bicho_id(&self) -> Option<TextureId> { self.bicho.as_ref().map(|t| t.id()) }

    /// Cómo entra, cómo sale y qué hace por el camino.
    pub fn movimiento_ui(&mut self, ui: &mut Ui, c: &mut V, t: f64, entradas: &[String]) {
        ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 0.0; for (i, n) in ["Entra", "Sale", "Animación"].iter().enumerate() { if pestana(ui, n, self.mov_tab == i as u8) { self.mov_tab = i as u8; } } });
        if self.mov_tab == 2 { self.animacion_ui(ui, c, t); self.tramo_ui(ui, c, t); return; }
        let (k, con) = if self.mov_tab == 0 { ("entrada", "entra_con") } else { ("salida", "sale_con") };
        let actual = if c.s(k).is_empty() { "aparece".to_owned() } else { c.s(k).to_owned() };
        ui.horizontal_wrapped(|ui| {
            ui.spacing_mut().item_spacing = vec2(4.0, 4.0);
            for x in entradas { let on = *x == actual; if ui.add(Button::new(rt(nombre_entrada(x), 11.5, if on { FONDO } else { TEXTO })).fill(if on { ACENTO } else { PANEL2 }).corner_radius(6)).on_hover_cursor(CursorIcon::PointingHand).clicked() { c[k] = json!(x); } }
        });
        if actual == "ninguna" || !entradas.iter().any(|x| x == "medida") { return; }
        let mut m = if c[con].is_object() { c[con].clone() } else { json!({}) };
        let mut q = de(&m["curva"]).unwrap_or(CURVAS[0].2);
        let mut cambio = editor(ui, con, &mut q, self.bicho_id());
        if let Some(x) = hechas(ui, &self.info, q) { q = x; cambio = true; }
        ui.spacing_mut().slider_width = 130.0;
        for (f, n, a, b, base, paso, u) in MANDOS {
            if let Some(v) = mando(ui, m.get(f).and_then(V::as_f64).unwrap_or(base), a..=b, paso, u, n) { m[f] = json!((v * 1000.0).round() / 1000.0); cambio = true; }
        }
        if cambio { m["curva"] = json(q); c[k] = json!("medida"); c[con] = m; }
        else if actual != "medida" { ui.label(rt("Toca la curva o un mando y la harás a tu medida.", 11.5, SUAVE)); }
    }

    /// La curva entre dos fotogramas clave: la del tramo en el que está el cabezal.
    fn tramo_ui(&mut self, ui: &mut Ui, c: &mut V, t: f64) {
        let l = c.l("claves");
        if l.len() < 2 { return; }
        let i = l.iter().rposition(|q| q.n("t") <= t + 1e-6).unwrap_or(0).min(l.len() - 2);
        let (a, b, suya) = (l[i].n("t"), l[i + 1].n("t"), de(&l[i]["curva"]));
        ui.add_space(4.0);
        ui.label(rt(format!("Curva del tramo de {a:.2} a {b:.2} s"), 12.5, TEXTO));
        let mut q = suya.unwrap_or([0.65, 0.0, 0.35, 1.0]);
        let mut cambio = editor(ui, "tramo", &mut q, self.bicho_id());
        if let Some(x) = hechas(ui, &self.info, q) { q = x; cambio = true; }
        if cambio { c["claves"][i]["curva"] = json(q); }
        ui.horizontal(|ui| {
            if boton(ui, "Igual en todos los tramos", Tono::Plano).clicked() { if let Some(l) = c["claves"].as_array_mut() { for z in l { z["curva"] = json(q); } } }
            if suya.is_some() && boton(ui, "Quitar", Tono::Plano).clicked() { if let Some(o) = c["claves"][i].as_object_mut() { o.remove("curva"); } }
        });
    }

    /// Los cuatro colores del vídeo y las paletas hechas, siempre a mano.
    pub fn colores_ui(&mut self, ui: &mut Ui) {
        if !self.animado() { return; }
        ui.label(rf("Colores del vídeo", 14.0, TEXTO));
        let mut tema = self.plan["motion"]["tema"].clone();
        let mut cambio = false;
        ui.horizontal(|ui| for (k, n) in [("fondo", "Fondo"), ("a", "Color 1"), ("b", "Color 2"), ("clave", "Destacado")] {
            let c = capas::color(tema.s(k), PANEL2);
            let mut rgb = [c.r(), c.g(), c.b()];
            ui.spacing_mut().interact_size = vec2(46.0, 28.0);
            if ui.color_edit_button_srgb(&mut rgb).on_hover_text(n).changed() { tema[k] = json!(format!("#{:02X}{:02X}{:02X}", rgb[0], rgb[1], rgb[2])); cambio = true; }
        });
        if cambio { self.cambia(|p| p["motion"]["tema"] = tema.clone()); }
        let mut pon = None;
        for x in self.info.l("paletas") {
            let on = ["fondo", "a", "b", "clave"].iter().all(|k| x["tema"].s(k).eq_ignore_ascii_case(tema.s(k)));
            let (r, q) = ui.allocate_exact_size(vec2(ui.available_width(), 30.0), Sense::click());
            let p = ui.painter();
            p.rect(r, 7, if q.hovered() { PANEL2 } else { PANEL }, Stroke::new(1.0, if on { ACENTO } else { LINEA }), StrokeKind::Inside);
            for (i, k) in ["fondo", "a", "b", "clave"].iter().enumerate() { p.rect(Rect::from_min_size(r.min + vec2(7.0 + i as f32 * 18.0, 7.0), vec2(16.0, 16.0)), 4, capas::color(x["tema"].s(k), PANEL2), Stroke::new(1.0, LINEA), StrokeKind::Inside); }
            p.galley(r.min + vec2(86.0, 7.0), corta(p, x.s("nombre"), normal(12.5), if on { ACENTO } else { TEXTO }, r.width() - 94.0), TEXTO);
            if q.on_hover_cursor(CursorIcon::PointingHand).on_hover_text(x.s("descripcion")).clicked() { pon = Some((x["tema"].clone(), x["fondo"].clone())); }
        }
        if let Some((t, f)) = pon { self.tocado = None; self.cambia(|p| { p["motion"]["tema"] = t; p["motion"]["fondo"] = json!({"tipo": f, "intensidad": 0.6}); }); }
    }
}

/// Desenfoque de una capa en un instante, sin contar su entrada.
pub fn nublado(c: &V, t: f64) -> f64 { valor(c, "desenfoque", t) }

#[cfg(test)]
mod pruebas {
    use super::*;
    #[test]
    fn la_curva_va_de_cero_a_uno() {
        for (_, _, k) in CURVAS { assert_eq!((curva(0.0, k), curva(1.0, k)), (0.0, 1.0)); }
        for i in 1..10 { let x = i as f64 / 10.0; assert!((curva(x, [0.0, 0.0, 1.0, 1.0]) - x).abs() < 1e-5); }
        assert!(curva(0.5, [1.0, 0.0, 1.0, 0.0]) < 0.13 && curva(0.2, [0.16, 1.0, 0.3, 1.0]) > 0.7 && curva(0.6, [0.3, 1.6, 0.5, 1.0]) > 1.0);
    }
    #[test]
    fn las_claves_siguen_su_curva() {
        let c = json!({"x": 0.5, "claves": [{"t": 0.0, "x": 0.0, "curva": [0.0, 0.0, 1.0, 1.0]}, {"t": 1.0, "x": 1.0}, {"t": 2.0, "x": 0.0}]});
        assert!((valor(&c, "x", 0.25) - 0.25).abs() < 1e-4);
        assert!((valor(&c, "x", 1.25) - 0.9375).abs() < 1e-4); // sin curva, la de siempre
        assert_eq!(nublado(&c, 1.0), 0.0);
    }
}
