package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"slices"
	"sync"
	"syscall"
	"time"
	"unsafe"
)

// La ventana del instalador: controles de Windows de verdad (teclado y lectores de pantalla incluidos) pintados a mano.
// Todo lo que tarda va en otra gorutina y vuelve aquí con enVentana; así nunca se queda colgada.

const (
	anchoV, altoV, franjaV = 800, 540, 236
	xV, contV              = 272, 492 // donde empieza el contenido y lo que mide de ancho
	claseV                 = "VideoStudio777Instalador"
	idSiguiente, idCancela = 1, 2 // los mismos números que Windows da a Intro y Escape
	idAtras, idCarpeta     = 3, 4
	idLibre                = 10
	idDisco, idExaminar    = 40, 50
)

type control struct {
	h               uintptr
	id              int
	clase           string // principal, boton, casilla, tarjeta o ruta
	texto, detalle  string
	x, y, w, alto   float64
	marca           *bool
	alPulsar        func()
	primera         bool                                        // abre un grupo de tarjetas: las flechas se mueven dentro
	dibuja          func(l *Lienzo, w, h float64, elegida bool) // lo de dentro de una tarjeta
	apagado, oculto bool
}

type pagina struct {
	escena       string
	paso         int // 0: sin número
	titulo, bajo string
	pinta        func(l *Lienzo)
	ctl          func() []*control
}

type Ventana struct {
	h       uintptr
	e       float64 // píxeles por punto de diseño
	ppp     int
	fondo   *Lienzo
	franja  *Lienzo // la ilustración quieta de esta página
	viva    *Lienzo // la misma, con lo que se mueve
	visto   time.Time
	colores []uint32
	parte   float64 // lo hecho, para las ilustraciones que avanzan
	quieta  bool    // la persona tiene quitadas las animaciones en Windows
	letras  map[string]uintptr
	pincel  uintptr
	campo   uintptr
	pag     pagina
	ctl     []*control
	foco    uintptr
	mu      sync.Mutex
	cola    []func()
	nuevo   func(Opciones, *Salida) (*Instalador, error)
	cerrar  func() // qué hace la X y Escape
	codigo  int
	modo    uintptr   // cómo se enseña; las pruebas la abren sin quitarle el foco a nadie
	sitio   *[4]int32 // dónde; vacío, en el centro
	asistir asistente
}

var ventana *Ventana

func abreVentana(o Opciones) int {
	if o.quitar && fueraDeCasa(&o) {
		return 0
	}
	if !unicoAbierto() {
		if h := usr.llama("FindWindowW", uintptr(unsafe.Pointer(w16(claseV))), 0); h != 0 {
			usr.llama("ShowWindow", h, 9)
			usr.llama("SetForegroundWindow", h)
		} else {
			usr.llama("MessageBoxW", 0, uintptr(unsafe.Pointer(w16("Ya hay otro instalador trabajando. Espera a que termine."))), uintptr(unsafe.Pointer(w16(carpeta))), 0x40)
		}
		return 1
	}
	if consolaPropia() { // por si se compila como programa de consola
		_, _, _ = k32.NewProc("FreeConsole").Call()
	}
	v := &Ventana{nuevo: nuevo, modo: 10} // 10: como pida quien lo abre
	return v.corre(o)
}

func consolaPropia() bool {
	var ids [4]uint32
	n, _, _ := k32.NewProc("GetConsoleProcessList").Call(uintptr(unsafe.Pointer(&ids[0])), 4)
	return n == 1
}

const copiaQuitar = "VideoStudio777-quitar-"

// fueraDeCasa: para poder borrar su propia carpeta, el desinstalador sigue desde una copia temporal, como hacen los demás.
func fueraDeCasa(o *Opciones) bool {
	i, err := nuevo(*o, &Salida{w: os.Stderr})
	if err != nil || i.prepara() != nil {
		return false
	}
	i.limpiaCopias()
	if o.destino = i.raiz; !i.ap.Programa || !dentro(i.yo, i.raiz) {
		return false
	}
	t, err := os.MkdirTemp("", copiaQuitar)
	if err != nil || copia(i.yo, filepath.Join(t, exeYo)) != nil {
		return false
	}
	c := exec.Command(filepath.Join(t, exeYo), "--quitar", "--ventana", "--destino", i.raiz)
	c.Dir = t
	return c.Start() == nil
}

