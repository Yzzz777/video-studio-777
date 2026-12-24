package main

import (
	"encoding/json"
	"fmt"
	"io"
	"os"
	"strings"
	"sync"
	"time"
)

// Salida cuenta lo que pasa: con colores y barra para una persona, o en líneas JSON para una IA.
type Salida struct {
	w                  io.Writer
	json, viva, abarra bool // viva: es una consola de verdad y admite colores
	mu                 sync.Mutex
	ultimo             time.Time
	avisos             []string
	oye                func(tipo, texto string) // la ventana y el modo MCP se enteran por aquí
}

func nuevaSalida(f *os.File, enJSON bool) *Salida {
	return &Salida{w: f, json: enJSON, viva: !enJSON && activaColores(f)}
}

func (s *Salida) color(c, t string) string {
	if !s.viva {
		return t
	}
	return "\x1b[" + c + "m" + t + "\x1b[0m"
}

// linea escribe un dato para la IA; en modo persona no hace nada.
func (s *Salida) linea(tipo string, datos map[string]any) {
	if !s.json {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if datos == nil {
		datos = map[string]any{}
	}
	datos["tipo"] = tipo
	e := json.NewEncoder(s.w)
	e.SetEscapeHTML(false)
	_ = e.Encode(datos)
}

// texto escribe solo para personas.
func (s *Salida) texto(f string, a ...any) {
	if s.json {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.borra()
	fmt.Fprintf(s.w, f+"\n", a...)
}

func (s *Salida) borra() {
	if s.abarra {
		fmt.Fprint(s.w, "\r\x1b[K")
		s.abarra = false
	}
}

func (s *Salida) marca(tipo, color, signo, t string) {
	if s.oye != nil {
		s.oye(tipo, t)
	}
	s.linea(tipo, map[string]any{"texto": t})
	s.texto("  %s %s", s.color(color, signo), t)
}
func (s *Salida) titulo(t string) { s.texto("\n%s", s.color("1;36", t)) }
func (s *Salida) paso(t string)   { s.marca("paso", "36", "·", t) }
func (s *Salida) hecho(t string)  { s.marca("hecho", "32", "√", t) }
func (s *Salida) aviso(t string) {
	s.mu.Lock()
	s.avisos = append(s.avisos, t)
	s.mu.Unlock()
	s.marca("aviso", "33", "!", t)
}

// progreso dibuja la barra, o manda una línea cada dos segundos si lo lee un programa.
func (s *Salida) progreso(que string, va, total int64) {
	s.mu.Lock()
	cada := 10 * time.Second
	if s.json {
		cada = 2 * time.Second
	} else if s.viva {
		cada = 150 * time.Millisecond
	}
	toca := total > 0 && (va >= total || time.Since(s.ultimo) >= cada)
	if toca {
		s.ultimo = time.Now()
	}
	s.mu.Unlock()
	if !toca {
		return
	}
	if s.json {
		s.linea("progreso", map[string]any{"texto": que, "bytes": va, "total": total, "porcentaje": va * 100 / total})
		return
	}
	n := int(min(va, total) * 24 / total)
	t := fmt.Sprintf("  %s%s %3d%%  %s de %s  %s", s.color("36", strings.Repeat("█", n)), strings.Repeat("░", 24-n), va*100/total, mb(va), mb(total), que)
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.viva {
		fmt.Fprint(s.w, "\r\x1b[K"+t)
		s.abarra = true
	} else {
		fmt.Fprintln(s.w, t)
	}
}

func coma(v float64, dec int) string {
	return strings.Replace(fmt.Sprintf("%.*f", dec, v), ".", ",", 1)
}

func mb(b int64) string {
	switch {
	case b >= 1e9:
		return coma(float64(b)/1e9, 1) + " GB"
	case b >= 1e6:
		return coma(float64(b)/1e6, 0) + " MB"
	}
	return coma(float64(b)/1e3, 0) + " KB"
}
