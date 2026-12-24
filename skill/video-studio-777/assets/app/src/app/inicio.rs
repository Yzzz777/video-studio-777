//! Pantalla de inicio: entrar con tu IA, pedir un vídeo y abrir proyectos.
use super::*;
use epaint::RectShape;

pub struct Tarjeta { pub id: String, pub nombre: String, pub detalle: String }

pub fn tarjetas(casa: &Casa) -> Vec<Tarjeta> {
    casa.lista().into_iter().map(|id| {
        let d = casa.proyectos.join(&id);
        let p = lee(&d.join("proyecto.json")).unwrap_or(V::Null);
        let n = std::fs::read_dir(d.join("planes")).map_or(0, |x| x.count());
        let v = std::fs::read_dir(d.join("salidas")).map_or(0, |x| x.flatten().filter(|f| f.path().extension().is_some_and(|e| e == "mp4")).count());
        let detalle = if v > 0 { format!("{v} exportado{}", if v == 1 { "" } else { "s" }) } else if n > 0 { format!("{n} versi{}", if n == 1 { "ón" } else { "ones" }) } else { "Vacío".into() };
        Tarjeta { nombre: if p.s("nombre").is_empty() { id.clone() } else { p.s("nombre").to_owned() }, id, detalle }
    }).collect()
}

/// Portada: un fotograma de la última hoja de prueba o la última escena dibujada.
fn portada(d: &std::path::Path) -> Option<ColorImage> {
    let hoja = std::fs::read_dir(d.join("pruebas")).ok().and_then(|x| x.flatten().map(|f| f.path()).filter(|p| p.extension().is_some_and(|e| e == "jpg")).max_by_key(|p| fecha(p)));
    if let Some(h) = hoja {
        let i = image::open(h).ok()?.to_rgb8();
        let (w, a) = ((i.width() - 12) / 4, (i.height() - 8) / 3);
        // de las doce, la que más color tiene: así no sale una negra
        let mejor = (0..12u32).max_by_key(|n| { let (x0, y0) = (n % 4 * (w + 4), n / 4 * (a + 4)); let mut s = 0u64; for y in (0..a).step_by(12) { for x in (0..w).step_by(12) { let p = i.get_pixel(x0 + x, y0 + y).0; s += (p[0].max(p[1]).max(p[2])) as u64; } } s })?;
        let c = image::imageops::crop_imm(&i, mejor % 4 * (w + 4), mejor / 4 * (a + 4), w, a).to_image();
        return Some(ColorImage::from_rgb([w as usize, a as usize], c.as_raw()));
    }
    imagen(&std::fs::read(d.join("vivo/foto1.jpg")).ok()?, 480)
}

impl Estudio {
    pub fn vuelve_inicio(&mut self) { self.para(); self.lugar = Lugar::Inicio; self.tarjetas = tarjetas(&self.m.casa); self.portadas.clear(); }

    fn pide_portada(&mut self, id: &str) -> Option<TextureHandle> {
        if let Some(t) = self.portadas.get(id) { return t.clone(); }
        self.portadas.insert(id.into(), None);
        let (tx, ctx, d, k) = (self.m.tx.clone(), self.m.ctx.clone(), self.m.casa.proyectos.join(id), format!("p:{id}"));
        std::thread::spawn(move || if let Some(i) = portada(&d) { let _ = tx.send(Msg::Textura(k, i)); ctx.request_repaint(); });
        None
    }
    fn dentro(&self) -> bool { self.cuentas.get(self.marca).is_some_and(|c| c.0) }