func (v *Ventana) corre(o Opciones) int {
	runtime.LockOSThread() // Windows manda los mensajes al hilo que creó la ventana
	defer runtime.UnlockOSThread()
	ventana = v
	inst, _, _ := k32.NewProc("GetModuleHandleW").Call(0)
	icono := func(lado uintptr) uintptr { return usr.llama("LoadImageW", inst, 1, 1, lado, lado, 0) }
	v.ppp = max(96, int(usr.llama("GetDpiForSystem")))
	clase := struct {
		size, estilo               uint32
		proc                       uintptr
		extraC, extraV             int32
		inst, icono, cursor, fondo uintptr
		menu, nombre               *uint16
		chico                      uintptr
	}{proc: syscall.NewCallback(procesa), inst: inst, icono: icono(32 * uintptr(v.ppp) / 96), chico: icono(16 * uintptr(v.ppp) / 96), cursor: usr.llama("LoadCursorW", 0, 32512), nombre: w16(claseV)}
	clase.size = uint32(unsafe.Sizeof(clase))
	usr.llama("RegisterClassExW", uintptr(unsafe.Pointer(&clase)))
	v.pincel, v.campo = gdi.llama("CreateSolidBrush", colorref(cPanel)), gdi.llama("CreateSolidBrush", colorref(cCampo))
	const estilo = 0x02CA0000 // título, menú de sistema, minimizar y sin repintar bajo los controles
	v.h = usr.llama("CreateWindowExW", 0, uintptr(unsafe.Pointer(w16(claseV))), uintptr(unsafe.Pointer(w16(carpeta))), estilo, 0x80000000, 0x80000000, 100, 100, 0, 0, inst, 0)
	if v.h == 0 {
		return 1
	}
	oscuro := uint32(1)
	dwm.llama("DwmSetWindowAttribute", v.h, 20, uintptr(unsafe.Pointer(&oscuro)), 4)
	if p := int(usr.llama("GetDpiForWindow", v.h)); p > 0 {
		v.ppp = p
	}
	anima := int32(1)
	usr.llama("SystemParametersInfoW", 0x1042, 0, uintptr(unsafe.Pointer(&anima)), 0)
	v.quieta = anima == 0
	v.mide(v.sitio)
	v.asistir.empieza(v, o)
	usr.llama("ShowWindow", v.h, v.modo)
	usr.llama("UpdateWindow", v.h)
	v.enfoca(idSiguiente)
	var m struct {
		h          uintptr
		m          uint32
		w, l       uintptr
		t          uint32
		x, y, otro int32
	}
	for int32(usr.llama("GetMessageW", uintptr(unsafe.Pointer(&m)), 0, 0, 0)) > 0 {
		if usr.llama("IsDialogMessageW", v.h, uintptr(unsafe.Pointer(&m))) == 0 {
			usr.llama("TranslateMessage", uintptr(unsafe.Pointer(&m)))
			usr.llama("DispatchMessageW", uintptr(unsafe.Pointer(&m)))
		}
	}
	return v.codigo
}

