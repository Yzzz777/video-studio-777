//! Herramientas de editor: copiar y pegar, alinear, guías, marcadores, animaciones con un clic, curvas y atajos.
use super::*;
use super::capas::valor;

pub const ANIMACIONES: [(&str, &str); 9] = [("Flotar", "Sube y baja despacio"), ("Latido", "Crece y encoge con el ritmo"), ("Sacudida", "Tiembla al entrar"), ("Acercar", "Se acerca poco a poco"), ("Alejar", "Se aleja poco a poco"), ("Cruzar", "Pasa de un lado a otro"), ("Vuelta", "Da una vuelta entera"), ("Caer", "Cae desde arriba y rebota"), ("Quitar", "Deja la capa quieta")];

const ATAJOS: [(&str, &str); 20] = [("Espacio", "Reproducir o pausar"), ("← →", "Un segundo atrás o adelante"), ("Mayús + ← →", "Una décima"), ("S", "Dividir por el cabezal"), ("Ctrl + C, Ctrl + V", "Copiar y pegar escena o capa"), ("Ctrl + D", "Duplicar"), ("Supr", "Borrar lo elegido"), ("Ctrl + Z, Ctrl + Y", "Deshacer y rehacer"), ("Ctrl + S", "Guardar una versión"), ("M", "Poner o quitar un marcador"), ("K", "Fotograma clave en la capa"), ("G", "Guías y zonas seguras"), ("Ctrl + rueda", "Acercar la línea de tiempo"), ("Mayús al estirar", "Ajuste fino de duración"), ("Ctrl + E", "Exportar"), ("F11", "Pantalla completa"), ("Esc", "Soltar la selección"), ("?", "Ver esta lista"), ("C", "Mostrar u ocultar el código"), ("N", "Imán de la línea de tiempo")];

fn copia_carpeta(a: &std::path::Path, b: &std::path::Path) -> std::io::Result<()> {
    std::fs::create_dir_all(b)?;
    for f in std::fs::read_dir(a)?.flatten() {
        let (n, d) = (f.file_name(), b.join(f.file_name()));
        if matches!(n.to_str(), Some("cache" | "salidas" | "pruebas" | "chat.json" | "estado.json")) { continue; } // se rehacen solos
        if f.file_type()?.is_dir() { copia_carpeta(&f.path(), &d)?; } else { std::fs::copy(f.path(), d)?; }
    }
    Ok(())
}

impl Estudio {
    pub fn copia(&mut self, ctx: &Context) {
        let (k, v) = if let Some(i) = self.cual() { ("capa", self.lista_capas()[i].clone()) } else if let Some(e) = escenas(&self.plan).get(self.sel) { ("escena", e.clone()) } else { return };
        let n = titulo(&v);
        self.portapapeles = Some((format!("Video Studio 777: {n}"), k, self.proyecto.clone(), v));
        ctx.copy_text(format!("Video Studio 777: {n}")); // así Ctrl+V sabe que lo último copiado es nuestro
        self.avisa(if k == "capa" { "Capa copiada." } else { "Escena copiada." });
    }
    pub fn pega(&mut self, texto: &str) {
        if self.trabajando() || !self.animado() { return; }
        let t = self.t;
        match self.portapapeles.clone().filter(|p| p.0 == texto) {
            Some((_, "capa", de, mut c)) => {
                if !c.s("medio").is_empty() && de != self.proyecto { self.avisa("Esa capa usa un archivo de otro proyecto. Súbelo antes a este."); return; }
                let d = c.n("fin") - c.n("ini");
                if let Some(o) = c.as_object_mut() { o.remove("id"); }
                c["fin"] = json!(d);
                self.pon_capa(c, t, None);
            }
            Some((_, _, _, e)) => { let i = (self.sel + 1).min(self.pist.escenas.len()); self.tocado = None; self.cambia(|p| if let Some(l) = p["motion"]["escenas"].as_array_mut() { l.insert(i, e); }); self.sel = i; self.capa = None; }
            None => { let s: String = texto.trim().chars().take(120).collect(); if !s.is_empty() { self.pon_capa(json!({"tipo": "texto", "texto": s, "tam": 72, "fin": 3.0}), t, None); } } // texto copiado de otro sitio
        }
    }

