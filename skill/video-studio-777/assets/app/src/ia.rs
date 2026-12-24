//! Chat con la IA. Usa el programa oficial de cada una y la sesión que la persona tenga iniciada en él:
//! esta aplicación no pide, no ve y no guarda contraseñas ni claves.
use crate::datos::*;
use crate::motor::{Motor, Msg, Oculta, casa as mi_casa, en_terminal};
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::{env, fs, thread};

pub struct Marca { pub id: &'static str, pub nombre: &'static str, pub exe: &'static str, pub entra: &'static [&'static str], pub web: &'static str, pub probada: bool }

pub const MARCAS: [Marca; 4] = [
    Marca { id: "claude", nombre: "Claude", exe: "claude", entra: &["auth", "login"], web: "https://claude.com/claude-code", probada: true },
    Marca { id: "codex", nombre: "ChatGPT (Codex)", exe: "codex", entra: &["login"], web: "https://developers.openai.com/codex/cli", probada: false },
    Marca { id: "gemini", nombre: "Gemini", exe: "gemini", entra: &[], web: "https://github.com/google-gemini/gemini-cli", probada: false },
    Marca { id: "opencode", nombre: "OpenCode", exe: "opencode", entra: &["auth", "login"], web: "https://opencode.ai", probada: false },
];

pub enum Ev { Texto(String), Paso { quien: String, que: String }, Agente(String), Sesion(String), Fin { error: Option<String> }, Cuenta { id: String, dentro: bool, detalle: String } }

/// Busca el programa de una IA en el PATH, donde lo dejan los instaladores habituales y, si es Claude, dentro de su aplicación.
static HALLADO: Mutex<Option<PathBuf>> = Mutex::new(None);
static BUSCANDO: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

pub fn busca(exe: &str) -> Option<PathBuf> {
    // en WindowsApps está la ventana de Claude, no Claude Code
    let camino = env::var_os("PATH").map(|p| env::split_paths(&p).filter(|d| !d.to_string_lossy().to_lowercase().contains("windowsapps")).collect()).unwrap_or_default();
    busca_en(exe, camino, &mi_casa()).or_else(|| (exe == "claude").then(|| HALLADO.lock().unwrap().clone()).flatten().filter(|p| p.is_file()))
}

/// La última oportunidad: mira todos los discos. Lo que encuentra queda apuntado, y si no hay nada no repite hasta mañana.
fn a_fondo(m: &Motor) -> Option<PathBuf> {
    let nota = m.casa.raiz.join("motor/claude.txt");
    if let Ok(t) = fs::read_to_string(&nota) {
        let p = PathBuf::from(t.trim());
        if p.is_file() { return Some(p); }
        if t.trim().is_empty() && fs::metadata(&nota).and_then(|x| x.modified()).ok().and_then(|x| x.elapsed().ok()).is_some_and(|x| x.as_secs() < 86400) { return None; }
    }
    let mut raices = vec![mi_casa()];
    raices.extend(crate::sistema::discos());
    let r = recorre(&raices, std::time::Instant::now() + std::time::Duration::from_secs(120), &crate::sistema::es_de_anthropic);
    let _ = fs::create_dir_all(m.casa.raiz.join("motor"));
    let _ = fs::write(&nota, r.as_ref().map(|p| p.to_string_lossy().into_owned()).unwrap_or_default());
    r
}

/// Busca el programa carpeta a carpeta, sin seguir enlaces ni repetir. Solo vale el que esté firmado.
fn recorre(raices: &[PathBuf], tope: std::time::Instant, vale: &dyn Fn(&Path) -> bool) -> Option<PathBuf> {
    let exe = if cfg!(windows) { "claude.exe" } else { "claude" };
    for (n, raiz) in raices.iter().enumerate() {
        let mut cola = std::collections::VecDeque::from([raiz.clone()]);
        while let Some(d) = cola.pop_front() {
            if std::time::Instant::now() > tope { return None; }
            for f in fs::read_dir(&d).into_iter().flatten().flatten() {
                let (Ok(t), nombre) = (f.file_type(), f.file_name().to_string_lossy().to_lowercase()) else { continue };
                let p = f.path();
                if t.is_dir() {
                    if !["windows", "windowsapps", "temp", "$recycle.bin", "system volume information", "proc", "sys", "dev"].contains(&nombre.as_str()) && !raices[..n].contains(&p) { cola.push_back(p); }
                } else if t.is_file() && nombre == exe && !d.join("resources/app.asar").exists() && vale(&p) { return Some(p); } // con app.asar al lado es la ventana de Claude
            }
        }
    }
    None
}

/// Vuelve a buscar desde cero, también en los discos.
pub fn rebusca(m: &Motor, id: &'static str) { if id == "claude" { let _ = fs::remove_file(m.casa.raiz.join("motor/claude.txt")); } cuenta(m, id); }

fn busca_en(exe: &str, mut dirs: Vec<PathBuf>, casa: &Path) -> Option<PathBuf> {
    dirs.extend([".local/bin", ".claude/local", ".claude/local/node_modules/.bin", ".npm-global/bin", ".bun/bin", ".opencode/bin", ".volta/bin"].map(|d| casa.join(d)));
    if cfg!(windows) {
        dirs.extend(["Roaming/npm", "Local/Microsoft/WinGet/Links", "Local/pnpm", "Local/pnpm/bin", "Local/Yarn/bin", "Local/Volta/bin"].map(|d| casa.join("AppData").join(d)));
        dirs.push(casa.join("scoop/shims"));
        dirs.extend([("ProgramFiles", "nodejs"), ("ProgramData", "chocolatey/bin"), ("NVM_SYMLINK", ""), ("PNPM_HOME", "")].iter().filter_map(|(e, d)| env::var_os(e).map(|b| PathBuf::from(b).join(d))));
    } else { dirs.extend(["/usr/local/bin".into(), "/opt/homebrew/bin".into()]); }
    // npm puede tener otra carpeta para los programas globales
    let npm = fs::read_to_string(casa.join(".npmrc")).unwrap_or_default();
    if let Some(d) = npm.lines().filter_map(|l| l.split_once('=')).find(|(k, _)| k.trim() == "prefix").map(|(_, d)| PathBuf::from(d.trim().trim_matches(['"', '\'']))) { dirs.push(d.join("bin")); dirs.push(d); }
    let fines: &[&str] = if cfg!(windows) { &[".exe", ".cmd"] } else { &[""] };
    dirs.iter().filter(|d| d.is_absolute()).flat_map(|d| fines.iter().map(move |e| d.join(format!("{exe}{e}")))).find(|p| p.is_file()).or_else(|| (exe == "claude").then(|| claude_dentro(casa)).flatten())
}

fn dentro_de(d: &Path) -> Vec<PathBuf> { fs::read_dir(d).map(|x| x.flatten().map(|f| f.path()).collect()).unwrap_or_default() }
fn llamado(p: &Path, con: &str) -> bool { p.file_name().is_some_and(|n| n.to_string_lossy().starts_with(con)) }

/// Las carpetas de datos de la aplicación de Claude de escritorio, instalada suelta o como paquete de Windows.
fn casas_escritorio(casa: &Path) -> Vec<PathBuf> {
    let mut v = vec![casa.join("AppData/Roaming/Claude"), casa.join(".config/Claude")];
    v.extend(dentro_de(&casa.join("AppData/Local/Packages")).into_iter().filter(|p| llamado(p, "Claude_")).map(|p| p.join("LocalCache/Roaming/Claude")));
    v.retain(|d| d.is_dir());
    v
}

/// El Claude Code que traen dentro la aplicación de escritorio y las extensiones de los editores: el más reciente.
fn claude_dentro(casa: &Path) -> Option<PathBuf> {
    let exe = if cfg!(windows) { "claude.exe" } else { "claude" };
    let nuevo = |v: Vec<PathBuf>| v.into_iter().filter(|p| p.is_file()).max_by_key(|p| fs::metadata(p).and_then(|m| m.modified()).ok());
    let app = casas_escritorio(casa).iter().flat_map(|d| dentro_de(&d.join("claude-code"))).flat_map(|v| { let mut h: Vec<PathBuf> = dentro_de(&v).iter().map(|d| d.join(exe)).collect(); h.push(v.join(exe)); h }).collect();
    nuevo(app).or_else(|| nuevo([".vscode", ".vscode-insiders", ".cursor", ".windsurf", ".antigravity"].iter().flat_map(|e| dentro_de(&casa.join(e).join("extensions"))).filter(|p| llamado(p, "anthropic.claude-code-")).map(|p| p.join("resources/native-binary").join(exe)).collect()))
        .or_else(|| nuevo(dentro_de(&casa.join("AppData/Local/Microsoft/WinGet/Packages")).into_iter().filter(|p| llamado(p, "Anthropic.ClaudeCode")).map(|p| p.join(exe)).collect()))
}

/// Está la aplicación de Claude, pero todavía no ha bajado su Claude Code.
pub fn solo_escritorio() -> bool { let c = mi_casa(); busca("claude").is_none() && !casas_escritorio(&c).is_empty() }

/// La conexión, para pegarla en cualquier programa que use MCP. Es local: no tiene dirección web.
pub fn conexion(m: &Motor) -> String {
    serde_json::to_string_pretty(&json!({"mcpServers": {"video-studio-777": {"command": m.casa.python(), "args": [m.casa.skill.join("scripts/mcp_server.py")]}}})).unwrap_or_default()
}

/// Mira si hay una sesión iniciada preguntándoselo al propio programa.
pub fn cuenta(m: &Motor, id: &'static str) {
    let m = m.clone();
    thread::spawn(move || {
        let marca = MARCAS.iter().find(|x| x.id == id).unwrap();
        let mut exe = busca(marca.exe);
        if exe.is_none() && id == "claude" && cfg!(windows) {
            if BUSCANDO.swap(true, std::sync::atomic::Ordering::SeqCst) { return; } // ya hay otra búsqueda en marcha
            let _ = m.tx.send(Msg::Ia(Ev::Cuenta { id: id.into(), dentro: false, detalle: "buscando".into() }));
            m.ctx.request_repaint();
            exe = a_fondo(&m);
            HALLADO.lock().unwrap().clone_from(&exe);
            BUSCANDO.store(false, std::sync::atomic::Ordering::SeqCst);
        }
        let (dentro, detalle) = match exe {
            None if id == "claude" && solo_escritorio() => (false, "sin code".to_owned()),
            None => (false, "no instalado".to_owned()),
            Some(p) if id == "claude" => {
                let o = Command::new(p).args(["auth", "status"]).oculta().stdin(Stdio::null()).output();
                let v: V = o.ok().and_then(|o| serde_json::from_slice(&o.stdout).ok()).unwrap_or(V::Null);
                (v.b("loggedIn"), if v.b("loggedIn") { v.s("subscriptionType").to_owned() } else { "sin sesión".into() })
            }
            Some(_) => (true, "instalado".to_owned()),
        };
        let _ = m.tx.send(Msg::Ia(Ev::Cuenta { id: id.into(), dentro, detalle }));
        m.ctx.request_repaint();
    });
}

/// Abre la ventana de inicio de sesión del propio programa.
pub fn entra(id: &str) -> Result<(), String> {
    let marca = MARCAS.iter().find(|x| x.id == id).ok_or("IA desconocida")?;
    let p = busca(marca.exe).ok_or(format!("{} no está instalado.", marca.nombre))?;
    en_terminal(&p, marca.entra)
}

pub struct Charla { hijo: Arc<Mutex<Option<Child>>>, entrada: Option<ChildStdin>, pub marca: &'static str }

fn mata(c: &mut Child) {
    // con sus procesos hijos, entre ellos el servidor MCP
    crate::motor::mata(c.id());
    let _ = c.wait();
}

impl Drop for Charla { fn drop(&mut self) { self.entrada = None; if let Some(c) = self.hijo.lock().unwrap().as_mut() { mata(c); } } }

fn prepara(m: &Motor, marca: &str, modelo: &str, exe: &Path, proyecto: &Path, sesion: &str, texto: &str) -> Result<Command, String> {
    let ia = m.casa.skill.join("assets/ia");
    let servidor = json!({"command": m.casa.python(), "args": [m.casa.skill.join("scripts/mcp_server.py")], "env": {"VS777_PROYECTOS": m.casa.proyectos}});
    let director = fs::read_to_string(ia.join("director.md")).map_err(|_| "Falta assets/ia/director.md en la skill.")?;
    let carpeta = proyecto.join("vivo");
    let _ = fs::create_dir_all(&carpeta);
    let mut c = Command::new(exe);
    c.current_dir(proyecto).env("VS777_PROYECTOS", &m.casa.proyectos);
    let completo = format!("{director}\n\n---\n{texto}");
    match marca {
        "claude" => {
            let f = carpeta.join("mcp.json");
            fs::write(&f, json!({"mcpServers": {"estudio": servidor}}).to_string()).map_err(|e| e.to_string())?;
            let agentes = fs::read_to_string(ia.join("agentes.json")).map_err(|_| "Falta assets/ia/agentes.json en la skill.")?;
            let ag = carpeta.join("agentes.json");
            fs::write(&ag, agentes).map_err(|e| e.to_string())?;
            let dir = carpeta.join("director.md");
            fs::write(&dir, &director).map_err(|e| e.to_string())?;
            // Solo puede usar las herramientas del estudio y repartir trabajo: ni consola, ni archivos, ni internet.
            c.args(["-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--include-partial-messages"])
                .args(["--tools", "Agent", "--allowedTools", "mcp__estudio,Agent", "--permission-mode", "dontAsk", "--restricted", "--strict-mcp-config", "--disable-slash-commands", "--no-chrome"])
                .arg("--mcp-config").arg(&f).arg("--agents").arg(&ag).arg("--system-prompt").arg(&director);
            c.args(["--model", if modelo.is_empty() { "best" } else { modelo }]); // «best» es siempre el mejor de la cuenta
            if !sesion.is_empty() { c.args(["--resume", sesion]); }
        }
        "codex" => {
            let q = |v: &V| v.to_string();
            c.arg("exec");
            if !sesion.is_empty() { c.args(["resume", sesion]); }
            c.args(["--json", "--skip-git-repo-check", "-c", &format!("mcp_servers.estudio.command={}", q(&servidor["command"])), "-c", &format!("mcp_servers.estudio.args={}", q(&servidor["args"]))]);
            c.arg(if sesion.is_empty() { completo.as_str() } else { texto });
        }
        "gemini" => {
            let d = proyecto.join(".gemini");
            fs::create_dir_all(&d).map_err(|e| e.to_string())?;
            fs::write(d.join("settings.json"), json!({"mcpServers": {"estudio": {"command": servidor["command"], "args": servidor["args"], "env": servidor["env"], "trust": true}}}).to_string()).map_err(|e| e.to_string())?;
            c.args(["--output-format", "stream-json", "--allowed-mcp-server-names", "estudio", "-p", &completo]);
        }
        _ => {
            let mut orden = vec![servidor["command"].clone()];
            orden.extend(servidor["args"].as_array().cloned().unwrap_or_default());
            c.env("OPENCODE_CONFIG_CONTENT", json!({"mcp": {"estudio": {"type": "local", "command": orden, "environment": servidor["env"], "enabled": true}},
                "permission": {"*": "deny", "estudio_*": "allow"}}).to_string());
            c.args(["run", "--format", "json"]);
            if !sesion.is_empty() { c.args(["--session", sesion]); }
            c.arg(if sesion.is_empty() { completo.as_str() } else { texto });
        }
    }
    Ok(c)
}

impl Charla {
    /// Empieza a responder. Los subagentes llegan con el identificador de la llamada que los creó.
    pub fn abre(m: &Motor, marca: &'static str, modelo: &str, proyecto: &Path, sesion: &str, texto: &str) -> Result<Charla, String> {
        let info = MARCAS.iter().find(|x| x.id == marca).unwrap();
        let exe = busca(info.exe).ok_or(format!("{} no está instalado en este equipo.", info.nombre))?;
        let mut c = prepara(m, marca, modelo, &exe, proyecto, sesion, texto)?;
        c.stdout(Stdio::piped()).stderr(Stdio::piped()).stdin(if marca == "claude" { Stdio::piped() } else { Stdio::null() }).oculta();
        let mut h = c.spawn().map_err(|e| format!("No se pudo abrir {}: {e}", info.nombre))?;
        let (sale, err) = (h.stdout.take().unwrap(), h.stderr.take().unwrap());
        let mut ch = Charla { entrada: h.stdin.take(), hijo: Arc::new(Mutex::new(Some(h))), marca };
        let fallo = Arc::new(Mutex::new(String::new()));
        { let f = fallo.clone(); thread::spawn(move || for l in BufReader::new(err).lines().map_while(Result::ok) { if !l.trim().is_empty() { let mut g = f.lock().unwrap(); *g = l; } }); }
        let (m, hijo) = (m.clone(), ch.hijo.clone());
        thread::spawn(move || {
            let (mut quien, mut fin) = (std::collections::HashMap::<String, String>::new(), false);
            for l in BufReader::new(sale).lines().map_while(Result::ok) {
                let Ok(v) = serde_json::from_str::<V>(&l) else { continue };
                for e in entiende(marca, &v, &mut quien) {
                    if matches!(e, Ev::Fin { .. }) { fin = true; }
                    let _ = m.tx.send(Msg::Ia(e));
                }
                m.ctx.request_repaint();
            }
            let codigo = hijo.lock().unwrap().as_mut().and_then(|c| c.wait().ok()).and_then(|s| s.code());
            if !fin {
                let f = fallo.lock().unwrap().clone();
                let _ = m.tx.send(Msg::Ia(Ev::Fin { error: (codigo != Some(0)).then(|| if f.is_empty() { "La IA se ha cerrado antes de terminar.".into() } else { f }) }));
                m.ctx.request_repaint();
            }
        });
        if marca == "claude" { ch.dice(texto)?; }
        Ok(ch)
    }
    pub fn dice(&mut self, texto: &str) -> Result<(), String> {
        let e = self.entrada.as_mut().ok_or("La conversación está cerrada.")?;
        writeln!(e, "{}", json!({"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": texto}]}})).and_then(|_| e.flush()).map_err(|e| e.to_string())
    }
}

