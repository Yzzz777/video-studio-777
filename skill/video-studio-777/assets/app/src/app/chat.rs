//! El chat con la IA: mensajes, equipo de agentes, pasos agrupados y acciones al terminar.
use super::*;

/// Texto con **negrita** y listas sencillas.
fn formato(ui: &mut Ui, s: &str) {
    for l in s.trim().lines() {
        let (sangria, l) = match l.trim_start() { x if x.starts_with("- ") || x.starts_with("* ") => (14.0, x[2..].to_owned()), x => (0.0, x.trim_start_matches('#').trim_start().to_owned()) };
        if l.is_empty() { ui.add_space(3.0); continue; }
        let mut j = text::LayoutJob::default();
        for (i, t) in l.split("**").enumerate() { j.append(&t.replace('`', ""), 0.0, TextFormat { line_height: Some(19.5), ..TextFormat::simple(if i % 2 == 1 { fuerte(13.5) } else { normal(13.5) }, TEXTO) }); }
        ui.horizontal_top(|ui| {
            ui.spacing_mut().item_spacing.x = 0.0;
            if sangria > 0.0 { let (r, _) = ui.allocate_exact_size(vec2(sangria, 19.5), Sense::hover()); ui.painter().circle_filled(r.left_center() + vec2(5.0, 0.0), 2.2, ACENTO); }
            j.wrap.max_width = ui.available_width();
            ui.add(Label::new(j).wrap().selectable(true));
        });
    }
}
fn ficha_agente(ui: &mut Ui, a: &str, lado: f32) -> Response {
    let (r, q) = ui.allocate_exact_size(vec2(lado, lado), Sense::hover());
    ui.painter().circle_filled(r.center(), lado / 2.0, color_agente(a));
    ui.painter().text(r.center(), Align2::CENTER_CENTER, nombre_agente(a).chars().next().unwrap_or('?'), fuerte(lado * 0.52), FONDO);
    q
}

