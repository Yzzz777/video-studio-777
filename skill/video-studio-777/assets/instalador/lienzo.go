package main

import (
	"math"
	"path/filepath"
	"sync"
	"syscall"
	"unsafe"
)

// Las librerías se piden por su ruta completa en Windows: un archivo con el mismo nombre en Descargas no se carga nunca.
type libreria struct {
	*syscall.LazyDLL
	usadas sync.Map
}

func delSistema32(n string) *libreria {
	b := make([]uint16, 300)
	_, _, _ = k32.NewProc("GetSystemDirectoryW").Call(uintptr(unsafe.Pointer(&b[0])), 300)
	return &libreria{LazyDLL: syscall.NewLazyDLL(filepath.Join(syscall.UTF16ToString(b), n))}
}

//go:uintptrescapes
func (d *libreria) llama(f string, a ...uintptr) uintptr {
	p, ok := d.usadas.Load(f)
	if !ok {
		p, _ = d.usadas.LoadOrStore(f, d.NewProc(f))
	}
	x := p.(*syscall.LazyProc)
	if x.Find() != nil {
		return 0
	}
	r, _, _ := x.Call(a...)
	return r
}

var (
	gdi = delSistema32("gdi32.dll")
	usr = delSistema32("user32.dll")
	dwm = delSistema32("dwmapi.dll")
	shl = delSistema32("shell32.dll")
	krn = delSistema32("kernel32.dll")
)

func w16(t string) *uint16 {
	p, err := syscall.UTF16PtrFromString(t)
	if err != nil {
		p, _ = syscall.UTF16PtrFromString("")
	}
	return p
}

const (
	cFondo, cPanel, cTexto, cSuave, cAcento = 0x08090E, 0x101218, 0xF2F3F8, 0x9DA3B5, 0xFFC524
	cBorde, cBoton, cMalo, cApagado, cCampo = 0x2C3040, 0x1B1E29, 0xFF7B72, 0x6B7080, 0x0B0C12
)

type punto struct{ x, y float64 }

// Lienzo es una imagen en memoria. Las formas se dibujan aquí con bordes suaves y el texto lo pone Windows.
type Lienzo struct {
	w, h    int
	px      []uint32
	dc, bmp uintptr
	antes   uintptr
}

func nuevoLienzo(w, h int) *Lienzo {
	w, h = max(1, w), max(1, h)
	cab := struct {
		size          uint32
		w, h          int32
		planos, bits  uint16
		comp, imagen  uint32
		px, py        int32
		usados, valen uint32
		_             uint32
	}{size: 40, w: int32(w), h: int32(-h), planos: 1, bits: 32}
	l := &Lienzo{w: w, h: h, dc: gdi.llama("CreateCompatibleDC", 0)}
	var bits *uint32
	l.bmp = gdi.llama("CreateDIBSection", l.dc, uintptr(unsafe.Pointer(&cab)), 0, uintptr(unsafe.Pointer(&bits)), 0, 0)
	if bits == nil { // sin memoria: se dibuja en un trozo normal y no se ve, pero no se cae
		l.px = make([]uint32, w*h)
		return l
	}
	l.px = unsafe.Slice(bits, w*h)
	l.antes = gdi.llama("SelectObject", l.dc, l.bmp)
	gdi.llama("SetBkMode", l.dc, 1)
	return l
}

func (l *Lienzo) suelta() {
	if l == nil {
		return
	}
	l.px = nil
	gdi.llama("SelectObject", l.dc, l.antes)
	gdi.llama("DeleteObject", l.bmp)
	gdi.llama("DeleteDC", l.dc)
}

func mezcla(a, b uint32, k float64) uint32 {
	k = max(0, min(1, k))
	f := func(d uint) uint32 {
		x, y := float64(a>>d&255), float64(b>>d&255)
		return uint32(x+(y-x)*k+.5) << d
	}
	return f(16) | f(8) | f(0)
}