// mide ajusta tamaño, letras y dibujos a la pantalla. Si la pantalla es pequeña, encoge todo para que quepa.
func (v *Ventana) mide(sitio *[4]int32) {
	var mon struct {
		size        uint32
		todo, libre [4]int32
		f           uint32
	}
	mon.size = 40
	usr.llama("GetMonitorInfoW", usr.llama("MonitorFromWindow", v.h, 2), uintptr(unsafe.Pointer(&mon)))
	var marco [4]int32
	if usr.llama("AdjustWindowRectExForDpi", uintptr(unsafe.Pointer(&marco)), 0x02CA0000, 0, 0, uintptr(v.ppp)) == 0 {
		usr.llama("AdjustWindowRectEx", uintptr(unsafe.Pointer(&marco)), 0x02CA0000, 0, 0)
	}
	mw, mh := int(marco[2]-marco[0]), int(marco[3]-marco[1])
	lw, lh := int(mon.libre[2]-mon.libre[0]), int(mon.libre[3]-mon.libre[1])
	if v.e = float64(v.ppp) / 96; lw > 0 && lh > 0 {
		v.e = max(.6, min(v.e, float64(lw-mw)/anchoV, float64(lh-mh)/altoV))
	}
	w, h := int(anchoV*v.e+.5), int(altoV*v.e+.5)
	x, y := int(mon.libre[0])+(lw-w-mw)/2, int(mon.libre[1])+(lh-h-mh)/2
	if sitio != nil {
		x, y = int(sitio[0]), int(sitio[1])
	}
	v.fondo.suelta()
	for _, f := range v.letras {
		gdi.llama("DeleteObject", f)
	}
	v.letras = map[string]uintptr{}
	for n, f := range map[string]struct {
		alto float64
		peso uintptr
		cara string
	}{"titulo": {26, 600, "Segoe UI Semibold"}, "medio": {17, 600, "Segoe UI Semibold"}, "normal": {15, 400, "Segoe UI"}, "fuerte": {15, 600, "Segoe UI Semibold"},
		"chica": {13, 400, "Segoe UI"}, "rotulo": {12, 600, "Segoe UI Semibold"}, "enorme": {46, 300, "Segoe UI Light"}} {
		v.letras[n] = gdi.llama("CreateFontW", uintptr(int32(-f.alto*v.e-.5)), 0, 0, 0, f.peso, 0, 0, 0, 1, 0, 0, 5, 0, uintptr(unsafe.Pointer(w16(f.cara))))
	}
	v.fondo = nuevoLienzo(w, h)
	v.ilustra()
	usr.llama("SetWindowPos", v.h, 0, uintptr(x), uintptr(y), uintptr(w+mw), uintptr(h+mh), 0x14)
	var dentro [4]int32 // si el marco de verdad mide otra cosa, se corrige: el dibujo tiene que llenar la ventana justa
	usr.llama("GetClientRect", v.h, uintptr(unsafe.Pointer(&dentro)))
	if dw, dh := w-int(dentro[2]), h-int(dentro[3]); dentro[2] > 0 && (dw != 0 || dh != 0) {
		usr.llama("SetWindowPos", v.h, 0, uintptr(x), uintptr(y), uintptr(w+mw+dw), uintptr(h+mh+dh), 0x14)
	}
}

// escribe pone texto en coordenadas de diseño y devuelve el alto que ocupa, también de diseño.
func (v *Ventana) escribe(l *Lienzo, t string, x, y, w, h float64, letra string, c uint32, modo uintptr) float64 {
	return l.texto(t, x*v.e, y*v.e, w*v.e, h*v.e, v.letras[letra], c, modo) / v.e
}

// parrafo escribe con saltos de línea y devuelve dónde acaba.
func (v *Ventana) parrafo(l *Lienzo, t string, x, y, w float64, letra string, c uint32) float64 {
	h := v.escribe(l, t, x, y, w, 0, letra, c, tParrafo|tMide)
	v.escribe(l, t, x, y, w, h+2, letra, c, tParrafo)
	return y + h
}

// recuadro pone un texto importante en una caja a su medida, con una raya de color, y devuelve dónde acaba.
func (v *Ventana) recuadro(l *Lienzo, t string, y, maximo float64, letra string, fondo, raya uint32) float64 {
	e := v.e
	h := min(maximo, v.escribe(l, t, xV, y, contV-36, 0, letra, cTexto, tParrafo|tMide)+26)
	l.forma(redondo(xV*e, y*e, contV*e, h*e, 8*e), fondo, 1)
	l.forma(redondo(xV*e, y*e, 4*e, h*e, 2*e), raya, 1)
	v.escribe(l, t, xV+18, y+12, contV-36, h-22, letra, cTexto, tParrafo|tPuntos)
	return y + h
}

