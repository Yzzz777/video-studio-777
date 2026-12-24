//! Biblioteca de la izquierda: escenas, fondos, efectos, imágenes libres y estilos.
use super::*;
use epaint::{Mesh, RectShape};

/// Nombre para personas de cada tipo de escena. Los que no estén salen con su identificador.
pub fn nombre_escena(t: &str) -> &str {
    match t { "perdidas" => "Se pierden", "aro" => "Aro de luz", "logo" => "Logo", "chat" => "Chat", "rueda" => "Rueda", "reloj" => "Reloj", "orbita" => "Órbita", "numero" => "Número", "bandas" => "Bandas", "particulas" => "Partículas", "terminal" => "Buscador", "enlace" => "Enlace", "voz" => "Sala de voz", "frase" => "Frase", "cierre" => "Cierre", "lienzo" => "Lienzo vacío",
        "lista" => "Lista", "comparacion" => "Antes y después", "cita" => "Cita", "cuenta" => "Cuenta atrás", "grafico" => "Gráfico", "texto3d" => "Texto 3D", "cubo" => "Cubo 3D", "bloques" => "Bloques", "mundo" => "Mundo", "ranking3d" => "Podio 3D", "carta" => "Carta 3D", o => o }
}
fn color_de(s: &str) -> Color32 { let n = s.bytes().fold(7u32, |a, b| a.wrapping_mul(31).wrapping_add(b as u32)); ecolor::Hsva::new((n % 360) as f32 / 360.0, 0.55, 0.62, 1.0).into() }

fn degrada(p: &Painter, r: Rect, a: Color32, b: Color32) { let mut m = Mesh::default(); m.colored_vertex(r.left_top(), a); m.colored_vertex(r.right_top(), a.lerp_to_gamma(b, 0.4)); m.colored_vertex(r.right_bottom(), b); m.colored_vertex(r.left_bottom(), a.lerp_to_gamma(b, 0.6)); m.add_triangle(0, 1, 2); m.add_triangle(0, 2, 3); p.add(m); }

pub type Op = (String, String, String, Color32, Option<TextureHandle>);

/// Cuadrícula de dos columnas con muestra de color, como la biblioteca de un editor.
fn cuadros(ui: &mut Ui, ops: &[Op], on: impl Fn(&str) -> bool) -> Option<String> {
    let mut sale = None;
    let w = (ui.available_width() - 14.0) / 2.0;
    for fila in ops.chunks(2) { ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 8.0; for (id, n, d, c, tx) in fila {
        let (r, q) = ui.allocate_exact_size(vec2(w, if tx.is_some() { 118.0 } else { 74.0 }), Sense::click());
        if !ui.is_rect_visible(r) { continue; }
        let s = Rect::from_min_size(r.min, vec2(w, r.height() - 22.0));
        let si = on(id);
        if let Some(t) = tx { let z = t.resolution_vec2(); let (a, b) = (z.x / z.y, s.width() / s.height()); let uv = if a > b { Rect::from_center_size(pos2(0.5, 0.5), vec2(b / a, 1.0)) } else { Rect::from_center_size(pos2(0.5, 0.5), vec2(1.0, a / b)) }; ui.painter().add(RectShape::filled(s, 7, if q.hovered() { Color32::WHITE } else { Color32::from_gray(222) }).with_texture(t.id(), uv)); }
        else { degrada(ui.painter(), s, *c, Color32::from_rgb(12, 13, 20).lerp_to_gamma(*c, 0.25)); }
        ui.painter().rect_stroke(s, 7, Stroke::new(if si { 2.0 } else { 1.0 }, if si || q.hovered() { ACENTO } else { LINEA }), StrokeKind::Inside);
        if si { ui.painter().circle_filled(s.right_top() + vec2(-11.0, 11.0), 7.5, ACENTO); ui.painter().text(s.right_top() + vec2(-11.0, 11.0), Align2::CENTER_CENTER, "✓", fuerte(10.0), FONDO); }
        let g = corta(ui.painter(), n, normal(12.0), if si { ACENTO } else { TEXTO }, w - 4.0);
        ui.painter().galley(pos2(r.left() + 2.0, s.bottom() + 3.0), g, TEXTO);
        let q = q.on_hover_cursor(CursorIcon::PointingHand);
        if (if d.is_empty() { q } else { q.on_hover_text(d) }).clicked() { sale = Some(id.clone()); }
    } }); }
    sale
}

