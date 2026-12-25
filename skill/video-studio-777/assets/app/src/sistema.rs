//! Lo que cambia entre Windows y Linux: procesos, memoria, ventanas para elegir archivos, papelera y sonido.
use std::path::{Path, PathBuf};
use std::process::Command;

pub const EXE: &str = if cfg!(windows) { ".exe" } else { "" };

/// Procesos sin ventana de consola y, en Linux, en su propio grupo para poder cerrarlos con sus hijos.
pub trait Oculta { fn oculta(&mut self) -> &mut Self; }

#[cfg(windows)]
impl Oculta for Command {
    fn oculta(&mut self) -> &mut Self { use std::os::windows::process::CommandExt; self.creation_flags(0x0800_0000) }
}
#[cfg(unix)]
impl Oculta for Command {
    fn oculta(&mut self) -> &mut Self { use std::os::unix::process::CommandExt; self.process_group(0) }
}

/// Abre un programa de texto en una ventana de terminal.
#[cfg(windows)]
pub fn en_terminal(p: &Path, args: &[&str]) -> Result<(), String> { use std::os::windows::process::CommandExt; Command::new(p).args(args).creation_flags(0x10).spawn().map(|_| ()).map_err(|e| e.to_string()) }
#[cfg(unix)]
pub fn en_terminal(p: &Path, args: &[&str]) -> Result<(), String> {
    for (t, sep) in [("x-terminal-emulator", "-e"), ("gnome-terminal", "--"), ("konsole", "-e"), ("xfce4-terminal", "-x"), ("kitty", "--"), ("alacritty", "-e"), ("xterm", "-e")] {
        if hay(t) { return Command::new(t).arg(sep).arg(p).args(args).spawn().map(|_| ()).map_err(|e| e.to_string()); }
    }
    Err(format!("No encuentro una terminal. Abre una y escribe: {} {}", p.display(), args.join(" ")))
}
#[cfg(unix)]
fn hay(n: &str) -> bool { std::env::var_os("PATH").is_some_and(|p| std::env::split_paths(&p).any(|d| d.join(n).is_file())) }

/// Cierra un proceso y los que haya abierto.
pub fn mata(pid: u32) {
    #[cfg(windows)]
    let _ = Command::new("taskkill").args(["/T", "/F", "/PID", &pid.to_string()]).oculta().stdout(std::process::Stdio::null()).stderr(std::process::Stdio::null()).status();
    #[cfg(unix)]
    let _ = Command::new("kill").args(["-KILL", "--", &format!("-{pid}")]).stdout(std::process::Stdio::null()).stderr(std::process::Stdio::null()).status();
}
/// Los discos fijos del equipo: ni red ni memorias USB, que pueden tardar o no estar.
#[cfg(windows)]
pub fn discos() -> Vec<PathBuf> {
    #[link(name = "kernel32")]
    unsafe extern "system" { fn GetDriveTypeW(raiz: *const u16) -> u32; }
    (b'A'..=b'Z').map(|l| format!("{}:\\", l as char)).filter(|r| { let w: Vec<u16> = r.encode_utf16().chain([0]).collect(); unsafe { GetDriveTypeW(w.as_ptr()) == 3 } }).map(PathBuf::from).collect()
}
#[cfg(unix)]
pub fn discos() -> Vec<PathBuf> { vec![] }

/// Comprueba con Windows la firma digital: por el disco puede haber cualquier cosa con ese nombre.
pub fn es_de_anthropic(p: &Path) -> bool {
    let ps = PathBuf::from(std::env::var_os("SystemRoot").unwrap_or_default()).join("System32/WindowsPowerShell/v1.0/powershell.exe");
    let orden = format!("$s=Get-AuthenticodeSignature -LiteralPath '{}'; if ($s.Status -eq 'Valid' -and $s.SignerCertificate.Subject -match 'O=\"Anthropic, PBC\"') {{'si'}}", p.to_string_lossy().replace('\'', "''"));
    Command::new(ps).args(["-NoProfile", "-NonInteractive", "-Command", &orden]).oculta().stdin(std::process::Stdio::null()).output().is_ok_and(|o| String::from_utf8_lossy(&o.stdout).trim() == "si")
}