// ilustra pinta la escena de la página. La parte quieta se guarda, así animarla cuesta muy poco.
func (v *Ventana) ilustra() {
	v.franja.suelta()
	v.viva.suelta()
	w, h := int(franjaV*v.e+.5), v.fondo.h
	v.franja, v.viva = nuevoLienzo(w, h), nuevoLienzo(w, h)
	if f := escenas[v.pag.escena].fondo; f != nil {
		f(v.trazo(v.franja))
	}
	v.anima()
}

func (v *Ventana) trazo(l *Lienzo) trazo {
	return trazo{l: l, e: float64(l.h) / altoV, colores: v.colores, parte: v.parte}
}

// anima dibuja lo que se mueve encima de lo quieto.
func (v *Ventana) anima() {
	copy(v.viva.px, v.franja.px)
	if f := escenas[v.pag.escena].mueve; f != nil {
		t := time.Since(v.visto).Seconds()
		if v.quieta { // un momento bonito y ya está
			t = 3
		}
		f(v.trazo(v.viva), t)
	}
	v.viva.llena(float64(v.viva.w)-max(1, v.e), 0, max(1, v.e), float64(v.viva.h), 0x1D2030)
	v.viva.texto(firma, 22*v.e, 500*v.e, 190*v.e, 24*v.e, v.letras["medio"], cAcento, tUna)
}

const pulso = 120 // milisegundos entre dibujo y dibujo: suave y sin gastar

// late mueve la ilustración. Se para si la ventana está minimizada o si nadie toca nada en dos minutos.
func (v *Ventana) late() {
	if time.Since(v.visto) > 2*time.Minute && v.pag.escena != "progreso" {
		usr.llama("KillTimer", v.h, 3)
		return
	}
	if usr.llama("IsIconic", v.h) == 0 {
		v.anima()
		v.repinta(0, 0, franjaV, altoV)
	}
}

func (v *Ventana) ir(p pagina) {
	otra := p.escena != v.pag.escena
	v.pag = p
	if otra || v.franja == nil {
		v.visto = time.Now()
		v.ilustra()
	} else {
		v.anima()
	}
	usr.llama("KillTimer", v.h, 3)
	if !v.quieta && escenas[p.escena].mueve != nil {
		usr.llama("SetTimer", v.h, 3, pulso, 0)
	}
	usr.llama("SetWindowTextW", v.h, uintptr(unsafe.Pointer(w16(p.titulo+" · "+carpeta))))
	v.rehace()
	v.enfoca(idSiguiente)
}

// rehace crea de nuevo los controles de la página y la pinta de una vez, sin parpadeo.
func (v *Ventana) rehace() {
	seVe := usr.llama("IsWindowVisible", v.h) != 0
	if seVe {
		usr.llama("SendMessageW", v.h, 0x0B, 0, 0)
	}
	for _, c := range v.ctl {
		usr.llama("DestroyWindow", c.h)
	}
	v.ctl = v.pag.ctl()
	for _, c := range v.ctl {
		clase, estilo := "BUTTON", uintptr(0x50010000) // visible, hija y alcanzable con Tab
		switch c.clase {
		case "casilla":
			estilo |= 0x20003
		case "tarjeta":
			if estilo |= 9; c.primera {
				estilo |= 0x20000
			}
		case "ruta":
			clase, estilo = "EDIT", estilo|0x20080
		default:
			estilo |= 0x20000
		}
		if c.apagado {
			estilo |= 0x08000000
		}
		if c.oculto {
			estilo &^= 0x10000000
		}
		c.h = usr.llama("CreateWindowExW", 0, uintptr(unsafe.Pointer(w16(clase))), uintptr(unsafe.Pointer(w16(c.texto))), estilo, v.px(c.x), v.px(c.y), v.px(c.w), v.px(c.alto), v.h, uintptr(c.id), 0, 0)
		usr.llama("SendMessageW", c.h, 0x30, v.letras["normal"], 0)
		if c.marca != nil && *c.marca {
			usr.llama("SendMessageW", c.h, 0xF1, 1, 0)
		}
		if c.clase == "ruta" {
			usr.llama("SendMessageW", c.h, 0xC5, 1000, 0)
		}
	}
	if seVe {
		usr.llama("SendMessageW", v.h, 0x0B, 1, 0)
		usr.llama("RedrawWindow", v.h, 0, 0, 0x185)
	}
}

