package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"syscall"
	"time"
)

// Modo MCP: un mensaje JSON por línea. Con todo instalado es una pasarela hacia el servidor de la skill; en un equipo
// sin nada ofrece solo mirar, instalar y abrir, y al terminar pasa a ser esa pasarela sin que haya que reconectar.
type servidorMCP struct {
	op     Opciones
	sal    io.Writer
	nuevo  func(Opciones, *Salida) (*Instalador, error)
	espera time.Duration // cuánto se retiene una respuesta larga antes de contestar «sigue en marcha»
	puerta sync.Mutex    // las respuestas salen enteras, de una en una
	mu     sync.Mutex    // protege lo de abajo
	inicio json.RawMessage
	raiz   string
	hijo   *hijo
	obra   *obra
}

type hijo struct {
	c   *exec.Cmd
	ent io.WriteCloser
	fin chan struct{}
}

// obra es una instalación en marcha o terminada.
type obra struct {
	id      string // el mensaje que la pidió, por si lo cancelan
	i       *Instalador
	cancela context.CancelFunc
	fin     chan struct{}
	mu      sync.Mutex
	que     string
}

type mensaje struct {
	ID     json.RawMessage `json:"id"`
	Method string          `json:"method"`
	Params json.RawMessage `json:"params"`
}

var protocolos = []string{"2025-06-18", "2025-03-26", "2024-11-05"}

func sirveMCP(o Opciones, ent io.Reader, sal io.Writer) int {
	o.si, o.noAbrir = true, true
	s := &servidorMCP{op: o, sal: sal, nuevo: nuevo, espera: 50 * time.Second}
	return s.sirve(ent)
}

func (s *servidorMCP) sirve(ent io.Reader) int {
	i, err := s.mira(s.op)
	if err != nil {
		fmt.Fprintln(os.Stderr, "Instalador777:", err)
	}
	if s.raiz = i.raiz; i.completa(i.raiz) {
		if err := s.conecta(); err != nil {
			fmt.Fprintln(os.Stderr, "Instalador777:", err)
			return 1
		}
	}
	r := bufio.NewReaderSize(ent, 1<<16)
	for {
		linea, err := r.ReadBytes('\n')
		if linea = bytes.TrimSpace(linea); len(linea) > 0 {
			s.recibe(linea)
		}
		if err != nil {
			break
		}
	}
	return s.cierra()
}

// mira prepara un instalador con esas opciones, sin cambiar nada.
func (s *servidorMCP) mira(o Opciones) (*Instalador, error) {
	i, err := s.nuevo(o, &Salida{w: io.Discard})
	if err == nil {
		err = i.prepara()
	}
	return i, err
}

func (s *servidorMCP) escribe(linea []byte) {
	s.puerta.Lock()
	defer s.puerta.Unlock()
	_, _ = s.sal.Write(append(linea, '\n'))
}

func (s *servidorMCP) manda(v map[string]any) {
	v["jsonrpc"] = "2.0"
	var b bytes.Buffer
	e := json.NewEncoder(&b)
	e.SetEscapeHTML(false)
	_ = e.Encode(v)
	s.escribe(bytes.TrimSpace(b.Bytes()))
}

func (s *servidorMCP) contesta(id json.RawMessage, r any) {
	s.manda(map[string]any{"id": id, "result": r})
}

func (s *servidorMCP) texto(id json.RawMessage, v map[string]any, malo bool) {
	b, _ := json.Marshal(v)
	s.contesta(id, map[string]any{"content": []any{map[string]any{"type": "text", "text": string(b)}}, "isError": malo})
}