fn recorta(s: &str, n: usize) -> String { let s = s.replace('\n', " "); if s.chars().count() > n { s.chars().take(n).collect::<String>() + "…" } else { s } }

/// Cuenta en una línea lo que hace una herramienta, con datos reales de la llamada.
fn paso(nombre: &str, a: &V) -> String {
    let n = nombre.rsplit("__").next().unwrap_or(nombre).trim_start_matches("estudio_");
    let e = a.n("escena") as i64;
    match n {
        "editar_escena" => format!("Cambia la escena {e}: {}", a.get("cambios").and_then(V::as_object).map(|o| o.keys().cloned().collect::<Vec<_>>().join(", ")).unwrap_or_default()),
        "nueva_escena" => format!("Añade la escena {e} ({})", a["contenido"].s("tipo")),
        "mover_escena" => format!("Mueve la escena {e} al puesto {}", a.n("a") as i64),
        "quitar_escena" => format!("Quita la escena {e}"),
        "nueva_capa" => match a["contenido"].s("tipo") { "imagen" => "Coloca una foto".into(), "video" => "Coloca un vídeo".into(), "audio" => "Añade un sonido".into(), _ => format!("Escribe «{}»", recorta(&limpio(a["contenido"].s("texto")), 40)) },
        "editar_capa" => format!("Ajusta la capa {}: {}", a.s("capa"), a.get("cambios").and_then(V::as_object).map(|o| o.keys().cloned().collect::<Vec<_>>().join(", ")).unwrap_or_default()),
        "quitar_capa" => format!("Quita la capa {}", a.s("capa")),
        "buscar_imagenes" => format!("Busca imágenes de «{}»", recorta(a.s("texto"), 40)),
        "usar_imagen" => "Descarga la imagen elegida".into(),
        "mirar_canal" => "Mira el canal que le has dado".into(),
        "estudiar_video" => "Estudia el ritmo y el color de tu vídeo de ejemplo".into(),
        "guardar_estilo" => "Guarda tu estilo".into(),
        "manejar_app" => "Te enseña una parte de la aplicación".into(),
        "nuevo_proyecto" => "Crea un proyecto".into(),
        "abrir_app" => "Abre la aplicación".into(),
        "controlar" => "Controla el trabajo en marcha".into(),
        "ajustes_del_video" => format!("Ajusta {}", a.get("cambios").and_then(V::as_object).map(|o| o.keys().cloned().collect::<Vec<_>>().join(", ")).unwrap_or_default()),
        "ver_fotogramas" => "Mira cómo queda".into(),
        "ajustar_a_la_voz" => "Graba la voz y cuadra las escenas".into(),
        "guardar_version" => "Guarda una versión nueva".into(),
        "hacer_prueba" => format!("Hace una prueba de {}", a.s("plan")),
        "abrir_borrador" => "Abre el borrador".into(),
        "perfil_de_estilo" => "Lee tu estilo".into(),
        "tipos_de_escena" => "Consulta las escenas disponibles".into(),
        "ver_borrador" | "ver_proyecto" | "ver_plan" | "listar_proyectos" => "Mira el proyecto".into(),
        "listar_voces" => "Mira las voces".into(),
        "listar_sonidos" => "Mira los sonidos y la música".into(),
        "analizar_video" => "Analiza el vídeo grabado".into(),
        "guardar_montaje" => "Guarda el montaje".into(),
        "progreso" => "Mira el progreso".into(),
        "exportar" => "Exporta el vídeo".into(),
        "Agent" | "Task" => format!("Llama a {}: {}", a.s("subagent_type"), recorta(a.s("description"), 60)),
        o => o.replace('_', " "),
    }
}