func (v *Ventana) px(n float64) uintptr { return uintptr(int(n*v.e + .5)) }

func (v *Ventana) busca(id int) *control {
	for _, c := range v.ctl {
		if c.id == id {
			return c
		}
	}
	return nil
}

func (v *Ventana) enfoca(id int) {
	c := v.busca(id)
	if c == nil || c.apagado {
		return
	}
	if v.foco = c.h; usr.llama("GetActiveWindow") == v.h {
		usr.llama("SetFocus", c.h)
	}
}

func (v *Ventana) enciende(id int, bien bool) {
	if c := v.busca(id); c != nil && c.apagado == bien {
		c.apagado = !bien
		usr.llama("EnableWindow", c.h, map[bool]uintptr{true: 1}[bien])
		usr.llama("InvalidateRect", c.h, 0, 0)
	}
}

// repinta vuelve a dibujar solo una parte, para que nada parpadee.
func (v *Ventana) repinta(x, y, w, h float64) {
	r := [4]int32{int32(x * v.e), int32(y * v.e), int32((x + w) * v.e), int32((y + h) * v.e)}
	usr.llama("InvalidateRect", v.h, uintptr(unsafe.Pointer(&r)), 0)
}

func (v *Ventana) repintaTodo() { v.repinta(franjaV, 0, anchoV-franjaV, altoV) }

// enVentana ejecuta algo en la gorutina de la ventana.
func (v *Ventana) enVentana(f func()) {
	v.mu.Lock()
	v.cola = append(v.cola, f)
	v.mu.Unlock()
	usr.llama("PostMessageW", v.h, 0x8001, 0, 0)
}

func (v *Ventana) escrito(id int) string {
	c := v.busca(id)
	if c == nil {
		return ""
	}
	b := make([]uint16, 1100)
	usr.llama("GetWindowTextW", c.h, uintptr(unsafe.Pointer(&b[0])), uintptr(len(b)))
	return syscall.UTF16ToString(b)
}

// compone dibuja la página en memoria, menos la ilustración.
func (v *Ventana) compone() {
	l, e := v.fondo, v.e
	l.llena(float64(v.viva.w), 0, float64(l.w-v.viva.w), float64(l.h), cPanel)
	l.llena(franjaV*e, 476*e, (anchoV-franjaV)*e, max(1, e), 0x1D2030)
	if p := v.pag; p.titulo != "" {
		if p.paso > 0 {
			v.escribe(l, "Paso "+string(rune('0'+p.paso))+" de 7", xV, 493, 120, 32, "chica", cApagado, tUna|tMedio)
		}
		v.escribe(l, p.titulo, xV, 34, contV, 36, "titulo", cTexto, tUna|tPuntos)
		if p.bajo != "" {
			v.escribe(l, p.bajo, xV, 70, contV, 24, "normal", cSuave, tUna|tRuta)
		}
	}
	if v.pag.pinta != nil {
		v.pag.pinta(l)
	}
}

// pintaEn lleva a la pantalla lo que haga falta: si solo se mueve la ilustración, la página no se vuelve a dibujar.
func (v *Ventana) pintaEn(dc uintptr, hasta int) {
	n := v.viva.w
	gdi.llama("BitBlt", dc, 0, 0, uintptr(n), uintptr(v.viva.h), v.viva.dc, 0, 0, 0xCC0020)
	if hasta > n {
		v.compone()
		gdi.llama("BitBlt", dc, uintptr(n), 0, uintptr(v.fondo.w-n), uintptr(v.fondo.h), v.fondo.dc, uintptr(n), 0, 0xCC0020)
	}
}