    /// Crea el proyecto, sube lo adjunto y deja a la IA trabajando.
    fn crea(&mut self, idea: String, con_ia: bool) {
        let nombre: String = { let l: Vec<&str> = idea.split_whitespace().filter(|p| p.chars().count() > 2 && !matches!(p.to_lowercase().as_str(), "hazme" | "haz" | "una" | "vídeo" | "video" | "para" | "sobre" | "que" | "los" | "las" | "del" | "con")).take(4).collect(); if l.is_empty() { "Vídeo".into() } else { l.join(" ") } };
        let mut id: String = nombre.to_lowercase().chars().map(|c| match c { 'á' => 'a', 'é' => 'e', 'í' => 'i', 'ó' => 'o', 'ú' | 'ü' => 'u', 'ñ' => 'n', c if c.is_ascii_alphanumeric() => c, _ => '-' }).collect();
        while id.contains("--") { id = id.replace("--", "-"); }
        let id = { let b = id.trim_matches('-').chars().take(32).collect::<String>(); let b = if b.is_empty() { "video".to_owned() } else { b }; let (mut x, mut n) = (b.clone(), 2); while self.m.casa.proyectos.join(&x).exists() { x = format!("{b}-{n}"); n += 1; } x };
        let (m, sube) = (self.m.clone(), std::mem::take(&mut self.adjuntos));
        self.avisa("Creando tu proyecto…");
        self.espera = con_ia.then_some(idea);
        std::thread::spawn(move || {
            let r = m.casa.proyectos.join(&id).to_string_lossy().into_owned();
            let mut x = m.corre(&["init".into(), r.clone(), "--name".into(), nombre]);
            if x.b("ok") && !sube.is_empty() { let mut a = vec!["import".to_owned(), r.clone()]; a.extend(sube); let y = m.corre(&a); if !y.b("ok") { let _ = m.tx.send(Msg::Hecho { que: "nada".into(), r: y }); } }
            if x.b("ok") { let _ = m.corre(&["draft".into(), r.clone(), "start".into()]); x["carpeta"] = json!(r); }
            let _ = m.tx.send(Msg::Hecho { que: "nuevo".into(), r: x });
            m.ctx.request_repaint();
        });
    }