    pub fn clave_aqui(&mut self) {
        let Some(i) = self.cual() else { self.avisa("Elige una capa para animarla."); return };
        let c = self.lista_capas()[i].clone();
        let t = self.t - c.n("ini");
        if t < 0.0 || t > c.n("fin") - c.n("ini") || c.s("tipo") == "audio" { return; }
        let mut q = json!({"t": (t * 100.0).round() / 100.0});
        for k in ["x", "y", "ancho", "giro", "opacidad"] { q[k] = json!((valor(&c, k, t) * 1000.0).round() / 1000.0); }
        if c.get("desenfoque").is_some() || c.l("claves").iter().any(|q| q.get("desenfoque").is_some()) { q["desenfoque"] = json!(valor(&c, "desenfoque", t).round()); }
        if let Some(a) = c.l("claves").iter().rev().find(|q| q.n("t") <= t && q["curva"].is_array()) { q["curva"] = a["curva"].clone(); } // al partir un tramo, los dos siguen con su curva
        self.cambia(|p| { let c = &mut p["motion"]["capas"][i]; if !c["claves"].is_array() { c["claves"] = json!([]); } if let Some(l) = c["claves"].as_array_mut() { l.retain(|x| (x.n("t") - t).abs() >= 0.08); l.push(q); l.sort_by(|a, b| a.n("t").total_cmp(&b.n("t"))); } });
    }

    /// Animación lista: escribe los fotogramas clave por ti y se pueden retocar después.
    pub fn anima(c: &mut V, cual: &str, bpm: f64) {
        let d = (c.n("fin") - c.n("ini")).max(0.2);
        let b = |k: &str| c.get(k).and_then(V::as_f64).unwrap_or(capas::base(k));
        let (y, w, g) = (b("y"), b("ancho"), b("giro"));
        let r = |v: f64| (v * 1000.0).round() / 1000.0;
        let paso = |p: f64| ((d / p).floor() as usize).clamp(1, 19);
        let l: Vec<V> = match cual {
            "Flotar" => (0..=paso((d / 18.0).max(0.9))).map(|i| json!({"t": r(i as f64 * (d / 18.0).max(0.9)), "y": r(y + if i % 2 == 0 { 0.0 } else { -0.022 })})).collect(),
            "Latido" => { let p = (30.0 / bpm).max(d / 18.0); (0..=paso(p)).map(|i| json!({"t": r(i as f64 * p), "ancho": r(w * if i % 2 == 0 { 1.0 } else { 1.08 })})).collect() }
            "Sacudida" => (0..=8).map(|i| json!({"t": r((i as f64 * 0.07).min(d)), "giro": r(g + [0.0, 5.0, -5.0, 4.0, -4.0, 2.5, -2.0, 1.0, 0.0][i])})).collect(),
            "Acercar" => vec![json!({"t": 0.0, "ancho": r(w)}), json!({"t": r(d), "ancho": r((w * 1.35).min(3.0))})],
            "Alejar" => vec![json!({"t": 0.0, "ancho": r((w * 1.35).min(3.0))}), json!({"t": r(d), "ancho": r(w)})],
            "Cruzar" => vec![json!({"t": 0.0, "x": -0.35}), json!({"t": r(d), "x": 1.35})],
            "Vuelta" => vec![json!({"t": 0.0, "giro": r(g)}), json!({"t": r(d.min(2.0)), "giro": r((g + 360.0).min(360.0))})],
            "Caer" => { let e = d.min(1.0); vec![json!({"t": 0.0, "y": -0.35}), json!({"t": r(e * 0.5), "y": r(y)}), json!({"t": r(e * 0.68), "y": r(y - 0.05)}), json!({"t": r(e * 0.85), "y": r(y)}), json!({"t": r(e * 0.93), "y": r(y - 0.012)}), json!({"t": r(e), "y": r(y)})] }
            _ => vec![],
        };
        if l.is_empty() { if let Some(o) = c.as_object_mut() { o.remove("claves"); } } else { c["claves"] = json!(l); }
        if matches!(cual, "Cruzar" | "Caer") { c["entrada"] = json!("ninguna"); }
    }