type dibujo struct {
	h, id  uintptr
	codigo uint32
	_      uint32
	fase   uint32
	dc     uintptr
	r      [4]int32
	item   uintptr
	estado uint32
}

// pintaControl dibuja botones y casillas; Windows dice si está pulsado, con el ratón encima o con el foco.
func (v *Ventana) pintaControl(d *dibujo) {
	i := slices.IndexFunc(v.ctl, func(c *control) bool { return c.h == d.h })
	if i < 0 {
		return
	}
	c, e := v.ctl[i], v.e
	w, h := float64(d.r[2]), float64(d.r[3])
	l := nuevoLienzo(int(w), int(h))
	defer l.suelta()
	l.llena(0, 0, w, h, cPanel)
	pulsado, foco, encima := d.estado&1 != 0, d.estado&0x10 != 0, d.estado&0x40 != 0
	if c.clase == "tarjeta" {
		elegida := usr.llama("SendMessageW", c.h, 0xF0, 0, 0)&1 != 0
		fondo, raya, g := uint32(0x161923), uint32(cBorde), max(1, e)
		if encima || pulsado {
			fondo = 0x1D2130
		}
		if elegida {
			fondo, raya, g = 0x221E14, cAcento, 1.8*e
		}
		l.forma(redondo(1*e, 1*e, w-2*e, h-2*e, 9*e), fondo, 1)
		c.dibuja(l, w, h, elegida)
		l.borde(1*e, 1*e, w-2*e, h-2*e, 9*e, g, raya, 1)
		if foco {
			l.borde(4*e, 4*e, w-8*e, h-8*e, 7*e, 1.2*e, cAcento, .8)
		}
	} else if c.clase == "casilla" {
		s, y, color := 18*e, (h-18*e)/2, uint32(cTexto)
		if c.apagado {
			color = cApagado
		}
		if usr.llama("SendMessageW", c.h, 0xF0, 0, 0)&1 != 0 {
			caja := uint32(cAcento)
			if c.apagado {
				caja = 0x6E5B24
			}
			l.forma(redondo(2*e, y, s, s, 5*e), caja, 1)
			l.visto(2*e, y, s, cFondo)
		} else {
			l.forma(redondo(2*e, y, s, s, 5*e), 0x14161F, 1)
			l.borde(2*e, y, s, s, 5*e, 1.4*e, map[bool]uint32{true: cSuave, false: 0x4A5066}[encima], 1)
		}
		if foco {
			l.borde(0, y-2*e, s+4*e, s+4*e, 7*e, 1.4*e, cAcento, .9)
		}
		x := s + 12*e
		if c.detalle != "" {
			l.texto(c.detalle, x, 0, w-x-2*e, h, v.letras["chica"], cSuave, tUna|tMedio|tDer)
			w -= 84 * e
		}
		l.texto(c.texto, x, 0, w-x, h, v.letras["normal"], color, tUna|tMedio|tPuntos)
	} else {
		fondo, texto, letra := uint32(cBoton), uint32(cTexto), "normal"
		if c.clase == "principal" {
			fondo, texto, letra = cAcento, cFondo, "fuerte"
		}
		switch {
		case c.apagado:
			fondo, texto = 0x1D2029, cApagado
		case pulsado:
			fondo = mezcla(fondo, 0, .18)
		case encima:
			fondo = mezcla(fondo, 0xFFFFFF, .1)
		}
		l.forma(redondo(1*e, 1*e, w-2*e, h-2*e, 8*e), fondo, 1)
		if c.clase == "boton" {
			l.borde(1*e, 1*e, w-2*e, h-2*e, 8*e, max(1, e), cBorde, 1)
		}
		if foco {
			anillo := uint32(cAcento)
			if c.clase == "principal" {
				anillo = cFondo
			}
			l.borde(3.2*e, 3.2*e, w-6.4*e, h-6.4*e, 6*e, 1.4*e, anillo, .85)
		}
		l.texto(c.texto, 4*e, 0, w-8*e, h-1*e, v.letras[letra], texto, tUna|tMedio|tCentro|tPuntos)
	}
	gdi.llama("BitBlt", d.dc, uintptr(d.r[0]), uintptr(d.r[1]), uintptr(l.w), uintptr(l.h), l.dc, 0, 0, 0xCC0020)
}