impl Estudio {
    pub fn chat_ui(&mut self, ui: &mut Ui) {
        let info = MARCAS.iter().find(|x| x.id == self.marca).unwrap();
        ui.horizontal(|ui| {
            let mut cambia = None;
            ComboBox::from_id_salt("ia").selected_text(info.nombre).width(96.0).show_ui(ui, |ui| for x in &MARCAS { let d = self.cuentas.get(x.id).map_or("", |c| if c.1 == "no instalado" { "  (no instalado)" } else { "" }); if ui.selectable_label(x.id == self.marca, format!("{}{d}", x.nombre)).clicked() { cambia = Some(x.id); } });
            if let Some(i) = cambia { if i != self.marca { self.marca = i; self.sesion.clear(); self.charla = None; self.pensando = None; } ia::cuenta(&self.m, i); }
            if self.marca == "claude" {
                let m = if self.prefs.s("modelo").is_empty() { "best".to_owned() } else { self.prefs.s("modelo").to_owned() };
                let n = |m: &str| match m { "sonnet" => "Equilibrado", "haiku" => "Rápido", _ => "El mejor" };
                ComboBox::from_id_salt("modelo").selected_text(n(&m)).width(92.0).show_ui(ui, |ui| for (k, d) in [("best", "Siempre el mejor modelo de tu cuenta"), ("sonnet", "Gasta menos de tu suscripción"), ("haiku", "Para cambios sencillos")] { if ui.selectable_label(k == m, n(k)).on_hover_text(d).clicked() && k != m { self.prefs["modelo"] = json!(k); self.guarda_prefs(); self.charla = None; } });
            }
            let (c, t) = match self.cuentas.get(self.marca) { Some((true, d)) => (VERDE, if d == "instalado" { "Listo".to_owned() } else { format!("Sesión iniciada · {d}") }), Some((false, d)) => (ROJO, d.clone()), None => (SUAVE, "Comprobando…".into()) };
            let (r, q) = ui.allocate_exact_size(vec2(14.0, 28.0), Sense::hover());
            ui.painter().circle_filled(r.center(), 4.5, c);
            q.on_hover_text(t);
            ui.with_layout(Layout::right_to_left(Align::Center), |ui| if icono(ui, "\u{E70F}", "Empezar otra conversación") { self.chat.clear(); self.sesion.clear(); self.charla = None; self.pensando = None; self.antes_ia = None; self.abiertos.clear(); self.guarda_chat(); });
        });
        if let Some((false, d)) = self.cuentas.get(self.marca).cloned() {
            Frame::new().fill(PANEL2).corner_radius(10).inner_margin(10).show(ui, |ui| {
                ui.set_width(ui.available_width());
                ui.add(Label::new(rt(if d == "buscando" { "Buscando Claude en tus discos…".to_owned() } else if d == "sin code" { "Abre Claude, entra una vez en su pestaña Code y vuelve a comprobar.".to_owned() } else if d == "no instalado" { format!("{} no está en este equipo.", info.nombre) } else { format!("Inicia sesión en {} para pedirle cambios.", info.nombre) }, 13.0, TEXTO)).wrap());
                ui.horizontal(|ui| {
                    if d == "sin code" || d == "buscando" {} else if d == "no instalado" { if boton(ui, "Cómo instalarlo", Tono::Principal).clicked() { ui.ctx().open_url(OpenUrl::new_tab(info.web)); } }
                    else if boton(ui, "Iniciar sesión", Tono::Principal).on_hover_text("Abre el inicio de sesión oficial").clicked() { if let Err(e) = ia::entra(self.marca) { self.avisa(e); } }
                    if boton(ui, "Volver a comprobar", Tono::Plano).clicked() { self.cuentas.remove(self.marca); ia::rebusca(&self.m, info.id); }
                });
            });
        }
        if !info.probada { ui.label(rt("Conexión experimental: sin probar todavía con esta IA.", 11.5, ORO)); }

        // quién está trabajando ahora mismo
        if self.pensando.is_some() && !self.cursores.is_empty() {
            Frame::new().fill(PANEL).stroke(Stroke::new(1.0, LINEA)).corner_radius(12).inner_margin(Margin::symmetric(10, 6)).show(ui, |ui| {
                ui.set_width(ui.available_width());
                ui.horizontal(|ui| {
                    let mut q: Vec<String> = self.cursores.keys().cloned().collect();
                    q.sort();
                    ui.spacing_mut().item_spacing.x = 4.0;
                    for a in &q { ficha_agente(ui, a, 22.0).on_hover_text(nombre_agente(a)); }
                    ui.add_space(4.0);
                    ui.label(rt(if q.len() == 1 { "Trabajando en tu vídeo".to_owned() } else { format!("{} agentes trabajando a la vez", q.len()) }, 12.5, TEXTO));
                    ui.with_layout(Layout::right_to_left(Align::Center), |ui| ui.label(rt(self.pensando.map_or(String::new(), |p| reloj(p.elapsed().as_secs_f64())), 12.0, SUAVE)));
                });
            });
        }

        let alto = (ui.available_height() - if self.pensando.is_some() { 96.0 } else { 130.0 }).max(60.0);
        let chat = std::mem::take(&mut self.chat);
        let mut ac = 0;
        ScrollArea::vertical().id_salt("chat").auto_shrink(false).max_height(alto).stick_to_bottom(!chat.is_empty()).show(ui, |ui| {
            ui.set_width(ui.available_width() - 6.0);
            ui.spacing_mut().item_spacing.y = 8.0;
            if chat.is_empty() {
                ui.spacing_mut().item_spacing.y = 5.0;
                ui.vertical_centered(|ui| {
                    if let Some(t) = &self.bicho { ui.add(Image::new((t.id(), vec2(52.0, 26.0))).tint(ACENTO)); }
                    ui.label(rf("¿Qué hacemos con tu vídeo?", 17.0, TEXTO));
                    ui.add(Label::new(rt("Verás a la IA moverse por el editor mientras trabaja. Todo se puede deshacer.", 13.0, SUAVE)).wrap());
                });
                ui.add_space(4.0);
                for (i, s, d) in [("\u{E720}", "Ponle voz y subtítulos a este vídeo", "Escribe la locución y la cuadra con las escenas"), ("\u{E945}", "Haz el principio más rápido y con más impacto", "Cambia textos, efectos y transiciones"), ("\u{E721}", "Busca imágenes que encajen y ponlas", "De uso libre, con su cita"), ("\u{E790}", "Dale un estilo más oscuro, tipo Gotham", "Fondo, filtro y colores")] {
                    let (r, q) = ui.allocate_exact_size(vec2(ui.available_width(), 46.0), Sense::click());
                    ui.painter().rect(r, 11, if q.hovered() { PANEL2 } else { PANEL }, Stroke::new(1.0, if q.hovered() { ACENTO } else { LINEA }), StrokeKind::Inside);
                    ui.painter().text(r.left_center() + vec2(22.0, 0.0), Align2::CENTER_CENTER, i, iconos(16.0), ACENTO);
                    let w = r.width() - 52.0;
                    ui.painter().galley(r.min + vec2(42.0, 5.0), corta(ui.painter(), s, fuerte(13.0), TEXTO, w), TEXTO);
                    ui.painter().galley(r.min + vec2(42.0, 25.0), corta(ui.painter(), d, normal(11.5), SUAVE, w), SUAVE);
                    if q.on_hover_cursor(CursorIcon::PointingHand).clicked() { self.texto = s.into(); ac = 1; }
                }
            }
            let mut i = 0;
            while i < chat.len() {
                let b = &chat[i];
                match b.quien.as_str() {
                    "yo" => { ui.with_layout(Layout::right_to_left(Align::Min), |ui| { Frame::new().fill(Color32::from_rgb(62, 53, 22)).corner_radius(CornerRadius { nw: 14, ne: 14, sw: 14, se: 4 }).inner_margin(Margin::symmetric(12, 8)).show(ui, |ui| { ui.set_max_width(ui.available_width().min(268.0)); ui.with_layout(Layout::top_down(Align::Min), |ui| ui.add(Label::new(rt(&b.texto, 13.5, TEXTO)).wrap().selectable(true))); }); }); i += 1; }
                    "ia" => { ui.horizontal_top(|ui| { ui.spacing_mut().item_spacing.x = 9.0; ficha_agente(ui, "director", 24.0); ui.vertical(|ui| { ui.spacing_mut().item_spacing.y = 3.0; formato(ui, &b.texto); }); }); i += 1; }
                    "error" => { Frame::new().fill(ROJO.gamma_multiply(0.12)).stroke(Stroke::new(1.0, ROJO.gamma_multiply(0.6))).corner_radius(10).inner_margin(10).show(ui, |ui| { ui.set_width(ui.available_width()); ui.add(Label::new(rt(&b.texto, 13.0, TEXTO)).wrap().selectable(true)); }); i += 1; }
                    _ => {
                        let j = chat[i..].iter().position(|x| !x.quien.starts_with("paso:")).map_or(chat.len(), |k| i + k);
                        let pasos = &chat[i..j];
                        let (vivo, abierto) = (self.pensando.is_some() && j == chat.len(), self.abiertos.contains(&i));
                        Frame::new().fill(PANEL).stroke(Stroke::new(1.0, LINEA)).corner_radius(10).inner_margin(Margin::symmetric(10, 7)).show(ui, |ui| {
                            ui.set_width(ui.available_width());
                            ui.spacing_mut().item_spacing.y = 4.0;
                            let (r, q) = ui.allocate_exact_size(vec2(ui.available_width(), 20.0), Sense::click());
                            let mut quien: Vec<&str> = vec![];
                            for p in pasos { let a = p.quien.trim_start_matches("paso:"); if !quien.contains(&a) { quien.push(a); } }
                            for (n, a) in quien.iter().enumerate() { ui.painter().circle(r.left_center() + vec2(8.0 + n as f32 * 11.0, 0.0), 7.0, color_agente(a), Stroke::new(1.5, PANEL)); }
                            ui.painter().text(r.left_center() + vec2(14.0 + quien.len() as f32 * 11.0, 0.0), Align2::LEFT_CENTER, format!("{} paso{}", pasos.len(), if pasos.len() == 1 { "" } else { "s" }), fuerte(12.5), TEXTO);
                            ui.painter().text(r.right_center() - vec2(4.0, 0.0), Align2::RIGHT_CENTER, if abierto { "\u{E70E}" } else { "\u{E70D}" }, iconos(10.0), SUAVE);
                            if q.on_hover_cursor(CursorIcon::PointingHand).clicked() { if abierto { self.abiertos.remove(&i); } else { self.abiertos.insert(i); } }
                            let ver = if abierto { pasos } else { &pasos[pasos.len().saturating_sub(if vivo { 4 } else { 1 })..] };
                            for p in ver { let a = p.quien.trim_start_matches("paso:"); ui.horizontal_wrapped(|ui| { ui.spacing_mut().item_spacing.x = 5.0; ui.label(rf(nombre_agente(a), 12.0, color_agente(a))); ui.label(rt(&p.texto, 12.0, SUAVE)); }); }
                        });
                        i = j;
                    }
                }
            }
            if self.pensando.is_some() {
                let t = ui.input(|i| i.time) as f32;
                let (r, _) = ui.allocate_exact_size(vec2(46.0, 18.0), Sense::hover());
                for n in 0..3 { let a = 0.35 + 0.65 * ((t * 5.0 - n as f32 * 0.7).sin() * 0.5 + 0.5); ui.painter().circle_filled(r.left_center() + vec2(8.0 + n as f32 * 13.0, 0.0), 3.6, ACENTO.gamma_multiply(a)); }
                ui.ctx().request_repaint_after(Duration::from_millis(60));
            } else if self.antes_ia.as_ref().is_some_and(|a| *a != self.plan) && !chat.is_empty() {
                ui.horizontal_wrapped(|ui| {
                    if boton(ui, "Ver cómo queda", Tono::Normal).clicked() { ac = 2; }
                    if boton(ui, "Deshacer lo de la IA", Tono::Normal).on_hover_text("Vuelve a como estaba antes de tu último mensaje").clicked() { ac = 3; }
                    if boton(ui, "Guardar versión", Tono::Normal).clicked() { ac = 4; }
                });
            }
        });
        self.chat = chat;
        ui.add_space(4.0);
        if self.pensando.is_none() {
            ScrollArea::horizontal().id_salt("ideas").auto_shrink([false, true]).show(ui, |ui| ui.horizontal(|ui| {
                ui.spacing_mut().item_spacing.x = 6.0;
                for (n, s) in [("Más ritmo", "Dale más ritmo: planos más cortos y transiciones variadas."), ("Hazlo 3D", "Añade escenas con aspecto 3D donde encajen."), ("Sonidos", "Pon efectos de sonido en los golpes importantes, sin saturar."), ("Acorta a 30 s", "Déjalo en 30 segundos sin perder lo importante."), ("Mejora esta escena", "Mejora la escena que tengo seleccionada."), ("Revísalo", "Pide al revisor que mire todo el vídeo y arregla lo que encuentre.")] {
                    if ui.add(Button::new(rt(n, 12.0, SUAVE)).corner_radius(13).fill(PANEL)).on_hover_text(s).on_hover_cursor(CursorIcon::PointingHand).clicked() { self.texto = s.into(); ac = 1; }
                }
            }));
        }
        let mut manda = false;
        Frame::new().fill(PANEL).stroke(Stroke::new(1.0, if ui.memory(|m| m.has_focus(Id::unique("escribe"))) { ACENTO } else { LINEA })).corner_radius(14).inner_margin(Margin { left: 12, right: 8, top: 8, bottom: 6 }).show(ui, |ui| {
            ui.set_width(ui.available_width());
            let r = ui.add(TextEdit::multiline(&mut self.texto).id(Id::unique("escribe")).hint_text("Pide un cambio o cuéntame una idea…").desired_rows(2).desired_width(f32::INFINITY).frame(Frame::NONE).return_key(KeyboardShortcut::new(Modifiers::SHIFT, Key::Enter)));
            if ac == 1 { r.request_focus(); }
            if r.has_focus() && ui.input(|i| i.key_pressed(Key::Enter) && !i.modifiers.shift) { manda = true; }
            ui.horizontal(|ui| {
                if icono(ui, "\u{E710}", "Subir fotos, vídeos o audio para que la IA los use") { let fs = elige_archivos(); if !fs.is_empty() { let n: Vec<String> = fs.iter().map(|f| f.rsplit(['\\', '/']).next().unwrap_or("").to_owned()).collect(); for f in &fs { self.importa(f); } if !self.texto.is_empty() { self.texto.push('\n'); } self.texto.push_str(&format!("Usa lo que acabo de subir: {}. ", n.join(", "))); } }
                ui.label(rt(self.estilo.s("nombre"), 11.5, SUAVE)).on_hover_text("Estilo que sigue la IA. Cámbialo en el panel Estilo");
                ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                    let (r, q) = ui.allocate_exact_size(vec2(30.0, 30.0), Sense::click());
                    let para = self.pensando.is_some();
                    let puede = para || !self.texto.trim().is_empty();
                    ui.painter().circle_filled(r.center(), 15.0, if para { ROJO } else if puede { ACENTO } else { PANEL2 });
                    ui.painter().text(r.center(), Align2::CENTER_CENTER, if para { "\u{E71A}" } else { "\u{E74A}" }, iconos(12.0), if puede { FONDO } else { SUAVE });
                    if q.on_hover_cursor(CursorIcon::PointingHand).on_hover_text(if para { "Parar" } else { "Enviar (Intro)" }).clicked() { if para { ac = 5; } else { manda = true; } }
                });
            });
        });
        match ac {
            2 => { self.t = 0.0; self.meta = 0.0; self.para(); self.modo = Modo::Foto; self.dale(); }
            3 => if let Some(a) = self.antes_ia.take() { self.tocado = None; self.cambia(|p| *p = a); self.avisa("Vuelto a como estaba. Con Ctrl+Z lo recuperas."); },
            4 => self.guarda_version(),
            5 => { self.charla = None; self.pensando = None; self.chat.push(Burbuja { quien: "error".into(), texto: "Has parado a la IA. Lo que hizo sigue en el borrador.".into() }); self.guarda_chat(); }
            _ => {}
        }
        if manda { self.envia(); }
    }
}
