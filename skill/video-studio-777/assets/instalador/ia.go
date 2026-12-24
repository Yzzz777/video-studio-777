package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// Las IA que se saben conectar. Cada una usa su propio programa y la sesión que la persona ya tenga: aquí no se
// piden, leen ni guardan contraseñas ni claves.
var ias = []struct {
	id, nombre      string
	ver, quita, pon []string // PY y SRV se cambian por el Python y el servidor instalados
}{
	{"claude", "Claude Code", []string{"mcp", "get", nombre}, []string{"mcp", "remove", "--scope", "user", nombre}, []string{"mcp", "add", "--scope", "user", nombre, "--", "PY", "SRV"}},
	{"codex", "Codex", []string{"mcp", "get", nombre}, []string{"mcp", "remove", nombre}, []string{"mcp", "add", nombre, "--", "PY", "SRV"}},
	{"gemini", "Gemini CLI", []string{"mcp", "list"}, []string{"mcp", "remove", "--scope", "user", nombre}, []string{"mcp", "add", "--scope", "user", nombre, "PY", "SRV"}},
	{"opencode", "OpenCode", nil, nil, nil},
}

func (i *Instalador) carpetaSkill() string {
	return filepath.Join(i.perfil, ".claude", "skills", nombre)
}

// enClaude pone la skill en Claude Code. Si hay otra con ese nombre que no es nuestra, no la toca.
func (i *Instalador) enClaude() {
	dst, de := i.carpetaSkill(), filepath.Join(i.raiz, "skill", nombre)
	nota := filepath.Join(dst, "carpeta.txt")
	i.res["skill"] = dst
	if v, _ := archivos(dst); len(v) > 0 && !hay(nota) { // una carpeta vacía no es de nadie
		if i.org.mia == "" || !misma(i.org.mia, dst) {
			i.res["skill"] = ""
			i.sal.aviso("Ya hay otra skill con ese nombre en " + dst + ". No la he tocado.")
			return
		}
		i.ap.SkillYaEstaba = true // la puso la persona y este programa vive dentro: solo se apunta dónde está lo demás
	}
	err := i.actualizaSkill(de, dst, nota)
	if err != nil {
		i.fallos = append(i.fallos, "no he podido poner la skill en Claude: "+err.Error())
		return
	}
	i.ap.Skill = dst
	_ = i.apunta()
}

func (i *Instalador) actualizaSkill(de, dst, nota string) error {
	if masNueva(versionDe(dst), versionDe(de)) {
		i.sal.aviso("La skill de Claude ya es más nueva: no la cambio.")
	} else if conj, err := i.conjunto(de); err != nil {
		return err
	} else if !iguales(conj, dst) {
		sobran, err := resta(conj, dst)
		if err != nil {
			return err
		}
		if err := i.pone(conj, dst, sobran); err != nil {
			return err
		}
		i.cambiado("Skill en Claude Code")
	}
	if b, _ := os.ReadFile(nota); strings.TrimSpace(string(b)) != i.raiz {
		return os.WriteFile(nota, []byte(i.raiz), 0o644)
	}
	return nil
}

func (i *Instalador) conectaIA() {
	estado := map[string]string{}
	i.res["mcp"] = estado
	for _, x := range ias {
		exe := i.eq.IA[x.id]
		switch {
		case exe == "" || i.sinMCP:
			continue
		case x.id == "opencode":
			estado[x.id] = "a mano"
			i.explicaOpenCode(exe)
		case i.registrado(exe, x.ver):
			estado[x.id] = "ya estaba"
			if i.ap.MCP[x.id] == "" {
				i.apuntaMCP(x.id, exe)
			}
		default:
			if err := i.registra(exe, x.quita, x.pon); err != "" {
				estado[x.id] = "no se pudo"
				i.sal.aviso("No he podido conectar " + x.nombre + ": " + err + ". Puedes hacerlo a mano: " + x.id + " " + strings.Join(i.rellena(x.pon, `"`), " "))
				continue
			}
			estado[x.id] = "puesto"
			i.apuntaMCP(x.id, exe)
			i.cambiado("Conexión MCP con " + x.nombre)
		}
	}
	i.conectaArchivos(estado)
}

func (i *Instalador) apuntaMCP(id, exe string) {
	if i.ap.MCP == nil {
		i.ap.MCP = map[string]string{}
	}
	i.ap.MCP[id] = exe
	_ = i.apunta()
}

func (i *Instalador) rellena(v []string, comillas string) []string {
	r := append([]string{}, v...)
	for k := range r {
		switch r[k] {
		case "PY":
			r[k] = comillas + i.python() + comillas
		case "SRV":
			r[k] = comillas + i.servidor() + comillas
		}
	}
	return r
}

// registrado pregunta a la propia IA si ya tiene la conexión y si apunta a esta carpeta.
func (i *Instalador) registrado(exe string, ver []string) bool {
	r, err := i.ejecuta(time.Minute, exe, ver...)
	llano := func(t string) string {
		return strings.ToLower(strings.ReplaceAll(strings.ReplaceAll(t, `\\`, `\`), "/", `\`))
	}
	return err == nil && strings.Contains(llano(r), llano(i.python())) && strings.Contains(llano(r), llano(i.servidor()))
}

func (i *Instalador) registra(exe string, quita, pon []string) string {
	args := i.rellena(pon, "")
	if e := strings.ToLower(filepath.Ext(exe)); (e == ".cmd" || e == ".bat") && strings.ContainsAny(strings.Join(args, ""), `%"&|<>^!`) {
		return "la ruta de la carpeta tiene símbolos que su programa no admite"
	}
	_, _ = i.ejecuta(time.Minute, exe, quita...) // si no estaba, da igual
	r, err := i.ejecuta(time.Minute, exe, args...)
	if err != nil {
		return ultima(r, err)
	}
	return ""
}

func (i *Instalador) explicaOpenCode(exe string) {
	var datos any = map[string]any{nombre: map[string]any{"type": "local", "command": []string{i.python(), i.servidor()}}}
	if r, _ := i.ejecuta(30*time.Second, exe, "--version"); !strings.HasPrefix(strings.TrimSpace(r), "1.") {
		datos = map[string]any{"servers": datos} // desde la versión 2 van dentro de «servers»
	}
	b, _ := json.Marshal(map[string]any{"mcp": datos})
	f := filepath.Join(i.perfil, ".config", "opencode", "opencode.json")
	i.opencode = string(b)
	i.res["opencode"] = map[string]string{"archivo": f, "anadir": i.opencode}
	i.sal.paso("OpenCode se conecta a mano. Añade esto a " + f + ":")
	i.sal.texto("    %s", b)
}

func (i *Instalador) quitaSkill(yaEstaba bool) error {
	dst := i.carpetaSkill() // nunca se borra una ruta leída de un archivo
	b, err := os.ReadFile(filepath.Join(dst, "carpeta.txt"))
	if err != nil || !strings.EqualFold(strings.TrimSpace(string(b)), i.raiz) {
		return nil // ya no está, o ahora es de otra carpeta
	}
	sobran := []string{"carpeta.txt"}
	if !yaEstaba {
		v, err := archivos(dst)
		if err != nil {
			return err
		}
		sobran = sobran[:0]
		for rel := range v {
			sobran = append(sobran, rel)
		}
	}
	t, err := i.taller(dst)
	if err != nil {
		return err
	}
	defer os.RemoveAll(t)
	if err := cambia("", dst, sobran, filepath.Join(t, "anterior")); err != nil {
		return err
	}
	_ = os.Remove(dst)
	return nil
}