func procesa(h, m, w, l uintptr) uintptr {
	v := ventana
	if v == nil || v.h != 0 && v.h != h {
		return usr.llama("DefWindowProcW", h, m, w, l)
	}
	switch m {
	case 0x0F: // WM_PAINT
		var ps struct {
			dc    uintptr
			borra int32
			r     [4]int32
			resto [40]byte
		}
		dc := usr.llama("BeginPaint", h, uintptr(unsafe.Pointer(&ps)))
		v.pintaEn(dc, int(ps.r[2]))
		usr.llama("EndPaint", h, uintptr(unsafe.Pointer(&ps)))
		return 0
	case 0x14: // WM_ERASEBKGND: se pinta todo de una vez
		return 1
	case 0x318: // WM_PRINTCLIENT
		v.pintaEn(w, v.fondo.w)
		return 0
	case 0x4E: // WM_NOTIFY
		if d := *(**dibujo)(unsafe.Pointer(&l)); int32(d.codigo) == -12 {
			if d.fase != 1 {
				return 0
			}
			v.pintaControl(d)
			return 4 // ya está pintado: Windows no dibuja nada encima
		}
	case 0x133: // colores de la caja de texto
		gdi.llama("SetTextColor", w, colorref(cTexto))
		gdi.llama("SetBkColor", w, colorref(cCampo))
		return v.campo
	case 0x135, 0x138:
		gdi.llama("SetTextColor", w, colorref(cTexto))
		gdi.llama("SetBkColor", w, colorref(cPanel))
		return v.pincel
	case 0x111: // WM_COMMAND
		id, que := int(w&0xFFFF), w>>16&0xFFFF
		if c := v.busca(id); c != nil && !c.apagado && !c.oculto {
			if c.clase == "ruta" {
				if que == 0x300 && c.h == l { // mientras se crea también avisa, y aún no hay nada que leer
					v.asistir.escribeRuta()
				}
				return 0
			}
			if que > 1 {
				return 0
			}
			if c.marca != nil {
				*c.marca = usr.llama("SendMessageW", c.h, 0xF0, 0, 0)&1 != 0
			}
			if c.alPulsar != nil { // al acabar este aviso: el botón puede desaparecer, y una pulsación doble no cuenta dos veces
				v.enVentana(func() {
					if slices.Contains(v.ctl, c) {
						c.alPulsar()
					}
				})
			}
		} else if id == idCancela && v.cerrar != nil {
			v.cerrar()
		}
		return 0
	case 0x400: // DM_GETDEFID: Intro pulsa el botón con el foco o, si no, el principal
		f := usr.llama("GetFocus")
		for _, c := range v.ctl {
			if c.h == f && (c.clase == "boton" || c.clase == "principal") {
				return uintptr(c.id) | 0x534B<<16
			}
		}
		return idSiguiente | 0x534B<<16
	case 0x06: // WM_ACTIVATE: al volver a la ventana, el foco sigue donde estaba
		if w&0xFFFF == 0 {
			if f := usr.llama("GetFocus"); f != 0 && f != h {
				v.foco = f
			}
		} else {
			usr.llama("PostMessageW", h, 0x8002, 0, 0)
		}
		return 0
	case 0x8002:
		if v.foco != 0 && usr.llama("GetActiveWindow") == h {
			usr.llama("SetFocus", v.foco)
		}
		return 0
	case 0x8001:
		v.mu.Lock()
		cola := v.cola
		v.cola = nil
		v.mu.Unlock()
		for _, f := range cola {
			f()
		}
		return 0
	case 0x113: // WM_TIMER
		if w == 3 {
			v.late()
		} else {
			v.asistir.reloj(int(w))
		}
		return 0
	case 0x2E0: // WM_DPICHANGED
		v.ppp = int(w & 0xFFFF)
		v.mide(*(**[4]int32)(unsafe.Pointer(&l)))
		v.rehace()
		return 0
	case 0x10: // WM_CLOSE
		if v.cerrar != nil {
			v.cerrar()
		}
		return 0
	case 0x02:
		usr.llama("PostQuitMessage", 0)
		return 0
	}
	return usr.llama("DefWindowProcW", h, m, w, l)
}

