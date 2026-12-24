package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"
)

// Dónde puede estar una IA y cómo se deja puesta la conexión aunque no se encuentre su programa.

// sitios son las carpetas donde dejan sus programas los instaladores habituales, después del PATH.
func (i *Instalador) sitios() []string {
	p, r, l := i.perfil, i.roaming, i.local
	v := []string{filepath.Join(p, ".local", "bin"), filepath.Join(p, ".claude", "local"), filepath.Join(p, ".claude", "local", "node_modules", ".bin"),
		filepath.Join(r, "npm"), filepath.Join(l, "Microsoft", "WinGet", "Links"), filepath.Join(p, "scoop", "shims"), filepath.Join(p, ".bun", "bin"),
		filepath.Join(p, ".opencode", "bin"), filepath.Join(l, "pnpm"), filepath.Join(l, "pnpm", "bin"), filepath.Join(l, "Yarn", "bin"), filepath.Join(l, "Volta", "bin"), filepath.Join(p, ".volta", "bin")}
	if !i.perfilDePrueba {
		v = append(v, filepath.Join(os.Getenv("ProgramFiles"), "nodejs"), filepath.Join(os.Getenv("ProgramData"), "chocolatey", "bin"))
		for _, e := range []string{"NVM_SYMLINK", "PNPM_HOME"} {
			if d := os.Getenv(e); d != "" {
				v = append(v, d)
			}
		}
	}
	// npm puede tener otra carpeta para los programas globales
	b, _ := os.ReadFile(filepath.Join(p, ".npmrc"))
	for x := range strings.Lines(string(b)) {
		if k, d, ok := strings.Cut(x, "="); ok && strings.TrimSpace(k) == "prefix" {
			if d = strings.Trim(strings.TrimSpace(d), `"'`); filepath.IsAbs(d) {
				v = append(v, d)
			}
		}
	}
	return v
}

// claudeDentro busca el Claude Code que traen dentro la aplicación de Claude para Windows y las extensiones de los editores.
func (i *Instalador) claudeDentro() string {
	mejor, fecha := "", int64(-1)
	mira := func(patron string) {
		v, _ := filepath.Glob(patron)
		for _, f := range v {
			if s, err := os.Stat(f); err == nil && !s.IsDir() && s.ModTime().UnixNano() > fecha {
				mejor, fecha = f, s.ModTime().UnixNano()
			}
		}
	}
	for _, d := range i.casasEscritorio() {
		mira(filepath.Join(llano(d), "claude-code", "*", "claude.exe"))
		mira(filepath.Join(llano(d), "claude-code", "*", "*", "claude.exe"))
	}
	if mejor != "" {
		return mejor
	}
	for _, e := range []string{".vscode", ".vscode-insiders", ".cursor", ".windsurf", ".antigravity"} {
		mira(filepath.Join(llano(i.perfil), e, "extensions", "anthropic.claude-code-*", "resources", "native-binary", "claude.exe"))
	}
	if mejor == "" {
		mira(filepath.Join(llano(i.local), "Microsoft", "WinGet", "Packages", "Anthropic.ClaudeCode_*", "claude.exe"))
	}
	return mejor
}

// llano quita el significado especial de los corchetes en los patrones: valen en nombres de carpeta.
func llano(d string) string { return strings.ReplaceAll(d, "[", "?") }

// casasEscritorio son las carpetas de datos de la aplicación de Claude para Windows, instalada suelta o como paquete.
func (i *Instalador) casasEscritorio() (v []string) {
	if d := filepath.Join(i.roaming, "Claude"); esDir(d) {
		v = append(v, d)
	}
	p, _ := filepath.Glob(filepath.Join(llano(i.local), "Packages", "Claude_*", "LocalCache", "Roaming", "Claude"))
	for _, d := range p {
		if esDir(d) {
			v = append(v, d)
		}
	}
	return v
}

// conexion es lo que hay que poner en cualquier programa que use MCP. Funciona en el equipo: no tiene dirección web.
func (i *Instalador) conexion() map[string]any {
	return map[string]any{"command": i.python(), "args": []string{i.servidor()}}
}

func (i *Instalador) conexionTexto() string {
	b, _ := enJSON(map[string]any{"mcpServers": map[string]any{nombre: i.conexion()}})
	return strings.TrimSpace(string(b))
}

func enJSON(v any) ([]byte, error) {
	var b bytes.Buffer
	e := json.NewEncoder(&b)
	e.SetEscapeHTML(false)
	e.SetIndent("", "  ")
	err := e.Encode(v)
	return b.Bytes(), err
}

