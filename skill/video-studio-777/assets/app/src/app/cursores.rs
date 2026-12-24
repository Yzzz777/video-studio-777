//! Los ratoncitos de los agentes: cada paso real de la IA los lleva por los paneles, los medios, el vídeo y la línea de tiempo.
use super::*;

#[derive(Clone, Default)]
pub struct Paso { sitio: String, panel: Option<Izq>, coge: Option<String>, suelta: bool, escena: Option<usize>, capa: Option<String>, texto: String }
pub struct Cursor { en: Pos2, ruta: VecDeque<Paso>, ahora: Option<Paso>, llego: Option<Instant>, visto: Instant, lleva: Option<String>, texto: String, base: Pos2 }

impl Cursor { fn nuevo(en: Pos2) -> Cursor { Cursor { en, ruta: VecDeque::new(), ahora: None, llego: None, visto: Instant::now(), lleva: None, texto: String::new(), base: en } } }

pub fn panel_de(s: &str) -> Option<Izq> { Some(match s { "medios" => Izq::Medios, "escenas" => Izq::Escenas, "texto" | "elementos" => Izq::Texto, "audio" => Izq::Audio, "fondos" => Izq::Fondos, "efectos" => Izq::Efectos, "voces" => Izq::Voces, "estilo" => Izq::Estilo, "plantillas" => Izq::Plantillas, "archivos" => Izq::Medios, _ => return None }) }

impl Estudio {
    fn salida(&self) -> Pos2 { self.sitios.get("chat").map_or(pos2(1150.0, 100.0), |r| r.center()) }
    /// Un agente nuevo sale del chat, para que se vea quién lo ha llamado.
    pub fn nace(&mut self, quien: &str, texto: &str) {
        let en = self.salida();
        let c = self.cursores.entry(quien.into()).or_insert(Cursor::nuevo(en));
        c.visto = Instant::now();
        c.ruta.push_back(Paso { sitio: "chat".into(), texto: texto.into(), ..Default::default() });
    }

    /// Convierte lo que ha hecho un agente en un recorrido por la ventana.
    pub fn pasos(&mut self) {
        while let Some(p) = self.cola.pop_front() {
            let q = p.s("agente").to_owned();
            if q == "persona" { continue; }
            let (campo, panel, medio, capa) = (p.s("campo"), p.s("panel"), p.s("medio"), p.s("capa"));
            let escena = p.get("escena").and_then(V::as_u64).map(|x| x as usize);
            let valor = limpio(p.s("valor"));
            let texto = if valor.is_empty() { p.s("accion").to_owned() } else if campo.is_empty() { valor } else { format!("{campo}: {valor}") };
            let mut r = vec![];
            let lateral = panel_de(panel).or(match campo { "voz" | "subtitulos" | "locucion" => Some(Izq::Voces), "transicion" | "efectos" | "color" | "destello" => Some(Izq::Efectos), "fondo" | "tema" => Some(Izq::Fondos), "tipo" => Some(Izq::Escenas), _ => None });
            if let Some(i) = lateral { r.push(Paso { sitio: format!("rail:{}", i as u8), panel: Some(i), texto: if medio.is_empty() && escena.is_none() && capa.is_empty() { texto.clone() } else { String::new() }, ..Default::default() }); }
            if !medio.is_empty() { r.push(Paso { sitio: format!("medio:{medio}"), coge: Some(medio.into()), texto: texto.clone(), ..Default::default() }); }
            if !capa.is_empty() { r.push(Paso { sitio: format!("capa:{capa}"), suelta: true, capa: Some(capa.into()), texto, ..Default::default() }); }
            else if let Some(i) = escena { r.push(Paso { sitio: if campo == "locucion" { format!("voz{i}") } else { format!("escena{i}") }, escena: Some(i), texto, ..Default::default() }); }
            else if lateral.is_none() { let s = match (panel, campo) { ("escenario", _) => "escenario", ("tiempo", _) | (_, "musica") => "musica", ("exportar", _) => "guardar", _ => "escenario" }; r.push(Paso { sitio: s.into(), texto, ..Default::default() }); }
            let en = self.salida();
            let c = self.cursores.entry(q).or_insert(Cursor::nuevo(en));
            c.visto = Instant::now();
            c.ruta.extend(r);
        }
    }

