//! Video Studio 777 · ! Yzzzzz — editor de vídeo local con IA.
#![cfg_attr(windows, windows_subsystem = "windows")]
mod app;
mod datos;
mod ia;
mod lienzo;
mod motor;
mod prueba;
mod sistema;
mod video;

fn main() {
    let icono = image::load_from_memory(include_bytes!("../icono.png")).map(|i| i.to_rgba8()).ok();
    let mut v = egui::ViewportBuilder::default().with_title("Video Studio 777").with_inner_size([1280.0, 720.0]).with_min_inner_size([980.0, 600.0]).with_maximized(true);
    if let Some(i) = icono { v = v.with_icon(egui::IconData { width: i.width(), height: i.height(), rgba: i.into_raw() }); }
    let o = eframe::NativeOptions { viewport: v, ..Default::default() };
    let _ = eframe::run_native("Video Studio 777", o, Box::new(|cc| Ok(Box::new(app::Estudio::nuevo(cc)))));
}
