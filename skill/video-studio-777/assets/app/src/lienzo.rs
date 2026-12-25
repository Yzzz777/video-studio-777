//! Colores, letras y piezas dibujadas a mano.
use egui::*;
use epaint::Mesh;
use std::sync::Arc;

// Noche en la ciudad: casi negro azulado, acero y un amarillo que manda.
pub const FONDO: Color32 = Color32::from_rgb(8, 9, 14);
pub const PANEL: Color32 = Color32::from_rgb(16, 18, 26);
pub const PANEL2: Color32 = Color32::from_rgb(28, 31, 43);
pub const LINEA: Color32 = Color32::from_rgb(43, 47, 63);
pub const TEXTO: Color32 = Color32::from_rgb(242, 243, 248);
pub const SUAVE: Color32 = Color32::from_rgb(157, 163, 181);
pub const ACENTO: Color32 = Color32::from_rgb(255, 197, 36);
pub const ROJO: Color32 = Color32::from_rgb(255, 107, 107);
pub const VERDE: Color32 = Color32::from_rgb(74, 214, 150);
pub const ORO: Color32 = Color32::from_rgb(255, 169, 77);

pub fn fuerte(t: f32) -> FontId { FontId::new(t, FontFamily::Name("fuerte".into())) }
/// La letra de una capa de texto, lo más parecida posible a la que pondrá el motor.
pub fn letra(n: &str, t: f32) -> FontId { match n { "serif" | "cursiva" | "condensada" => FontId::new(t, FontFamily::Name(n.into())), "mono" => FontId::monospace(t), "fina" => normal(t), _ => fuerte(t) } }
pub fn normal(t: f32) -> FontId { FontId::proportional(t) }
pub fn rt(s: impl Into<String>, t: f32, c: Color32) -> RichText { RichText::new(s).size(t).color(c) }
pub fn rf(s: impl Into<String>, t: f32, c: Color32) -> RichText { RichText::new(s).font(fuerte(t)).color(c) }

pub fn estilo(ctx: &Context) {
    let mut f = FontDefinitions::default();
    let mut fam = vec![];
    let mut neg = vec![];
    for (n, archivo) in crate::sistema::letras() {
        if let Some(b) = archivo {
            f.font_data.insert(n.into(), Arc::new(FontData::from_owned(b)));
            match n { "neg" => neg.push(n.to_owned()), "mono" | "ico" | "serif" | "cursiva" | "condensada" => {} , _ => fam.push(n.to_owned()) }
        }
    }
    fam.extend(f.families.get(&FontFamily::Proportional).cloned().unwrap_or_default()); // en Linux, las que trae egui
    neg.extend(fam.iter().cloned());
    f.families.insert(FontFamily::Name("fuerte".into()), neg);
    if f.font_data.contains_key("mono") { f.families.insert(FontFamily::Monospace, vec!["mono".into(), "ui".into()]); }
    f.families.insert(FontFamily::Name("iconos".into()), if f.font_data.contains_key("ico") { vec!["ico".into()] } else { fam.clone() });
    for n in ["serif", "cursiva", "condensada"] { let mut l = if f.font_data.contains_key(n) { vec![n.to_owned()] } else { vec![] }; l.extend(fam.iter().cloned()); f.families.insert(FontFamily::Name(n.into()), l); }
    f.families.insert(FontFamily::Proportional, fam);
    ctx.set_fonts(f);
    ctx.set_theme(Theme::Dark);
    ctx.all_styles_mut(|s| {
        for (k, t) in [(TextStyle::Body, 13.5), (TextStyle::Button, 13.5), (TextStyle::Small, 12.0), (TextStyle::Heading, 19.0)] { s.text_styles.insert(k, normal(t)); }
        s.spacing.item_spacing = vec2(7.0, 6.0);
        s.spacing.button_padding = vec2(12.0, 6.0);
        s.spacing.interact_size.y = 28.0;
        s.spacing.scroll = style::ScrollStyle::floating();
        s.interaction.selectable_labels = false;
        let v = &mut s.visuals;
        v.panel_fill = FONDO;
        v.window_fill = PANEL;
        v.window_stroke = Stroke::new(1.0, LINEA);
        v.window_corner_radius = CornerRadius::same(12);
        v.menu_corner_radius = CornerRadius::same(9);
        v.extreme_bg_color = Color32::from_rgb(4, 5, 8);
        v.faint_bg_color = PANEL;
        v.override_text_color = None;
        v.selection.bg_fill = Color32::from_rgb(92, 72, 14);
        v.selection.stroke = Stroke::new(1.0, TEXTO);
        v.hyperlink_color = ACENTO;
        for (w, fondo, borde, letra) in [(&mut v.widgets.noninteractive, PANEL, LINEA, TEXTO), (&mut v.widgets.inactive, PANEL2, LINEA, TEXTO), (&mut v.widgets.hovered, PANEL2, ACENTO, TEXTO), (&mut v.widgets.active, LINEA, ACENTO, TEXTO), (&mut v.widgets.open, PANEL2, ACENTO, TEXTO)] {
            w.bg_fill = fondo; w.weak_bg_fill = fondo; w.bg_stroke = Stroke::new(1.0, borde); w.fg_stroke = Stroke::new(1.0, letra); w.corner_radius = CornerRadius::same(8); w.expansion = 0.0;
        }
    });
}

