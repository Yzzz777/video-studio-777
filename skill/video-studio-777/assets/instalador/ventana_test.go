package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"image"
	"image/color"
	"image/png"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
	"time"
	"unsafe"
)

// TestMain deja que este mismo programa haga de Python: así se prueba la pasarela MCP con un proceso de verdad.
func TestMain(m *testing.M) {
	if strings.EqualFold(filepath.Base(os.Args[0]), "python.exe") {
		if len(os.Args) > 1 && strings.HasSuffix(os.Args[1], "mcp_server.py") {
			r := bufio.NewReader(os.Stdin)
			for {
				l, err := r.ReadBytes('\n')
				var x mensaje
				if json.Unmarshal(l, &x) == nil && x.ID != nil {
					fmt.Printf(`{"jsonrpc":"2.0","id":%s,"result":{"soy":"el motor","pide":%q}}`+"\n", x.ID, x.Method)
				}
				if err != nil {
					os.Exit(0)
				}
			}
		}
		os.Exit(0)
	}
	os.Exit(m.Run())
}

func (b *banco) pythonDeVerdad() {
	yo, _ := os.Executable()
	exe, err := os.ReadFile(yo)
	vale(b.t, err == nil, "%v", err)
	py := b.base["python"]
	py.Archivos = []Archivo{b.s.archivo("pyv.zip", paquete(map[string]string{"python.exe": string(exe), "python314.dll": "dll"}))}
	b.base["python"] = py
}

// lento reparte una respuesta en trozos, para ver el progreso y poder cancelar.
func (b *banco) lento(ruta string, trozos int, pausa time.Duration) {
	b.s.trampa = func(w http.ResponseWriter, r *http.Request, _ int) bool {
		d := b.s.datos[r.URL.Path]
		if !strings.HasSuffix(r.URL.Path, ruta) || r.Header.Get("Range") != "" {
			return false
		}
		w.Header().Set("Content-Length", fmt.Sprint(len(d)))
		for k := range trozos {
			if _, err := w.Write(d[k*len(d)/trozos : (k+1)*len(d)/trozos]); err != nil {
				return true
			}
			w.(http.Flusher).Flush()
			time.Sleep(pausa)
		}
		return true
	}
}

type charla struct {
	t   *testing.T
	ent io.WriteCloser
	sal *bufio.Reader
	fin chan int
}

func (b *banco) charla(yo string) *charla {
	b.entorno()
	b.t.Setenv("VS777_SIN_MCP", "1")
	er, ew := io.Pipe()
	sr, sw := io.Pipe()
	s := &servidorMCP{op: Opciones{si: true, noAbrir: true}, sal: sw, nuevo: b.nuevo(yo), espera: 20 * time.Second}
	c := &charla{t: b.t, ent: ew, sal: bufio.NewReader(sr), fin: make(chan int, 1)}
	go func() { c.fin <- s.sirve(er); sw.Close() }()
	return c
}

func (c *charla) di(t string) { _, _ = io.WriteString(c.ent, t+"\n") }

func (c *charla) lee() map[string]any {
	c.t.Helper()
	l, err := c.sal.ReadBytes('\n')
	vale(c.t, err == nil, "no contesta: %v", err)
	var m map[string]any
	vale(c.t, json.Unmarshal(l, &m) == nil && m["jsonrpc"] == "2.0", "no es JSON-RPC: %s", l)
	return m
}

// orden llama a una herramienta y devuelve su texto ya leído, junto con los avisos que llegaron antes.
func (c *charla) orden(id int, nombre, args string) (r map[string]any, malo bool, avisos []map[string]any) {
	c.t.Helper()
	c.di(fmt.Sprintf(`{"jsonrpc":"2.0","id":%d,"method":"tools/call","params":{"name":%q,"arguments":%s,"_meta":{"progressToken":"p%d"}}}`, id, nombre, args, id))
	for {
		m := c.lee()
		if m["id"] != float64(id) {
			avisos = append(avisos, m)
			continue
		}
		x := m["result"].(map[string]any)
		t := x["content"].([]any)[0].(map[string]any)["text"].(string)
		vale(c.t, json.Unmarshal([]byte(t), &r) == nil, "texto: %s", t)
		return r, x["isError"] == true, avisos
	}
}