impl Estudio {
    /// Foto de muestra que viene con la skill, dibujada por el propio motor.
    pub fn muestra(&mut self, k: &str, id: &str) -> Option<TextureHandle> {
        let n = format!("{k}-{id}");
        if let Some(t) = self.muestras.get(&n) { return t.clone(); }
        let t = std::fs::read(self.m.casa.skill.join("assets/muestras").join(format!("{n}.jpg"))).ok().and_then(|b| imagen(&b, 260)).map(|i| self.m.ctx.load_texture(&n, i, TextureOptions::LINEAR));
        self.muestras.insert(n, t.clone());
        t
    }
    fn opciones(&mut self, k: &str, si_no: &[(&str, &str)]) -> Vec<Op> {
        let l: Vec<(String, String, String)> = if self.info.l(k).is_empty() { si_no.iter().map(|(a, b)| (a.to_string(), b.to_string(), String::new())).collect() } else { self.info.l(k).iter().map(|x| (x.s("id").into(), x.s("nombre").into(), x.s("descripcion").into())).collect() };
        l.into_iter().map(|(a, b, c)| { let t = self.muestra(k, &a); let z = color_de(&a); (a, b, c, z, t) }).collect()
    }

    pub fn escenas_ui(&mut self, ui: &mut Ui) {
        let (mut ir, mut anade) = (None, None);
        if self.animado() && !self.trabajando() {
            ui.horizontal(|ui| { if boton(ui, if self.galeria { "‹ Volver" } else { "+ Añadir escena" }, if self.galeria { Tono::Plano } else { Tono::Principal }).clicked() { self.galeria = !self.galeria; } });
        } else { self.galeria = false; }
        ScrollArea::vertical().id_salt(("escenas", self.galeria)).auto_shrink(false).show(ui, |ui| {
            if self.galeria {
                let ids: Vec<String> = self.info["catalogo"].as_object().into_iter().flatten().map(|(k, _)| k.clone()).collect();
                let ops: Vec<Op> = ids.into_iter().map(|k| { let t = self.muestra("escenas", &k); (k.clone(), nombre_escena(&k).to_owned(), String::new(), color_de(&k), t) }).collect();
                anade = cuadros(ui, &ops, |_| false);
                return;
            }
            ui.spacing_mut().item_spacing.y = 3.0;
            for (i, (b, e)) in self.pist.escenas.iter().zip(escenas(&self.plan)).enumerate() {
                let (r, q) = ui.allocate_exact_size(vec2(ui.available_width(), 46.0), Sense::click());
                let on = i == self.sel && self.capa.is_none();
                if on && self.sel_vista != i { ui.scroll_to_rect(r, None); }
                if !ui.is_rect_visible(r) { continue; }
                let p = ui.painter();
                if on { p.rect(r, 9, PANEL2, Stroke::new(1.0, ACENTO), StrokeKind::Inside); } else if q.hovered() { p.rect_filled(r, 9, PANEL); }
                p.rect_filled(Rect::from_min_size(r.min + vec2(6.0, 8.0), vec2(3.0, 30.0)), 1, color_de(e.s("tipo")));
                p.text(r.left_center() + vec2(15.0, 0.0), Align2::LEFT_CENTER, reloj(b.a), normal(12.0), SUAVE);
                let g = corta(p, &b.nombre, fuerte(13.5), TEXTO, r.width() - 62.0);
                p.galley(r.min + vec2(52.0, 5.0), g, TEXTO);
                p.text(r.min + vec2(52.0, 25.0), Align2::LEFT_TOP, format!("{} · {:.1} s{}", if e.s("tipo").is_empty() { e.s("medio") } else { nombre_escena(e.s("tipo")) }, b.b - b.a, if e.s("locucion").is_empty() { "" } else { " · voz" }), normal(12.0), SUAVE);
                if q.on_hover_cursor(CursorIcon::PointingHand).clicked() { ir = Some((i, b.a)); }
            }
            self.sel_vista = self.sel;
            if self.pist.escenas.is_empty() { ui.add_space(10.0); ui.add(Label::new(rt("Este proyecto está vacío. Pide un vídeo en el chat, sube tus archivos en Medios o empieza tú.", 13.0, SUAVE)).wrap()); if !self.proyecto.is_empty() && boton(ui, "Empezar vídeo animado", Tono::Normal).clicked() { ir = Some((usize::MAX, 0.0)); } }
        });
        if let Some(t) = anade {
            let mut e = json!({"tipo": t, "dur": 3});
            for (c, d) in self.info["catalogo"][&t]["campos"].as_object().into_iter().flatten() { if d.b("obligatorio") { e[c] = Self::valor(d); } }
            let i = (self.sel + 1).min(self.pist.escenas.len());
            self.tocado = None;
            self.cambia(|p| if let Some(l) = p["motion"]["escenas"].as_array_mut() { l.insert(i, e); });
            self.sel = i; self.capa = None; self.galeria = false; self.der = Der::Props;
            self.t = self.pist.escenas.get(i).map_or(0.0, |b| b.a + 0.02); self.meta = self.t;
        }
        match ir { Some((usize::MAX, _)) => self.pide("nada", "draft", &["start"]), Some((i, a)) => { self.salta(a + 0.02); self.sel = i; self.capa = None; if self.der != Der::Chat { self.der = Der::Props; } } None => {} }
    }