    /// Llevar la capa a un borde o al centro.
    pub fn alinea_ui(&mut self, ui: &mut Ui, c: &mut V, t: f64) {
        let texto = c.s("tipo") == "texto";
        if !c.b("cubre") {
            ui.horizontal(|ui| {
                ui.spacing_mut().item_spacing.x = 2.0;
                let w = if texto { 0.35 } else { valor(c, "ancho", t) / 2.0 + 0.05 };
                for (i, a, k, v) in [("\u{E8E4}", "A la izquierda", "x", w), ("\u{E8E3}", "Al centro", "x", 0.5), ("\u{E8E2}", "A la derecha", "x", 1.0 - w), ("\u{E74A}", "Arriba", "y", 0.2), ("\u{E738}", "En medio", "y", 0.5), ("\u{E74B}", "Abajo", "y", 0.72)] { if icono(ui, i, a) { Self::fija(c, k, v, t); } }
            });
        }
    }
    /// Animaciones con un clic y el valor de cada campo a lo largo de la capa.
    pub fn animacion_ui(&mut self, ui: &mut Ui, c: &mut V, t: f64) {
        let texto = c.s("tipo") == "texto";
        ui.add_space(4.0);
        let bpm = self.plan["motion"]["musica"].n("bpm").max(60.0);
        ui.horizontal_wrapped(|ui| { ui.spacing_mut().item_spacing = vec2(5.0, 5.0); for (n, a) in ANIMACIONES { if texto && matches!(n, "Latido" | "Acercar" | "Alejar") { continue; } if ui.add(Button::new(rt(n, 12.0, if n == "Quitar" { SUAVE } else { TEXTO })).corner_radius(12)).on_hover_text(a).on_hover_cursor(CursorIcon::PointingHand).clicked() { Self::anima(c, n, bpm); } } });
        ui.horizontal(|ui| { if boton(ui, "◆ Fotograma clave aquí", Tono::Normal).on_hover_text("Tecla K. Pon uno, mueve el cabezal, cambia la capa y se anima sola entre los dos").clicked() { self.clave_luego = true; } });
        if c.l("claves").is_empty() { return; }
        // curva: el valor de un campo a lo largo de la capa
        let campos = [("x", "Horizontal", ACENTO), ("y", "Vertical", VERDE), ("ancho", "Tamaño", Color32::from_rgb(96, 205, 255)), ("giro", "Giro", Color32::from_rgb(255, 132, 190)), ("opacidad", "Opacidad", SUAVE), ("desenfoque", "Desenfoque", Color32::from_rgb(190, 160, 255))];
        ui.horizontal_wrapped(|ui| { ui.spacing_mut().item_spacing.x = 4.0; for (k, n, col) in campos { if c.l("claves").iter().any(|q| q.get(k).is_some()) { if ui.selectable_label(self.curva == k, rt(n, 12.0, col)).clicked() { self.curva = k; } } } });
        if !c.l("claves").iter().any(|q| q.get(self.curva).is_some()) { if let Some(x) = campos.iter().find(|x| c.l("claves").iter().any(|q| q.get(x.0).is_some())) { self.curva = x.0; } }
        let (k, col) = (self.curva, campos.iter().find(|x| x.0 == self.curva).map_or(ACENTO, |x| x.2));
        let d = (c.n("fin") - c.n("ini")).max(0.1);
        let v: Vec<f64> = (0..=90).map(|i| valor(c, k, i as f64 / 90.0 * d)).collect();
        let (mut a, mut b) = v.iter().fold((f64::MAX, f64::MIN), |(a, b), x| (a.min(*x), b.max(*x)));
        let m = ((b - a) * 0.18).max(if matches!(k, "giro" | "desenfoque") { 5.0 } else { 0.03 });
        a -= m; b += m;
        let (r, q) = ui.allocate_exact_size(vec2(ui.available_width(), 96.0), Sense::click_and_drag());
        let p = ui.painter_at(r.expand(2.0));
        p.rect(r, 8, Color32::from_rgb(4, 5, 8), Stroke::new(1.0, LINEA), StrokeKind::Inside);
        for i in 1..4 { p.hline(r.x_range(), r.top() + r.height() * i as f32 / 4.0, Stroke::new(0.5, PANEL2)); }
        let en = |t: f64, v: f64| pos2(r.left() + (t / d) as f32 * r.width(), r.bottom() - ((v - a) / (b - a)) as f32 * r.height());
        p.add(Shape::line(v.iter().enumerate().map(|(i, x)| en(i as f64 / 90.0 * d, *x)).collect(), Stroke::new(2.0, col)));
        p.vline(en(t, a).x, r.y_range(), Stroke::new(1.0, TEXTO.gamma_multiply(0.7)));
        let raton = ui.input(|i| i.pointer.latest_pos()).unwrap_or_default();
        let puntos: Vec<(usize, Pos2)> = c.l("claves").iter().enumerate().filter_map(|(i, z)| Some((i, en(z.n("t"), z.get(k)?.as_f64()?)))).collect();
        if q.drag_started() { self.punto = puntos.iter().find(|x| x.1.distance(ui.input(|i| i.pointer.press_origin()).unwrap_or(raton)) < 11.0).map(|x| x.0); }
        for (i, x) in &puntos { let on = self.punto == Some(*i) || x.distance(raton) < 9.0; let s = if on { 6.5 } else { 5.0 }; p.add(Shape::convex_polygon(vec![*x - vec2(s, 0.0), *x - vec2(0.0, s), *x + vec2(s, 0.0), *x + vec2(0.0, s)], if on { Color32::WHITE } else { ORO }, Stroke::new(1.0, FONDO))); }
        if let Some(i) = self.punto { let (na, nb) = match k { "x" | "y" => (-0.5, 1.5), "ancho" => (0.03, 3.0), "giro" => (-360.0, 360.0), "desenfoque" => (0.0, 60.0), _ => (0.0, 1.0) }; let n = (a + ((r.bottom() - raton.y) / r.height()) as f64 * (b - a)).clamp(na, nb); if q.dragged() { c["claves"][i][k] = json!((n * 1000.0).round() / 1000.0); } if q.drag_stopped() { self.punto = None; } }
        else if q.clicked() { let x = c.n("ini") + ((raton.x - r.left()) / r.width()).clamp(0.0, 1.0) as f64 * d; self.t = x; self.meta = x; self.foto_pedida = Some(Instant::now()); }
        q.on_hover_text("Arrastra un punto para cambiar su valor. Haz clic para mover el cabezal");
        let mut fuera = None;
        ui.horizontal_wrapped(|ui| { ui.spacing_mut().item_spacing = vec2(4.0, 4.0); for (j, z) in c.l("claves").iter().enumerate() { let s = z.n("t"); if ui.add(Button::new(rt(format!("{s:.2} s  ×"), 11.5, if (s - t).abs() < 0.08 { ORO } else { SUAVE })).corner_radius(10)).on_hover_text("Quitar este fotograma clave").clicked() { fuera = Some(j); } } });
        if let Some(j) = fuera { if let Some(l) = c["claves"].as_array_mut() { l.remove(j); } if c.l("claves").is_empty() { if let Some(o) = c.as_object_mut() { o.remove("claves"); } } }
    }