pub fn casa() -> PathBuf { std::env::var_os(if cfg!(windows) { "USERPROFILE" } else { "HOME" }).map(PathBuf::from).unwrap_or_default() }
pub fn videos() -> PathBuf { let c = casa(); ["Videos", "Vídeos"].iter().map(|n| c.join(n)).find(|p| p.is_dir()).unwrap_or(c) }

pub fn abre_carpeta(p: &Path) { let _ = Command::new(if cfg!(windows) { "explorer.exe" } else { "xdg-open" }).arg(p).spawn(); }
pub fn ensena(p: &Path) {
    #[cfg(windows)]
    let _ = Command::new("explorer.exe").arg("/select,").arg(p).spawn();
    #[cfg(unix)]
    abre_carpeta(p.parent().unwrap_or(p));
}

#[cfg(windows)]
pub fn vivo(pid: u32) -> bool {
    use windows_sys::Win32::{Foundation::CloseHandle, System::Threading::*};
    unsafe {
        let h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid);
        if h.is_null() { return false; }
        let mut c = 0;
        let ok = GetExitCodeProcess(h, &mut c);
        CloseHandle(h);
        ok != 0 && c == 259
    }
}
#[cfg(unix)]
pub fn vivo(pid: u32) -> bool { std::fs::read_to_string(format!("/proc/{pid}/stat")).is_ok_and(|s| !s.rsplit(')').next().unwrap_or("").trim_start().starts_with('Z')) }

/// Memoria libre y total, en GB.
#[cfg(windows)]
pub fn memoria() -> (f32, f32) {
    use windows_sys::Win32::System::SystemInformation::*;
    unsafe {
        let mut m: MEMORYSTATUSEX = std::mem::zeroed();
        m.dwLength = size_of::<MEMORYSTATUSEX>() as u32;
        GlobalMemoryStatusEx(&mut m);
        let g = 1024.0 * 1024.0 * 1024.0;
        (m.ullAvailPhys as f32 / g, m.ullTotalPhys as f32 / g)
    }
}
#[cfg(unix)]
pub fn memoria() -> (f32, f32) {
    let t = std::fs::read_to_string("/proc/meminfo").unwrap_or_default();
    let n = |k: &str| t.lines().find(|l| l.starts_with(k)).and_then(|l| l.split_whitespace().nth(1)).and_then(|x| x.parse::<f32>().ok()).unwrap_or(0.0) / 1048576.0;
    (n("MemAvailable:"), n("MemTotal:"))
}

#[cfg(windows)]
fn ancho(s: &str) -> Vec<u16> { s.encode_utf16().chain([0]).collect() }
const TIPOS: &str = "*.png;*.jpg;*.jpeg;*.webp;*.mp4;*.mov;*.mkv;*.webm;*.avi;*.m4v;*.mp3;*.wav;*.m4a;*.ogg;*.flac";

