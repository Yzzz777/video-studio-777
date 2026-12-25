//! Paneles laterales: escenas, archivos, voces, estilo, chat y proceso.
use super::*;

impl Estudio {
    pub fn archivos_ui(&mut self, ui: &mut Ui) {
        let mut ac: Option<(u8, String)> = None;
        ScrollArea::vertical().auto_shrink(false).show(ui, |ui| {
            if boton(ui, "Subir archivos", Tono::Principal).on_hover_text("También puedes arrastrarlo a la ventana").clicked() { ac = Some((0, String::new())); }
            for (k, tit, nada) in [("salidas", "Exportaciones", "Aparecerán aquí al exportar."), ("pruebas", "Pruebas", "Todavía no hay ninguna.")] {
                ui.add_space(8.0);
                ui.label(rf(tit, 14.0, TEXTO));
                let mut hay = false;
                for f in self.vista.l("archivos").iter().filter(|f| f.s("tipo") == k) {
                    hay = true;
                    let n = f.s("ruta").rsplit('/').next().unwrap_or("");
                    if ui.add(Button::new(rt(format!("{n}\n{:.1} MB", f.n("mb")), 12.5, TEXTO)).truncate().min_size(vec2(ui.available_width(), 0.0))).on_hover_text("Reproducir").clicked() { ac = Some((1, f.s("ruta").into())); }
                }
                if !hay { ui.label(rt(nada, 12.5, SUAVE)); }
            }
            ui.add_space(6.0);
            if boton(ui, "Abrir carpeta", Tono::Normal).clicked() { ac = Some((2, String::new())); }
            ui.add_space(8.0);
            ui.label(rf("Grabaciones", 14.0, TEXTO));
            for m in self.vista.l("medios").iter().filter(|m| m.s("clase") != "imagen") {
                let audio = m.s("clase") == "audio";
                ui.label(rt(format!("{}\n{} · {}", m.s("archivo"), m.s("tamano"), reloj(m.n("duracion"))), 12.5, SUAVE));
                if !m.b("existe") { ui.label(rt("Falta el original.", 12.5, ROJO)); continue; }
                ui.horizontal_wrapped(|ui| {
                    if boton(ui, "Proponer cortes", Tono::Normal).on_hover_text("Escucha lo que se dice y te propone ganchos, cortes y textos. Tú eliges").clicked() { ac = Some((5, m.s("id").into())); }
                    if !audio && boton(ui, "Quitar silencios", Tono::Normal).on_hover_text("Crea una versión sin pausas. El original no se toca").clicked() { ac = Some((3, m.s("id").into())); }
                    if boton(ui, "Transcribir", Tono::Normal).on_hover_text("Saca lo que se dice, para subtítulos. Se hace en tu equipo y tarda").clicked() { ac = Some((4, m.s("id").into())); }
                });
            }
        });
        match ac {
            Some((0, _)) => for f in elige_archivos() { self.importa(&f); },
            Some((1, r)) => { let d = self.vista.l("planes").iter().find(|p| p.s("prueba") == r).map_or(0.0, |p| p.n("prueba_desde")); if let Some(n) = self.vista.l("planes").iter().map(|p| p.s("nombre").to_owned()).find(|n| r.contains(&format!("{n}_"))) { if !self.en_borrador { self.elige_version(&n); } } self.reproduce(&r, d, true); }
            Some((2, _)) => { abre_carpeta(&self.raiz().join("salidas")); }
            Some((3, id)) => { self.avisa("Buscando silencios…"); let (m, r) = (self.m.clone(), self.ruta()); std::thread::spawn(move || { let a = m.corre(&["analyze".into(), r.clone(), id.clone()]); let x = if a.b("ok") { m.corre(&["propose".into(), r, id]) } else { a }; let _ = m.tx.send(Msg::Hecho { que: "guardada".into(), r: x }); m.ctx.request_repaint(); }); }
            Some((5, id)) => self.propone(&id, 60.0),
            Some((4, id)) => if self.recurso("subtitulos").b("instalado") { self.avisa("Transcribiendo en tu equipo. Puedes seguir usando la aplicación."); self.pide("analisis", "transcribe", &[&id]); } else { self.confirma = Some("subtitulos".into()); },
            _ => {}
        }
    }