#[derive(Clone, Copy, PartialEq)]
pub enum Tono { Normal, Principal, Peligro, Plano }

pub fn boton(ui: &mut Ui, s: &str, t: Tono) -> Response {
    let b = match t {
        Tono::Normal => Button::new(rt(s, 13.5, TEXTO)),
        Tono::Principal => Button::new(rf(s, 13.5, FONDO)).fill(ACENTO).stroke(Stroke::new(1.0, ACENTO)),
        Tono::Peligro => Button::new(rt(s, 13.5, ROJO)),
        Tono::Plano => Button::new(rt(s, 13.0, SUAVE)).fill(Color32::TRANSPARENT).stroke(Stroke::NONE),
    };
    ui.add(b).on_hover_cursor(CursorIcon::PointingHand)
}

/// Mando con pasos. Un valor animado cae entre dos pasos: se enseña redondeado y solo cuenta como cambio si lo mueve la persona.
pub fn mando(ui: &mut Ui, v: f64, de: std::ops::RangeInclusive<f64>, paso: f64, unidad: &str, nombre: &str) -> Option<f64> {
    let antes = ((v / paso).round() * paso).clamp(*de.start(), *de.end());
    let mut x = antes;
    ui.add(Slider::new(&mut x, de).step_by(paso).suffix(unidad).text(nombre));
    ((x - antes).abs() > paso * 0.01).then_some(x)
}

/// Lo mismo sobre una variable; dice si la persona lo ha movido.
pub fn mueve(ui: &mut Ui, v: &mut f64, de: std::ops::RangeInclusive<f64>, paso: f64, unidad: &str, nombre: &str) -> bool { if let Some(x) = mando(ui, *v, de, paso, unidad, nombre) { *v = x; true } else { false } }

pub fn pestana(ui: &mut Ui, s: &str, on: bool) -> bool {
    let g = ui.painter().layout_no_wrap(s.into(), if on { fuerte(13.5) } else { normal(13.5) }, if on { TEXTO } else { SUAVE });
    let (r, resp) = ui.allocate_exact_size(vec2(g.size().x + 14.0, 32.0), Sense::click());
    let resp = resp.on_hover_cursor(CursorIcon::PointingHand);
    let c = if on || resp.hovered() { TEXTO } else { SUAVE };
    ui.painter().galley_with_override_text_color(r.center() - g.size() / 2.0, g, c);
    if on { ui.painter().rect_filled(Rect::from_min_max(pos2(r.left() + 5.0, r.bottom() - 2.0), pos2(r.right() - 5.0, r.bottom())), 1, ACENTO); }
    if resp.has_focus() { ui.painter().rect_stroke(r.shrink(2.0), 6, Stroke::new(1.5, ACENTO), StrokeKind::Inside); }
    resp.clicked()
}