#[cfg(windows)]
pub fn elige_archivos() -> Vec<String> {
    use windows_sys::Win32::UI::Controls::Dialogs::*;
    let filtro = ancho(&format!("Fotos, vídeos y audio\0{TIPOS}\0"));
    let tit = ancho("Elige tus archivos. Los originales no se tocan.");
    let mut buf = vec![0u16; 32768];
    unsafe {
        let mut o: OPENFILENAMEW = std::mem::zeroed();
        o.lStructSize = size_of::<OPENFILENAMEW>() as u32;
        o.lpstrFilter = filtro.as_ptr();
        o.lpstrFile = buf.as_mut_ptr();
        o.nMaxFile = buf.len() as u32;
        o.lpstrTitle = tit.as_ptr();
        o.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST | OFN_NOCHANGEDIR | OFN_EXPLORER | OFN_ALLOWMULTISELECT;
        if GetOpenFileNameW(&mut o) == 0 { return vec![]; }
    }
    // con varios: primero la carpeta y luego cada nombre, separados por ceros
    let v: Vec<String> = buf.split(|c| *c == 0).take_while(|x| !x.is_empty()).map(String::from_utf16_lossy).collect();
    if v.len() < 2 { v } else { v[1..].iter().map(|n| PathBuf::from(&v[0]).join(n).to_string_lossy().into_owned()).collect() }
}
#[cfg(windows)]
pub fn elige_carpeta() -> Option<String> {
    use windows_sys::Win32::{System::Com::CoTaskMemFree, UI::Shell::*};
    let tit = ancho("¿Dónde quieres guardar el vídeo?");
    unsafe {
        let mut b: BROWSEINFOW = std::mem::zeroed();
        b.lpszTitle = tit.as_ptr();
        b.ulFlags = 0x41; // solo carpetas de disco, con la ventana moderna
        let p = SHBrowseForFolderW(&b);
        if p.is_null() { return None; }
        let mut r = [0u16; 1024];
        let ok = SHGetPathFromIDListW(p, r.as_mut_ptr()) != 0;
        CoTaskMemFree(p as *const _);
        ok.then(|| String::from_utf16_lossy(&r[..r.iter().position(|c| *c == 0).unwrap_or(0)]))
    }
}
/// En Linux se usa la ventana del escritorio: zenity (GNOME y otros) o kdialog (KDE).
#[cfg(unix)]
fn pregunta(varios: bool) -> Vec<String> {
    let t = TIPOS.replace(';', " ");
    let mut c = if hay("zenity") { let mut c = Command::new("zenity"); c.args(["--file-selection", "--separator=\n"]); if varios { c.args(["--multiple", "--title=Elige tus archivos"]).arg(format!("--file-filter=Fotos, vídeos y audio | {t}")); } else { c.args(["--directory", "--title=¿Dónde quieres guardar el vídeo?"]); } c }
        else if hay("kdialog") { let mut c = Command::new("kdialog"); if varios { c.args(["--getopenfilename", "--multiple", "--separate-output"]).arg(casa()).arg(t); } else { c.arg("--getexistingdirectory").arg(casa()); } c }
        else { return vec![]; };
    c.output().map(|o| String::from_utf8_lossy(&o.stdout).lines().filter(|l| !l.is_empty()).map(str::to_owned).collect()).unwrap_or_default()
}
#[cfg(unix)]
pub fn elige_archivos() -> Vec<String> { pregunta(true) }
#[cfg(unix)]
pub fn elige_carpeta() -> Option<String> { pregunta(false).into_iter().next() }

/// Mueve una carpeta a la papelera. En Windows, si no cabe, pregunta antes de borrarla del todo.
#[cfg(windows)]
pub fn a_la_papelera(p: &Path) -> bool {
    use windows_sys::Win32::UI::Shell::*;
    let de: Vec<u16> = p.to_string_lossy().encode_utf16().chain([0, 0]).collect();
    unsafe {
        let mut o: SHFILEOPSTRUCTW = std::mem::zeroed();
        o.wFunc = 3;
        o.pFrom = de.as_ptr();
        o.fFlags = 0x40 | 0x10 | 0x4 | 0x4000;
        SHFileOperationW(&mut o) == 0 && o.fAnyOperationsAborted == 0
    }
}
#[cfg(unix)]
pub fn a_la_papelera(p: &Path) -> bool { Command::new("gio").arg("trash").arg(p).status().is_ok_and(|s| s.success()) }