// conecta arranca el servidor de la skill con el Python instalado.
func (s *servidorMCP) conecta() error {
	s.mu.Lock()
	ya := s.hijo != nil
	s.mu.Unlock()
	if ya {
		return nil
	}
	i := &Instalador{raiz: s.raiz}
	c := exec.Command(i.python(), i.servidor())
	c.Dir, c.Stderr = s.raiz, os.Stderr
	c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}
	ent, e1 := c.StdinPipe()
	sal, e2 := c.StdoutPipe()
	if err := errors.Join(e1, e2); err != nil {
		return err
	}
	if err := c.Start(); err != nil {
		return fmt.Errorf("el motor no arranca: %w", err)
	}
	h := &hijo{c: c, ent: ent, fin: make(chan struct{})}
	s.mu.Lock()
	s.hijo = h
	inicio := s.inicio
	s.mu.Unlock()
	const saludo = "video-studio-777-inicio"
	if inicio != nil { // la IA ya se presentó a este programa: se le presenta también al servidor de verdad
		_, _ = fmt.Fprintf(ent, "{\"jsonrpc\":\"2.0\",\"id\":%q,\"method\":\"initialize\",\"params\":%s}\n{\"jsonrpc\":\"2.0\",\"method\":\"notifications/initialized\"}\n", saludo, inicio)
	}
	go func() {
		defer close(h.fin)
		r := bufio.NewReaderSize(sal, 1<<16)
		for {
			linea, err := r.ReadBytes('\n')
			if linea = bytes.TrimRight(linea, "\r\n"); len(linea) > 0 {
				var m mensaje
				if inicio != nil && len(linea) < 1<<16 && json.Unmarshal(linea, &m) == nil && string(m.ID) == `"`+saludo+`"` {
					inicio = nil // esta respuesta era para este programa
				} else {
					s.escribe(linea)
				}
			}
			if err != nil {
				return
			}
		}
	}()
	return nil
}

// cierra termina en orden: el servidor sale solo al quedarse sin entrada.
func (s *servidorMCP) cierra() int {
	s.mu.Lock()
	h, o := s.hijo, s.obra
	s.mu.Unlock()
	if o != nil {
		o.cancela()
		select {
		case <-o.fin:
		case <-time.After(10 * time.Second):
		}
	}
	if h == nil {
		return 0
	}
	_ = h.ent.Close()
	select {
	case <-h.fin:
	case <-time.After(20 * time.Second):
		_ = h.c.Process.Kill()
	}
	_ = h.c.Wait()
	return max(0, h.c.ProcessState.ExitCode())
}

func (s *servidorMCP) recibe(linea []byte) {
	s.mu.Lock()
	h, o := s.hijo, s.obra
	s.mu.Unlock()
	var m mensaje
	if h != nil && o == nil { // pasarela pura: los mensajes no se tocan ni se leen
		if _, err := h.ent.Write(append(linea, '\n')); err != nil {
			fmt.Fprintln(os.Stderr, "Instalador777: el motor se ha cerrado:", err)
		}
		return
	}
	if err := json.Unmarshal(linea, &m); err != nil {
		s.manda(map[string]any{"id": nil, "error": map[string]any{"code": -32700, "message": "JSON no válido"}})
		return
	}
	var p struct {
		Name      string          `json:"name"`
		Arguments json.RawMessage `json:"arguments"`
		Version   string          `json:"protocolVersion"`
		RequestID json.RawMessage `json:"requestId"`
		Meta      struct {
			Token json.RawMessage `json:"progressToken"`
		} `json:"_meta"`
	}
	_ = json.Unmarshal(m.Params, &p)
	if h != nil { // recién instalado: solo se atiende aquí lo que la IA aún crea que son las órdenes de antes
		if m.Method != "tools/call" || p.Name != "estado" && p.Name != "instalar" && !(p.Name == "abrir_app" && !bytes.Contains(p.Arguments, []byte("proyecto"))) {
			_, _ = h.ent.Write(append(linea, '\n'))
			return
		}
	}
	if m.Method == "notifications/cancelled" && o != nil && string(p.RequestID) == o.id {
		o.cancela()
	}
	if m.ID == nil {
		return
	}
	switch m.Method {
	case "initialize":
		s.mu.Lock()
		s.inicio = m.Params
		s.mu.Unlock()
		if !slices.Contains(protocolos, p.Version) {
			p.Version = protocolos[0]
		}
		s.contesta(m.ID, map[string]any{"protocolVersion": p.Version, "capabilities": map[string]any{"tools": map[string]any{"listChanged": true}},
			"serverInfo":   map[string]any{"name": nombre, "title": carpeta, "version": s.version()},
			"instructions": "Video Studio 777 todavía no está instalado en este equipo. Llama a instalar sin confirmado para ver las descargas; enséñaselas a la persona, pregúntale la carpeta y si quiere acceso directo, espera su sí y repite con confirmado: true. Al terminar, dale las gracias con el texto que recibas."})
	case "ping":
		s.contesta(m.ID, map[string]any{})
	case "tools/list":
		s.contesta(m.ID, map[string]any{"tools": s.herramientas()})
	case "tools/call":
		switch p.Name {
		case "estado":
			s.estado(m.ID)
		case "instalar":
			go s.instalar(m.ID, p.Arguments, p.Meta.Token)
		case "abrir_app":
			s.abrir(m.ID)
		default:
			s.texto(m.ID, map[string]any{"error": "No existe la herramienta " + p.Name + " hasta que Video Studio 777 esté instalado. Usa instalar."}, true)
		}
	default:
		s.manda(map[string]any{"id": m.ID, "error": map[string]any{"code": -32601, "message": "Método no admitido"}})
	}
}