pub fn iconos(t: f32) -> FontId { FontId::new(t, FontFamily::Name("iconos".into())) }

/// Botón del raíl izquierdo: icono y nombre. Devuelve su sitio y si se ha pulsado.
pub fn rail(ui: &mut Ui, icono: &str, s: &str, on: bool) -> (Rect, bool) {
    let (r, q) = ui.allocate_exact_size(vec2(64.0, 43.0), Sense::click());
    let c = if on { ACENTO } else if q.hovered() || q.has_focus() { TEXTO } else { SUAVE };
    if on { ui.painter().rect_filled(r, 10, PANEL2); } else if q.hovered() { ui.painter().rect_filled(r, 10, PANEL); }
    ui.painter().text(r.center_top() + vec2(0.0, 15.0), Align2::CENTER_CENTER, icono, iconos(16.0), c);
    ui.painter().text(r.center_bottom() - vec2(0.0, 9.0), Align2::CENTER_CENTER, s, normal(10.5), c);
    (r, q.on_hover_cursor(CursorIcon::PointingHand).clicked())
}

/// Botón cuadrado con icono.
pub fn icono(ui: &mut Ui, s: &str, ayuda: &str) -> bool {
    let (r, q) = ui.allocate_exact_size(vec2(30.0, 28.0), Sense::click());
    let on = ui.is_enabled();
    if on && (q.hovered() || q.has_focus()) { ui.painter().rect_filled(r, 7, PANEL2); }
    ui.painter().text(r.center(), Align2::CENTER_CENTER, s, iconos(15.0), if !on { LINEA } else if q.hovered() { TEXTO } else { SUAVE });
    q.on_hover_cursor(CursorIcon::PointingHand).on_hover_text(ayuda).clicked()
}

/// El botón grande de reproducir.
pub fn play(ui: &mut Ui, sonando: bool, espera: bool) -> bool {
    let (r, q) = ui.allocate_exact_size(vec2(38.0, 38.0), Sense::click());
    ui.painter().circle_filled(r.center(), if q.hovered() { 19.0 } else { 18.0 }, ACENTO);
    if espera { let t = ui.input(|i| i.time) as f32 * 5.0; let p: Vec<Pos2> = (0..=18).map(|i| { let a = t + i as f32 * 0.23; r.center() + vec2(a.cos(), a.sin()) * 9.0 }).collect(); ui.painter().add(Shape::line(p, Stroke::new(2.6, FONDO))); ui.ctx().request_repaint(); }
    else if sonando { for x in [-5.0, 2.0] { ui.painter().rect_filled(Rect::from_min_size(r.center() + vec2(x, -6.5), vec2(3.6, 13.0)), 1, FONDO); } }
    else { let c = r.center() + vec2(1.5, 0.0); ui.painter().add(Shape::convex_polygon(vec![c + vec2(-5.0, -7.5), c + vec2(8.0, 0.0), c + vec2(-5.0, 7.5)], FONDO, Stroke::NONE)); }
    q.on_hover_cursor(CursorIcon::PointingHand).on_hover_text("Reproducir o pausar (barra espaciadora)").clicked()
}

pub fn ficha(ui: &mut Ui, s: &str, c: Color32) {
    Frame::new().fill(c.gamma_multiply(0.16)).stroke(Stroke::new(1.0, c.gamma_multiply(0.8))).corner_radius(11).inner_margin(Margin::symmetric(9, 2)).show(ui, |ui| ui.label(rt(s, 12.0, TEXTO)));
}