    /// Tercios, centro y la zona que tapan los botones de TikTok, Reels y Shorts.
    pub fn pinta_guias(&self, p: &Painter, r: Rect) {
        if self.guias == 0 { return; }
        let l = Stroke::new(1.0, Color32::from_white_alpha(70));
        if self.guias == 1 { for i in 1..3 { let k = i as f32 / 3.0; p.vline(r.left() + r.width() * k, r.y_range(), l); p.hline(r.x_range(), r.top() + r.height() * k, l); } p.circle_stroke(r.center(), 4.0, l); return; }
        if self.guias == 3 { // márgenes de maqueta: donde empiezan y acaban los textos editoriales
            let (m, c) = (r.width().min(r.height()) * 84.0 / 1080.0, Stroke::new(1.0, ACENTO.gamma_multiply(0.55)));
            let q = Rect::from_min_max(r.min + vec2(m, r.height() * 0.1), r.max - vec2(m, r.height() * 0.14));
            p.rect_stroke(q, 0, c, StrokeKind::Inside);
            for i in 1..4 { p.vline(q.left() + q.width() * i as f32 / 4.0, q.y_range(), Stroke::new(1.0, ACENTO.gamma_multiply(0.2))); }
            for i in 1..12 { p.hline(q.x_range(), q.top() + q.height() * i as f32 / 12.0, Stroke::new(1.0, ACENTO.gamma_multiply(0.1))); }
            return;
        }
        let z = Color32::from_rgba_unmultiplied(255, 80, 80, 46);
        if r.height() > r.width() {
            let (arr, aba, der) = (r.height() * 0.07, r.height() * 0.17, r.width() * 0.13);
            for q in [Rect::from_min_size(r.min, vec2(r.width(), arr)), Rect::from_min_max(pos2(r.left(), r.bottom() - aba), r.max), Rect::from_min_max(pos2(r.right() - der, r.top() + r.height() * 0.45), pos2(r.right(), r.bottom() - aba))] { p.rect_filled(q, 0, z); }
        } else { let q = r.shrink2(vec2(r.width() * 0.05, r.height() * 0.05)); p.rect_stroke(q, 0, Stroke::new(1.0, Color32::from_rgb(255, 120, 120)), StrokeKind::Inside); }
    }