func (s *servidorMCP) version() string {
	i, _ := s.mira(s.op)
	return si(versionDe(i.org.skill), "0")
}

func (s *servidorMCP) herramientas() []map[string]any {
	i, _ := s.mira(s.op)
	t := func(n, d string, lee, red bool, props map[string]any) map[string]any {
		return map[string]any{"name": n, "description": d, "inputSchema": map[string]any{"type": "object", "properties": props, "additionalProperties": false},
			"annotations": map[string]any{"readOnlyHint": lee, "destructiveHint": false, "idempotentHint": true, "openWorldHint": red}}
	}
	return []map[string]any{
		t("estado", "Qué hay instalado de Video Studio 777, qué falta y, si se está instalando, cómo va.", true, false, map[string]any{}),
		t("instalar", "Instala Video Studio 777 en este equipo. Sin confirmado no cambia nada: devuelve las descargas (nombre, tamaño, dominio y licencia) y lo que hay que preguntar. "+
			"Enseña la lista a la persona, pregúntale en qué carpeta y si quiere acceso directo, y solo cuando diga que sí repite con confirmado: true. Puede tardar varios minutos: si responde en_marcha, sigue con estado.", false, true, map[string]any{
			"carpeta":        map[string]any{"type": "string", "description": "Ruta completa que ha elegido la persona. Se propone " + i.porDefecto()},
			"acceso_directo": map[string]any{"type": "boolean", "description": "Lo que haya dicho la persona sobre el acceso directo en el Escritorio"},
			"voces":          map[string]any{"type": "array", "items": map[string]any{"type": "string", "enum": i.voces()}, "description": "Voces elegidas. Si falta, davefx; vacía, ninguna"},
			"subtitulos":     map[string]any{"type": "boolean", "description": "Añade los subtítulos automáticos"},
			"uso":            map[string]any{"type": "string", "enum": ids(usos), "description": "Para qué lo va a usar, si lo ha dicho"},
			"estilo":         map[string]any{"type": "string", "enum": append([]string{}, i.idsPerfiles()...), "description": "Estilo que ha elegido, si lo ha dicho"},
			"nivel":          map[string]any{"type": "string", "enum": ids(niveles), "description": "Su experiencia editando, si la ha dicho"},
			"confirmado":     map[string]any{"type": "boolean", "description": "true solo cuando la persona haya visto las descargas y haya dicho que sí"}}),
		t("abrir_app", "Abre Video Studio 777, si ya está instalado.", false, false, map[string]any{}),
	}
}

func (s *servidorMCP) estado(id json.RawMessage) {
	s.mu.Lock()
	o := s.obra
	s.mu.Unlock()
	if o != nil {
		s.texto(id, o.cuenta(), o.mal())
		return
	}
	i, err := s.mira(s.op)
	if err != nil {
		s.fallo(id, err)
		return
	}
	i.eq = i.mira(i.raiz)
	falta := []string{}
	for _, p := range i.piezas() {
		falta = append(falta, p.nombre())
	}
	s.texto(id, map[string]any{"instalado": i.completa(i.raiz), "carpeta": i.raiz, "falta": append(falta, "la aplicación"), "equipo": i.eq, "version": versionDe(i.org.skill), "sigue_con": "instalar, sin confirmado"}, false)
}