pub fn barra(ui: &mut Ui, ancho: f32, alto: f32, v: f32, c: Color32) {
    let (r, _) = ui.allocate_exact_size(vec2(ancho, alto), Sense::hover());
    let k = (alto / 2.0) as u8;
    ui.painter().rect_filled(r, k, PANEL2);
    if v > 0.004 { ui.painter().rect_filled(Rect::from_min_size(r.min, vec2((ancho * v.min(1.0)).max(alto), alto)), k, c); }
}

pub fn corta(p: &Painter, s: &str, f: FontId, c: Color32, ancho: f32) -> Arc<Galley> {
    let mut j = text::LayoutJob::simple_singleline(s.into(), f, c);
    j.wrap = text::TextWrapping { max_width: ancho.max(1.0), max_rows: 1, break_anywhere: true, overflow_character: Some('…') };
    p.layout_job(j)
}

pub fn color_agente(a: &str) -> Color32 { match a { "guionista" => ORO, "diseno" => Color32::from_rgb(167, 120, 255), "sonido" => VERDE, "revisor" => Color32::from_rgb(255, 132, 190), "buscador" => Color32::from_rgb(120, 230, 210), "montaje" => Color32::from_rgb(255, 120, 90), "efectos" => Color32::from_rgb(214, 90, 240), "persona" => TEXTO, _ => Color32::from_rgb(96, 205, 255) } }
pub fn nombre_agente(a: &str) -> &str { match a { "guionista" => "Guionista", "diseno" => "Diseño", "sonido" => "Sonido", "revisor" => "Revisor", "buscador" => "Buscador", "montaje" => "Montaje", "efectos" => "Efectos", "persona" => "Tú", "director" => "Director", o => o } }

/// Puntero de un agente, con su nombre y lo que está escribiendo.
pub fn puntero(p: &Painter, en: Pos2, agente: &str, texto: &str, onda: Option<f32>, a: f32) {
    let c = color_agente(agente).gamma_multiply(a);
    if let Some(o) = onda { p.circle_stroke(en, 6.0 + 26.0 * o, Stroke::new(2.5 * (1.0 - o), c.gamma_multiply(1.0 - o))); }
    let pts = [(0.0, 0.0), (0.0, 19.0), (5.2, 14.6), (12.8, 14.2)].map(|(x, y)| en + vec2(x, y));
    p.add(Shape::convex_polygon(pts.iter().map(|q| *q + vec2(1.0, 2.0)).collect(), Color32::from_black_alpha((110.0 * a) as u8), Stroke::NONE));
    p.add(Shape::convex_polygon(pts.to_vec(), c, Stroke::new(1.2, Color32::WHITE.gamma_multiply(a))));
    let g = p.layout_no_wrap(nombre_agente(agente).into(), fuerte(11.5), FONDO);
    let borde = p.clip_rect().right();
    let r = Rect::from_min_size(en + vec2(13.0, 16.0), g.size() + vec2(14.0, 5.0));
    let r = r.translate(vec2((borde - 6.0 - r.right()).min(0.0), 0.0));
    p.rect_filled(r, 9, c);
    p.galley(r.min + vec2(7.0, 2.0), g, FONDO);
    if !texto.is_empty() {
        let g = p.layout(texto.into(), normal(12.5), TEXTO.gamma_multiply(a), 230.0);
        let q = Rect::from_min_size(pos2(r.left(), r.bottom() + 3.0), g.size() + vec2(16.0, 9.0));
        let q = q.translate(vec2((borde - 6.0 - q.right()).min(0.0), (p.clip_rect().bottom() - 6.0 - q.bottom()).min(0.0)));
        p.rect(q, 8, PANEL2.gamma_multiply(a), Stroke::new(1.0, c), StrokeKind::Inside);
        p.galley(q.min + vec2(8.0, 4.0), g, TEXTO);
    }
}