// conectaArchivos apunta la conexión en los archivos de Claude: en los conectores de la aplicación de escritorio, si
// está, y en Claude Code cuando no se ha podido hacer con su propio programa.
func (i *Instalador) conectaArchivos(estado map[string]string) {
	if i.sinMCP {
		return
	}
	pon := func(id, donde, f string) {
		nuevo, err := i.ponConexion(f)
		switch {
		case err != nil:
			estado[id] = "no se pudo"
			i.sal.aviso("No he tocado " + f + ": " + err.Error() + ". Copia la conexión y añádela a mano.")
			return
		case nuevo:
			estado[id] = "puesto"
			i.cambiado("Conexión en " + donde)
		case estado[id] != "puesto":
			estado[id] = "ya estaba"
		}
		for _, x := range i.ap.Archivos {
			if misma(x, f) {
				return
			}
		}
		i.ap.Archivos = append(i.ap.Archivos, f)
		_ = i.apunta()
	}
	for _, d := range i.casasEscritorio() {
		pon("claude-escritorio", "los conectores de Claude para Windows", filepath.Join(d, "claude_desktop_config.json"))
	}
	if e := estado["claude"]; e == "" || e == "no se pudo" {
		pon("claude", "Claude Code", filepath.Join(i.perfil, ".claude.json"))
	}
}

// leeConfig lee un archivo de ajustes sin perder nada de lo que no conocemos. Si no se entiende, no se toca.
func leeConfig(f string) (todo, serv map[string]json.RawMessage, err error) {
	todo, serv = map[string]json.RawMessage{}, map[string]json.RawMessage{}
	b, err := os.ReadFile(f)
	if errors.Is(err, os.ErrNotExist) {
		return todo, serv, nil
	} else if err != nil {
		return nil, nil, err
	}
	if b = bytes.TrimSpace(bytes.TrimPrefix(b, []byte("\xef\xbb\xbf"))); len(b) > 0 && json.Unmarshal(b, &todo) != nil {
		return nil, nil, errors.New("no entiendo su contenido")
	}
	if x := todo["mcpServers"]; len(x) > 0 && json.Unmarshal(x, &serv) != nil {
		return nil, nil, errors.New("no entiendo su lista de conexiones")
	}
	if todo == nil {
		todo = map[string]json.RawMessage{}
	}
	if serv == nil {
		serv = map[string]json.RawMessage{}
	}
	return todo, serv, nil
}

func (i *Instalador) esNuestra(x json.RawMessage) bool {
	var c struct {
		Command string   `json:"command"`
		Args    []string `json:"args"`
	}
	igual := func(a, b string) bool { return strings.EqualFold(filepath.Clean(a), b) } // sin mirar el disco: al quitar, pueden no estar ya
	return json.Unmarshal(x, &c) == nil && len(c.Args) == 1 && igual(c.Command, i.python()) && igual(c.Args[0], i.servidor())
}

func (i *Instalador) ponConexion(f string) (bool, error) {
	todo, serv, err := leeConfig(f)
	if err != nil || i.esNuestra(serv[nombre]) {
		return false, err
	}
	serv[nombre], _ = enJSON(i.conexion())
	return true, guardaConfig(f, todo, serv)
}

// quitaConexion borra solo nuestra línea, y solo si sigue apuntando a esta carpeta.
func (i *Instalador) quitaConexion(f string) (bool, error) {
	todo, serv, err := leeConfig(f)
	if err != nil || !i.esNuestra(serv[nombre]) {
		return false, err
	}
	delete(serv, nombre)
	return true, guardaConfig(f, todo, serv)
}

// guardaConfig cambia el archivo de una vez, para que un corte no lo deje a medias.
func guardaConfig(f string, todo, serv map[string]json.RawMessage) error {
	if len(serv) > 0 {
		b, err := enJSON(serv)
		if err != nil {
			return err
		}
		todo["mcpServers"] = b
	} else {
		delete(todo, "mcpServers")
	}
	b, err := enJSON(todo)
	if err != nil {
		return err
	}
	t, err := os.CreateTemp(filepath.Dir(f), ".vs777-*")
	if err != nil {
		return err
	}
	_, err = t.Write(b)
	if err = errors.Join(err, t.Close()); err == nil {
		err = os.Rename(t.Name(), f)
	}
	if err != nil {
		_ = os.Remove(t.Name())
	}
	return err
}