    pub fn voces_ui(&mut self, ui: &mut Ui) {
        let (mut poner, mut oir, mut instala, mut ajusta) = (None, None, None, false);
        let voz = self.plan["motion"]["voz"].clone();
        ScrollArea::vertical().auto_shrink(false).show(ui, |ui| {
            if let Some(d) = &self.descarga { ui.label(rt(format!("Descargando {}: {:.0} %", d.s("titulo"), d.n("progreso") * 100.0), 12.5, TEXTO)); let w = ui.available_width(); barra(ui, w, 6.0, d.n("progreso") as f32, ACENTO); }
            ui.label(rt("Frase de prueba", 12.0, SUAVE));
            ui.add(TextEdit::singleline(&mut self.voz_prueba).desired_width(f32::INFINITY).char_limit(200));
            for r in self.info.l("recursos").iter().filter(|r| r.s("tipo") == "voz") {
                let quienes: Vec<Option<&str>> = if r.l("hablantes").is_empty() { vec![None] } else { r.l("hablantes").iter().map(|h| h.as_str()).collect() };
                for h in quienes {
                    let mia = voz.s("id") == r.s("id") && voz.s("hablante") == h.unwrap_or("") ;
                    Frame::new().fill(if mia { PANEL2 } else { PANEL }).stroke(Stroke::new(1.0, if mia { ACENTO } else { LINEA })).corner_radius(10).inner_margin(10).show(ui, |ui| {
                        ui.set_width(ui.available_width());
                        ui.label(rf(format!("{}{}", r.s("titulo"), h.map_or(String::new(), |h| format!(" ({h})"))), 13.5, TEXTO));
                        ui.label(rt(format!("Licencia {}{}", r.s("licencia"), if r.s("cita").is_empty() { "" } else { ". Hay que citarla al publicar" }), 11.5, SUAVE)).on_hover_text(if r.s("cita").is_empty() { "Uso libre" } else { r.s("cita") });
                        ui.horizontal(|ui| if r.b("instalado") {
                            if boton(ui, "Escuchar", Tono::Normal).clicked() { oir = Some((r.s("id").to_owned(), h.map(str::to_owned))); }
                            if mia { ui.label(rt("✓ En este vídeo", 12.5, VERDE)); } else if self.animado() && boton(ui, "Usar", Tono::Normal).clicked() { poner = Some((r.s("id").to_owned(), h.map(str::to_owned))); }
                        } else if boton(ui, &format!("Instalar, {} MB", r.n("mb")), Tono::Normal).clicked() { instala = Some(r.s("id").to_owned()); });
                    });
                }
            }
            if self.animado() {
                ui.add_space(8.0);
                if !voz.is_null() {
                    let (mut v, mut vol) = (voz.n("velocidad"), voz.n("volumen"));
                    let a = mueve(ui, &mut v, 0.7..=1.4, 0.05, "", "velocidad");
                    let b = mueve(ui, &mut vol, 0.3..=1.5, 0.05, "", "volumen");
                    if a || b { let (v, vol) = ((v * 100.0).round() / 100.0, (vol * 100.0).round() / 100.0); self.cambia(|p| { p["motion"]["voz"]["velocidad"] = json!(v); p["motion"]["voz"]["volumen"] = json!(vol); }); }
                    if boton(ui, "Cuadrar escenas con la voz", Tono::Normal).on_hover_text("Alarga las escenas donde la locución no quepa").clicked() { ajusta = true; }
                }
                self.subtitulos_ui(ui);
            }
        });
        if let Some((id, h)) = poner { self.cambia(|p| { let mut v = json!({"id": id, "velocidad": 1.0, "volumen": 1.0}); if let Some(h) = h { v["hablante"] = json!(h); } p["motion"]["voz"] = v; if p["motion"].get("subtitulos").is_none() { p["motion"]["subtitulos"] = json!({"estilo": "karaoke", "palabras": 3, "tam": 66, "posicion": "abajo"}); } }); }
        if let Some((id, h)) = oir { self.avisa("Preparando la voz…"); let t = self.voz_prueba.clone(); let mut a = vec![t.as_str(), "--voice", &id]; if let Some(h) = &h { a.extend(["--speaker", h]); } self.pide("voz", "say", &a); }
        if let Some(id) = instala { self.confirma = Some(id); }
        if ajusta { if self.en_borrador { self.avisa("Grabando la voz…"); self.pide("ajuste", "fit", &["--plan", "borrador"]); } else { self.avisa("Cambia algo primero: la voz se cuadra sobre un borrador."); } }
    }