fn entiende(marca: &str, v: &V, quien: &mut std::collections::HashMap<String, String>) -> Vec<Ev> {
    let mut o = vec![];
    if marca == "claude" {
        let padre = v.s("parent_tool_use_id");
        let nombre = quien.get(padre).cloned().unwrap_or_else(|| "director".into());
        match v.s("type") {
            "system" if v.s("subtype") == "init" => {
                o.push(Ev::Sesion(v.s("session_id").into()));
                if let Some(s) = v.l("mcp_servers").iter().find(|s| s.s("name") == "estudio") { if s.s("status") == "failed" { o.push(Ev::Fin { error: Some("No se ha podido conectar con el estudio (MCP).".into()) }); } }
            }
            "stream_event" if padre.is_empty() => {
                let e = &v["event"];
                if e.s("type") == "content_block_delta" && e["delta"].s("type") == "text_delta" { o.push(Ev::Texto(e["delta"].s("text").into())); }
                if e.s("type") == "content_block_start" && e["content_block"].s("type") == "text" { o.push(Ev::Texto("\n".into())); }
            }
            "assistant" => for b in v["message"].l("content") {
                if b.s("type") == "tool_use" {
                    if matches!(b.s("name"), "Agent" | "Task") { quien.insert(b.s("id").into(), b["input"].s("subagent_type").into()); o.push(Ev::Agente(b["input"].s("subagent_type").into())); }
                    o.push(Ev::Paso { quien: nombre.clone(), que: paso(b.s("name"), &b["input"]) });
                }
            },
            "result" => o.push(Ev::Fin { error: v.b("is_error").then(|| { let r = v.s("result"); if r.is_empty() { v.s("subtype").to_owned() } else { r.to_owned() } }) }),
            _ => {}
        }
        return o;
    }
    // Los demás programas: cada uno con su formato de líneas JSON.
    match (marca, v.s("type")) {
        ("codex", "thread.started") => o.push(Ev::Sesion(v.s("thread_id").into())),
        ("codex", "item.completed") if v["item"].s("type") == "agent_message" => o.push(Ev::Texto(format!("{}\n", v["item"].s("text")))),
        ("codex", "item.started") if v["item"].s("type") == "mcp_tool_call" => o.push(Ev::Paso { quien: "director".into(), que: paso(v["item"].s("tool"), &v["item"]["arguments"]) }),
        ("codex", "turn.completed") => o.push(Ev::Fin { error: None }),
        ("codex", "turn.failed" | "error") => o.push(Ev::Fin { error: Some(if v["error"].s("message").is_empty() { v.s("message") } else { v["error"].s("message") }.to_owned()) }),
        ("gemini", "init") => o.push(Ev::Sesion(v.s("session_id").into())),
        ("gemini", "message") if v.s("role") == "assistant" => o.push(Ev::Texto(v.s("content").into())),
        ("gemini", "tool_use") => o.push(Ev::Paso { quien: "director".into(), que: paso(v.s("tool_name"), &v["parameters"]) }),
        ("gemini", "result") => o.push(Ev::Fin { error: (v.s("status") == "error").then(|| v["error"].s("message").to_owned()) }),
        ("opencode", t) => {
            if !v.s("sessionID").is_empty() && quien.insert("s".into(), String::new()).is_none() { o.push(Ev::Sesion(v.s("sessionID").into())); }
            match t {
                "text" => o.push(Ev::Texto(format!("{}\n", v["part"].s("text")))),
                "tool_use" => o.push(Ev::Paso { quien: "director".into(), que: paso(v["part"].s("tool"), &v["part"]["state"]["input"]) }),
                "error" => o.push(Ev::Fin { error: Some(if v["error"]["data"].s("message").is_empty() { v["error"].s("name") } else { v["error"]["data"].s("message") }.to_owned()) }),
                _ => {}
            }
        }
        _ => {}
    }
    o
}