func (l *Lienzo) pon(x, y int, c uint32, k float64) {
	if x >= 0 && y >= 0 && x < l.w && y < l.h && k > 0 {
		p := &l.px[y*l.w+x]
		*p = mezcla(*p, c, k)
	}
}

func (l *Lienzo) llena(x, y, w, h float64, c uint32) {
	for j := max(0, int(y+.5)); j < min(l.h, int(y+h+.5)); j++ {
		for i := max(0, int(x+.5)); i < min(l.w, int(x+w+.5)); i++ {
			l.px[j*l.w+i] = c
		}
	}
}

// forma rellena un polígono con bordes suaves: cuenta qué parte de cada píxel queda dentro.
func (l *Lienzo) forma(p []punto, c uint32, k float64) {
	const ss = 4
	x0, x1, y0, y1 := math.Inf(1), math.Inf(-1), math.Inf(1), math.Inf(-1)
	for _, a := range p {
		x0, x1, y0, y1 = min(x0, a.x), max(x1, a.x), min(y0, a.y), max(y1, a.y)
	}
	izq, der := max(0, int(x0)), min(l.w, int(x1)+1)
	if izq >= der {
		return
	}
	fila, cortes := make([]float64, der-izq), make([]float64, 0, 16)
	for y := max(0, int(y0)); y < min(l.h, int(y1)+1); y++ {
		clear(fila)
		toca := false
		for s := range ss {
			sy := float64(y) + (float64(s)+.5)/ss
			cortes = cortes[:0]
			for i, a := range p {
				if b := p[(i+1)%len(p)]; (a.y <= sy) != (b.y <= sy) {
					cortes = append(cortes, a.x+(sy-a.y)*(b.x-a.x)/(b.y-a.y))
				}
			}
			ordena(cortes)
			for i := 0; i+1 < len(cortes); i += 2 {
				for x := max(izq, int(cortes[i])); x < min(der, int(cortes[i+1])+1); x++ {
					fila[x-izq] += max(0, min(cortes[i+1], float64(x+1))-max(cortes[i], float64(x))) / ss
					toca = true
				}
			}
		}
		if toca {
			for x, v := range fila {
				if v > 0 {
					l.pon(izq+x, y, c, v*k)
				}
			}
		}
	}
}

func ordena(v []float64) {
	for i := 1; i < len(v); i++ {
		for j := i; j > 0 && v[j] < v[j-1]; j-- {
			v[j], v[j-1] = v[j-1], v[j]
		}
	}
}

func redondo(x, y, w, h, r float64) (p []punto) {
	r = min(r, w/2, h/2)
	for q, c := range []punto{{x + w - r, y + r}, {x + w - r, y + h - r}, {x + r, y + h - r}, {x + r, y + r}} {
		for i := range 9 {
			a := (float64(q)-1)*math.Pi/2 + float64(i)/8*math.Pi/2
			p = append(p, punto{c.x + r*math.Cos(a), c.y + r*math.Sin(a)})
		}
	}
	return p
}

func circulo(x, y, r float64) (p []punto) {
	for i := range 72 {
		a := float64(i) / 72 * 2 * math.Pi
		p = append(p, punto{x + r*math.Cos(a), y + r*math.Sin(a)})
	}
	return p
}

// borde dibuja un marco redondeado de grosor g.
func (l *Lienzo) borde(x, y, w, h, r, g float64, c uint32, k float64) {
	a, b := redondo(x, y, w, h, r), redondo(x+g, y+g, w-2*g, h-2*g, r-g)
	p := append(a, a[0], b[0])
	for i := len(b) - 1; i >= 0; i-- {
		p = append(p, b[i])
	}
	l.forma(p, c, k)
}

// visto dibuja la marca de «hecho» en una caja de lado s.
func (l *Lienzo) visto(x, y, s float64, c uint32) {
	p := []punto{{.2, .53}, {.29, .44}, {.43, .58}, {.72, .27}, {.81, .36}, {.43, .76}}
	for i := range p {
		p[i] = punto{x + p[i].x*s, y + p[i].y*s}
	}
	l.forma(p, c, 1)
}