    fn subtitulos_ui(&mut self, ui: &mut Ui) {
        ui.add_space(8.0);
        ui.label(rf("Subtítulos", 14.0, TEXTO));
        let s = self.plan["motion"]["subtitulos"].clone();
        let mut hay = !s.is_null();
        if ui.checkbox(&mut hay, "Mostrar en el vídeo").changed() { self.cambia(|p| if hay { p["motion"]["subtitulos"] = json!({"estilo": "karaoke", "palabras": 3, "tam": 66, "posicion": "abajo"}); } else if let Some(o) = p["motion"].as_object_mut() { o.remove("subtitulos"); }); return; }
        if s.is_null() { return; }
        let mut n = s.clone();
        ui.horizontal_wrapped(|ui| for (k, ops) in [("estilo", ["karaoke", "caja", "limpio"]), ("posicion", ["abajo", "centro", "arriba"])] {
            let v = s.s(k).to_owned();
            ComboBox::from_id_salt(k).selected_text(v.clone()).width(96.0).show_ui(ui, |ui| for o in ops { if ui.selectable_label(v == o, o).clicked() { n[k] = json!(o); } });
        });
        let (mut p, mut t) = (s.n("palabras") as i32, s.n("tam") as i32);
        if ui.add(Slider::new(&mut p, 1..=8).text("palabras")).changed() { n["palabras"] = json!(p); }
        if ui.add(Slider::new(&mut t, 36..=120).text("tamaño")).changed() { n["tam"] = json!(t); }
        if n != s { self.cambia(|p| p["motion"]["subtitulos"] = n); }
    }

    pub fn guarda_estilo(&mut self, nuevo: bool) {
        for k in ["voz", "subtitulos", "tema"] { let v = self.plan["motion"][k].clone(); if !v.is_null() { self.estilo[k] = v; } }
        if nuevo { let base: String = self.estilo.s("nombre").to_lowercase().chars().map(|c| if c.is_ascii_alphanumeric() { c } else { '-' }).take(24).collect(); let mut id = base.trim_matches('-').to_owned(); if id.is_empty() { id = "estilo".into(); } let usados: Vec<&str> = self.info.l("perfiles").iter().map(|p| p.s("id")).collect(); let raiz = id.clone(); let mut n = 2; while usados.contains(&id.as_str()) { id = format!("{raiz}-{n}"); n += 1; } self.estilo["id"] = json!(id); }
        let f = std::env::temp_dir().join("vs777-estilo.json");
        if escribe(&f, &self.estilo).is_ok() { let (m, f, id) = (self.m.clone(), f.to_string_lossy().into_owned(), self.estilo.s("id").to_owned()); std::thread::spawn(move || { let mut r = m.corre(&["profiles".into(), "save".into(), f]); if r.b("ok") { r = m.corre(&["profiles".into(), "use".into(), id]); } let _ = m.tx.send(Msg::Hecho { que: "estilo".into(), r }); m.ctx.request_repaint(); }); }
    }

    pub fn valor(tipo: &V) -> V {
        let r = tipo.l("regla");
        match r.first().and_then(V::as_str).unwrap_or("") {
            "numero" => r[1].clone(), "opcion" => r[1].clone(),
            "lista" => json!((1..=r[1].as_u64().unwrap_or(1)).map(|i| format!("Texto {i}")).collect::<Vec<_>>()),
            "datos" => json!([{"nombre": "Uno", "valor": 40}, {"nombre": "Dos", "valor": 75}, {"nombre": "Tres", "valor": 100}]),
            "iconos" => json!([{"icono": "voz", "nombre": "Uno"}, {"icono": "lupa", "nombre": "Dos"}, {"icono": "escudo", "nombre": "Tres"}]),
            _ => json!("Texto"),
        }
    }