func TestMCPDesdeCero(t *testing.T) {
	b := nuevoBanco(t)
	b.pythonDeVerdad()
	c := b.charla(filepath.Join(b.origen, exeYo))
	c.di(`{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{}}}`)
	r := c.lee()["result"].(map[string]any)
	vale(t, r["protocolVersion"] == "2025-06-18" && r["serverInfo"].(map[string]any)["name"] == nombre, "saludo: %v", r)
	c.di(`{"jsonrpc":"2.0","method":"notifications/initialized"}`)
	c.di(`{"jsonrpc":"2.0","id":2,"method":"tools/list"}`)
	vale(t, len(c.lee()["result"].(map[string]any)["tools"].([]any)) == 3, "herramientas")
	c.di(`esto no es json`)
	vale(t, c.lee()["error"].(map[string]any)["code"] == -32700.0, "JSON roto")

	e, malo, _ := c.orden(3, "estado", `{}`)
	vale(t, !malo && e["instalado"] == false && len(e["falta"].([]any)) == 5, "estado: %v", e)
	_, malo, _ = c.orden(4, "abrir_app", `{}`)
	vale(t, malo, "abre algo que no está instalado")
	raiz := filepath.Join(b.casa, "Estudio")
	args := fmt.Sprintf(`{"carpeta":%q,"acceso_directo":false`, raiz)
	for k, a := range []string{`{}`, args + `}`, `{"confirmado":true}`} { // sin el sí, o sin haber preguntado la carpeta, solo enseña
		e, malo, _ = c.orden(10+k, "instalar", a)
		vale(t, !malo && len(e["descargas"].([]any)) == 4 && len(e["pregunta"].([]any)) == 7 && len(b.s.pedidos) == 0 && !hay(raiz), "%s: %v", a, e)
	}
	for k, a := range []string{`{"carpeta":"aqui"}`, `{"voces":["pepito"]}`, `{"orden":"borra"}`, `{"uso":"volar"}`, `{"confirmado":"si"}`, fmt.Sprintf(`{"carpeta":%q}`, filepath.Join(b.casa, "AppData", "Local", "x"))} {
		_, malo, _ = c.orden(20+k, "instalar", a)
		vale(t, malo, "se ha aceptado %s", a)
	}

	b.lento("/pyv.zip", 8, 300*time.Millisecond)
	e, malo, avisos := c.orden(30, "instalar", args+`,"confirmado":true}`)
	vale(t, !malo && e["ok"] == true && strings.HasPrefix(e["gracias"].(string), "¡Gracias"), "instalar: %v", e)
	antes := -1.0
	for _, a := range avisos {
		p := a["params"].(map[string]any)
		vale(t, a["method"] == "notifications/progress" && p["progressToken"] == "p30" && p["progress"].(float64) > antes, "aviso: %v", a)
		antes = p["progress"].(float64)
	}
	vale(t, len(avisos) > 0, "no ha avisado del progreso")
	vale(t, hay(filepath.Join(raiz, exeApp)) && !hay(filepath.Join(b.casa, "Desktop", carpeta+".lnk")), "no ha hecho caso a lo pedido")
	vale(t, c.lee()["method"] == "notifications/tools/list_changed", "no avisa de las herramientas nuevas")
	c.di(`{"jsonrpc":"2.0","id":"x-40","method":"tools/list"}`) // y ya contesta el motor
	m := c.lee()
	vale(t, m["id"] == "x-40" && m["result"].(map[string]any)["soy"] == "el motor", "pasarela: %v", m)
	e, _, _ = c.orden(41, "estado", `{}`)
	vale(t, e["instalado"] == true, "estado al final: %v", e)
	c.ent.Close()
	vale(t, <-c.fin == 0, "no termina bien")

	c = b.charla(filepath.Join(raiz, exeYo)) // otro día: pasarela desde el primer mensaje
	c.di(`{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}`)
	vale(t, c.lee()["result"].(map[string]any)["soy"] == "el motor", "no hace de pasarela")
	c.ent.Close()
	vale(t, <-c.fin == 0, "la pasarela no termina bien")
}