// murcielago es la silueta propia del logotipo (la misma de scripts/logo.py), girada y al tamaño pedido.
func murcielago(cx, cy, k, giro float64) (p []punto) {
	r := []punto{{0, -.17}, {.045, -.19}, {.1, -.36}, {.135, -.13}}
	for _, c := range [][3]punto{{{.135, -.13}, {.24, -.05}, {.33, -.14}}, {{.33, -.14}, {.42, -.4}, {.66, -.44}}, {{.66, -.44}, {.9, -.42}, {1, -.2}}, {{1, -.2}, {.84, -.2}, {.8, .04}},
		{{.8, .04}, {.66, -.09}, {.56, .12}}, {{.56, .12}, {.42, -.01}, {.34, .2}}, {{.34, .2}, {.2, .07}, {.13, .27}}, {{.13, .27}, {.05, .24}, {0, .46}}} {
		for i := 1; i <= 8; i++ {
			t := float64(i) / 8
			a, b, d := (1-t)*(1-t), 2*t*(1-t), t*t
			r = append(r, punto{a*c[0].x + b*c[1].x + d*c[2].x, a*c[0].y + b*c[1].y + d*c[2].y})
		}
	}
	for i := len(r) - 2; i > 0; i-- {
		r = append(r, punto{-r[i].x, r[i].y})
	}
	s, c := math.Sincos(giro)
	for _, a := range r {
		p = append(p, punto{cx + k*(a.x*c-a.y*s), cy + k*(a.x*s+a.y*c)})
	}
	return p
}

// logo dibuja el 7 con el murciélago detrás, nítido a cualquier tamaño.
func (l *Lienzo) logo(x, y, s float64) {
	for j := range int(s) {
		for i := range int(s) {
			u, v, r := float64(i)+.5, float64(j)+.5, s*.22
			dx, dy := max(r-u, u-(s-r), 0), max(r-v, v-(s-r), 0)
			g := math.Pow(max(0, 1-math.Hypot(u-s/2, v-s*.47)/(s*.52)), 1.6)
			c := uint32(9+34*g)<<16 | uint32(10+33*g)<<8 | uint32(17+44*g)
			l.pon(int(x)+i, int(y)+j, c, r-math.Hypot(dx, dy)+.5)
		}
	}
	siete := func(k float64) (p []punto) {
		for _, a := range []punto{{-.34, -.47}, {.38, -.47}, {.38, -.27}, {.06, .5}, {-.2, .5}, {.09, -.24}, {-.34, -.24}} {
			p = append(p, punto{x + s*.5 + a.x*k, y + s*.585 + a.y*k})
		}
		return p
	}
	l.forma(murcielago(x+s/2, y+s*.385, s*.49, 0), 0x626E94, 1)
	l.forma(siete(s*.655), 0x090A0F, 1)
	l.forma(siete(s*.6), cAcento, 1)
}

func colorref(c uint32) uintptr { return uintptr(c&255<<16 | c&0xFF00 | c>>16&255) }

const (
	tIzq, tCentro, tDer, tMedio, tParrafo, tUna, tMide, tPuntos, tSinTecla, tRuta = 0, 1, 2, 4, 0x2010, 0x20, 0x400, 0x8000, 0x800, 0x4000
)

// texto escribe dentro de una caja y devuelve lo que ocupa de alto.
func (l *Lienzo) texto(t string, x, y, w, h float64, letra uintptr, c uint32, modo uintptr) float64 {
	r := [4]int32{int32(x + .5), int32(y + .5), int32(x + w + .5), int32(y + h + .5)}
	gdi.llama("SelectObject", l.dc, letra)
	gdi.llama("SetTextColor", l.dc, colorref(c))
	n := usr.llama("DrawTextW", l.dc, uintptr(unsafe.Pointer(w16(t))), ^uintptr(0), uintptr(unsafe.Pointer(&r[0])), modo|tSinTecla)
	gdi.llama("GdiFlush")
	return float64(int32(n))
}