    pub fn dibuja_cursores(&mut self, ctx: &Context) {
        if self.cursores.is_empty() { return; }
        let p = ctx.layer_painter(LayerId::new(Order::Tooltip, Id::unique("agentes")));
        let (dt, tiempo) = ctx.input(|i| (i.stable_dt.min(0.05), i.time as f32));
        let trabaja = self.pensando.is_some();
        let mut hechos: Vec<Paso> = vec![];
        let mut cs = std::mem::take(&mut self.cursores);
        cs.retain(|_, c| trabaja || !c.ruta.is_empty() || c.ahora.is_some() || c.visto.elapsed() < Duration::from_secs(3));
        for (n, (q, c)) in cs.iter_mut().enumerate() {
            let prisa = c.ruta.len() as f32;
            if c.ahora.is_none() { if let Some(s) = c.ruta.pop_front() { c.texto = s.texto.clone(); c.ahora = Some(s); c.llego = None; c.visto = Instant::now(); } }
            if let Some(s) = &c.ahora {
                // el destino se busca en cada cuadro: los paneles se abren y las cosas se mueven
                let r = self.sitios.get(&s.sitio).or_else(|| s.capa.as_ref().and_then(|x| self.sitios.get(&format!("pista:{x}")))).or_else(|| self.sitios.get("escenario"));
                c.base = r.map_or(pos2(600.0, 350.0), |r| if s.sitio.starts_with("rail") || s.sitio.starts_with("medio") { r.center() } else { pos2(r.center().x.min(r.left() + 70.0), r.center().y) });
                let d = c.base - c.en;
                c.en += d * (1.0 - (-dt * (17.0 + prisa * 4.0)).exp());
                if d.length() < 7.0 && c.llego.is_none() { c.llego = Some(Instant::now()); hechos.push(s.clone()); if s.coge.is_some() { c.lleva = s.coge.clone(); } if s.suelta { c.lleva = None; } }
                let pausa = if prisa > 5.0 { 0.04 } else if s.panel.is_some() || s.coge.is_some() { 0.16 } else { 0.22 + (s.texto.chars().count() as f32 / 150.0).min(0.5) };
                if c.llego.is_some_and(|l| l.elapsed().as_secs_f32() > pausa) { c.ahora = None; c.visto = Instant::now(); }
            } else {
                // mientras piensa se queda cerca, sin estorbar
                let f = tiempo * 1.3 + n as f32 * 2.1;
                let m = c.base + vec2(f.sin() * 13.0 + n as f32 * 9.0, (f * 0.8).cos() * 9.0);
                c.en += (m - c.en) * (1.0 - (-dt * 5.0).exp());
            }
            let s = c.llego.map(|l| l.elapsed().as_secs_f32());
            let txt: String = c.texto.chars().take(s.map_or(0, |s| (s * 150.0) as usize).min(110)).collect();
            let viejo = c.visto.elapsed().as_secs_f32();
            let a = if trabaja || viejo < 2.0 { 1.0 } else { (3.0 - viejo).clamp(0.0, 1.0) };
            if let Some(m) = c.lleva.clone() { if let Some(t) = self.mini(&m) { let r = Rect::from_min_size(c.en + vec2(-46.0, -38.0), vec2(60.0, 42.0)); p.add(epaint::RectShape::filled(r, 7, Color32::WHITE.gamma_multiply(0.9 * a)).with_texture(t.id(), Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)))); p.rect_stroke(r, 7, Stroke::new(1.5, color_agente(q)), StrokeKind::Inside); } }
            puntero(&p, c.en, q, if viejo < 2.5 { &txt } else { "" }, s.filter(|s| *s < 0.3).map(|s| s / 0.3), a);
        }
        self.cursores = cs;
        for s in hechos {
            if let Some(i) = s.panel { if self.izq != i && self.panel_ia.elapsed() > Duration::from_millis(350) && !ctx.egui_wants_keyboard_input() { self.izq = i; self.panel_ia = Instant::now(); } }
            if let Some(i) = s.escena { if i < self.pist.escenas.len() { self.sel = i; self.capa = None; self.meta = self.pist.escenas[i].a + 0.02; if self.modo != Modo::Video { self.t = self.meta; } } }
            if let Some(k) = s.capa { if let Some(c) = self.lista_capas().iter().find(|c| c.s("id") == k).cloned() { self.capa = Some(k); if self.t < c.n("ini") || self.t >= c.n("fin") { self.meta = c.n("ini") + ((c.n("fin") - c.n("ini")) * 0.5).min(0.6); if self.modo != Modo::Video { self.t = self.meta; } } } }
        }
        ctx.request_repaint_after(Duration::from_millis(if self.ram.1 < 6.0 { 20 } else { 8 }));
    }
}