func TestMCPCancela(t *testing.T) {
	b := nuevoBanco(t)
	b.lento("/py.zip", 10, 200*time.Millisecond)
	c := b.charla(filepath.Join(b.origen, exeYo))
	go func() {
		time.Sleep(700 * time.Millisecond)
		c.di(`{"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":5}}`)
	}()
	e, malo, _ := c.orden(5, "instalar", fmt.Sprintf(`{"carpeta":%q,"acceso_directo":true,"confirmado":true}`, filepath.Join(b.casa, "Estudio")))
	vale(t, malo && strings.Contains(e["error"].(string), "cancelado") && !hay(filepath.Join(b.casa, "Estudio", exeApp)), "cancelar: %v", e)
	c.ent.Close()
	<-c.fin
}

func TestCancelaYSigue(t *testing.T) {
	b := nuevoBanco(t)
	b.entorno()
	t.Setenv("VS777_SIN_MCP", "1")
	hace := func(ctx context.Context) (*Instalador, error) {
		i, _ := b.nuevo(filepath.Join(b.origen, exeYo))(Opciones{si: true}, &Salida{w: io.Discard})
		vale(t, i.prepara() == nil && i.equipo() == nil, "prepara")
		i.ctx = ctx
		return i, i.haz(i.piezas())
	}
	b.lento("/ff.zip", 10, 300*time.Millisecond)
	ctx, para := context.WithTimeout(context.Background(), 1500*time.Millisecond)
	defer para()
	i, err := hace(ctx)
	vale(t, err != nil && strings.Contains(err.Error(), "cancelado") && !hay(filepath.Join(i.raiz, exeApp)), "cancelar: %v", err)
	vale(t, i.av.parte() < 1 && i.av.parte() > 0, "avance: %v", i.av.parte())
	i.deshaz()
	vale(t, !hay(i.raiz), "deshacer ha dejado algo en %s", i.raiz)
	b.s.trampa = nil
	i, err = hace(context.Background())
	vale(t, err == nil && i.av.parte() == 1, "seguir: %v %v", err, i.av.parte())
}

func TestDesinstalaConDatos(t *testing.T) {
	b := nuevoBanco(t)
	t.Setenv("VS777_SIN_MCP", "1")
	yo, raiz := filepath.Join(b.origen, exeYo), filepath.Join(b.casa, carpeta)
	b.lanza(yo, "--si")
	pon(t, filepath.Join(raiz, "proyectos", "uno", "proyecto.json"), "{}")
	i, _ := b.nuevo(yo)(Opciones{quitar: true}, &Salida{w: io.Discard})
	vale(t, i.prepara() == nil, "prepara")
	n, peso := i.datos()
	vale(t, n == 1 && peso > 0 && len(i.queQuita()) == 5, "%d %d %v", n, peso, i.queQuita())
	vale(t, i.desinstala(true) == nil && len(i.fallos) == 0 && !hay(raiz), "ha quedado algo: %v", i.fallos)

	// En una carpeta que ya venía completa, la aplicación no la puso el instalador: no la quita.
	b.lanza(yo, "--si", "--destino", b.origen)
	b.lanza(yo, "--quitar", "--si", "--destino", b.origen)
	vale(t, hay(filepath.Join(b.origen, exeApp)) && hay(filepath.Join(b.origen, "skill", nombre, "SKILL.md")), "ha borrado una carpeta que no instaló")
}