    pub fn escena_ui(&mut self, ui: &mut Ui) {
        let Some(orig) = escenas(&self.plan).get(self.sel).cloned() else { ui.label(rt("Elige una escena en la línea de tiempo.", 13.0, SUAVE)); return };
        let (mut e, n) = (orig.clone(), self.sel);
        let mut quita = false;
        ui.horizontal(|ui| {
            ui.label(rf(format!("Escena {}", n + 1), 17.0, TEXTO));
            ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                if self.pist.escenas.len() > 1 && boton(ui, "Quitar", Tono::Peligro).clicked() { quita = true; }
                if boton(ui, "Duplicar", Tono::Plano).clicked() { let c = orig.clone(); let anim = self.animado(); self.cambia(|p| if let Some(l) = if anim { p["motion"]["escenas"].as_array_mut() } else { p["segmentos"].as_array_mut() } { l.insert(n + 1, c); }); }
            });
        });
        ScrollArea::vertical().id_salt("escena").auto_shrink(false).show(ui, |ui| {
            ui.set_width(ui.available_width() - 6.0);
            if !self.animado() {
                for k in ["inicio", "fin"] { let mut v = e.n(k); ui.horizontal(|ui| { ui.label(rt(k, 12.5, SUAVE)); if ui.add(DragValue::new(&mut v).speed(0.05).suffix(" s").max_decimals(2)).changed() { e[k] = json!(v.max(0.0)); } }); }
                let mut t = e.s("motivo").to_owned();
                ui.label(rt("nota", 12.5, SUAVE));
                if ui.add(TextEdit::singleline(&mut t).desired_width(f32::INFINITY)).changed() { e["motivo"] = json!(t); }
                return;
            }
            let cat = self.info["catalogo"].clone();
            let tipo = e.s("tipo").to_owned();
            ui.horizontal(|ui| {
                ComboBox::from_id_salt("tipo").selected_text(galeria::nombre_escena(&tipo).to_owned()).width(136.0).height(420.0).show_ui(ui, |ui| if let Some(o) = cat.as_object() { for k in o.keys() { if ui.selectable_label(*k == tipo, galeria::nombre_escena(k)).clicked() && *k != tipo {
                    let mut x = json!({"tipo": k, "dur": e["dur"]});
                    for c in ["transicion", "destello", "locucion", "fondo", "efectos"] { if let Some(v) = e.get(c) { x[c] = v.clone(); } }
                    for (c, d) in cat[k]["campos"].as_object().into_iter().flatten() { if let Some(v) = e.get(c).filter(|_| cat[&tipo]["campos"][c]["regla"][0] == d["regla"][0]) { x[c] = v.clone(); } else if d.b("obligatorio") { x[c] = Self::valor(d); } }
                    e = x;
                } } });
                let mut d = e.n("dur");
                if ui.add(DragValue::new(&mut d).speed(0.1).range(1.0..=12.0).suffix(" s").max_decimals(2)).on_hover_text("Duración").changed() { e["dur"] = json!((d * 10.0).round() / 10.0); }
            });
            ui.horizontal_wrapped(|ui| {
                let tr = if e.s("transicion").is_empty() { "zoom" } else { e.s("transicion") };
                let n = self.info.l("transiciones").iter().find(|x| x.s("id") == tr).map_or(tr, |x| x.s("nombre")).to_owned();
                if ui.add(Button::new(rt(format!("Entra con {}", n.to_lowercase()), 12.5, TEXTO)).corner_radius(12)).clicked() { self.izq = Izq::Efectos; self.efecto_tab = 0; }
                let ef: Vec<&str> = e.l("efectos").iter().filter_map(V::as_str).collect();
                if ui.add(Button::new(rt(if ef.is_empty() { "Sin efectos".to_owned() } else { ef.join(", ") }, 12.5, TEXTO)).corner_radius(12)).clicked() { self.izq = Izq::Efectos; self.efecto_tab = 1; }
                if ui.add(Button::new(rt(if e["fondo"].is_object() { format!("Fondo: {}", e["fondo"].s("tipo")) } else { "Fondo del vídeo".to_owned() }, 12.5, TEXTO)).corner_radius(12)).clicked() { self.izq = Izq::Fondos; self.fondo_escena = true; }
            });
            if let Some(cs) = cat[e.s("tipo")]["campos"].as_object() { for (k, d) in cs { campo(ui, &mut e, k, d, &self.info, self.vista.l("medios")); } }
            ui.add_space(4.0);
            ui.label(rt("Lo que dice la voz", 12.5, SUAVE)).on_hover_text("[Quarki|Cuarqui] enseña una cosa y pronuncia otra");
            let mut t = e.s("locucion").to_owned();
            if ui.add(TextEdit::multiline(&mut t).desired_rows(3).char_limit(240).desired_width(f32::INFINITY).hint_text("Vacío: esta escena no habla")).changed() { if t.is_empty() { if let Some(o) = e.as_object_mut() { o.remove("locucion"); } } else { e["locucion"] = json!(t); } }
            if !t.is_empty() { let s = t.split_whitespace().count() as f64 / 2.6 + 0.5; let d = e.n("dur"); ui.label(rt(format!("Unos {s:.1} s de voz en una escena de {d:.1} s"), 12.0, if s > d { ORO } else { SUAVE })); if self.plan["motion"].get("voz").is_none() { ui.label(rt("Elige una voz en la pestaña Voces.", 12.0, ORO)); } }
            self.video_ui(ui);
        });
        if quita { self.cambia(|p| { let l = if p.get("motion").is_some() { p["motion"]["escenas"].as_array_mut() } else { p["segmentos"].as_array_mut() }; if let Some(l) = l { l.remove(n); } }); }
        else if e != orig { self.cambia(|p| { let k = if p.get("motion").is_some() { &mut p["motion"]["escenas"] } else { &mut p["segmentos"] }; k[n] = e; }); }
    }

    /// Ajustes de todo el vídeo: color y música.
    fn video_ui(&mut self, ui: &mut Ui) {
        ui.add_space(8.0);
        CollapsingHeader::new(rf("Color y música del vídeo", 14.0, TEXTO)).id_salt("global").show(ui, |ui| {
            let m = self.plan["motion"].clone();
            let mut c = if m["color"].is_object() { m["color"].clone() } else { json!({}) };
            let mut cambio = false;
            for (k, n) in [("brillo", "brillo"), ("contraste", "contraste"), ("saturacion", "saturación"), ("temperatura", "temperatura")] { let mut v = c.n(k) * 100.0; if mueve(ui, &mut v, -100.0..=100.0, 1.0, "", n) { c[k] = json!(v / 100.0); cambio = true; } }
            if m["color"].is_object() && boton(ui, "Color original", Tono::Plano).clicked() { self.cambia(|p| if let Some(o) = p["motion"].as_object_mut() { o.remove("color"); }); return; }
            if cambio { self.cambia(|p| p["motion"]["color"] = c); }
            let mut v = m["musica"].get("volumen").and_then(V::as_f64).unwrap_or(1.0);
            if mueve(ui, &mut v, 0.0..=1.5, 0.05, "", "música") { let v = (v * 100.0).round() / 100.0; self.cambia(|p| p["motion"]["musica"]["volumen"] = json!(v)); }
            let mut b = m["musica"].n("bpm");
            if mueve(ui, &mut b, 70.0..=180.0, 1.0, "", "ritmo (ppm)") { self.cambia(|p| p["motion"]["musica"]["bpm"] = json!(b)); }
        });
    }
    pub fn proceso_ui(&mut self, ui: &mut Ui) {
        let t = self.trabajo.clone();
        let (vivo, es, r) = (activo(&t), t.s("estado").to_owned(), &t["resultado"]);
        ui.label(rf(match es.as_str() { "" => "En espera", "en pausa" => "En pausa", "en curso" if t.s("tipo") == "prueba" => "Haciendo la prueba", "en curso" => "Exportando", "terminado" => "Terminado", "cancelado" => "Cancelado", "error" => "Ha fallado", _ => "Interrumpido" }, 19.0, TEXTO));
        let sub = if vivo { let m = t.n("musica"); if m > 0.0 && t.get("tiempo").is_none() && t.s("etapa").contains("música") { format!("{} · {m:.0} %", t.s("etapa")) } else { t.s("etapa").into() } } else if !t.s("error").is_empty() { t.s("error").into() } else if !r.is_null() { format!("{} · {:.1} s · {:.1} MB · hecho en {}", r.s("tamano"), r.n("duracion"), r.n("mb"), reloj(r.n("segundos"))) } else { "Aquí verás cada paso al probar o exportar.".into() };
        ui.add(Label::new(rt(sub, 13.0, SUAVE)).wrap());
        let w = ui.available_width();
        let v = ui.ctx().animate_value_with_time(Id::unique("progreso"), t.n("progreso") as f32, 0.35);
        barra(ui, w, 9.0, v, ACENTO);
        ui.columns(4, |c| for (i, (k, x)) in [("Hecho", format!("{:.0} %", t.n("progreso") * 100.0)), ("Momento", if vivo && t.get("tiempo").is_some() { reloj(t.n("tiempo")) } else { "–".into() }), ("Ritmo", if vivo && t.n("fps_dibujo") > 0.0 { format!("{:.1} f/s", t.n("fps_dibujo")) } else { "–".into() }), ("Falta", if vivo && t.get("falta_s").is_some() { reloj(t.n("falta_s")) } else { "–".into() })].into_iter().enumerate() { c[i].spacing_mut().item_spacing.y = 1.0; c[i].label(rt(k, 11.5, SUAVE)); c[i].label(rf(x, 14.5, TEXTO)); });
        let fs = t.l("fragmentos");
        if !fs.is_empty() { let (q, _) = ui.allocate_exact_size(vec2(w, 8.0), Sense::hover()); let a = w / fs.len() as f32; for (i, f) in fs.iter().enumerate() { ui.painter().rect_filled(Rect::from_min_size(q.min + vec2(i as f32 * a, 0.0), vec2((a - 3.0).max(1.0), 8.0)), 2, match f.as_str() { Some("listo") => VERDE, Some("dibujando") if vivo => ACENTO, _ => PANEL2 }); } }
        ui.add_space(3.0);
        if vivo { ui.horizontal(|ui| { if es == "en pausa" { if boton(ui, "Reanudar", Tono::Principal).clicked() { self.pide("nada", "resume", &[]); } } else if boton(ui, "Pausar", Tono::Normal).clicked() { self.pide("nada", "pause", &[]); } if boton(ui, "Cancelar", Tono::Peligro).clicked() { self.pide("nada", "cancel", &[]); } }); }
        else if !self.version.is_empty() && !self.en_borrador { ui.horizontal(|ui| { let pr = self.ficha_version().s("prueba").to_owned(); let d = self.ficha_version().n("prueba_desde"); if !pr.is_empty() { if boton(ui, "Ver prueba", Tono::Normal).clicked() { self.reproduce(&pr, d, true); } if boton(ui, "Rechazar", Tono::Peligro).clicked() { let n = self.version.clone(); self.pide("hecho", "reject", &["--plan", &n]); } } }); }
        ui.label(rt("Efectos en este momento", 12.0, SUAVE));
        ui.allocate_ui(vec2(w, 52.0), |ui| { ui.set_min_height(52.0); ui.horizontal_wrapped(|ui| { let mut v: Vec<&str> = vec![]; for e in self.pist.efectos.iter().filter(|e| self.t >= e.a && self.t < e.b) { if !v.contains(&e.nombre.as_str()) { v.push(&e.nombre); ficha(ui, &e.nombre, Color32::from_rgb(139, 92, 246)); } } }); });
        ui.label(rt("Registro", 12.0, SUAVE));
        ScrollArea::vertical().id_salt("reg").auto_shrink(false).stick_to_bottom(true).show(ui, |ui| { ui.spacing_mut().item_spacing.y = 2.0; for l in self.registro.iter().rev().take(80).rev() { ui.add(Label::new(RichText::new(format!("{}  {}", l.s("hora"), l.s("texto"))).font(FontId::monospace(11.5)).color(match l.s("nivel") { "error" => ROJO, "bien" => VERDE, _ => SUAVE })).wrap()); } });
    }
}

