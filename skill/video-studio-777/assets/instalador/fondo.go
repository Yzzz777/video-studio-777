package main

import (
	"errors"
	"io/fs"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

// La última oportunidad de encontrar Claude Code: mirar todos los discos del equipo.

var fondo struct {
	sync.Mutex
	hecho bool
	ruta  string
}

const topeFondo = 25 * time.Second

func (i *Instalador) claudeAFondo() string {
	if i.op.quitar || i.op.sinIA {
		return ""
	}
	if i.perfilDePrueba {
		return recorre([]string{i.perfil}, time.Now().Add(topeFondo), i.firmado)
	}
	fondo.Lock()
	defer fondo.Unlock()
	if !fondo.hecho || fondo.ruta != "" && !hay(fondo.ruta) {
		raices := []string{i.perfil, os.Getenv("ProgramFiles"), os.Getenv("ProgramFiles(x86)")}
		for _, d := range i.discos() {
			raices = append(raices, d.Letra+`\`)
		}
		fondo.ruta, fondo.hecho = recorre(raices, time.Now().Add(topeFondo), i.firmado), true
	}
	return fondo.ruta
}

var errTope = errors.New("se acabó el tiempo")

// recorre busca claude.exe carpeta a carpeta, sin seguir enlaces y sin repetir. Solo vale el que esté firmado.
func recorre(raices []string, tope time.Time, vale func(string) bool) (r string) {
	visto := map[string]bool{}
	for _, raiz := range raices {
		if raiz == "" {
			continue
		}
		err := filepath.WalkDir(raiz, func(p string, d fs.DirEntry, err error) error {
			if time.Now().After(tope) {
				return errTope
			}
			if err != nil {
				if d != nil && d.IsDir() {
					return fs.SkipDir // sin permiso para entrar
				}
				return nil
			}
			n := strings.ToLower(d.Name())
			if d.IsDir() {
				if k := strings.ToLower(filepath.Clean(p)); p != raiz && (visto[k] || n == "windows" || n == "windowsapps" || n == "temp" || n == "$recycle.bin" || n == "system volume information") {
					return fs.SkipDir
				}
				return nil
			}
			// con app.asar al lado es la ventana de Claude, no Claude Code
			if n == "claude.exe" && !hay(filepath.Join(filepath.Dir(p), "resources", "app.asar")) && vale(p) {
				r = p
				return fs.SkipAll
			}
			return nil
		})
		if r != "" || errors.Is(err, errTope) {
			return r
		}
		visto[strings.ToLower(filepath.Clean(raiz))] = true
	}
	return ""
}

// firmadoPorAnthropic comprueba con Windows que el programa es de Anthropic: por el disco puede haber cualquier cosa con ese nombre.
func firmadoPorAnthropic(p string) bool {
	i := &Instalador{}
	ps := filepath.Join(os.Getenv("SystemRoot"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
	r, err := i.ejecuta(time.Minute, ps, "-NoProfile", "-NonInteractive", "-Command",
		"$s=Get-AuthenticodeSignature -LiteralPath '"+strings.ReplaceAll(p, "'", "''")+"'; if ($s.Status -eq 'Valid' -and $s.SignerCertificate.Subject -match 'O=\"Anthropic, PBC\"') {'si'}")
	return err == nil && strings.TrimSpace(r) == "si"
}