func TestClaveDePruebas(t *testing.T) {
	vale(t, claveDe("", false) == claveReal && claveDe("", true) == "" && claveDe("Software", true) == "" && claveDe(`Software\Cosa`, true) == `Software\Cosa`, "claves")
}

// Con VS777_VENTANA=carpeta abre la ventana detrás de las demás, sin quitar el foco, recorre los pasos con mensajes y
// guarda una captura de cada uno.
func TestVentana(t *testing.T) {
	dir := os.Getenv("VS777_VENTANA")
	if dir == "" {
		t.Skip("sin VS777_VENTANA no se abre ninguna ventana")
	}
	b := nuevoBanco(t)
	b.entorno()
	t.Setenv("VS777_SIN_MCP", "1")
	for id, x := range map[string]string{"davefx": "Davefx, España", "ald": "Ald, México"} {
		r := b.recurso[id]
		r.Titulo = x
		b.recurso[id] = r
	}
	b.recurso["daniela"] = Recurso{Tipo: "voz", Titulo: "Daniela, Argentina", Destino: "voces", Licencia: "CC BY-SA 4.0", Archivos: []Archivo{b.s.archivo("dani.onnx", gordo)}}
	b.recurso["sharvard"] = Recurso{Tipo: "voz", Titulo: "Sharvard, España", Destino: "voces", Licencia: "CC BY 3.0", Archivos: []Archivo{b.s.archivo("shar.onnx", gordo)}}
	b.discos = append(b.discos, Disco{Letra: "D:", Nombre: "Datos", Libre: 410 * gb, Total: 931 * gb, Tipo: "disco duro", Interno: true})
	b.version("0.4.0")
	if p, err := os.ReadFile(filepath.Join("..", "perfiles.json")); err == nil { // los estilos de verdad, para ver cómo quedan
		pon(t, filepath.Join(b.origen, "skill", nombre, "assets", "perfiles.json"), string(p))
	}
	b.s.datos["/ff.zip"] = append(gordo, b.s.datos["/ff.zip"]...)
	ff := b.base["ffmpeg"]
	ff.Titulo, ff.Archivos[0].Bytes, ff.Archivos[0].SHA256 = "FFmpeg 9.0.2 essentials (gyan.dev)", int64(len(b.s.datos["/ff.zip"])), sha(b.s.datos["/ff.zip"])
	b.base["ffmpeg"] = ff
	b.lento("/ff.zip", 40, 200*time.Millisecond)
	yo := filepath.Join(b.origen, exeYo)

	abre := func(o Opciones, f func(v *Ventana)) int {
		v := &Ventana{nuevo: b.nuevo(yo), sitio: &[4]int32{40, 20}} // nace escondida y se enseña detrás de todo lo demás
		bien := false
		go func() {
			defer func() { // si algo falla a mitad, la ventana no se queda abierta
				if !bien {
					v.enVentana(func() { v.termina(9) })
				}
			}()
			for k := 0; k < 100 && v.foco == 0; k++ {
				time.Sleep(50 * time.Millisecond)
			}
			usr.llama("SetWindowPos", v.h, 1, 0, 0, 0, 0, 0x53)
			if os.Getenv("VS777_PPP") == "144" { // como al llevar la ventana a una pantalla de más resolución
				usr.llama("SendMessageW", v.h, 0x2E0, 144|144<<16, uintptr(unsafe.Pointer(v.sitio)))
			}
			f(v)
			bien = true
		}()
		return v.corre(o)
	}
	espera := func(v *Ventana, titulo string) {
		for range 200 {
			if strings.Contains(v.pag.titulo, titulo) {
				time.Sleep(150 * time.Millisecond)
				return
			}
			time.Sleep(50 * time.Millisecond)
		}
		t.Errorf("no llega la página %q, sigue en %q", titulo, v.pag.titulo)
	}
	mirada := func(v *Ventana) { // espera a que acabe de comprobar la carpeta
		for k := 0; k < 100 && (k < 3 || v.asistir.mirando); k++ {
			time.Sleep(100 * time.Millisecond)
		}
		time.Sleep(200 * time.Millisecond)
	}
	pulsa := func(v *Ventana, id int) {
		usr.llama("SendMessageW", v.busca(id).h, 0xF5, 0, 0)
		time.Sleep(250 * time.Millisecond)
	}
	tecla := func(v *Ventana, k uintptr) { // al control que tenga el teclado, como haría Windows
		v.enVentana(func() {
			h := usr.llama("GetFocus")
			if h == 0 {
				h = v.ctl[0].h
			}
			usr.llama("PostMessageW", h, 0x100, k, 0)
		})
		time.Sleep(250 * time.Millisecond)
	}
	foco := func(v *Ventana) string { // qué control tiene el teclado
		r := make(chan string, 1)
		v.enVentana(func() {
			f := usr.llama("GetFocus")
			for _, c := range v.ctl {
				if c.h == f {
					r <- c.texto
					return
				}
			}
			r <- ""
		})
		return <-r
	}
	cod := abre(Opciones{}, func(v *Ventana) {
		espera(v, "Instalar")
		captura(t, v, dir, "0-bienvenida")
		pulsa(v, idSiguiente)
		espera(v, "Dónde")
		usr.llama("SendMessageW", v.busca(idCarpeta).h, 0x0C, 0, uintptr(unsafe.Pointer(w16(`C:\Windows\Video Studio 777`))))
		mirada(v)
		captura(t, v, dir, "1-disco-no-vale")
		vale(t, v.busca(idSiguiente).apagado, "deja seguir con una carpeta del sistema")
		usr.llama("SendMessageW", v.busca(idCarpeta).h, 0x0C, 0, uintptr(unsafe.Pointer(w16(filepath.Join(b.casa, "Mis programas", carpeta)))))
		mirada(v)
		captura(t, v, dir, "1-disco-a-mano")
		pulsa(v, idDisco+1)
		mirada(v)
		vale(t, v.asistir.ruta == `D:\`+carpeta && v.escrito(idCarpeta) == v.asistir.ruta, "la tarjeta no cambia la ruta: %q", v.asistir.ruta)
		captura(t, v, dir, "1-disco")
		usr.llama("SendMessageW", v.busca(idCarpeta).h, 0x0C, 0, uintptr(unsafe.Pointer(w16(filepath.Join(b.casa, "Mis programas", carpeta)))))
		mirada(v)
		pulsa(v, idSiguiente)
		espera(v, "Para qué")
		pulsa(v, idLibre)
		pulsa(v, idLibre+1)
		captura(t, v, dir, "2-uso")
		pulsa(v, idSiguiente)
		espera(v, "Qué estilo")
		pulsa(v, idLibre+1)
		captura(t, v, dir, "3-estilo")
		pulsa(v, idSiguiente)
		espera(v, "Has editado")
		pulsa(v, idLibre+1)
		captura(t, v, dir, "4-nivel")
		pulsa(v, idSiguiente)
		espera(v, "Qué quieres")
		pulsa(v, idLibre+3)
		captura(t, v, dir, "5-opciones")
		pulsa(v, idSiguiente)
		espera(v, "Esto es")
		captura(t, v, dir, "6-resumen")
		pulsa(v, idSiguiente)
		espera(v, "Instalando")
		time.Sleep(4 * time.Second)
		captura(t, v, dir, "7-progreso")
		pulsa(v, idCancela)
		espera(v, "cancelada")
		captura(t, v, dir, "7-cancelada")
		pulsa(v, idSiguiente)
		espera(v, "Gracias")
		captura(t, v, dir, "8-final")
		if *v.asistir.abrir {
			pulsa(v, idLibre)
		}
		pulsa(v, idSiguiente)
	})
	vale(t, cod == 0 && !t.Failed(), "código %d", cod)
	raiz := filepath.Join(b.casa, "Mis programas", carpeta)
	vale(t, hay(filepath.Join(raiz, exeApp)) && hay(filepath.Join(raiz, "voces", "davefx.onnx")), "no ha instalado")
	vale(t, strings.Contains(lee1(filepath.Join(raiz, "motor", "app.json")), `"uso": "youtube"`) && lee1(filepath.Join(raiz, "perfiles", "activo.txt")) != "", "no ha guardado las respuestas")
	pon(t, filepath.Join(raiz, "proyectos", "uno", "proyecto.json"), "{}")

	malo := b.base["python"]
	bueno := malo
	malo.Version, malo.Archivos = "3.14.9", []Archivo{{Nombre: "x.zip", URL: b.s.URL + "/no-esta.zip", Bytes: 5, SHA256: sha([]byte("x"))}}
	b.base["python"] = malo
	abre(Opciones{destino: raiz}, func(v *Ventana) {
		espera(v, "Video Studio 777")
		captura(t, v, dir, "0-actualizar")
		vistos := []string{}
		for range 3 {
			tecla(v, 9)
			vistos = append(vistos, foco(v))
		}
		if len(v.ctl) != 2 || vistos[0] == vistos[1] || vistos[0] != vistos[2] || vistos[0] == "" {
			t.Errorf("Tab no recorre los botones: %v", vistos)
		}
		if vistos[2] == "Cancelar" {
			tecla(v, 9)
		}
		tecla(v, 13) // Intro
		espera(v, "Dónde")
		pulsa(v, idAtras)
		espera(v, "Video Studio 777")
		for _, p := range []string{"Dónde", "Para qué", "Qué estilo", "Has editado", "Qué quieres", "Esto es"} {
			pulsa(v, idSiguiente)
			espera(v, p)
		}
		pulsa(v, idSiguiente)
		espera(v, "No he podido")
		captura(t, v, dir, "9-error")
		tecla(v, 27) // Escape
	})
	b.base["python"] = bueno
	vale(t, abre(Opciones{quitar: true, destino: raiz}, func(v *Ventana) {
		espera(v, "¿Quitar")
		captura(t, v, dir, "a-quitar")
		pulsa(v, idLibre)
		pulsa(v, idSiguiente)
		espera(v, "¿Borrar")
		captura(t, v, dir, "a-quitar-proyectos")
		pulsa(v, idSiguiente)
		espera(v, "¿Quitar")
		pulsa(v, idLibre)
		pulsa(v, idSiguiente)
		espera(v, "se ha quitado")
		captura(t, v, dir, "a-quitado")
		pulsa(v, idSiguiente)
	}) == 0, "quitar por la ventana")
	vale(t, !hay(filepath.Join(raiz, exeApp)) && hay(filepath.Join(raiz, "proyectos", "uno", "proyecto.json")) && leeClave(os.Getenv("VS777_CLAVE"), "DisplayName") == "", "desinstalar")
}

// Con VS777_ESCENAS=carpeta dibuja todas las ilustraciones juntas, para verlas de un vistazo.
func TestEscenas(t *testing.T) {
	const cuantas = 11
	orden := []string{"bienvenida", "disco", "uso", "estilo", "nivel", "opciones", "resumen", "progreso", "final", "error", "quitar"}
	vale(t, len(escenas) == cuantas, "hay %d escenas", len(escenas))
	dir := os.Getenv("VS777_ESCENAS")
	hoja := nuevoLienzo(6*240, 2*544)
	defer hoja.suelta()
	for k, n := range orden {
		vale(t, escenas[n].fondo != nil && escenas[n].mueve != nil, "%s no está entera", n)
		l := nuevoLienzo(eAncho, eAlto)
		d := trazo{l: l, e: 1, parte: map[string]float64{"progreso": .55}[n], colores: []uint32{0xFFC93C, 0x8B5CF6, 0x22D3EE, 0xFFD21F, 0xFF2E93, 0x12E2FF, 0xF6FF3D, 0xFF9F1C}}
		t0 := time.Now()
		escenas[n].fondo(d)
		t1 := time.Now()
		escenas[n].mueve(d, 3)
		t.Logf("%-11s quieta %v, cada dibujo %v", n, t1.Sub(t0).Round(time.Millisecond), time.Since(t1).Round(10*time.Microsecond))
		for y := range l.h {
			copy(hoja.px[(y+k/6*544)*hoja.w+k%6*240:], l.px[y*l.w:(y+1)*l.w])
		}
		l.suelta()
	}
	if dir != "" {
		guardaPNG(t, hoja, filepath.Join(dir, "escenas.png"))
	}
}

// La ilustración que se mueve no puede pasar de un 5 % de un núcleo.
func TestLoQueGasta(t *testing.T) {
	if os.Getenv("VS777_VENTANA") == "" {
		t.Skip("sin VS777_VENTANA no se abre ninguna ventana")
	}
	b := nuevoBanco(t)
	b.entorno()
	v := &Ventana{nuevo: b.nuevo(filepath.Join(b.origen, exeYo)), sitio: &[4]int32{40, 20}}
	gastado := func() int64 {
		var nada, k, u syscall.Filetime
		h, _ := syscall.GetCurrentProcess()
		_ = syscall.GetProcessTimes(h, &nada, &nada, &k, &u)
		return (int64(k.HighDateTime)<<32 + int64(k.LowDateTime) + int64(u.HighDateTime)<<32 + int64(u.LowDateTime)) / 10000
	}
	go func() {
		for v.foco == 0 {
			time.Sleep(50 * time.Millisecond)
		}
		usr.llama("SetWindowPos", v.h, 1, 0, 0, 0, 0, 0x53)
		for _, n := range []string{"bienvenida", "estilo", "error", "final", "progreso"} {
			v.enVentana(func() {
				v.quieta, v.parte = false, .6
				v.ir(pagina{escena: n, titulo: "Prueba de " + n, ctl: func() []*control { return nil }})
			})
			time.Sleep(700 * time.Millisecond)
			antes, t0 := gastado(), time.Now()
			time.Sleep(4 * time.Second)
			q := float64(gastado()-antes) / float64(time.Since(t0).Milliseconds()) * 100
			t.Logf("%-11s %.1f %% de un núcleo", n, q)
			if q > 5 {
				t.Errorf("%s gasta demasiado: %.1f %%", n, q)
			}
		}
		v.enVentana(func() { v.termina(0) })
	}()
	v.corre(Opciones{})
}

func TestDiscosYGustos(t *testing.T) {
	b := nuevoBanco(t)
	b.entorno()
	t.Setenv("VS777_SIN_MCP", "1")
	c := filepath.VolumeName(b.casa)
	yo := filepath.Join(b.origen, exeYo)
	for _, x := range []struct {
		libreC, libreD int64
		interno        bool
		gana, porque   string
	}{{80, 400, true, c, "le sobra"}, {4, 400, true, "D:", "va justo"}, {4, 400, false, c, "va justo"}, {4, 3, true, c, "va justo"}} {
		b.discos = []Disco{{Letra: c, Libre: x.libreC * gb, Total: 237 * gb, Interno: true}, {Letra: "D:", Libre: x.libreD * gb, Total: 931 * gb, Interno: x.interno}}
		i, _ := b.nuevo(yo)(Opciones{}, &Salida{w: io.Discard})
		vale(t, i.prepara() == nil, "prepara")
		v, porque := i.discosPara(gb)
		vale(t, v[0].Recomendado && !v[1].Recomendado && v[0].Letra == x.gana && strings.Contains(porque, x.porque), "%v: %v %s", x, v, porque)
		vale(t, i.raiz == map[bool]string{true: filepath.Join(b.casa, carpeta), false: `D:\` + carpeta}[x.gana == c], "propone %s", i.raiz)
		vale(t, strings.Contains(i.avisoDelSitio(`\\equipo\cosas\x`, 0), "red") && (x.libreC > 5) == (i.avisoDelSitio(b.casa, 0) == ""), "avisos")
	}
	b.discos = b.discos[:1]
	b.discos[0].Libre = 80 * gb

	raiz := filepath.Join(b.casa, carpeta)
	pon(t, filepath.Join(raiz, "motor", "app.json"), `{"marca":"claude","entro":true}`)
	pon(t, filepath.Join(raiz, "perfiles", "gotham.json"), `{"id":"gotham","nombre":"Mío"}`)
	pon(t, filepath.Join(raiz, apuntes), `{}`)
	r := b.lanza(yo, "--si", "--uso", "volar")
	vale(t, r["codigo"] == 2.0 && len(b.s.pedidos) == 0, "uso que no existe: %v", r)
	r = b.lanza(yo, "--si", "--uso", "youtube", "--estilo", "gotham", "--nivel", "nuevo")
	vale(t, r["ok"] == true, "%v", r)
	var m map[string]any
	vale(t, leeJSON(filepath.Join(raiz, "motor", "app.json"), &m) == nil && fmt.Sprint(m) == "map[entro:true formato:horizontal marca:claude nivel:nuevo uso:youtube]", "app.json: %v", m)
	vale(t, lee1(filepath.Join(raiz, "perfiles", "activo.txt")) == "gotham" && strings.Contains(lee1(filepath.Join(raiz, "perfiles", "gotham.json")), "Mío"), "ha pisado un perfil de la persona")
	vale(t, strings.Contains(lee1(filepath.Join(raiz, "perfiles", "casa.json")), `"extra": 7`), "falta un perfil")
	v, _ := os.ReadDir(filepath.Join(raiz, "perfiles"))
	vale(t, len(v) == 3 && !hay(filepath.Join(raiz, "fuera.json")), "perfiles: %v", v)
	r = b.lanza(yo, "--si")
	vale(t, len(r["cambios"].([]any)) == 0 && lee1(filepath.Join(raiz, "perfiles", "activo.txt")) == "gotham", "sin responder no se cambia nada: %v", r)
}

// Pregunta a los discos de este equipo: solo lee cómo son.
func TestDiscosDeVerdad(t *testing.T) {
	v := discosFijos()
	vale(t, len(v) > 0, "no encuentra ningún disco")
	for _, d := range v {
		t.Logf("%s %q %s libres de %s, tipo %q, interno %v", d.Letra, d.Nombre, gib(d.Libre), gib(d.Total), d.Tipo, d.Interno)
		vale(t, d.Libre > 0 && d.Total > d.Libre, "%v", d)
	}
}

// captura copia la ventana tal como la compone Windows, aunque esté fuera de la pantalla.
func captura(t *testing.T, v *Ventana, dir, nombre string) {
	var r [4]int32
	usr.llama("GetWindowRect", v.h, uintptr(unsafe.Pointer(&r)))
	l := nuevoLienzo(int(r[2]-r[0]), int(r[3]-r[1]))
	defer l.suelta()
	vale(t, usr.llama("PrintWindow", v.h, l.dc, 2) != 0, "PrintWindow")
	guardaPNG(t, l, filepath.Join(dir, nombre+".png"))
}

func guardaPNG(t *testing.T, l *Lienzo, ruta string) {
	m := image.NewRGBA(image.Rect(0, 0, l.w, l.h))
	for k, p := range l.px {
		m.Set(k%l.w, k/l.w, color.RGBA{byte(p >> 16), byte(p >> 8), byte(p), 255})
	}
	var b bytes.Buffer
	_ = png.Encode(&b, m)
	pon(t, ruta, b.String())
}