    // ---------- marcadores ----------
    pub fn lee_marcas(&mut self) { self.marcas = lee(&self.raiz().join("marcas.json")).and_then(|v| v.as_array().map(|l| l.iter().filter_map(V::as_f64).collect())).unwrap_or_default(); }
    pub fn marca_aqui(&mut self) {
        let t = (self.t * 20.0).round() / 20.0;
        if let Some(i) = self.marcas.iter().position(|m| (m - t).abs() < 0.15) { self.marcas.remove(i); } else if self.marcas.len() < 100 { self.marcas.push(t); self.marcas.sort_by(f64::total_cmp); }
        let _ = escribe(&self.raiz().join("marcas.json"), &json!(self.marcas));
    }

    // ---------- proyectos ----------
    pub fn duplica_proyecto(&mut self, id: &str) {
        let (m, de) = (self.m.clone(), self.m.casa.proyectos.join(id));
        let (mut n, mut x) = (2, format!("{id}-copia"));
        while self.m.casa.proyectos.join(&x).exists() { x = format!("{id}-copia-{n}"); n += 1; }
        self.avisa("Copiando el proyecto…");
        std::thread::spawn(move || {
            let a = m.casa.proyectos.join(&x);
            let r = copia_carpeta(&de, &a).and_then(|_| {
                let f = a.join("proyecto.json");
                let mut p = lee(&f).ok_or(std::io::Error::other("proyecto.json no se puede leer"))?;
                p["nombre"] = json!(format!("{} (copia)", p.s("nombre")));
                let (va, vb) = (de.to_string_lossy().into_owned(), a.to_string_lossy().into_owned());
                if let Some(o) = p["medios"].as_object_mut() { for (_, m) in o.iter_mut() { let r = m.s("ruta").replacen(&va, &vb, 1); m["ruta"] = json!(r); } } // sus fotos son ahora las copias
                p["pruebas"] = json!({});
                escribe(&f, &p)
            });
            let _ = m.tx.send(Msg::Hecho { que: "proyectos".into(), r: match r { Ok(()) => json!({"ok": true, "aviso": "Proyecto duplicado."}), Err(e) => json!({"ok": false, "error": format!("No se pudo duplicar: {e}")}) } });
            m.ctx.request_repaint();
        });
    }
    pub fn dialogos_extra(&mut self, ctx: &Context) {
        if let Some((id, n)) = self.tira.clone() {
            let mut fin = false;
            let f = dialogo("tirar").show(ctx, |ui| {
                ui.set_width(400.0);
                ui.label(rf(format!("¿Mover «{n}» a la papelera?"), 18.0, TEXTO));
                ui.add(Label::new(rt("Van también sus versiones, sus pruebas y los vídeos exportados que siguen dentro del proyecto. Puedes recuperarlo desde la papelera de Windows.", 13.0, SUAVE)).wrap());
                ui.add_space(6.0);
                ui.horizontal(|ui| { if boton(ui, "Mover a la papelera", Tono::Peligro).clicked() { fin = true; let ok = a_la_papelera(&self.m.casa.proyectos.join(&id)); self.avisa(if ok { "Está en la papelera." } else { "Windows no ha podido moverlo. Mira si hay algún archivo abierto." }); self.tarjetas = inicio::tarjetas(&self.m.casa); } if boton(ui, "Cancelar", Tono::Normal).clicked() { fin = true; } });
            });
            if fin || f.should_close() { self.tira = None; }
        }
        if self.ayuda {
            let f = dialogo("atajos").show(ctx, |ui| {
                ui.set_width(540.0);
                ui.label(rf("Atajos de teclado", 20.0, TEXTO));
                ui.add_space(4.0);
                ui.columns(2, |c| for (i, (k, n)) in ATAJOS.iter().enumerate() { let ui = &mut c[i % 2]; ui.horizontal(|ui| { Frame::new().fill(PANEL2).stroke(Stroke::new(1.0, LINEA)).corner_radius(6).inner_margin(Margin::symmetric(7, 2)).show(ui, |ui| ui.label(rf(*k, 11.5, TEXTO))); ui.add(Label::new(rt(*n, 12.5, SUAVE)).truncate()); }); });
                ui.add_space(6.0);
                if boton(ui, "Cerrar", Tono::Normal).clicked() { self.ayuda = false; }
            });
            if f.should_close() { self.ayuda = false; }
        }
    }
}
