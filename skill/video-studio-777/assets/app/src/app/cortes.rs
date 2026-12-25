//! De lo que se dice a una lista de cortes: el motor propone, tú marcas qué se queda y sale una versión nueva.
use super::*;

pub struct Cortes { d: V, segundos: f64, tarjetas: bool, paleta: String }

fn color_tipo(t: &str) -> Color32 { match t { "gancho" => ACENTO, "dato" => VERDE, "contraste" => Color32::from_rgb(255, 132, 190), "paso" => Color32::from_rgb(110, 178, 255), "llamada" => ORO, _ => SUAVE } }
fn nombre_tipo(t: &str) -> &str { match t { "gancho" => "Engancha", "dato" => "Dato", "contraste" => "Contraste", "paso" => "Paso", "llamada" => "Llamada", "sobra" => "Sobra", _ => "Idea" } }

impl Estudio {
    /// Transcribe si hace falta y pide la propuesta. Nada de esto toca el vídeo.
    pub fn propone(&mut self, id: &str, segundos: f64) {
        let lista = self.raiz().join("analisis").join(format!("{id}.palabras.json")).is_file();
        if !lista && !self.recurso("subtitulos").b("instalado") { self.confirma = Some("subtitulos".into()); return; }
        self.avisa(if lista { "Buscando los mejores cortes…" } else { "Escuchando la grabación en tu equipo. Puede tardar unos minutos." });
        let (m, r, id) = (self.m.clone(), self.ruta(), id.to_owned());
        std::thread::spawn(move || {
            let a = if lista { json!({"ok": true}) } else { m.corre(&["transcribe".into(), r.clone(), id.clone()]) };
            let x = if a.b("ok") { m.corre(&["cutlist".into(), r, id, "--target".into(), format!("{segundos}")]) } else { a };
            let _ = m.tx.send(Msg::Hecho { que: "cortes".into(), r: x });
            m.ctx.request_repaint();
        });
    }
    pub fn abre_cortes(&mut self, d: V) {
        let (tarjetas, paleta) = self.cortes.take().map_or((true, "gotham".to_owned()), |c| (c.tarjetas, c.paleta));
        self.cortes = Some(Cortes { segundos: d.n("objetivo"), d, tarjetas, paleta });
    }
    pub fn cortes_ui(&mut self, ctx: &Context) {
        let Some(mut c) = self.cortes.take() else { return };
        let (mut fin, mut otra, mut crea) = (false, false, false);
        let medio = c.d.s("medio").to_owned();
        let video = matches!(self.medio(&medio).s("clase"), "" | "video");
        if !video { c.tarjetas = true; }
        let alto = (ctx.content_rect().height() - 250.0).clamp(180.0, 460.0);
        let mut oir = None;
        let f = dialogo("cortes").show(ctx, |ui| {
            ui.set_width(660.0);
            ui.label(rf("Cortes propuestos", 20.0, TEXTO));
            ui.add(Label::new(rt(format!("Sacados de lo que se dice en {}. Marca lo que se queda. El original y tus versiones no se tocan.", self.medio(&medio).s("archivo")), 12.5, SUAVE)).wrap());
            ui.horizontal(|ui| {
                ui.label(rt("Busco unos", 12.5, SUAVE));
                ui.add(DragValue::new(&mut c.segundos).range(5.0..=600.0).speed(1.0).suffix(" s").max_decimals(0));
                if boton(ui, "Proponer otra vez", Tono::Normal).clicked() { otra = true; }
                let (n, t) = c.d.l("frases").iter().filter(|x| x.b("usar")).fold((0, 0.0), |(n, t), x| (n + 1, t + x.n("b") - x.n("a")));
                ui.with_layout(Layout::right_to_left(Align::Center), |ui| ui.label(rf(format!("{n} frases · {t:.0} s"), 13.5, ACENTO)));
            });
            ScrollArea::vertical().id_salt("frases").auto_shrink([false, true]).max_height(alto).show(ui, |ui| {
                ui.spacing_mut().item_spacing.y = 4.0;
                for x in c.d["frases"].as_array_mut().into_iter().flatten() {
                    let mut on = x.b("usar");
                    ui.push_id(x["n"].to_string(), |ui| Frame::new().fill(if on { PANEL2 } else { PANEL }).stroke(Stroke::new(1.0, if on { color_tipo(x.s("tipo")).gamma_multiply(0.7) } else { LINEA })).corner_radius(8).inner_margin(Margin::symmetric(9, 5)).show(ui, |ui| {
                        ui.set_width(ui.available_width());
                        ui.horizontal(|ui| {
                            if ui.checkbox(&mut on, "").changed() { x["usar"] = json!(on); }
                            if ui.add(Button::new(rt(format!("{} – {}", reloj(x.n("a")), reloj(x.n("b"))), 11.5, SUAVE)).frame(false)).on_hover_cursor(CursorIcon::PointingHand).on_hover_text("Oír desde aquí").clicked() { oir = Some(x.n("a")); }
                            ficha(ui, nombre_tipo(x.s("tipo")), color_tipo(x.s("tipo")));
                            ui.label(rt(x.s("motivo"), 11.5, SUAVE));
                        });
                        ui.add(Label::new(rt(limpio(x.s("texto")), 13.5, if on { TEXTO } else { SUAVE })).wrap());
                    }));
                }
            });
            ui.add_space(4.0);
            ui.horizontal(|ui| {
                if ui.selectable_label(c.tarjetas, "Tarjetas animadas con su voz").clicked() { c.tarjetas = true; }
                if video && ui.selectable_label(!c.tarjetas, "Montaje del vídeo con subtítulos").clicked() { c.tarjetas = false; }
                if c.tarjetas { let ps = self.info.l("paletas"); ComboBox::from_id_salt("paleta").width(150.0).selected_text(ps.iter().find(|p| p.s("id") == c.paleta).map_or("Gotham", |p| p.s("nombre"))).show_ui(ui, |ui| for p in ps { if ui.selectable_label(p.s("id") == c.paleta, p.s("nombre")).on_hover_text(p.s("descripcion")).clicked() { c.paleta = p.s("id").into(); } }); }
            });
            ui.horizontal(|ui| {
                let hay = c.d.l("frases").iter().any(|x| x.b("usar"));
                if ui.add_enabled_ui(hay, |ui| boton(ui, "Crear versión", Tono::Principal)).inner.clicked() { crea = true; }
                if boton(ui, "Cancelar", Tono::Normal).clicked() { fin = true; }
            });
        });
        if let Some(t) = oir { if let Some(f) = self.rutas.get(&medio).cloned() { self.oye = Some(Video::abre(self.m.casa.herramienta("ffmpeg"), f, 0.0, t, 0, false, true, self.m.ctx.clone())); } }
        if fin || f.should_close() { self.oye = None; return; }
        if otra { self.propone(&medio, c.segundos.round()); }
        if crea {
            self.oye = None;
            let mut a = vec![medio.clone(), "--mode".into(), if c.tarjetas { "editorial" } else { "montaje" }.into(), "--palette".into(), c.paleta.clone(), "--use".into()];
            a.extend(c.d.l("frases").iter().filter(|x| x.b("usar")).map(|x| x["n"].to_string()));
            let a: Vec<&str> = a.iter().map(String::as_str).collect();
            self.avisa("Montando tu versión…");
            self.pide("montada", "cutlist-apply", &a);
            return;
        }
        self.cortes = Some(c);
    }
}