func (s *servidorMCP) fallo(id json.RawMessage, err error) {
	f := fallo{err.Error(), "Vuelve a intentarlo.", 1}
	errors.As(err, &f)
	s.texto(id, map[string]any{"error": f.que, "que_hacer": f.haz}, true)
}

func (s *servidorMCP) abrir(id json.RawMessage) {
	i, _ := s.mira(s.op)
	s.mu.Lock()
	i.raiz = s.raiz
	s.mu.Unlock()
	if !i.completa(i.raiz) {
		s.texto(id, map[string]any{"error": "Video Studio 777 todavía no está instalado. Usa instalar."}, true)
		return
	}
	i.abre()
	s.texto(id, map[string]any{"abierta": i.res["abierta"] == true}, i.res["abierta"] != true)
}

func (s *servidorMCP) instalar(id, args, token json.RawMessage) {
	var a struct {
		Carpeta    *string   `json:"carpeta"`
		Acceso     *bool     `json:"acceso_directo"`
		Voces      *[]string `json:"voces"`
		Subtitulos bool      `json:"subtitulos"`
		Uso        string    `json:"uso"`
		Estilo     string    `json:"estilo"`
		Nivel      string    `json:"nivel"`
		Confirmado bool      `json:"confirmado"`
	}
	if len(args) > 0 {
		d := json.NewDecoder(bytes.NewReader(args))
		d.DisallowUnknownFields()
		if err := d.Decode(&a); err != nil {
			s.texto(id, map[string]any{"error": "Argumentos no válidos: carpeta, uso, estilo y nivel (texto), acceso_directo, subtitulos y confirmado (sí o no) y voces (lista)."}, true)
			return
		}
	}
	s.mu.Lock()
	o := s.obra
	s.mu.Unlock()
	if o != nil && (!o.acabada() || !o.mal()) {
		s.texto(id, o.cuenta(), false)
		return
	}
	op := s.op
	if a.Carpeta != nil {
		if op.destino = *a.Carpeta; !filepath.IsAbs(op.destino) {
			s.texto(id, map[string]any{"error": "La carpeta tiene que ser una ruta completa, por ejemplo C:\\Users\\nombre\\Video Studio 777."}, true)
			return
		}
	}
	if op.subtitulos = a.Subtitulos; a.Voces != nil {
		op.voces, op.sinVoces = *a.Voces, len(*a.Voces) == 0
	}
	op.sinAcceso, op.uso, op.estilo, op.nivel = a.Acceso != nil && !*a.Acceso, a.Uso, a.Estilo, a.Nivel
	i, err := s.mira(op)
	if err == nil && tam(i.org.app) <= 0 {
		err = fallo{"falta " + exeApp + " junto al instalador", "Usa el paquete completo.", 1}
	}
	if err == nil {
		err = i.equipo()
	}
	if err != nil {
		s.fallo(id, err)
		return
	}
	ps := i.piezas()
	if !a.Confirmado || a.Carpeta == nil || a.Acceso == nil {
		lista, total, copias := i.lista(ps)
		r := map[string]any{"instalado": false, "carpeta": i.raiz, "descargas": lista, "total_bytes": total, "total": mb(total), "se_copia": copias, "hacen_falta_mb": hueco(ps), "libres_mb": i.eq.Disco,
			"se_conecta_con": i.nombresIA(), "avisos": append([]string{}, i.sal.avisos...), "que_esperar": queEsperar(i.eq.Perfil), "pregunta": i.preguntas(),
			"que_hacer": "No he cambiado nada. Enseña las descargas a la persona con su tamaño y su origen, pregúntale el disco y la carpeta y si quiere acceso directo en el Escritorio, y espera su sí. Las demás preguntas son opcionales: hazlas en una sola vez y sin insistir. Después repite instalar con carpeta, acceso_directo, lo que haya respondido y confirmado: true."}
		s.texto(id, r, false)
		return
	}
	if !unicoAbierto() {
		s.texto(id, map[string]any{"error": "Ya hay otro instalador trabajando.", "que_hacer": "Espera a que termine."}, true)
		return
	}
	s.trabaja(id, token, i, ps)
}