/// Salida de sonido de 44,1 kHz estéreo. «sonadas» dice cuántas muestras se han oído de verdad: marca el tiempo del vídeo.
pub const HZ: u32 = 44100;
#[cfg(windows)]
pub struct Altavoz { h: windows_sys::Win32::Media::Audio::HWAVEOUT, b: Vec<(Vec<u8>, Box<windows_sys::Win32::Media::Audio::WAVEHDR>)> }
#[cfg(windows)]
impl Altavoz {
    pub fn abre() -> Option<Altavoz> {
        use windows_sys::Win32::Media::Audio::*;
        unsafe {
            let f = WAVEFORMATEX { wFormatTag: 1, nChannels: 2, nSamplesPerSec: HZ, nAvgBytesPerSec: HZ * 4, nBlockAlign: 4, wBitsPerSample: 16, cbSize: 0 };
            let mut h: HWAVEOUT = std::ptr::null_mut();
            (waveOutOpen(&mut h, WAVE_MAPPER, &f, 0, 0, 0) == 0).then(|| Altavoz { h, b: (0..6).map(|_| (vec![0u8; 4096 * 4], Box::new(std::mem::zeroed()))).collect() })
        }
    }
    pub fn pausa(&mut self, p: bool) { use windows_sys::Win32::Media::Audio::*; unsafe { if p { waveOutPause(self.h); } else { waveOutRestart(self.h); } } }
    /// Rellena los huecos libres. «lee» devuelve los bytes escritos; 0 es que no hay más. Devuelve cuántos trozos quedan por sonar.
    pub fn llena(&mut self, mut lee: impl FnMut(&mut [u8]) -> usize) -> usize {
        use windows_sys::Win32::Media::Audio::*;
        let (mut pend, tam) = (0, size_of::<WAVEHDR>() as u32);
        for (b, w) in self.b.iter_mut() { unsafe {
            if w.dwFlags & WHDR_PREPARED != 0 && w.dwFlags & WHDR_DONE == 0 { pend += 1; continue; }
            if w.dwFlags & WHDR_PREPARED != 0 { waveOutUnprepareHeader(self.h, w.as_mut(), tam); w.dwFlags = 0; }
            let n = lee(b);
            if n == 0 { continue; }
            w.lpData = b.as_mut_ptr();
            w.dwBufferLength = n as u32;
            w.dwFlags = 0;
            waveOutPrepareHeader(self.h, w.as_mut(), tam);
            waveOutWrite(self.h, w.as_mut(), tam);
            pend += 1;
        } }
        pend
    }
    pub fn sonadas(&self) -> Option<u64> { use windows_sys::Win32::Media::{Audio::*, MMTIME}; unsafe { let mut t: MMTIME = std::mem::zeroed(); t.wType = 2; (waveOutGetPosition(self.h, &mut t, size_of::<MMTIME>() as u32) == 0).then(|| t.u.sample as u64) } }
}
#[cfg(windows)]
impl Drop for Altavoz { fn drop(&mut self) { use windows_sys::Win32::Media::Audio::*; unsafe { waveOutReset(self.h); for (_, w) in self.b.iter_mut() { if w.dwFlags & WHDR_PREPARED != 0 { waveOutUnprepareHeader(self.h, w.as_mut(), size_of::<WAVEHDR>() as u32); } } waveOutClose(self.h); } } }

/// En Linux, ALSA cargado al vuelo: vale también con PipeWire y PulseAudio, y si falta la aplicación abre igual, sin sonido.
#[cfg(unix)]
pub struct Altavoz { l: libloading::Library, h: *mut std::ffi::c_void, escritas: u64, quieto: bool }
#[cfg(unix)]
mod alsa { use std::ffi::*; pub type H = *mut c_void; pub type Abre = unsafe extern "C" fn(*mut H, *const c_char, c_int, c_int) -> c_int; pub type Pon = unsafe extern "C" fn(H, c_int, c_int, c_uint, c_uint, c_int, c_uint) -> c_int; pub type Escribe = unsafe extern "C" fn(H, *const c_void, c_ulong) -> c_long; pub type Uno = unsafe extern "C" fn(H) -> c_int; pub type Largo = unsafe extern "C" fn(H) -> c_long; pub type Dos = unsafe extern "C" fn(H, c_int) -> c_int; pub type Retraso = unsafe extern "C" fn(H, *mut c_long) -> c_int; pub type Arregla = unsafe extern "C" fn(H, c_int, c_int) -> c_int; }
#[cfg(unix)]
impl Altavoz {
    pub fn abre() -> Option<Altavoz> {
        unsafe {
            let l = libloading::Library::new("libasound.so.2").ok()?;
            let mut h: alsa::H = std::ptr::null_mut();
            if l.get::<alsa::Abre>(b"snd_pcm_open").ok()?(&mut h, c"default".as_ptr(), 0, 1) < 0 { return None; } // reproducir, sin bloquear
            if l.get::<alsa::Pon>(b"snd_pcm_set_params").ok()?(h, 2, 3, 2, HZ, 1, 250_000) < 0 { if let Ok(f) = l.get::<alsa::Uno>(b"snd_pcm_close") { f(h); } return None; } // S16_LE entrelazado, 250 ms
            Some(Altavoz { l, h, escritas: 0, quieto: false })
        }
    }
    fn retraso(&self) -> u64 { unsafe { let mut n = 0; match self.l.get::<alsa::Retraso>(b"snd_pcm_delay") { Ok(f) if f(self.h, &mut n) == 0 => n.max(0) as u64, _ => 0 } } }
    pub fn pausa(&mut self, p: bool) { self.quieto = p; unsafe { if let Ok(f) = self.l.get::<alsa::Dos>(b"snd_pcm_pause") { f(self.h, p as i32); } } }
    pub fn llena(&mut self, mut lee: impl FnMut(&mut [u8]) -> usize) -> usize {
        if self.quieto { return 1; }
        unsafe {
            let (Ok(libre), Ok(escribe), Ok(arregla)) = (self.l.get::<alsa::Largo>(b"snd_pcm_avail_update"), self.l.get::<alsa::Escribe>(b"snd_pcm_writei"), self.l.get::<alsa::Arregla>(b"snd_pcm_recover")) else { return 0 };
            let mut hueco = libre(self.h);
            if hueco < 0 { arregla(self.h, hueco as i32, 1); hueco = libre(self.h).max(0); }
            while hueco >= 1024 {
                let mut b = [0u8; 1024 * 4];
                let n = lee(&mut b) / 4;
                if n == 0 { break; }
                let mut k = 0;
                while k < n { let r = escribe(self.h, b[k * 4..].as_ptr().cast(), (n - k) as _); if r < 0 { if arregla(self.h, r as i32, 1) < 0 { return 0; } } else { k += r as usize; self.escritas += r as u64; if r == 0 { break; } } }
                hueco -= n as std::ffi::c_long;
            }
        }
        (self.retraso() > 0) as usize
    }
    pub fn sonadas(&self) -> Option<u64> { Some(self.escritas.saturating_sub(self.retraso())) }
}
#[cfg(unix)]
impl Drop for Altavoz { fn drop(&mut self) { unsafe { for n in [&b"snd_pcm_drop"[..], b"snd_pcm_close"] { if let Ok(f) = self.l.get::<alsa::Uno>(n) { f(self.h); } } } } }

