//! Barra superior, escenario, atajos y ventanas de exportar e instalar.
use super::*;

pub struct Exportar { nombre: String, carpeta: String, corto: u32, fps: u32, calidad: &'static str, mbps: f64, mas: Vec<String> }

impl Estudio {
    pub fn barra(&mut self, ui: &mut Ui) {
        ui.horizontal_centered(|ui| {
            if boton(ui, "‹ Inicio", Tono::Plano).clicked() { self.vuelve_inicio(); }
            if let Some(b) = &self.bicho { let (r, _) = ui.allocate_exact_size(vec2(38.0, 19.0), Sense::hover()); ui.painter().image(b.id(), r, Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), ACENTO); }
            ui.label(rf("777", 18.0, ACENTO));
            ui.label(rf(if self.vista.s("nombre").is_empty() { self.proyecto.as_str() } else { self.vista.s("nombre") }, 15.0, TEXTO));
            let mut ver = None;
            let nombre = if self.en_borrador { "Borrador".to_owned() } else if self.version.is_empty() { "Sin versiones".into() } else { self.version.clone() };
            ComboBox::from_id_salt("versiones").selected_text(nombre).width(130.0).show_ui(ui, |ui| {
                if self.en_borrador { let _ = ui.selectable_label(true, "Borrador"); }
                for p in self.vista.l("planes").iter().rev() { let n = p.s("nombre"); let t = format!("{n}   {}{}", reloj(p.n("duracion")), if p.b("aprobado") { "   ✓" } else { "" }); if ui.selectable_label(!self.en_borrador && n == self.version, t).clicked() { ver = Some(n.to_owned()); } }
            });
            if let Some(v) = ver { if self.en_borrador { self.avisa("Tu borrador sigue guardado: edita y pulsa Ctrl+Z para volver a él."); } self.elige_version(&v); self.para(); self.capa = None; self.modo = Modo::Nada; self.pide("vista", "view", &[]); }
            ui.add_enabled_ui(!self.atras.is_empty(), |ui| if icono(ui, "\u{E7A7}", "Deshacer (Ctrl+Z)") { self.deshaz(true); });
            ui.add_enabled_ui(!self.delante.is_empty(), |ui| if icono(ui, "\u{E7A6}", "Rehacer (Ctrl+Y)") { self.deshaz(false); });
            ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                if self.trabajando() { ui.label(rf(format!("{:.0} %", self.trabajo.n("progreso") * 100.0), 14.0, ACENTO)); barra(ui, 120.0, 7.0, self.trabajo.n("progreso") as f32, ACENTO); }
                else if !self.plan.is_null() {
                    let b = boton(ui, "Exportar", Tono::Principal);
                    self.sitios.insert("guardar".into(), b.rect);
                    if b.clicked() { self.abre_exportar(); }
                    if self.en_borrador {
                        if boton(ui, "Guardar", Tono::Normal).on_hover_text("Guarda una versión nueva; las anteriores se conservan (Ctrl+S)").clicked() { self.guarda_version(); }
                        if boton(ui, "Descartar", Tono::Plano).on_hover_text("Cierra el borrador y vuelve a la última versión").clicked() { if self.animado() { self.pide("nada", "draft", &["discard"]); } let v = self.version.clone(); self.elige_version(&v); }
                    } else if boton(ui, "Probar 12 s", Tono::Normal).on_hover_text("Dibuja un trozo con movimiento y sonido desde el cabezal").clicked() { self.prueba(); }
                }
                ui.add_space(8.0);
                let uso = 1.0 - self.ram.0 / self.ram.1.max(0.1);
                barra(ui, 56.0, 6.0, uso, if uso > 0.93 { ROJO } else { SUAVE });
                ui.label(rt(format!("{:.1} GB", self.ram.0), 12.0, SUAVE)).on_hover_text("Memoria libre del equipo");
                if icono(ui, "\u{E897}", "Atajos de teclado (?)") { self.ayuda = true; }
                if icono(ui, "\u{E943}", "Código y registro de agentes (C)") { self.cambia_taller(); }
                // quién está trabajando
                let mut q: Vec<&String> = self.cursores.keys().collect();
                q.sort();
                if !q.is_empty() && ui.available_width() > 190.0 {
                    ui.label(rt(if q.len() == 1 { "1 agente trabajando".to_owned() } else { format!("{} agentes trabajando", q.len()) }, 12.0, TEXTO));
                    let (r, _) = ui.allocate_exact_size(vec2(12.0 + q.len() as f32 * 12.0, 20.0), Sense::hover());
                    for (i, n) in q.iter().enumerate() { ui.painter().circle(r.left_center() + vec2(10.0 + i as f32 * 12.0, 0.0), 8.5, color_agente(n), Stroke::new(1.5, FONDO)); }
                }
            });
        });
    }

    fn abre_exportar(&mut self) {
        let videos = videos();
        let c = self.prefs.s("carpeta").to_owned();
        let carpeta = if std::path::Path::new(&c).is_dir() { c } else if videos.is_dir() { videos.to_string_lossy().into_owned() } else { self.raiz().join("salidas").to_string_lossy().into_owned() };
        let n = if self.vista.s("nombre").is_empty() { self.proyecto.clone() } else { self.vista.s("nombre").to_owned() };
        self.para();
        self.exporta = Some(Exportar { nombre: n, carpeta, corto: 1080, fps: self.fps() as u32, calidad: "final", mbps: 12.0, mas: vec![] });
    }
    /// Guarda si hace falta, deja constancia de tu visto bueno y exporta a tu carpeta.
    fn exporta_ya(&mut self, e: &Exportar) {
        self.prefs["carpeta"] = json!(e.carpeta);
        self.guarda_prefs();
        self.der = Der::Proceso;
        self.hecho_en = None;
        self.avisa("Preparando la exportación…");
        let (m, r, borr, anim, plan, v) = (self.m.clone(), self.ruta(), self.en_borrador, self.animado(), self.plan.clone(), self.version.clone());
        let (n, c, mas) = (e.nombre.trim().to_owned(), e.carpeta.clone(), e.mas.clone());
        let mut como = vec!["--to".to_owned(), c, "--short".into(), e.corto.to_string(), "--fps".into(), e.fps.to_string()];
        if e.calidad == "mbps" { como.extend(["--mbps".into(), format!("{}", e.mbps)]); } else { como.extend(["--quality".into(), e.calidad.into()]); }
        std::thread::spawn(move || {
            let fin = |que: &str, x: V| { let _ = m.tx.send(Msg::Hecho { que: que.into(), r: x }); m.ctx.request_repaint(); };
            let mut v = v;
            if borr {
                let x = if anim { m.corre(&["draft".into(), r.clone(), "commit".into()]) } else { let f = PathBuf::from(&r).join("vivo/montaje.json"); let _ = std::fs::create_dir_all(f.parent().unwrap()); let _ = escribe(&f, &plan); m.corre(&["plan".into(), r.clone(), f.to_string_lossy().into_owned()]) };
                if !x.b("ok") { return fin("trabajo", x); }
                v = x.s("plan").to_owned();
                fin("guardada", x);
            }
            let aprueba = |v: &str| m.corre(&["approve".into(), r.clone(), "--plan".into(), v.into(), "--direct".into(), "--note".into(), "Exportado por la persona desde la aplicación".into()]);
            let x = aprueba(&v);
            if !x.b("ok") { return fin("trabajo", x); }
            let mut a = vec!["export".to_owned(), r.clone(), "--plan".into(), v.clone(), "--name".into(), n];
            a.extend(como.clone());
            let x = m.corre(&a);
            if !x.b("ok") || mas.is_empty() { return fin("exportado", x); }
            // los demás formatos: una versión nueva por cada uno, y uno detrás de otro
            let Some(plan) = lee(&PathBuf::from(&r).join("planes").join(format!("{v}.json"))) else { return fin("exportado", x) };
            let mut otros = vec![];
            for f in &mas {
                let (mut p, j) = (plan.clone(), PathBuf::from(&r).join("vivo/formato.json"));
                p["preset"] = json!(f);
                if escribe(&j, &p).is_err() { continue; }
                let y = m.corre(&["plan".into(), r.clone(), j.to_string_lossy().into_owned()]);
                if y.b("ok") && aprueba(y.s("plan")).b("ok") { otros.push(y.s("plan").to_owned()); }
            }
            if otros.is_empty() { return fin("exportado", x); }
            let mut a = vec!["batch".to_owned(), r, "--plan".into()];
            a.extend(otros);
            a.extend(como);
            fin("exportado", m.corre(&a));
        });
    }

    /// El código y el registro caben al lado del vídeo solo si la ventana es ancha; el botón manda.
    pub fn taller(&self, ctx: &Context) -> bool { self.prefs.get("codigo").and_then(V::as_bool).unwrap_or(true) && ctx.content_rect().width() >= 1180.0 && !self.plan.is_null() }
    fn cambia_taller(&mut self) { let on = !self.prefs.get("codigo").and_then(V::as_bool).unwrap_or(true); self.prefs["codigo"] = json!(on); self.guarda_prefs(); if on && self.m.ctx.content_rect().width() < 1180.0 { self.avisa("Ensancha la ventana para ver el código junto al vídeo."); } }

    pub fn escenario(&mut self, ui: &mut Ui) {
        let tot = ui.available_rect_before_wrap();
        ui.painter().rect_filled(tot, 0, Color32::from_rgb(4, 5, 8));
        let mandos = 42.0;
        let (w, h) = self.formato();
        let hueco = Rect::from_min_max(tot.min + vec2(10.0, 9.0), tot.max - vec2(10.0, mandos + 3.0));
        let k = (hueco.width() / w).min(hueco.height() / h);
        let r = Rect::from_center_size(hueco.center(), vec2(w * k, h * k));
        self.sitios.insert("escenario".into(), r);
        let vivo = self.modo == Modo::Vivo && self.trabajando();
        let p = ui.painter().clone();
        p.rect_filled(r, 6, Color32::BLACK);
        if let Some(t) = &self.tex { if self.modo != Modo::Nada { let s = t.resolution_vec2(); let z = (r.width() / s.x).min(r.height() / s.y); p.image(t.id(), Rect::from_center_size(r.center(), s * z), Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), Color32::WHITE); } }
        else if self.modo != Modo::Foto || self.lista_capas().is_empty() { let g = p.layout("Aquí verás tu vídeo mientras se edita.".into(), normal(14.0), SUAVE, r.width() - 40.0); p.galley(r.center() - g.size() / 2.0, g, SUAVE); }
        let q = ui.interact(r, Id::unique("escenario"), Sense::click_and_drag());
        if self.modo == Modo::Foto { self.pinta_capas(ui, r); }
        let usado = self.toca_capas(ui, r, &q);
        self.pinta_guias(&p, r);
        p.rect_stroke(r.expand(1.5), 7, Stroke::new(if vivo { 2.0 } else { 1.0 }, if vivo { ACENTO } else { LINEA }), StrokeKind::Outside);
        let espera_r = self.pide_rapida.is_some();
        let sello = match self.modo { Modo::Vivo if vivo => if self.trabajo.s("estado") == "en pausa" { "En pausa" } else { "En directo" }, Modo::Video if self.original.is_some() => "Original", Modo::Video => { let r = self.video.as_ref().map_or(String::new(), |v| v.ruta.to_string_lossy().into_owned()); if r.contains("salidas") { "Vídeo terminado" } else if r.contains("rapida") { "Vista rápida" } else { "Prueba" } } _ if espera_r => "Preparando para reproducir…", Modo::Foto if self.foto_en_curso => "Dibujando la escena…", _ => "" };
        if !sello.is_empty() { let g = p.layout_no_wrap(sello.into(), fuerte(11.5), TEXTO); let q = Rect::from_min_size(r.min + vec2(9.0, 9.0), g.size() + vec2(if vivo { 28.0 } else { 16.0 }, 6.0)); p.rect_filled(q, 10, Color32::from_black_alpha(205)); if vivo { let a = 0.45 + 0.55 * (ui.input(|i| i.time) * 4.0).sin().abs() as f32; p.circle_filled(q.left_center() + vec2(11.0, 0.0), 4.0, ROJO.gamma_multiply(a)); ui.ctx().request_repaint_after(Duration::from_millis(60)); } p.galley(q.min + vec2(if vivo { 20.0 } else { 8.0 }, 3.0), g, TEXTO); }
        if q.clicked() && !usado { self.dale(); }
        let abajo = Rect::from_min_max(pos2(tot.left(), tot.bottom() - mandos), tot.max);
        let suena = self.video.as_ref().is_some_and(|v| v.suena());
        let espera = self.pide_rapida.is_some();
        ui.scope_builder(UiBuilder::new().max_rect(abajo).layout(Layout::left_to_right(Align::Center)), |ui| {
            ui.spacing_mut().item_spacing.x = 6.0;
            ui.add_space(12.0);
            ui.label(rt(if self.original.is_some() { "Original".to_owned() } else { format!("{} / {}", reloj(self.t), reloj(self.pist.dur)) }, 13.0, SUAVE));
            ui.add_space((abajo.center().x - 62.0 - ui.cursor().left()).max(0.0));
            if icono(ui, "\u{E892}", "Escena anterior") { let i = self.sel.saturating_sub(1); let i = if self.t > self.pist.escenas.get(self.sel).map_or(0.0, |b| b.a + 0.8) { self.sel } else { i }; if let Some(b) = self.pist.escenas.get(i) { let a = b.a + 0.02; self.salta(a); } }
            if play(ui, suena, espera) { self.dale(); }
            if icono(ui, "\u{E893}", "Escena siguiente") { if let Some(b) = self.pist.escenas.get(self.sel + 1) { let a = b.a + 0.02; self.salta(a); } }
            ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                ui.add_space(8.0);
                if icono(ui, if self.pleno { "\u{E73F}" } else { "\u{E740}" }, if self.pleno { "Salir de pantalla completa (Escape)" } else { "Pantalla completa (F11)" }) { self.pantalla(ui.ctx()); }
                if icono(ui, "\u{E80A}", ["Guías: ninguna. Clic para ver los tercios (G)", "Guías: tercios. Clic para ver lo que tapan TikTok, Reels y Shorts", "Guías: zonas que tapan los botones. Clic para ver los márgenes de los textos", "Guías: márgenes de los textos. Clic para quitarlas"][self.guias as usize]) { self.guias = (self.guias + 1) % 4; }
                let fs = self.info.l("formatos").to_vec();
                let act = self.plan.s("preset").to_owned();
                let corto = |n: &str| n.split(' ').find(|p| p.contains(':')).unwrap_or(n).to_owned();
                if self.animado() && !fs.is_empty() {
                    let mut pon = None;
                    ComboBox::from_id_salt("formato").selected_text(fs.iter().find(|f| f.s("id") == act).map_or("9:16".into(), |f| corto(f.s("nombre")))).width(58.0).show_ui(ui, |ui| for f in &fs { if ui.selectable_label(f.s("id") == act, f.s("nombre")).on_hover_text(f.s("para")).clicked() && f.s("id") != act { pon = Some(f.s("id").to_owned()); } });
                    if let Some(f) = pon { self.tocado = None; self.cambia(|p| p["preset"] = json!(f)); self.tex = None; self.foto_pedida = Some(Instant::now()); if !self.lista_capas().is_empty() { self.avisa("Formato cambiado. Revisa el sitio y el tamaño de tus capas."); } }
                }
            });
        });
    }
    /// Tamaño del vídeo según el formato elegido.
    pub fn formato(&self) -> (f32, f32) {
        let p = self.plan.s("preset");
        if let Some(f) = self.info.l("formatos").iter().find(|f| f.s("id") == p) { return (f.n("ancho") as f32, f.n("alto") as f32); }
        let v = self.ficha_version();
        if v.n("ancho") > 0.0 { (v.n("ancho") as f32, v.n("alto") as f32) } else { (1080.0, 1920.0) }
    }
    pub fn que_reproducir(&self) -> Option<(String, f64)> {
        if self.trabajando() || self.en_borrador { return None; }
        let v = self.ficha_version();
        let (pr, d) = (v.s("prueba").to_owned(), v.n("prueba_desde"));
        self.vista.l("archivos").iter().find(|f| f.s("tipo") == "salidas" && (f.s("plan") == self.version || f.s("ruta").contains(&format!("_{}_", self.version)))).map(|f| (f.s("ruta").to_owned(), 0.0)).or((!pr.is_empty()).then_some((pr, d)))
    }
    pub fn pantalla(&mut self, ctx: &Context) { self.pleno = !self.pleno; ctx.send_viewport_cmd(ViewportCommand::Fullscreen(self.pleno)); }

    pub fn atajos(&mut self, ctx: &Context) {
        let caen: Vec<String> = ctx.input(|i| i.raw.dropped_files.iter().map(|f| f.path().to_string_lossy().into_owned()).filter(|p| !p.is_empty()).collect());
        if !caen.is_empty() { if self.lugar == Lugar::Inicio { self.adjuntos.extend(caen); } else { for f in caen { self.importa(&f); } self.izq = Izq::Medios; } }
        if self.lugar == Lugar::Inicio { return; }
        if ctx.input(|i| i.key_pressed(Key::F11)) || self.pleno && ctx.input(|i| i.key_pressed(Key::Escape)) { self.pantalla(ctx); }
        if ctx.egui_wants_keyboard_input() || self.exporta.is_some() || self.cortes.is_some() || self.confirma.is_some() || self.ayuda || self.tira.is_some() { return; }
        let k = |k: Key, c: bool| ctx.input(|i| i.key_pressed(k) && i.modifiers.ctrl == c);
        if k(Key::Space, false) { self.dale(); }
        if k(Key::Z, true) { self.deshaz(true); }
        if k(Key::Y, true) { self.deshaz(false); }
        let (cop, peg) = ctx.input(|i| (i.events.iter().any(|e| matches!(e, Event::Copy)), i.events.iter().find_map(|e| if let Event::Paste(t) = e { Some(t.clone()) } else { None })));
        if cop { self.copia(ctx); }
        if let Some(t) = peg { self.pega(&t); }
        if k(Key::M, false) { self.marca_aqui(); }
        if k(Key::K, false) { self.clave_aqui(); }
        if k(Key::G, false) { self.guias = (self.guias + 1) % 4; }
        if k(Key::C, false) { self.cambia_taller(); }
        if k(Key::N, false) { self.iman = !self.iman; }
        if k(Key::E, true) && !self.plan.is_null() && !self.trabajando() { self.abre_exportar(); }
        if ctx.input(|i| i.events.iter().any(|e| matches!(e, Event::Text(t) if t == "?"))) { self.ayuda = true; }
        if k(Key::S, true) && self.en_borrador { self.guarda_version(); }
        if k(Key::S, false) { self.divide(); }
        if k(Key::D, true) { self.duplica(); }
        if k(Key::ArrowLeft, false) { self.salta(self.t - if ctx.input(|i| i.modifiers.shift) { 0.1 } else { 1.0 }); }
        if k(Key::ArrowRight, false) { self.salta(self.t + if ctx.input(|i| i.modifiers.shift) { 0.1 } else { 1.0 }); }
        if k(Key::Delete, false) || k(Key::Backspace, false) { self.borra(); }
        if k(Key::Escape, false) { self.capa = None; }
    }

    pub fn ventanas(&mut self, ctx: &Context) {
        self.dialogos_extra(ctx);
        self.cortes_ui(ctx);
        if let Some(mut e) = self.exporta.take() {
            let (mut fin, mut ya) = (false, false);
            let f = dialogo("exportar").show(ctx, |ui| {
                ui.set_width(460.0);
                ui.label(rf("Exportar vídeo", 20.0, TEXTO));
                ui.add_space(4.0);
                ui.label(rt("Nombre", 12.5, SUAVE));
                ui.add(TextEdit::singleline(&mut e.nombre).desired_width(f32::INFINITY).char_limit(80));
                ui.label(rt("Carpeta", 12.5, SUAVE));
                ui.horizontal(|ui| { let w = ui.available_width() - 100.0; ui.add_sized(vec2(w, 28.0), Label::new(rt(&e.carpeta, 13.0, TEXTO)).truncate()).on_hover_text(&e.carpeta); if boton(ui, "Cambiar", Tono::Normal).clicked() { if let Some(c) = elige_carpeta() { e.carpeta = c; } } });
                if self.animado() { ui.label(rt("Tamaño", 12.5, SUAVE)); ui.horizontal(|ui| for (k, n) in [(1080, "1080p"), (720, "720p, más rápido")] { if ui.selectable_label(e.corto == k, n).clicked() { e.corto = k; } }); }
                ui.label(rt("Fluidez", 12.5, SUAVE));
                ui.horizontal(|ui| for (k, n) in [(30, "30 fps"), (60, "60 fps, tarda el doble")] { if ui.selectable_label(e.fps == k, n).clicked() { e.fps = k; } });
                ui.label(rt("Calidad", 12.5, SUAVE));
                ui.horizontal(|ui| {
                    for (k, n) in [("ligera", "Ligera"), ("final", "Normal"), ("alta", "Alta"), ("mbps", "Bitrate")] { if ui.selectable_label(e.calidad == k, n).clicked() { e.calidad = k; } }
                    if e.calidad == "mbps" { ui.add(DragValue::new(&mut e.mbps).range(1.0..=80.0).speed(0.2).suffix(" Mbps").max_decimals(1)); }
                });
                if self.animado() {
                    ui.label(rt("También en", 12.5, SUAVE)).on_hover_text("Guarda una versión con cada formato y las exporta seguidas");
                    let yo = self.formato();
                    ui.horizontal_wrapped(|ui| for f in self.info.l("formatos").iter().filter(|f| f.s("id").ends_with("1080p30") && (f.n("ancho") as f32, f.n("alto") as f32) != yo) {
                        let on = e.mas.iter().any(|x| x == f.s("id"));
                        if ui.selectable_label(on, f.s("nombre")).on_hover_text(f.s("para")).clicked() { if on { e.mas.retain(|x| x != f.s("id")); } else { e.mas.push(f.s("id").into()); } }
                    });
                }
                let q = self.trabajo["resultado"].n("segundos") / self.trabajo["resultado"].n("duracion").max(1.0);
                ui.add_space(4.0);
                ui.add(Label::new(rt(if q > 1.0 && self.trabajo.s("tipo").starts_with("exp") { format!("La última vez, cada segundo de vídeo tardó {q:.0} en este equipo. Puedes seguir usando el ordenador.") } else { "Puedes seguir usando el ordenador mientras se exporta.".to_owned() }, 12.5, SUAVE)).wrap());
                if !self.en_borrador && self.ficha_version().s("prueba").is_empty() || self.en_borrador { ui.add(Label::new(rt("Todavía no has visto una prueba de esta versión con movimiento y sonido.", 12.5, ORO)).wrap()); }
                ui.add_space(6.0);
                ui.horizontal(|ui| {
                    if ui.add_enabled_ui(!e.nombre.trim().is_empty(), |ui| boton(ui, "Exportar", Tono::Principal)).inner.clicked() { ya = true; }
                    if boton(ui, "Cancelar", Tono::Normal).clicked() { fin = true; }
                });
            });
            if ya { self.exporta_ya(&e); } else if !fin && !f.should_close() { self.exporta = Some(e); }
        }
        if let Some(c) = self.hecho_en.clone() {
            let f = dialogo("hecho").show(ctx, |ui| {
                ui.set_width(430.0);
                ui.label(rf("Tu vídeo está listo", 20.0, TEXTO));
                ui.add(Label::new(rt(&c, 13.0, SUAVE)).wrap());
                ui.add_space(6.0);
                ui.horizontal(|ui| {
                    if boton(ui, "Abrir carpeta", Tono::Principal).clicked() { ensena(std::path::Path::new(&c)); self.hecho_en = None; }
                    if boton(ui, "Seguir editando", Tono::Normal).clicked() { self.hecho_en = None; }
                });
            });
            if f.should_close() { self.hecho_en = None; }
        }
        if let Some(id) = self.confirma.clone() {
            let r = self.recurso(&id).clone();
            let falta_motor = r.s("tipo") == "voz" && !self.recurso("motor-voz").b("instalado");
            let mut fin = false;
            dialogo("descarga").show(ctx, |ui| {
                ui.set_width(380.0);
                ui.label(rf(format!("¿Instalar {}?", r.s("titulo")), 17.0, TEXTO));
                ui.add(Label::new(rt(format!("Se descargan {} MB de su página oficial ({}) y se comprueba que el archivo es el correcto. Licencia: {}.{}", r.n("mb") + if falta_motor { self.recurso("motor-voz").n("mb") } else { 0.0 }, r.s("origen"), r.s("licencia"), if falta_motor { " Incluye el motor de voz." } else { "" }), 13.0, SUAVE)).wrap());
                ui.horizontal(|ui| {
                    if boton(ui, "Descargar e instalar", Tono::Principal).clicked() { let mut a = vec!["resources".to_owned(), "install".into()]; if falta_motor { a.push("motor-voz".into()); } a.push(id.clone()); self.m.pide("recurso", a); fin = true; }
                    if boton(ui, "Cancelar", Tono::Normal).clicked() { fin = true; }
                });
            });
            if fin { self.confirma = None; }
        }
        if let Some((s, t)) = &self.aviso {
            let e = t.elapsed().as_secs_f32();
            if e > 5.5 { self.aviso = None; } else {
                let a = (e / 0.18).min(1.0) * ((5.5 - e) / 0.4).clamp(0.0, 1.0);
                Area::new(Id::unique("aviso")).order(Order::Foreground).anchor(Align2::CENTER_BOTTOM, vec2(0.0, if self.lugar == Lugar::Inicio { -30.0 } else { -270.0 })).interactable(false).show(ctx, |ui| { ui.set_opacity(a); Frame::new().fill(PANEL2).stroke(Stroke::new(1.0, ACENTO)).corner_radius(10).inner_margin(Margin::symmetric(16, 9)).show(ui, |ui| { ui.set_max_width(560.0); ui.add(Label::new(rt(s, 13.5, TEXTO)).wrap()); }); });
                ctx.request_repaint_after(Duration::from_millis(if (0.2..5.0).contains(&e) { 250 } else { 16 }));
            }
        }
    }

    /// Órdenes que llegan de fuera por el MCP: solo mueven la ventana, nunca borran ni aprueban.
    pub fn manda(&mut self, o: &V) {
        self.m.ctx.send_viewport_cmd(ViewportCommand::Focus);
        let p = o.s("proyecto").to_owned();
        if !p.is_empty() && (p != self.proyecto || self.lugar == Lugar::Inicio) && self.m.casa.lista().contains(&p) { self.abre(&p); }
        match o.s("accion") {
            "inicio" => self.vuelve_inicio(),
            "ir_a" => { let t = o.n("segundo"); self.salta(t); }
            "reproducir" => if !self.video.as_ref().is_some_and(|v| v.suena()) { self.dale(); },
            "pausar" => if let Some(v) = &self.video { v.pausa(true); },
            "panel" => match o.s("panel") { "chat" => self.der = Der::Chat, "propiedades" => self.der = Der::Props, "proceso" => self.der = Der::Proceso, p => if let Some(i) = cursores::panel_de(p) { self.izq = i; } },
            _ => {}
        }
    }
}