func (v *Ventana) termina(codigo int) {
	v.codigo = codigo
	usr.llama("DestroyWindow", v.h)
}

// elegirCarpeta abre el cuadro de Windows para elegir carpetas.
func elegirCarpeta(h uintptr, desde string) string {
	r := ole.NewProc("CoInitializeEx")
	if x, _, _ := r.Call(0, 2); int32(x) >= 0 {
		defer func() { _, _, _ = ole.NewProc("CoUninitialize").Call() }()
	}
	clase := syscall.GUID{Data1: 0xDC1C5A9C, Data2: 0xE88A, Data3: 0x4DDE, Data4: [8]byte{0xA5, 0xA1, 0x60, 0xF8, 0x2A, 0x20, 0xAE, 0xF7}}
	cuadro := syscall.GUID{Data1: 0xD57C7288, Data2: 0xD4AD, Data3: 0x4768, Data4: [8]byte{0xBE, 0x02, 0x9D, 0x96, 0x95, 0x32, 0xD9, 0x60}}
	sitio := syscall.GUID{Data1: 0x43826D1E, Data2: 0xE718, Data3: 0x42EE, Data4: [8]byte{0xBC, 0x55, 0xA1, 0xE2, 0x61, 0xC3, 0x7B, 0xFE}}
	var d, de, a *com
	if x, _, _ := ole.NewProc("CoCreateInstance").Call(uintptr(unsafe.Pointer(&clase)), 0, 1, uintptr(unsafe.Pointer(&cuadro)), uintptr(unsafe.Pointer(&d))); int32(x) < 0 || d == nil {
		return ""
	}
	defer func() { _ = d.llama(2) }()
	_ = d.llama(9, 0x20|0x40|0x800) // carpetas de verdad y que existan
	_ = d.llama(17, uintptr(unsafe.Pointer(w16("Elige dónde instalar Video Studio 777"))))
	for !esDir(desde) && filepath.Dir(desde) != desde {
		desde = filepath.Dir(desde)
	}
	if shl.llama("SHCreateItemFromParsingName", uintptr(unsafe.Pointer(w16(desde))), 0, uintptr(unsafe.Pointer(&sitio)), uintptr(unsafe.Pointer(&de))) == 0 && de != nil {
		_ = d.llama(12, uintptr(unsafe.Pointer(de)))
		_ = de.llama(2)
	}
	if d.llama(3, h) != nil || d.llama(20, uintptr(unsafe.Pointer(&a))) != nil || a == nil {
		return ""
	}
	defer func() { _ = a.llama(2) }()
	var p *uint16
	if a.llama(5, 0x80058000, uintptr(unsafe.Pointer(&p))) != nil {
		return ""
	}
	defer func() { _, _, _ = ole.NewProc("CoTaskMemFree").Call(uintptr(unsafe.Pointer(p))) }()
	return deUTF16(p)
}

// alPortapapeles copia un texto, solo cuando la persona pulsa el botón.
func alPortapapeles(h uintptr, t string) {
	u, err := syscall.UTF16FromString(t)
	if err != nil || usr.llama("OpenClipboard", h) == 0 {
		return
	}
	defer usr.llama("CloseClipboard")
	usr.llama("EmptyClipboard")
	m, _, _ := k32.NewProc("GlobalAlloc").Call(2, uintptr(len(u)*2))
	if p, _, _ := k32.NewProc("GlobalLock").Call(m); p != 0 {
		_, _, _ = k32.NewProc("RtlMoveMemory").Call(p, uintptr(unsafe.Pointer(&u[0])), uintptr(len(u)*2))
		_, _, _ = k32.NewProc("GlobalUnlock").Call(m)
		usr.llama("SetClipboardData", 13, m)
	}
}