#[cfg(test)]
mod pruebas {
    use super::*;
    #[test]
    fn encuentra_claude_donde_este() {
        let casa = env::temp_dir().join(format!("vs777-ia-{}", std::process::id()));
        let exe = if cfg!(windows) { "claude.exe" } else { "claude" };
        assert_eq!(busca_en("claude", vec![], &casa), None);
        for d in [".vscode/extensions/anthropic.claude-code-2.1.0/resources/native-binary", "AppData/Local/Packages/Claude_abc/LocalCache/Roaming/Claude/claude-code/2.1.1", "AppData/Roaming/Claude/claude-code/2.1.2/3a05", ".local/bin"] {
            let f = casa.join(d).join(exe);
            fs::create_dir_all(f.parent().unwrap()).unwrap();
            fs::write(&f, "x").unwrap();
            assert_eq!(busca_en("claude", vec![], &casa).map(|p| p.canonicalize().unwrap()), Some(f.canonicalize().unwrap()));
            thread::sleep(std::time::Duration::from_millis(30));
        }
        let en = |t: u64, si: bool| recorre(&[casa.join("nada"), casa.clone()], std::time::Instant::now() + std::time::Duration::from_secs(t), &|_| si);
        assert!(en(30, true).is_some() && en(30, false).is_none() && en(0, true).is_none());
        fs::create_dir_all(casa.join(".local/bin/resources")).unwrap();
        fs::write(casa.join(".local/bin/resources/app.asar"), "x").unwrap();
        assert!(!en(30, true).unwrap().starts_with(casa.join(".local"))); // esa es la ventana de Claude
        let _ = fs::remove_dir_all(&casa);
    }
}