fn campo(ui: &mut Ui, e: &mut V, k: &str, d: &V, info: &V, medios: &[V]) {
    let r = d.l("regla");
    let max = |i: usize| r.get(i).and_then(V::as_u64).unwrap_or(100) as usize;
    ui.add_space(2.0);
    ui.label(rt(match k { "sobre" => "línea de arriba", "pie" => "línea de abajo", "alinea" => "alineación", "medio" => "foto", "otro" => "texto contrario", k => k }, 12.5, SUAVE));
    match r.first().and_then(V::as_str).unwrap_or("") {
        "texto" => { let mut t = e.s(k).to_owned(); let w = if matches!(k, "texto" | "sub") { TextEdit::multiline(&mut t).desired_rows(2) } else { TextEdit::singleline(&mut t) }; if ui.add(w.id_salt(k).char_limit(max(1)).desired_width(f32::INFINITY)).changed() { if t.is_empty() && !d.b("obligatorio") { if let Some(o) = e.as_object_mut() { o.remove(k); } } else { e[k] = json!(t); } } }
        "numero" => { let mut v = e.n(k); if ui.add(DragValue::new(&mut v).speed(1.0).range(r[1].as_f64().unwrap_or(0.0)..=r[2].as_f64().unwrap_or(1e6)).max_decimals(0)).changed() { e[k] = json!(v.round() as i64); } }
        "opcion" => { let v = e.s(k).to_owned(); ComboBox::from_id_salt(k).selected_text(v.clone()).show_ui(ui, |ui| for o in r[1..].iter().filter_map(V::as_str) { if ui.selectable_label(o == v, o).clicked() { e[k] = json!(o); } }); }
        "medio" => {
            let v = e.s(k).to_owned();
            let nombre = |id: &str| medios.iter().find(|m| m.s("id") == id).map_or("Ninguna", |m| m.s("archivo")).to_owned();
            ComboBox::from_id_salt(k).width(200.0).selected_text(nombre(&v)).show_ui(ui, |ui| {
                if !d.b("obligatorio") && ui.selectable_label(v.is_empty(), "Ninguna").clicked() { if let Some(o) = e.as_object_mut() { o.remove(k); } }
                for m in medios.iter().filter(|m| m.s("clase") == "imagen") { if ui.selectable_label(m.s("id") == v, m.s("archivo")).clicked() { e[k] = m["id"].clone(); } }
            });
        }
        "datos" => {
            let mut l = e.l(k).to_vec();
            let (antes, mut quita) = (l.clone(), None);
            for (i, x) in l.iter_mut().enumerate() { ui.push_id((k, i), |ui| ui.horizontal(|ui| {
                let (mut t, mut v) = (x.s("nombre").to_owned(), x.n("valor"));
                if ui.add(TextEdit::singleline(&mut t).char_limit(18).desired_width(ui.available_width() - 130.0)).changed() { x["nombre"] = json!(t); }
                if ui.add(DragValue::new(&mut v).speed(1.0).max_decimals(1)).changed() { x["valor"] = json!(v); }
                if antes.len() > max(1) && boton(ui, "×", Tono::Plano).clicked() { quita = Some(i); }
            })); }
            if let Some(i) = quita { l.remove(i); }
            if l.len() < max(2) && boton(ui, "Añadir", Tono::Plano).clicked() { l.push(json!({"nombre": "Nuevo", "valor": 50})); }
            if l != antes { e[k] = json!(l); }
        }
        t => {
            let mut l = e.l(k).to_vec();
            let (antes, iconos, mut quita) = (l.clone(), t == "iconos", None);
            for (i, x) in l.iter_mut().enumerate() { ui.push_id((k, i), |ui| ui.horizontal(|ui| {
                if iconos { let ic = x.s("icono").to_owned(); ComboBox::from_id_salt("ic").selected_text(ic.clone()).width(84.0).show_ui(ui, |ui| for o in info.l("iconos").iter().filter_map(V::as_str) { if ui.selectable_label(o == ic, o).clicked() { x["icono"] = json!(o); } }); }
                let mut t = if iconos { x.s("nombre").to_owned() } else { x.as_str().unwrap_or("").to_owned() };
                if ui.add(TextEdit::singleline(&mut t).char_limit(if iconos { 24 } else { max(3) }).desired_width(ui.available_width() - 38.0)).changed() { if iconos { x["nombre"] = json!(t); } else { *x = json!(t); } }
                if i >= max(1) || antes.len() > max(1) { if boton(ui, "×", Tono::Plano).clicked() { quita = Some(i); } }
            })); }
            if let Some(i) = quita { l.remove(i); }
            if l.len() < max(2) && boton(ui, "Añadir", Tono::Plano).clicked() { l.push(if iconos { json!({"icono": "voz", "nombre": "Nuevo"}) } else { json!("Texto") }); }
            if l != antes { e[k] = json!(l); }
        }
    }
}