/// Letras del sistema: texto, negrita, símbolos, ancho fijo e iconos.
#[cfg(windows)]
pub fn letras() -> Vec<(&'static str, Option<Vec<u8>>)> {
    let d = PathBuf::from(std::env::var("WINDIR").unwrap_or("C:\\Windows".into())).join("Fonts");
    [("ui", "segoeui.ttf"), ("neg", "seguisb.ttf"), ("sim", "seguisym.ttf"), ("mono", "consola.ttf"), ("ico", "segmdl2.ttf"), ("serif", "georgiab.ttf"), ("cursiva", "georgiai.ttf"), ("condensada", "bahnschrift.ttf")].map(|(n, a)| (n, std::fs::read(d.join(a)).ok())).into()
}
#[cfg(unix)]
pub fn letras() -> Vec<(&'static str, Option<Vec<u8>>)> {
    let busca = |l: &[&str]| l.iter().find_map(|a| ["truetype", "TTF", "", "google-noto", "dejavu-sans-fonts", "dejavu-sans-mono-fonts", "noto"].iter().find_map(|d| std::fs::read(Path::new("/usr/share/fonts").join(d).join(a)).ok()));
    vec![("ui", busca(&["noto/NotoSans-Regular.ttf", "NotoSans-Regular.ttf", "dejavu/DejaVuSans.ttf", "DejaVuSans.ttf", "liberation/LiberationSans-Regular.ttf"])),
        ("neg", busca(&["noto/NotoSans-Bold.ttf", "NotoSans-Bold.ttf", "dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf", "liberation/LiberationSans-Bold.ttf"])),
        ("sim", busca(&["dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"])),
        ("mono", busca(&["dejavu/DejaVuSansMono.ttf", "DejaVuSansMono.ttf", "noto/NotoSansMono-Regular.ttf", "NotoSansMono-Regular.ttf"])),
        ("serif", busca(&["noto/NotoSerif-Bold.ttf", "NotoSerif-Bold.ttf", "dejavu/DejaVuSerif-Bold.ttf", "DejaVuSerif-Bold.ttf", "liberation/LiberationSerif-Bold.ttf"])),
        ("cursiva", busca(&["noto/NotoSerif-Italic.ttf", "NotoSerif-Italic.ttf", "liberation/LiberationSerif-Italic.ttf"])),
        ("condensada", busca(&["liberation-narrow/LiberationSansNarrow-Bold.ttf", "liberation/LiberationSansNarrow-Bold.ttf", "dejavu/DejaVuSansCondensed-Bold.ttf", "DejaVuSansCondensed-Bold.ttf"])),
        ("ico", Some(include_bytes!("../iconos-linux.ttf").to_vec()))]
}