    pub fn fondos_ui(&mut self, ui: &mut Ui) {
        if !self.animado() { ui.add(Label::new(rt("Los fondos son para vídeos animados.", 13.0, SUAVE)).wrap()); return; }
        ui.horizontal(|ui| { if pestana(ui, "Todo el vídeo", !self.fondo_escena) { self.fondo_escena = false; } if pestana(ui, "Esta escena", self.fondo_escena) { self.fondo_escena = true; } });
        let (i, solo) = (self.sel, self.fondo_escena);
        let actual = if solo { self.plan["motion"]["escenas"][i]["fondo"].clone() } else { self.plan["motion"]["fondo"].clone() };
        let ops = self.opciones("fondos", &[("aurora", "Aurora")]);
        let tipo = if actual.is_null() && !solo { "aurora".to_owned() } else { actual.s("tipo").to_owned() };
        let (mut nuevo, mut quita, mut medio) = (None, false, None);
        ScrollArea::vertical().id_salt("fondos").auto_shrink(false).show(ui, |ui| {
            if solo && !actual.is_null() && boton(ui, "Usar el fondo del vídeo", Tono::Plano).clicked() { quita = true; }
            nuevo = cuadros(ui, &ops, |k| k == tipo);
            if !tipo.is_empty() && !actual.is_null() { ui.add_space(4.0); let mut v = actual.get("intensidad").and_then(V::as_f64).unwrap_or(0.6) * 100.0; if ui.add(Slider::new(&mut v, 0.0..=100.0).step_by(1.0).suffix(" %").text("intensidad")).changed() { let mut f = actual.clone(); f["intensidad"] = json!(v / 100.0); medio = Some(f); } }
            if tipo == "foto" { ui.label(rt("Foto de fondo", 12.5, SUAVE)); let fotos: Vec<(String, String)> = self.vista.l("medios").iter().filter(|m| m.s("clase") == "imagen").map(|m| (m.s("id").into(), m.s("archivo").into())).collect(); for (id, n) in fotos { if ui.selectable_label(actual.s("medio") == id, n).clicked() { let mut f = actual.clone(); f["medio"] = json!(id); medio = Some(f); } } }
            ui.add_space(8.0);
            ui.label(rf("Colores", 14.0, TEXTO));
            let mut tema = self.plan["motion"]["tema"].clone();
            let mut cambio = false;
            for (k, n) in [("fondo", "Fondo"), ("a", "Color 1"), ("b", "Color 2"), ("clave", "Destacado")] { ui.horizontal(|ui| { let c = capas::color(tema.s(k), PANEL2); let mut rgb = [c.r(), c.g(), c.b()]; if ui.color_edit_button_srgb(&mut rgb).changed() { tema[k] = json!(format!("#{:02X}{:02X}{:02X}", rgb[0], rgb[1], rgb[2])); cambio = true; } ui.label(rt(n, 13.0, TEXTO)); }); }
            if cambio { self.cambia(|p| p["motion"]["tema"] = tema); }
        });
        let mut pon = medio;
        if let Some(k) = nuevo {
            let mut f = json!({"tipo": k, "intensidad": 0.6});
            if k == "foto" { match self.vista.l("medios").iter().find(|m| m.s("clase") == "imagen").map(|m| m.s("id").to_owned()) { Some(m) => f["medio"] = json!(m), None => { self.avisa("Sube antes una foto en Medios."); return; } } }
            pon = Some(f);
        }
        if quita { self.cambia(|p| if let Some(o) = p["motion"]["escenas"][i].as_object_mut() { o.remove("fondo"); }); }
        else if let Some(f) = pon { self.cambia(|p| if solo { p["motion"]["escenas"][i]["fondo"] = f; } else { p["motion"]["fondo"] = f; }); }
    }