/// Fondo del inicio: luna, murciélagos y ciudad, dibujados una vez con formas propias.
pub fn ciudad(p: &Painter, r: Rect, murcielago: Option<TextureId>) {
    let mut m = Mesh::default();
    for (q, c) in [(r.left_top(), Color32::from_rgb(7, 8, 13)), (r.right_top(), Color32::from_rgb(11, 13, 21)), (r.right_bottom(), Color32::from_rgb(21, 23, 36)), (r.left_bottom(), Color32::from_rgb(15, 17, 27))] { m.colored_vertex(q, c); }
    m.add_triangle(0, 1, 2);
    m.add_triangle(0, 2, 3);
    p.add(m);
    let luna = pos2(r.right() - r.width() * 0.13, r.top() + 128.0);
    for i in (1..=9).rev() { p.circle_filled(luna, 52.0 + i as f32 * 17.0, Color32::from_rgba_unmultiplied(255, 214, 110, 5)); }
    p.circle_filled(luna, 52.0, Color32::from_rgb(226, 214, 178));
    for (x, y, k) in [(-16.0, -12.0, 11.0), (14.0, 9.0, 8.0), (-6.0, 20.0, 6.0), (22.0, -18.0, 5.0)] { p.circle_filled(luna + vec2(x, y), k, Color32::from_rgb(208, 195, 158)); }
    if let Some(t) = murcielago { for (x, y, w, a) in [(-34.0, 8.0, 86.0, -0.12f32), (-128.0, 58.0, 40.0, 0.16), (-176.0, 22.0, 25.0, -0.2)] { p.add(epaint::RectShape::filled(Rect::from_center_size(luna + vec2(x, y), vec2(w, w / 2.0)), 0, Color32::from_rgb(9, 10, 16)).with_texture(t, Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0))).with_angle(a)); } }
    let az = |n: u32| { let x = (n as f32 * 127.1 + 311.7).sin() * 43758.547; x - x.floor() };
    for (capa, color, alto) in [(0u32, Color32::from_rgb(18, 20, 32), 170.0f32), (1, Color32::from_rgb(10, 11, 18), 105.0)] {
        let (mut x, mut n) = (r.left() - 10.0, capa * 500);
        while x < r.right() {
            let (w, h) = (34.0 + az(n) * 62.0, alto * (0.45 + az(n + 1) * 0.62));
            let e = Rect::from_min_max(pos2(x, r.bottom() - h), pos2(x + w, r.bottom()));
            p.rect_filled(e, 0, color);
            match (az(n + 2) * 5.0) as u32 { // remates góticos
                0 => { p.add(Shape::convex_polygon(vec![pos2(e.center().x - w * 0.28, e.top()), pos2(e.center().x, e.top() - w * 0.75), pos2(e.center().x + w * 0.28, e.top())], color, Stroke::NONE)); }
                1 => { p.rect_filled(Rect::from_min_max(pos2(e.center().x - 1.5, e.top() - 26.0), pos2(e.center().x + 1.5, e.top())), 0, color); }
                2 => { p.rect_filled(Rect::from_min_max(pos2(x + w * 0.2, e.top() - 12.0), pos2(x + w * 0.8, e.top())), 0, color); }
                _ => {}
            }
            let (mut j, mut fy) = (0, e.top() + 9.0);
            while fy < r.bottom() - 8.0 { let mut fx = x + 7.0; while fx < x + w - 8.0 { j += 1; if az(n * 31 + j) > 0.86 { p.rect_filled(Rect::from_min_size(pos2(fx, fy), vec2(3.0, 5.0)), 0, Color32::from_rgba_unmultiplied(255, 197, 36, if capa == 0 { 70 } else { 130 })); } fx += 9.0; } fy += 12.0; }
            x += w + az(n + 3) * 5.0;
            n += 7;
        }
    }
}

pub fn dialogo(id: &str) -> Modal {
    Modal::new(Id::unique(id)).frame(Frame::new().fill(PANEL).stroke(Stroke::new(1.0, LINEA)).corner_radius(16).inner_margin(24))
}