// trabaja instala en otra gorutina. Contesta al terminar o, si tarda, avisa de que sigue en marcha.
func (s *servidorMCP) trabaja(id, token json.RawMessage, i *Instalador, ps []Pieza) {
	o := &obra{id: string(id), i: i, fin: make(chan struct{}), que: "Empezando"}
	i.ctx, o.cancela = context.WithCancel(context.Background())
	i.sal.oye = func(tipo, t string) {
		if tipo == "paso" {
			o.mu.Lock()
			o.que = t
			o.mu.Unlock()
		}
	}
	s.mu.Lock()
	s.obra = o
	s.mu.Unlock()
	go func() {
		defer cierraMutex()
		if i.termina(i.haz(ps)) == 0 || i.completa(i.raiz) && i.res["aplicacion"] != nil {
			s.mu.Lock()
			s.raiz = i.raiz
			s.mu.Unlock()
			if err := s.conecta(); err != nil {
				i.res["avisos"] = append(i.sal.avisos, err.Error())
			}
		}
		close(o.fin)
	}()
	limite := s.espera
	if token != nil {
		limite *= 4 // con avisos de progreso la IA sabe que sigue vivo
	}
	reloj, tope := time.NewTicker(time.Second), time.After(limite)
	defer reloj.Stop()
	antes := -1.0
	for {
		select {
		case <-o.fin:
			s.texto(id, o.cuenta(), o.mal())
			s.cambian()
			return
		case <-tope:
			s.texto(id, o.cuenta(), false)
			<-o.fin
			s.cambian()
			return
		case <-reloj.C:
			if v := float64(int(i.av.parte() * 100)); token != nil && v > antes {
				antes = v
				o.mu.Lock()
				que := o.que
				o.mu.Unlock()
				s.manda(map[string]any{"method": "notifications/progress", "params": map[string]any{"progressToken": token, "progress": v, "total": 100, "message": que}})
			}
		}
	}
}

func (s *servidorMCP) cambian() {
	s.mu.Lock()
	h := s.hijo
	s.mu.Unlock()
	if h != nil {
		s.manda(map[string]any{"method": "notifications/tools/list_changed"})
	}
}

func (o *obra) acabada() bool {
	select {
	case <-o.fin:
		return true
	default:
		return false
	}
}

func (o *obra) mal() bool { return o.acabada() && o.i.res["ok"] != true }

func (o *obra) cuenta() map[string]any {
	if !o.acabada() {
		o.mu.Lock()
		defer o.mu.Unlock()
		a := &o.i.av
		return map[string]any{"en_marcha": true, "porcentaje": int(a.parte() * 100), "haciendo": o.que, "descargado": mb(a.bajado.Load()), "de": mb(a.porBajar.Load()), "sigue_con": "estado"}
	}
	r := map[string]any{}
	for k, v := range o.i.res {
		if k != "pregunta" && k != "carpeta_por_defecto" {
			r[k] = v
		}
	}
	if r["ok"] == true {
		r["instalado"] = true
		r["que_hacer"] = "Dile a la persona dónde ha quedado y dale las gracias con el texto de «gracias». Ofrécele abrirla con abrir_app. Ya puedes usar todas las herramientas del estudio."
	}
	return r
}

func (i *Instalador) nombresIA() []string {
	v := []string{}
	for _, x := range ias {
		if i.eq.IA[x.id] != "" && x.pon != nil {
			v = append(v, x.nombre)
		}
	}
	if len(i.casasEscritorio()) > 0 {
		v = append(v, "Claude para Windows")
	}
	return v
}

// lista prepara las descargas y lo que se copia, para enseñarlo.
func (i *Instalador) lista(ps []Pieza) (lista []map[string]any, total int64, copias []string) {
	lista, copias = []map[string]any{}, []string{}
	for _, p := range ps {
		if p.local != "" {
			copias = append(copias, p.nombre())
			continue
		}
		total += p.r.bytes()
		lista = append(lista, map[string]any{"id": p.id, "nombre": p.r.Titulo, "dominio": p.r.dominios(), "bytes": p.r.bytes(), "tamano": strings.TrimSpace(mb(p.r.bytes())), "licencia": p.r.Licencia})
	}
	return lista, total, copias
}