    pub fn efectos_ui(&mut self, ui: &mut Ui) {
        if !self.animado() { ui.add(Label::new(rt("Los efectos son para vídeos animados.", 13.0, SUAVE)).wrap()); return; }
        ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 0.0; for (k, n) in [(0, "Transición"), (1, "Efectos"), (2, "Filtros")] { if pestana(ui, n, self.efecto_tab == k) { self.efecto_tab = k; } } });
        let i = self.sel;
        let e = escenas(&self.plan).get(i).cloned().unwrap_or(V::Null);
        let mut ac: Option<(u8, String)> = None;
        let c = self.plan["motion"]["color"].clone();
        let tab = self.efecto_tab;
        ScrollArea::vertical().id_salt(("efectos", tab)).auto_shrink(false).show(ui, |ui| match tab {
            0 => {
                ui.add(Label::new(rt(format!("Cómo entra la escena {}", i + 1), 12.5, SUAVE)).wrap());
                let actual = if e.s("transicion").is_empty() { "zoom" } else { e.s("transicion") };
                if let Some(k) = cuadros(ui, &self.opciones("transiciones", &[("zoom", "Zoom"), ("barrido", "Barrido"), ("apertura", "Apertura")]), |k| k == actual) { ac = Some((0, k)); }
                if boton(ui, "Variar en todo el vídeo", Tono::Normal).on_hover_text("Reparte transiciones distintas sin repetir seguidas").clicked() { ac = Some((1, String::new())); }
                let mut f = e.b("destello");
                if ui.checkbox(&mut f, "Flash al entrar").changed() { ac = Some((2, f.to_string())); }
            }
            1 => {
                ui.add(Label::new(rt(format!("Encima de la escena {}. Hasta tres a la vez", i + 1), 12.5, SUAVE)).wrap());
                let ops = self.opciones("efectos", &[]);
                if ops.is_empty() || self.info.l("efectos").is_empty() { ui.label(rt("No hay efectos disponibles.", 12.5, SUAVE)); return; }
                if let Some(k) = cuadros(ui, &ops, |k| e.l("efectos").iter().any(|x| x.as_str() == Some(k))) { ac = Some((3, k)); }
            }
            _ => {
                let ops: Vec<Op> = FILTROS.iter().enumerate().map(|(i, (n, _, k))| { let t = self.muestra("filtros", &i.to_string()); (n.to_string(), n.to_string(), String::new(), Color32::from_rgb(k[0], k[1], k[2]), t) }).collect();
                if let Some(k) = cuadros(ui, &ops, |n| FILTROS.iter().find(|f| f.0 == n).is_some_and(|f| ["brillo", "contraste", "saturacion", "temperatura"].iter().zip(f.1).all(|(a, b)| (c.n(a) - b).abs() < 0.005))) { ac = Some((4, k)); }
                ui.add(Label::new(rt("Ajusta el color a mano en Propiedades de la escena.", 12.0, SUAVE)).wrap());
            }
        });
        match ac {
            Some((0, k)) => self.cambia(|p| p["motion"]["escenas"][i]["transicion"] = json!(k)),
            Some((1, _)) => { let ids: Vec<String> = self.opciones("transiciones", &[("zoom", ""), ("barrido", ""), ("apertura", "")]).into_iter().map(|x| x.0).collect(); self.cambia(|p| if let Some(l) = p["motion"]["escenas"].as_array_mut() { for (n, e) in l.iter_mut().enumerate() { e["transicion"] = json!(ids[(n * 2 + n / ids.len()) % ids.len()]); } }); self.avisa("Transiciones repartidas por todo el vídeo."); }
            Some((2, f)) => self.cambia(|p| p["motion"]["escenas"][i]["destello"] = json!(f == "true")),
            Some((3, k)) => { let mut l: Vec<V> = e.l("efectos").to_vec(); if let Some(n) = l.iter().position(|x| x.as_str() == Some(&k)) { l.remove(n); } else if l.len() >= 3 { self.avisa("Tres efectos por escena como mucho. Quita uno antes."); return; } else { l.push(json!(k)); } self.cambia(|p| if l.is_empty() { if let Some(o) = p["motion"]["escenas"][i].as_object_mut() { o.remove("efectos"); } } else { p["motion"]["escenas"][i]["efectos"] = json!(l); }); }
            Some((_, k)) => { let v = FILTROS.iter().find(|f| f.0 == k).map_or([0.0; 4], |f| f.1); self.cambia(|p| if v.iter().all(|x| *x == 0.0) { if let Some(o) = p["motion"].as_object_mut() { o.remove("color"); } } else { p["motion"]["color"] = json!({"brillo": v[0], "contraste": v[1], "saturacion": v[2], "temperatura": v[3]}); }); }
            None => {}
        }
    }

    /// Imágenes de licencia libre de Openverse.
    pub fn buscar_ui(&mut self, ui: &mut Ui) {
        let mut va = false;
        ui.horizontal(|ui| { let r = ui.add(TextEdit::singleline(&mut self.busca).hint_text("ciudad de noche, gato…").desired_width(ui.available_width() - 66.0)); if r.lost_focus() && ui.input(|i| i.key_pressed(Key::Enter)) { va = true; } if boton(ui, "Buscar", Tono::Principal).clicked() { va = true; } });
        if va && !self.busca.trim().is_empty() && !self.buscando { self.buscando = true; self.hallazgos.clear(); let t = self.busca.trim().to_owned(); self.pide("busqueda", "search-images", &[&t]); }
        if self.buscando { ui.horizontal(|ui| { ui.spinner(); ui.label(rt("Buscando…", 12.5, SUAVE)); }); }
        let mut baja = None;
        let hs = self.hallazgos.clone();
        ScrollArea::vertical().id_salt("buscar").auto_shrink(false).show(ui, |ui| {
            if hs.is_empty() && !self.buscando { ui.add(Label::new(rt("Fotos e ilustraciones que puedes usar gratis, de Openverse. En inglés salen más resultados. Algunas piden citar a su autor: te dejo la cita preparada al exportar.", 12.5, SUAVE)).wrap()); }
            let w = (ui.available_width() - 14.0) / 2.0;
            for fila in hs.chunks(2) { ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 8.0; for x in fila {
                let (r, q) = ui.allocate_exact_size(vec2(w, w * 0.75 + 18.0), Sense::click());
                let c = Rect::from_min_size(r.min, vec2(w, w * 0.75));
                ui.painter().rect_filled(c, 8, PANEL);
                if let Some(t) = self.mini_ruta(x.s("id"), x.s("mini")) { let s = t.resolution_vec2(); let (a, b) = (s.x / s.y, c.width() / c.height()); let uv = if a > b { Rect::from_center_size(pos2(0.5, 0.5), vec2(b / a, 1.0)) } else { Rect::from_center_size(pos2(0.5, 0.5), vec2(1.0, a / b)) }; ui.painter().add(RectShape::filled(c, 8, Color32::WHITE).with_texture(t.id(), uv)); }
                ui.painter().rect_stroke(c, 8, Stroke::new(1.0, if q.hovered() { ACENTO } else { LINEA }), StrokeKind::Inside);
                let g = corta(ui.painter(), &format!("{} · {}", x.s("licencia"), x.s("titulo")), normal(11.0), SUAVE, w - 4.0);
                ui.painter().galley(pos2(r.left() + 2.0, c.bottom() + 2.0), g, SUAVE);
                if q.on_hover_cursor(CursorIcon::PointingHand).on_hover_text(format!("{}\nDe {} · {}\nClic para usarla", x.s("titulo"), x.s("autor"), x.s("licencia"))).clicked() { baja = Some(x.s("id").to_owned()); }
            } }); }
        });
        if let Some(id) = baja { self.avisa("Descargando la imagen…"); self.pide("imagen", "add-image", &[&id]); }
    }
    fn mini_ruta(&mut self, id: &str, ruta: &str) -> Option<TextureHandle> {
        let k = format!("b{id}");
        if let Some(t) = self.minis.get(&k) { return t.clone(); }
        let t = std::fs::read(self.raiz().join(ruta)).ok().and_then(|b| imagen(&b, 220)).map(|i| self.m.ctx.load_texture(&k, i, TextureOptions::LINEAR));
        self.minis.insert(k, t.clone());
        t
    }

    pub fn estilo_ui(&mut self, ui: &mut Ui) {
        let mut manda = None;
        ScrollArea::vertical().id_salt("estilo").auto_shrink(false).show(ui, |ui| {
            ui.set_width(ui.available_width() - 4.0);
            ui.add(Label::new(rt("La IA sigue tu estilo en cada vídeo, uses el modelo que uses.", 12.5, SUAVE)).wrap());
            let activo = self.info.s("activo").to_owned();
            let mut usa = None;
            for p in self.info.l("perfiles") {
                let (r, q) = ui.allocate_exact_size(vec2(ui.available_width(), 40.0), Sense::click());
                let on = p.s("id") == activo;
                ui.painter().rect(r, 9, if on || q.hovered() { PANEL2 } else { PANEL }, Stroke::new(1.0, if on { ACENTO } else { LINEA }), StrokeKind::Inside);
                for (n, k) in ["fondo", "a", "b", "clave"].iter().enumerate() { ui.painter().circle(r.left_center() + vec2(17.0 + n as f32 * 12.0, 0.0), 7.5, capas::color(p["tema"].s(k), PANEL2), Stroke::new(1.0, FONDO)); }
                ui.painter().galley(r.left_center() + vec2(70.0, -9.0), corta(ui.painter(), p.s("nombre"), fuerte(13.5), TEXTO, r.width() - 90.0), TEXTO);
                if q.on_hover_cursor(CursorIcon::PointingHand).on_hover_text(p.s("inspiracion")).clicked() && !on { usa = Some(p.clone()); }
            }
            if let Some(p) = usa { self.m.pide("estilo", vec!["profiles".into(), "use".into(), p.s("id").into()]); self.info["activo"] = p["id"].clone(); self.estilo = p; }
            ui.add_space(8.0);
            ui.label(rf("Enséñale un estilo", 14.0, TEXTO));
            ui.add(TextEdit::singleline(&mut self.canal).hint_text("Enlace de un canal de TikTok, YouTube…").desired_width(f32::INFINITY));
            ui.horizontal_wrapped(|ui| {
                if ui.add_enabled_ui(self.canal.trim().starts_with("http"), |ui| boton(ui, "Aprender del canal", Tono::Normal)).inner.on_hover_text("La IA mira la página pública y escribe el estilo").clicked() { manda = Some(format!("Mira este canal con mirar_canal: {} . Aprende su ritmo, tipografía, colores y recursos, y guárdalo como un estilo nuevo sin copiar sus frases, su marca ni sus composiciones. Si la página no deja verlo, dímelo y pídeme un vídeo de ejemplo.", self.canal.trim())); self.canal.clear(); }
                if boton(ui, "Aprender de un vídeo", Tono::Normal).on_hover_text("Elige un vídeo que te guste y la IA mira cómo está editado").clicked() { if let Some(f) = elige_archivos().first().cloned() { self.importa(&f); manda = Some(format!("Estudia el vídeo «{}» que acabo de subir y guarda un estilo nuevo con su ritmo, tipografía, colores y recursos, sin copiar sus frases ni su marca. Después cuéntame qué has aprendido.", f.rsplit(['\\', '/']).next().unwrap_or(""))); } }
            });
            if self.estilo.is_null() { return; }
            ui.add_space(6.0);
            for (k, tit, filas) in [("nombre", "Nombre", 1), ("inspiracion", "Inspiración: qué te gusta y de quién", 5), ("instrucciones", "Instrucciones para la IA", 6), ("firma", "Firma", 1)] {
                ui.label(rt(tit, 12.0, SUAVE));
                let mut t = self.estilo.s(k).to_owned();
                let e = if filas == 1 { TextEdit::singleline(&mut t) } else { TextEdit::multiline(&mut t).desired_rows(filas) };
                if ui.add(e.desired_width(f32::INFINITY)).changed() { self.estilo[k] = json!(t); }
            }
            ui.add(Label::new(rt("Al guardar se copian la voz, los subtítulos y los colores del vídeo abierto.", 12.0, SUAVE)).wrap());
            ui.horizontal_wrapped(|ui| { if boton(ui, "Guardar", Tono::Principal).clicked() { self.guarda_estilo(false); } if boton(ui, "Guardar como nuevo", Tono::Normal).clicked() { self.guarda_estilo(true); } });
        });
        if let Some(t) = manda { self.der = Der::Chat; self.texto = t; self.envia_luego = Some(Instant::now() + Duration::from_millis(1800)); }
    }
}

const FILTROS: [(&str, [f64; 4], [u8; 3]); 10] = [("Original", [0.0, 0.0, 0.0, 0.0], [120, 124, 140]), ("Gotham", [-0.1, 0.35, -0.45, -0.25], [62, 78, 104]), ("Cine", [-0.03, 0.22, -0.1, 0.18], [150, 112, 78]), ("Vívido", [0.04, 0.15, 0.45, 0.0], [214, 72, 128]), ("Cálido", [0.04, 0.05, 0.1, 0.5], [222, 142, 62]), ("Frío", [0.0, 0.08, 0.0, -0.5], [72, 142, 214]), ("Blanco y negro", [0.0, 0.2, -1.0, 0.0], [168, 168, 168]), ("Suave", [0.08, -0.25, -0.12, 0.1], [196, 176, 170]), ("Retro", [0.05, -0.12, -0.3, 0.35], [186, 140, 96]), ("Neón", [-0.04, 0.3, 0.6, -0.12], [150, 70, 230])];