    fn entrar_ui(&mut self, ui: &mut Ui) {
        let mut ac: Option<(&'static str, bool)> = None;
        ui.vertical_centered(|ui| {
            ui.add_space((ui.available_height() * 0.13).max(10.0));
            ui.label(rf("Edita vídeos hablando", 38.0, TEXTO));
            ui.add_space(2.0);
            ui.label(rt("Entra con la IA que uses. Editará contigo, y verás cada cambio en directo.", 15.5, SUAVE));
            ui.add_space(22.0);
            for x in &MARCAS {
                let c = self.cuentas.get(x.id).cloned();
                let (r, q) = ui.allocate_exact_size(vec2(430.0, 58.0), Sense::click());
                let on = q.hovered() || q.has_focus();
                ui.painter().rect(r, 12, if on { PANEL2 } else { PANEL }, Stroke::new(if x.id == "claude" { 1.6 } else { 1.0 }, if on || x.id == "claude" { ACENTO } else { LINEA }), StrokeKind::Inside);
                ui.painter().text(r.min + vec2(20.0, 9.0), Align2::LEFT_TOP, x.nombre, fuerte(16.0), TEXTO);
                let (s, k) = match &c { None => ("Comprobando…".to_owned(), SUAVE), Some((true, d)) if x.id == "claude" => (format!("Sesión iniciada · {d}"), VERDE), Some((true, _)) => ("Instalado · conexión experimental".into(), SUAVE), Some((false, d)) if d == "no instalado" => ("No está en este equipo".into(), SUAVE), Some((false, d)) if d == "buscando" => ("Buscándolo en tus discos…".into(), SUAVE), Some((false, d)) if d == "sin code" => ("Abre Claude y entra una vez en su pestaña Code".into(), ORO), _ => ("Sin sesión".into(), ORO) };
                ui.painter().text(r.min + vec2(20.0, 32.0), Align2::LEFT_TOP, s, normal(12.5), k);
                let fuera = c.as_ref().is_some_and(|c| c.1 == "no instalado" || c.1 == "sin code");
                let listo = c.as_ref().is_some_and(|c| c.0);
                let espera = c.as_ref().is_none_or(|c| c.1 == "buscando");
                ui.painter().text(r.right_center() - vec2(20.0, 0.0), Align2::RIGHT_CENTER, if espera { "" } else if fuera { "Cómo instalarlo" } else if listo { "Continuar" } else { "Iniciar sesión" }, fuerte(14.0), if listo { ACENTO } else { TEXTO });
                if q.on_hover_cursor(CursorIcon::PointingHand).clicked() && !espera { if fuera { ui.ctx().open_url(OpenUrl::new_tab(x.web)); } else { ac = Some((x.id, listo)); } }
                ui.add_space(3.0);
            }
            ui.add_space(8.0);
            ui.label(rt("El inicio de sesión lo hace el programa oficial de cada IA. Esta aplicación no ve ni guarda tus contraseñas.", 12.5, SUAVE));
            ui.add_space(6.0);
            if boton(ui, "Copiar conexión MCP", Tono::Plano).on_hover_text("Para añadirla tú en Claude u otra IA. Funciona en tu equipo, así que no tiene dirección web.").clicked() { ui.ctx().copy_text(ia::conexion(&self.m)); self.avisa("Conexión copiada. Pégasela a tu IA y pídele que la añada."); }
            if boton(ui, "Volver a buscar", Tono::Plano).on_hover_text("Si acabas de instalar tu IA o de entrar en ella").clicked() { self.cuentas.clear(); for x in &MARCAS { ia::rebusca(&self.m, x.id); } }
            if boton(ui, "Seguir sin IA", Tono::Plano).clicked() { self.prefs["sin_ia"] = json!(true); self.guarda_prefs(); }
        });
        if let Some((id, listo)) = ac {
            self.marca = id;
            self.prefs["marca"] = json!(id);
            if listo { self.prefs["entro"] = json!(true); self.guarda_prefs(); }
            else { match ia::entra(id) { Ok(()) => { self.avisa("Termina de entrar en la ventana que se ha abierto. Luego vuelve aquí."); self.mira_cuenta = Some(Instant::now()); } Err(e) => self.avisa(e) } }
        }
    }

    pub fn inicio(&mut self, ui: &mut Ui) {
        ciudad(ui.painter(), ui.ctx().content_rect(), self.bicho.as_ref().map(|t| t.id()));
        // mientras inicias sesión en la otra ventana, se comprueba solo
        if self.mira_cuenta.is_some_and(|t| t.elapsed() > Duration::from_secs(3)) { self.mira_cuenta = (!self.dentro()).then(Instant::now); ia::cuenta(&self.m, self.marca); }
        if self.mira_cuenta.is_some() { ui.ctx().request_repaint_after(Duration::from_secs(1)); }
        ui.horizontal(|ui| {
            ui.label(rf("VIDEO STUDIO", 16.0, TEXTO));
            ui.add_space(-3.0);
            ui.label(rf("777", 19.0, ACENTO));
            ui.add_space(8.0);
            ui.label(rt("! Yzzzzz", 12.5, SUAVE));
            if self.prefs.b("entro") || self.prefs.b("sin_ia") { ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                let (s, c) = match self.cuentas.get(self.marca) { Some((true, d)) if self.prefs.b("entro") => (format!("● {}{}", MARCAS.iter().find(|x| x.id == self.marca).map_or("", |x| x.nombre), if d == "instalado" { String::new() } else { format!(" · {d}") }), VERDE), None if self.prefs.b("entro") => ("Comprobando tu sesión…".to_owned(), SUAVE), _ => ("Iniciar sesión".to_owned(), ACENTO) };
                if ui.add(Button::new(rt(s, 13.0, c))).on_hover_text("Cambiar de IA o de cuenta").clicked() { self.prefs["entro"] = json!(false); self.prefs["sin_ia"] = json!(false); }
            }); }
        });
        if !self.prefs.b("entro") && !self.prefs.b("sin_ia") { self.entrar_ui(ui); return; }
        let ia = self.prefs.b("entro") && self.cuentas.get(self.marca).is_none_or(|c| c.0); // mientras comprueba, se fía de la última vez
        let (mut abre, mut usa) = (None, None);
        let mut hace: Option<(u8, String, String)> = None;
        ScrollArea::vertical().id_salt("inicio").auto_shrink(false).show(ui, |ui| {
            ui.vertical_centered(|ui| {
                ui.add_space((ui.available_height() * 0.07).max(8.0));
                ui.label(rf("¿Qué vídeo hacemos hoy?", 32.0, TEXTO));
                ui.add_space(12.0);
                Frame::new().fill(PANEL).stroke(Stroke::new(1.0, LINEA)).corner_radius(16).inner_margin(14).show(ui, |ui| {
                    ui.set_width(700.0);
                    ui.add(TextEdit::multiline(&mut self.idea).hint_text(if ia { "Cuéntamelo como a un editor: de qué va, cuánto dura, para dónde es…" } else { "Ponle nombre a tu vídeo" }).desired_rows(3).desired_width(f32::INFINITY).frame(Frame::NONE).font(normal(15.0)));
                    ui.horizontal(|ui| {
                        if boton(ui, "+ Fotos, vídeos o audio", Tono::Normal).clicked() { self.adjuntos.extend(elige_archivos()); }
                        let n = self.adjuntos.len();
                        if n > 0 { ui.label(rt(format!("{n} archivo{}", if n == 1 { "" } else { "s" }), 12.5, VERDE)).on_hover_text(self.adjuntos.iter().map(|a| a.rsplit(['\\', '/']).next().unwrap_or("")).collect::<Vec<_>>().join("\n")); if boton(ui, "×", Tono::Plano).clicked() { self.adjuntos.clear(); } }
                        ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                            if ia && ui.add_enabled_ui(!self.idea.trim().is_empty(), |ui| boton(ui, "Crear con IA", Tono::Principal)).inner.clicked() { let i = self.idea.trim().to_owned(); self.idea.clear(); self.crea(i, true); }
                            if boton(ui, if ia { "Empezar a mano" } else { "Crear proyecto" }, if ia { Tono::Normal } else { Tono::Principal }).clicked() { let i = self.idea.trim().to_owned(); self.idea.clear(); self.crea(i, false); }
                        });
                    });
                });
                if ia { ui.add_space(4.0); ui.horizontal(|ui| { ui.add_space(((ui.available_width() - 690.0) / 2.0).max(0.0)); for s in match self.prefs.s("uso") {
                    "youtube" => ["Una intro para mi canal", "Un vídeo de 60 segundos con 5 datos", "Un tutorial con voz"],
                    "juegos" => ["Los 3 mejores trucos de un juego", "Presenta mi mapa de bloques en 3D", "Novedades de mi juego en 30 segundos"],
                    "negocio" => ["Un anuncio con mis fotos y voz", "Antes y después de mi trabajo", "Presenta mi negocio en 20 segundos"],
                    _ => ["Presenta mi proyecto en 30 segundos", "Resume este vídeo para TikTok", "Un anuncio con mis fotos y voz"],
                } { if ui.add(Button::new(rt(s, 12.5, SUAVE)).corner_radius(14)).clicked() { self.idea = s.into(); } } }); }
            });
            ui.add_space(20.0);
            let total = ui.available_width();
            let ancho = 148.0f32;
            let n = ((total.min(1180.0) + 16.0) / (ancho + 16.0)).floor().max(1.0) as usize;
            let margen = ((total - (n as f32 * (ancho + 16.0) - 16.0)) / 2.0).max(0.0);
            let pl = self.plantillas.clone();
            if !pl.is_empty() {
                ui.horizontal(|ui| { ui.add_space(margen); ui.label(rf("Empieza con una plantilla", 17.0, TEXTO)); });
                ui.horizontal(|ui| { ui.add_space(margen); ScrollArea::horizontal().id_salt("fila_plantillas").max_width(total - margen * 2.0).show(ui, |ui| ui.horizontal(|ui| { ui.spacing_mut().item_spacing.x = 12.0; for p in &pl { if self.tarjeta_plantilla(ui, p, 106.0) { usa = Some(p.clone()); } } })); });
                ui.add_space(10.0);
            }
            ui.horizontal(|ui| { ui.add_space(margen); ui.label(rf("Tus proyectos", 17.0, TEXTO)); });
            if self.tarjetas.is_empty() { ui.horizontal(|ui| { ui.add_space(margen); ui.label(rt("Todavía no hay ninguno.", 13.0, SUAVE)); }); }
            let ts = std::mem::take(&mut self.tarjetas);
            for fila in ts.chunks(n) { ui.horizontal(|ui| {
                ui.add_space(margen);
                ui.spacing_mut().item_spacing.x = 16.0;
                for t in fila {
                    let (r, q) = ui.allocate_exact_size(vec2(ancho, ancho * 1.45 + 44.0), Sense::click());
                    if !ui.is_rect_visible(r) { continue; }
                    let c = Rect::from_min_size(r.min, vec2(ancho, ancho * 1.45));
                    let tx = self.pide_portada(&t.id);
                    let p = ui.painter();
                    p.rect_filled(c, 12, PANEL);
                    if let Some(x) = tx { let s = x.resolution_vec2(); let (a, b) = (s.x / s.y, c.width() / c.height()); let uv = if a > b { Rect::from_center_size(pos2(0.5, 0.5), vec2(b / a, 1.0)) } else { Rect::from_center_size(pos2(0.5, 0.45), vec2(1.0, a / b)) }; p.add(RectShape::filled(c, 12, Color32::WHITE).with_texture(x.id(), uv)); } else { p.text(c.center(), Align2::CENTER_CENTER, t.nombre.chars().next().unwrap_or('7').to_uppercase().to_string(), fuerte(44.0), LINEA); }
                    let on = q.hovered() || q.has_focus();
                    p.rect_stroke(c, 12, Stroke::new(if on { 2.0 } else { 1.0 }, if on { ACENTO } else { LINEA }), StrokeKind::Inside);
                    p.galley(pos2(r.left() + 2.0, c.bottom() + 6.0), corta(p, &t.nombre, fuerte(14.0), TEXTO, ancho - 4.0), TEXTO);
                    p.text(pos2(r.left() + 2.0, c.bottom() + 25.0), Align2::LEFT_TOP, &t.detalle, normal(12.0), SUAVE);
                    q.context_menu(|ui| { if ui.button("Abrir").clicked() { abre = Some(t.id.clone()); ui.close(); } if ui.button("Duplicar").clicked() { hace = Some((0, t.id.clone(), t.nombre.clone())); ui.close(); } if ui.button("Abrir su carpeta").clicked() { hace = Some((1, t.id.clone(), t.nombre.clone())); ui.close(); } if ui.button("Mover a la papelera").clicked() { hace = Some((2, t.id.clone(), t.nombre.clone())); ui.close(); } });
                    if q.on_hover_cursor(CursorIcon::PointingHand).on_hover_text("Clic derecho para duplicarlo o quitarlo").clicked() { abre = Some(t.id.clone()); }
                }
            }); ui.add_space(10.0); }
            self.tarjetas = ts;
        });
        match hace { Some((0, i, _)) => self.duplica_proyecto(&i), Some((1, i, _)) => { abre_carpeta(&self.m.casa.proyectos.join(i)); } Some((_, i, n)) => self.tira = Some((i, n)), None => {} }
        if let Some(p) = abre { self.abre(&p); }
        if let Some(t) = usa { let i = if self.idea.trim().is_empty() { t.s("nombre").to_owned() } else { self.idea.trim().to_owned() }; self.idea.clear(); self.crea(i, false); self.plantilla_nueva = Some(t); }
    }
}
