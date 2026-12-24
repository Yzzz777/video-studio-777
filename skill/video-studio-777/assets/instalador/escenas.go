package main

import (
	"math"
	"strconv"
	"strings"
)

// Las ilustraciones de la franja, una por paso. Son dibujos propios hechos con formas: se ven nítidos a cualquier tamaño.
// «fondo» se pinta una vez y se guarda; «mueve» pinta encima lo poco que cambia.
type escena struct {
	fondo func(d trazo)
	mueve func(d trazo, t float64)
}

const (
	eAncho, eAlto = 236.0, 540.0
	noche, luz    = 0x08090E, cAcento
)

// trazo dibuja en puntos de diseño sobre un lienzo de cualquier escala.
type trazo struct {
	l       *Lienzo
	e       float64
	colores []uint32 // los de los perfiles de estilo, para los carteles
	parte   float64  // de 0 a 1: cuánto va hecho, para las escenas que avanzan
}

func (d trazo) poli(c uint32, k float64, xy ...float64) {
	p := make([]punto, len(xy)/2)
	for i := range p {
		p[i] = punto{xy[2*i] * d.e, xy[2*i+1] * d.e}
	}
	d.l.forma(p, c, k)
}

func (d trazo) red(x, y, w, h, r float64, c uint32, k float64) {
	d.l.forma(redondo(x*d.e, y*d.e, w*d.e, h*d.e, r*d.e), c, k)
}

func (d trazo) marco(x, y, w, h, r, g float64, c uint32, k float64) {
	d.l.borde(x*d.e, y*d.e, w*d.e, h*d.e, r*d.e, g*d.e, c, k)
}

func (d trazo) elip(x, y, rx, ry float64, c uint32, k float64) {
	p := circulo(0, 0, 1)
	for i := range p {
		p[i] = punto{(x + p[i].x*rx) * d.e, (y + p[i].y*ry) * d.e}
	}
	d.l.forma(p, c, k)
}

func (d trazo) circ(x, y, r float64, c uint32, k float64) { d.elip(x, y, r, r, c, k) }

func (d trazo) aro(x, y, r, g float64, c uint32, k float64) {
	d.marco(x-r, y-r, 2*r, 2*r, r, g, c, k)
}

func (d trazo) linea(x0, y0, x1, y1, g float64, c uint32, k float64) {
	n := math.Hypot(x1-x0, y1-y0)
	if n == 0 {
		return
	}
	a, b := (y1-y0)/n*g/2, (x1-x0)/n*g/2
	d.poli(c, k, x0-a, y0+b, x1-a, y1+b, x1+a, y1-b, x0+a, y0-b)
}

// brillo suma una luz redonda que se apaga hacia fuera.
func (d trazo) brillo(x, y, r float64, c uint32, k float64) {
	x, y, r = x*d.e, y*d.e, r*d.e
	for j := max(0, int(y-r)); j < min(d.l.h, int(y+r)+1); j++ {
		for i := max(0, int(x-r)); i < min(d.l.w, int(x+r)+1); i++ {
			if q := 1 - math.Hypot(float64(i)-x, float64(j)-y)/r; q > 0 {
				d.l.pon(i, j, c, k*q*q)
			}
		}
	}
}

// cielo reparte varios colores de arriba abajo.
func (d trazo) cielo(c ...uint32) {
	for y := range d.l.h {
		t := float64(y) / float64(d.l.h) * float64(len(c)-1)
		n := min(int(t), len(c)-2)
		q := mezcla(c[n], c[n+1], t-float64(n))
		for x := range d.l.w {
			d.l.px[y*d.l.w+x] = q
		}
	}
}

type azar uint32

func (a *azar) entre(x, y float64) float64 {
	*a = *a*1664525 + 1013904223
	return x + (y-x)*float64(*a>>8&0xFFFF)/0xFFFF
}

func (d trazo) estrellas(s azar, n int, hasta float64) {
	for range n {
		d.circ(s.entre(4, 232), s.entre(6, hasta), s.entre(.4, 1), 0xDDE3FF, s.entre(.2, .75))
	}
}

func (d trazo) luna(x, y, r float64) {
	d.brillo(x, y, r*3.6, 0xFFD98A, .3)
	d.circ(x, y, r, 0xF8DFA0, 1)
	for _, c := range [][3]float64{{-.36, -.31, .2}, {.31, .22, .27}, {-.27, .44, .13}, {.44, -.4, .11}} {
		d.circ(x+c[0]*r, y+c[1]*r, c[2]*r, 0xD9B86C, .28)
	}
}

// bati es un murciélago en vuelo; «ala» lo aplana o lo estira para que aletee.
func (d trazo) bati(x, y, k, giro, ala float64, c uint32) {
	p := murcielago(0, 0, k*d.e, 0)
	s, q := math.Sincos(giro)
	for i, a := range p {
		a.y *= ala
		p[i] = punto{x*d.e + a.x*q - a.y*s, y*d.e + a.x*s + a.y*q}
	}
	d.l.forma(p, c, 1)
}

func aleteo(t, fase float64) float64 { return .8 + .32*math.Sin(t*5+fase) }

type hueco2 struct{ x, y, w, h float64 }

// casas dibuja una fila de edificios y devuelve sus ventanas, encendidas o no según «encendidas».
func (d trazo) casas(s azar, bajo, alto, estrecho, ancho float64, c uint32, encendidas, fuerza float64) (v []hueco2) {
	for x := -6.0; x < eAncho+4; {
		an, al := s.entre(estrecho, ancho), s.entre(bajo, alto)
		y := eAlto - al
		d.l.llena(x*d.e, y*d.e, an*d.e, al*d.e, c)
		if s.entre(0, 1) > .6 {
			a := s.entre(8, 20)
			d.l.llena((x+an/2)*d.e, (y-a)*d.e, max(1, 1.4*d.e), a*d.e, c)
		}
		for j := y + 9; j < 522; j += 11 {
			for i := x + 6; i < x+an-7; i += 8 {
				q := hueco2{i, j, 3.4, 5}
				if v = append(v, q); s.entre(0, 1) < encendidas {
					d.ventana(q, mezcla(c, luz, fuerza*s.entre(.5, 1)))
				}
			}
		}
		x += an + s.entre(-2, 3)
	}
	return v
}

func (d trazo) ventana(v hueco2, c uint32) {
	d.l.llena(v.x*d.e, v.y*d.e, max(1, v.w*d.e), max(1, v.h*d.e), c)
}

// suelo oscurece la parte de abajo, para que la firma se lea siempre.
func (d trazo) suelo(desde, k float64) {
	for y := int(desde * d.e); y < d.l.h; y++ {
		q := k * (float64(y) - desde*d.e) / ((eAlto - desde) * d.e)
		for x := range d.l.w {
			d.l.pon(x, y, noche, q)
		}
	}
}

// neon dibuja un tubo de luz siguiendo unos puntos.
func (d trazo) neon(c uint32, k float64, cierra bool, xy ...float64) {
	if cierra {
		xy = append(xy, xy[0], xy[1])
	}
	for _, g := range [][2]float64{{9, .10}, {5, .22}, {2.2, 1}} {
		for i := 0; i+3 < len(xy); i += 2 {
			d.linea(xy[i], xy[i+1], xy[i+2], xy[i+3], g[0], c, g[1]*k)
		}
	}
	for i := 0; i+3 < len(xy); i += 2 {
		d.linea(xy[i], xy[i+1], xy[i+2], xy[i+3], .9, mezcla(c, 0xFFFFFF, .7), k)
	}
}

func arco(x, y, rx, ry, desde, hasta float64) (xy []float64) {
	for i := range 21 {
		a := desde + (hasta-desde)*float64(i)/20
		xy = append(xy, x+rx*math.Cos(a), y+ry*math.Sin(a))
	}
	return xy
}

func colorHex(t string, otro uint32) uint32 {
	n, err := strconv.ParseUint(strings.TrimPrefix(t, "#"), 16, 32)
	if err != nil || len(strings.TrimPrefix(t, "#")) != 6 {
		return otro
	}
	return uint32(n)
}

var escenas = map[string]escena{
	"bienvenida": {fondo: func(d trazo) {
		d.cielo(0x07080D, 0x10142A, 0x171B34, 0x2A2540, 0x3A2F45)
		d.estrellas(777, 46, 300)
		d.luna(146, 122, 45)
		d.bati(148, 126, 31, -.06, 1, noche)
		d.casas(4242, 120, 215, 22, 44, 0x1C2036, .26, .4)
		d.casas(99, 62, 138, 26, 52, 0x0C0D14, .26, .75)
		d.suelo(430, .8)
	}, mueve: func(d trazo, t float64) {
		for i, b := range [][3]float64{{52, 62, 13}, {202, 212, 15}, {84, 196, 10}, {36, 240, 8}, {206, 48, 8}} {
			f := float64(i) * 1.7
			d.bati(b[0]+9*math.Sin(t*.35+f), b[1]+5*math.Cos(t*.5+f), b[2], .18*math.Sin(t*.4+f), aleteo(t, f), 0x2B3154)
		}
	}},

	"disco": {fondo: func(d trazo) {
		d.cielo(0x060810, 0x0E1830, 0x1A2B4E, 0x25395C)
		d.estrellas(31, 34, 210)
		d.brillo(58, 74, 80, 0xFFD98A, .16)
		cuarto := []float64{} // luna creciente
		for i := range 41 {
			a, k := math.Pi/2+float64(i)*math.Pi/20, 1.0
			if i > 20 {
				a, k = math.Pi*3/2-float64(i-20)*math.Pi/20, .42
			}
			x, y := 23*k*math.Cos(a), 23*math.Sin(a)
			cuarto = append(cuarto, 64+x*.88-y*.47, 74+x*.47+y*.88)
		}
		d.poli(0xF8DFA0, 1, cuarto...)
		d.casas(61, 190, 290, 24, 46, 0x14203C, .2, .3)
		d.casas(8, 130, 190, 30, 54, 0x0F172C, .2, .4)
		d.poli(0x0B0F1B, 1, 0, 432, 236, 432, 236, 540, 0, 540) // la azotea
		d.poli(0x202B47, 1, 0, 424, 236, 424, 236, 434, 0, 434)
		d.linea(0, 424, 236, 424, 1.4, 0x3A4A72, 1)
		// Estantería de discos.
		d.red(16, 246, 78, 180, 5, 0x1D2742, 1)
		d.marco(16, 246, 78, 180, 5, 2, 0x3A4A72, 1)
		for k := range 6 {
			y := 254 + float64(k)*28
			d.red(23, y, 64, 23, 3, 0x2B3961, 1)
			d.red(23, y, 64, 5, 2.5, 0x3C4E80, 1)
			for j := range 4 {
				d.l.llena((30+float64(j)*8)*d.e, (y+11)*d.e, 4.5*d.e, 6*d.e, 0x182038)
			}
		}
		// Caja fuerte, con discos encima.
		for k, c := range []uint32{0x6E7FAE, 0x8FA0CC, 0xB4C2E6} {
			d.elip(162, 290-float64(k)*9, 34, 9, mezcla(c, 0, .45), 1)
			d.elip(162, 287-float64(k)*9, 34, 9, c, 1)
		}
		d.elip(162, 269, 9, 2.6, 0x2B3961, 1)
		d.red(108, 420, 18, 9, 2, 0x11182B, 1)
		d.red(200, 420, 18, 9, 2, 0x11182B, 1)
		d.red(102, 296, 122, 128, 10, 0x33426E, 1)
		d.red(110, 304, 106, 112, 7, 0x222E50, 1)
		d.marco(110, 304, 106, 112, 7, 2, 0x4A5C94, 1)
		d.red(98, 322, 8, 20, 3, 0x5B6EA8, 1)
		d.red(98, 380, 8, 20, 3, 0x5B6EA8, 1)
		d.brillo(166, 360, 66, luz, .2)
		d.circ(166, 360, 31, 0x3B4C80, 1)
		d.circ(166, 360, 26, 0x151D35, 1)
		for k := range 24 {
			s, c := math.Sincos(float64(k) / 24 * 2 * math.Pi)
			d.linea(166+23*c, 360+23*s, 166+26*c, 360+26*s, 1.2, 0x8FA0CC, .8)
		}
		d.suelo(440, .8)
	}, mueve: func(d trazo, t float64) {
		giro := 1.1 * math.Sin(t*.25)
		for k := range 3 {
			s, c := math.Sincos(giro + float64(k)*2*math.Pi/3)
			d.linea(166, 360, 166+18*c, 360+18*s, 3.4, luz, 1)
			d.circ(166+18*c, 360+18*s, 3.2, luz, 1)
		}
		d.circ(166, 360, 6, 0xFFDD7A, 1)
		for k := range 6 {
			on := .3 + .7*max(0, math.Sin(t*(1.1+.3*float64(k))+float64(k)*1.9))
			d.circ(79, 267+float64(k)*28, 2.2, luz, on)
			d.circ(72, 267+float64(k)*28, 2.2, 0x59D98E, .75)
		}
		d.bati(158+10*math.Sin(t*.3), 150+6*math.Cos(t*.4), 17, -.12+.1*math.Sin(t*.4), aleteo(t, 0), 0x2E4270)
	}},

	"uso": {fondo: func(d trazo) {
		d.cielo(0x0A0714, 0x1B1433, 0x3A2350, 0x5E3357)
		d.estrellas(52, 30, 190)
		d.casas(303, 170, 260, 24, 46, 0x271A3E, .2, .35)
		d.casas(17, 118, 170, 30, 50, 0x1A122C, .2, .5)
		d.poli(0x0E0A18, 1, 0, 446, 236, 446, 236, 540, 0, 540)
		d.linea(0, 446, 236, 446, 2, 0x3B2A58, 1)
		d.poli(luz, .1, 74, 262, -20, 196, -20, 350, 74, 292) // lo que ve la cámara
		d.poli(luz, .08, 74, 268, -20, 226, -20, 322, 74, 286)
		// Trípode y cámara.
		for _, x := range []float64{98, 146, 196} {
			d.linea(146, 314, x, 448, 5, 0x4B3F74, 1)
			d.circ(x, 448, 4, 0x2A2145, 1)
		}
		d.linea(122, 382, 170, 382, 3, 0x4B3F74, 1)
		d.red(134, 304, 26, 14, 4, 0x5E5090, 1)
		d.linea(118, 238, 182, 238, 6, 0x5E5090, 1)
		d.linea(122, 238, 122, 252, 5, 0x5E5090, 1)
		d.linea(178, 238, 178, 252, 5, 0x5E5090, 1)
		d.red(102, 248, 98, 58, 9, 0x372C5C, 1)
		d.red(102, 248, 98, 16, 8, 0x4B3F74, 1)
		d.red(194, 256, 24, 20, 5, 0x5E5090, 1)
		d.red(80, 258, 28, 38, 5, 0x241B40, 1)
		d.red(72, 254, 12, 46, 4, 0x5E5090, 1)
		d.elip(73, 277, 5, 19, 0x9FC2FF, .95)
		d.elip(72, 270, 2, 7, 0xFFFFFF, .8)
		d.red(120, 272, 44, 24, 4, 0x171029, 1)
		d.poli(0x7C6BB5, 1, 137, 278, 149, 284, 137, 290)
		// Claqueta apoyada en el suelo.
		d.poli(0x15101F, 1, 18, 402, 92, 392, 99, 444, 25, 454)
		d.poli(0xF2F3F8, .16, 24, 416, 91, 407, 92, 410, 24, 419)
		d.poli(0xF2F3F8, .16, 26, 430, 93, 421, 94, 424, 26, 433)
		barra := func(x, y, dx, dy, nx, ny float64) { // una tira a rayas
			d.poli(0xF2F3F8, 1, x, y, x+dx, y+dy, x+dx+nx, y+dy+ny, x+nx, y+ny)
			for k := range 5 {
				a, b := (float64(k)+.1)/5, (float64(k)+.55)/5
				d.poli(0x15101F, 1, x+dx*a, y+dy*a, x+dx*b, y+dy*b, x+dx*(b-.07)+nx, y+dy*(b-.07)+ny, x+dx*(a-.07)+nx, y+dy*(a-.07)+ny)
			}
		}
		barra(17, 392, 74, -10, 1.4, 11)
		barra(15, 384, 68, -30, 4, 10)
		d.suelo(450, .75)
	}, mueve: func(d trazo, t float64) {
		if math.Mod(t, 1.6) < 1 {
			d.brillo(188, 283, 13, 0xFF4D4D, .7)
			d.circ(188, 283, 3.6, 0xFF5A52, 1)
		} else {
			d.circ(188, 283, 3.6, 0x5B2540, 1)
		}
		for i, b := range [][3]float64{{60, 96, 16}, {150, 62, 10}, {196, 130, 12}} {
			f := float64(i) * 2.1
			d.bati(b[0]+12*math.Sin(t*.3+f), b[1]+6*math.Cos(t*.45+f), b[2], .15*math.Sin(t*.4+f), aleteo(t, f), 0x554582)
		}
	}},

	"estilo": {fondo: func(d trazo) {
		d.cielo(0x14101E, 0x1A1527, 0x120E1B)
		s := azar(5)
		for f := range 40 {
			for c := -1.0; c < 8; c++ {
				x, y := c*35+float64(f%2)*17, float64(f)*14
				d.l.llena(x*d.e, y*d.e, 33*d.e, 12.4*d.e, mezcla(0x1D172B, 0x2B2340, s.entre(0, 1)))
			}
		}
		for i := range 5 { // cables
			x := 20 + float64(i)*47
			d.linea(x, 0, x+s.entre(-14, 14), 60, 1.4, 0x0B0812, 1)
		}
		d.poli(0x0B0911, 1, 0, 470, 236, 470, 236, 540, 0, 540)
		d.linea(0, 470, 236, 470, 1.6, 0x352B4D, 1)
		for i, x := range []float64{44, 120, 194} {
			d.elip(x, 496, 42, 9, d.color(i), .16)
		}
		cartel := func(n int, x, y, w, h float64) uint32 { // un marco encendido y el color de su dibujo
			c := d.color(n)
			d.brillo(x+w/2, y+h/2, w*.95, c, .22)
			d.red(x, y, w, h, 9, 0x0C0913, .82)
			xy := []float64{}
			for _, a := range redondo(x+4, y+4, w-8, h-8, 8) {
				xy = append(xy, a.x, a.y)
			}
			d.neon(c, 1, true, xy...)
			return d.color(n + 3)
		}
		d.neon(cartel(0, 18, 40, 92, 84), 1, true, 53, 62, 82, 82, 53, 102)
		d.neon(cartel(1, 124, 28, 92, 74), 1, false, 138, 65, 150, 65, 157, 46, 168, 84, 178, 54, 185, 65, 202, 65)
		p := []float64{}
		for i := range 10 {
			s, q := math.Sincos(float64(i)*math.Pi/5 - math.Pi/2)
			r := []float64{27, 11}[i%2]
			p = append(p, 170+r*q, 184+r*s)
		}
		d.neon(cartel(2, 128, 124, 84, 116), 1, true, p...)
		p = nil
		for _, a := range murcielago(65, 186, 32, 0) {
			p = append(p, a.x, a.y)
		}
		d.neon(cartel(4, 18, 146, 94, 78), 1, true, p...)
		d.neon(cartel(5, 24, 248, 84, 112), 1, true, 72, 266, 50, 308, 64, 308, 56, 342, 84, 298, 68, 298)
		c := cartel(6, 126, 264, 90, 80)
		d.neon(c, 1, true, arco(171, 304, 22, 22, 0, 2*math.Pi*20/21)...)
		d.neon(c, 1, false, arco(171, 304, 34, 9, .5, 2.7)...)
		cartel(7, 44, 384, 150, 58)
	}, mueve: func(d trazo, t float64) {
		if q := math.Mod(t, 5.3); q > 4.6 && int(q*16)%3 == 0 { // uno falla de vez en cuando
			d.red(120, 24, 100, 82, 10, 0x0C0913, .7)
		}
		for i := range 5 {
			x := 71 + float64(i)*24
			d.neon(d.color(10), 1, false, x, 430, x, 422-18*math.Abs(math.Sin(t*1.7+float64(i)*1.3)))
		}
	}},

	"nivel": {fondo: func(d trazo) {
		d.cielo(0x15131F, 0x1A1724, 0x120F19)
		d.red(24, 34, 188, 210, 6, 0x2A2438, 1) // la ventana y lo que se ve por ella
		dentro := trazo{l: nuevoLienzo(d.l.w, d.l.h), e: d.e}
		defer dentro.l.suelta()
		dentro.cielo(0x070912, 0x151B38, 0x33325C, 0x33325C)
		dentro.estrellas(12, 40, 170)
		dentro.luna(164, 92, 24)
		dentro.bati(160, 96, 15, -.1, 1, noche)
		dentro.casas(14, 330, 400, 20, 38, 0x161B33, .3, .5)
		for y := int(42 * d.e); y < int(236*d.e); y++ {
			copy(d.l.px[y*d.l.w+int(32*d.e):y*d.l.w+int(204*d.e)], dentro.l.px[y*d.l.w+int(32*d.e):])
		}
		d.linea(118, 40, 118, 238, 5, 0x2A2438, 1)
		d.linea(30, 142, 206, 142, 5, 0x2A2438, 1)
		d.red(16, 240, 204, 10, 3, 0x3A3250, 1)
		d.brillo(118, 330, 130, 0x6D8BFF, .14)
		// Mesa, pantalla y teclado.
		d.poli(0x241B2E, 1, 0, 430, 236, 430, 236, 540, 0, 540)
		d.poli(0x3B2C49, 1, 0, 424, 236, 424, 236, 434, 0, 434)
		d.poli(0x323A5C, 1, 106, 386, 130, 386, 138, 424, 98, 424)
		d.red(30, 268, 176, 122, 9, 0x323A5C, 1)
		d.red(37, 275, 162, 104, 5, 0x0C0E16, 1)
		d.red(44, 282, 92, 52, 3, 0x1B2142, 1)
		d.circ(104, 298, 9, 0xF8DFA0, 1)
		d.poli(0x0F1326, 1, 44, 334, 44, 318, 62, 318, 62, 310, 80, 310, 80, 322, 98, 322, 98, 314, 116, 314, 116, 324, 136, 324, 136, 334)
		for i := range 4 {
			d.red(142, 283+float64(i)*13, 50, 9, 2.5, []uint32{0x2A3158, 0x3A2F66, 0x2A3158, 0x243A5C}[i], 1)
		}
		for _, p := range []struct {
			x, y, w float64
			c       uint32
		}{{44, 340, 40, luz}, {87, 340, 30, 0xE0A91E}, {120, 340, 72, luz}, {52, 350, 60, 0x8B6CF6}, {118, 350, 46, 0x8B6CF6}, {44, 360, 148, 0x2BB3C8}} {
			d.red(p.x, p.y, p.w, 7.5, 2, p.c, .9)
		}
		d.poli(0x3F4874, 1, 62, 444, 168, 444, 178, 466, 52, 466)
		for f := range 3 {
			for c := range 11 {
				d.red(65+float64(c)*9.2-float64(f)*1.6, 446.5+float64(f)*6, 7, 4.2, 1, 0x232947, 1)
			}
		}
		d.red(192, 398, 22, 27, 3, luz, 1) // la taza
		d.aro(216, 411, 7, 2.6, luz, 1)
		d.bati(203, 412, 8, 0, 1, noche)
		d.suelo(470, .8)
	}, mueve: func(d trazo, t float64) {
		x := 46 + math.Mod(t*12, 144)
		d.linea(x, 337, x, 371, 1.5, 0xFFFFFF, 1)
		d.poli(0xFFFFFF, 1, x-3, 335, x+3, 335, x, 339.5)
		for i := range 3 {
			p := math.Mod(t*.35+float64(i)/3, 1)
			d.circ(203+4*math.Sin(t+float64(i)*2), 392-26*p, 3+3*p, 0xC9CEE6, .22*(1-p))
		}
	}},

	"opciones": {fondo: func(d trazo) {
		d.cielo(0x0D0C15, 0x171424, 0x100E19)
		for f := range 7 { // espuma de estudio
			for c := range 7 {
				x, y := float64(c)*34, float64(f)*34
				d.poli(0x221D35, 1, x, y, x+33, y, x+16.5, y+16.5)
				d.poli(0x15121F, 1, x, y+33, x+33, y+33, x+16.5, y+16.5)
				d.poli(0x1C182B, 1, x, y, x+16.5, y+16.5, x, y+33)
				d.poli(0x191526, 1, x+33, y, x+16.5, y+16.5, x+33, y+33)
			}
		}
		d.brillo(112, 176, 130, luz, .17)
		// Brazo y micrófono.
		d.linea(236, 44, 176, 92, 7, 0x4B4470, 1)
		d.linea(176, 92, 128, 74, 7, 0x4B4470, 1)
		d.circ(176, 92, 7, luz, 1)
		d.linea(122, 74, 122, 100, 6, 0x4B4470, 1)
		d.aro(118, 168, 62, 3, 0x5A5286, .9)
		for _, a := range [][4]float64{{74, 124, 88, 138}, {162, 124, 148, 138}, {74, 212, 88, 198}, {162, 212, 148, 198}} {
			d.linea(a[0], a[1], a[2], a[3], 2, luz, .9)
		}
		d.red(84, 104, 68, 134, 32, 0x6C74A0, 1)
		d.red(90, 110, 56, 72, 27, 0x2B3052, 1)
		for i := range 6 {
			d.linea(90, 122+float64(i)*10, 146, 122+float64(i)*10, 1.2, 0x7F88B8, .7)
		}
		for i := range 5 {
			d.linea(98+float64(i)*10, 112, 98+float64(i)*10, 181, 1.2, 0x7F88B8, .7)
		}
		d.red(84, 180, 68, 9, 2, luz, 1)
		d.red(94, 196, 48, 32, 8, 0x4A5180, 1)
		d.bati(118, 211, 15, 0, 1, luz)
		// Mesa de mezclas.
		d.poli(0x2C3152, 1, 0, 306, 236, 306, 236, 540, 0, 540)
		d.poli(0x454C7C, 1, 0, 300, 236, 300, 236, 308, 0, 308)
		d.red(14, 318, 208, 50, 5, 0x0D0F1A, 1)
		for c := range 6 {
			x := 31 + float64(c)*35
			for f := range 2 {
				y := 384 + float64(f)*24
				d.circ(x, y, 8.6, 0x14172A, 1)
				d.circ(x, y, 7, 0x565E94, 1)
				s, q := math.Sincos(-2.4 + float64((c*5+f*3)%7)*.65)
				d.linea(x, y, x+6*q, y+6*s, 1.8, luz, 1)
			}
			d.red(x-2, 426, 4, 86, 2, 0x0D0F1A, 1)
			for k := range 6 {
				d.linea(x+7, 432+float64(k)*14, x+12, 432+float64(k)*14, 1, 0x6C74A0, .7)
			}
		}
		d.suelo(486, .75)
	}, mueve: func(d trazo, t float64) {
		for c := range 6 {
			f := float64(c)
			x := 31 + f*35
			nivel := .5 + .28*math.Sin(t*2.1+f*1.3) + .2*math.Sin(t*3.7+f*2.9)
			for k := range 8 {
				col := uint32(0x232845)
				if float64(k)/8 < nivel {
					col = []uint32{0x3FBF7F, 0x3FBF7F, 0x3FBF7F, 0x3FBF7F, luz, luz, luz, 0xFF6B5E}[k]
				}
				d.l.llena((x-11)*d.e, (361-float64(k)*5.4)*d.e, 22*d.e, 3.6*d.e, col)
			}
			y := 448 + 22*math.Sin(f*1.9) + 5*math.Sin(t*.6+f)
			d.red(x-9, y, 18, 11, 3, []uint32{luz, 0xD5D9EC}[c%2], 1)
			d.linea(x-7, y+5.5, x+7, y+5.5, 1.2, noche, .7)
		}
	}},

	"resumen": {fondo: func(d trazo) {
		d.cielo(0x1A1219, 0x20161C, 0x170F15)
		for k := range 8 { // tablas de la mesa
			x := float64(k) * 31
			d.l.llena(x*d.e, 0, 30*d.e, eAlto*d.e, mezcla(0x21161C, 0x2C1E22, float64(k*37%8)/8))
			d.l.llena(x*d.e, 0, max(1, d.e), eAlto*d.e, 0x120B10)
		}
		d.brillo(118, 268, 260, 0xFFD98A, .3)
		d.poli(0x0A0609, .5, 26, 172, 218, 154, 230, 424, 38, 444) // sombra del plano
		plano := []float64{20, 164, 212, 146, 224, 416, 32, 436}
		d.poli(0x1F4272, 1, plano...)
		en := func(u, v float64) (float64, float64) { // de 0 a 1 dentro del plano
			return 20 + 192*u + 12*v, 164 - 18*u + 272*v
		}
		raya := func(a, b, c, e, g float64, col uint32, k float64) {
			x0, y0 := en(a, b)
			x1, y1 := en(c, e)
			d.linea(x0, y0, x1, y1, g, col, k)
		}
		for k := 1; k < 10; k++ {
			raya(float64(k)/10, 0, float64(k)/10, 1, .8, 0x8FB7E8, .25)
		}
		for k := 1; k < 14; k++ {
			raya(0, float64(k)/14, 1, float64(k)/14, .8, 0x8FB7E8, .25)
		}
		for _, m := range [][4]float64{{.08, .07, .38, .24}, {.5, .06, .92, .2}, {.1, .36, .3, .62}, {.42, .3, .66, .52}, {.76, .3, .93, .62}, {.12, .74, .5, .93}, {.62, .72, .9, .92}} {
			a, b, c, e := m[0], m[1], m[2], m[3]
			for _, r := range [][4]float64{{a, b, c, b}, {c, b, c, e}, {c, e, a, e}, {a, e, a, b}, {a, (b + e) / 2, c, (b + e) / 2}} {
				raya(r[0], r[1], r[2], r[3], 1.6, 0xCFE2FF, .85)
			}
		}
		x, y := en(.77, .82)
		d.circ(x, y, 15, 0x1F4272, 1)
		d.linea(x-8, y-8, x+8, y+8, 4, 0xFF6B5E, 1)
		d.linea(x+8, y-8, x-8, y+8, 4, 0xFF6B5E, 1)
		x, y = en(.2, .15)
		d.circ(x, y, 13, 0x1F4272, 1)
		d.aro(x, y, 13, 2, luz, 1)
		d.bati(x, y, 9, 0, 1, luz)
		d.linea(150, 474, 214, 446, 7, luz, 1) // lápiz
		d.poli(0xE9CFA6, 1, 150, 470.5, 139, 479, 153, 477.5)
		d.linea(208, 448.6, 216, 445.2, 7, 0xE98A8A, 1)
		// Lámpara.
		d.linea(118, 0, 118, 30, 4, 0x0F0B10, 1)
		d.poli(0x14202E, 1, 96, 30, 140, 30, 172, 84, 64, 84)
		d.poli(0x2A3D56, 1, 96, 30, 108, 30, 86, 84, 64, 84)
		d.elip(118, 84, 54, 8, 0xFFE7B0, 1)
		d.brillo(118, 90, 90, 0xFFE7B0, .4)
		d.suelo(440, .85)
	}, mueve: func(d trazo, t float64) {
		ruta := [][2]float64{{.2, .22}, {.2, .3}, {.36, .3}, {.36, .67}, {.56, .67}, {.71, .67}, {.71, .74}}
		n, va := 0, math.Mod(t*7, 40)
		for i := 0; i+1 < len(ruta); i++ {
			a, b := ruta[i], ruta[i+1]
			pasos := max(1, int(math.Hypot(192*(b[0]-a[0]), 272*(b[1]-a[1]))/10))
			for k := range pasos {
				if n++; float64(n) > va {
					return
				}
				q, r := float64(k)/float64(pasos), (float64(k)+.55)/float64(pasos)
				p := func(s float64) (float64, float64) {
					u, v := a[0]+(b[0]-a[0])*s, a[1]+(b[1]-a[1])*s
					return 20 + 192*u + 12*v, 164 - 18*u + 272*v
				}
				x0, y0 := p(q)
				x1, y1 := p(r)
				d.linea(x0, y0, x1, y1, 3, luz, 1)
			}
		}
	}},

	"progreso": {fondo: func(d trazo) {
		d.cielo(0x060812, 0x11183A, 0x2B2C5A, 0x4A3A63)
		d.estrellas(90, 44, 240)
		d.luna(186, 66, 22)
		d.casas(23, 230, 330, 26, 48, 0x1B2147, .1, .25)
		torres(d, centro, nil)
		d.suelo(480, .75)
	}, mueve: func(d trazo, t float64) {
		torres(d, centro, func(orden float64) bool { return orden < d.parte })
		x := 20 + 196*d.parte // el que lleva la cuenta va cruzando el cielo
		d.bati(x+3*math.Sin(t*.8), 150-26*math.Sin(d.parte*math.Pi)+4*math.Cos(t), 19, -.08, aleteo(t, 0), 0x0A0D1E)
	}},

	"final": {fondo: func(d trazo) {
		d.cielo(0x1C1D48, 0x4A2F68, 0xA8485E, 0xF08A4B, 0xFFC46B, 0xFFC46B)
		d.brillo(118, 372, 210, 0xFFE9A8, .75)
		for k := range 13 {
			s, c := math.Sincos(math.Pi + float64(k)*math.Pi/12)
			d.poli(0xFFF0C0, .10, 118+58*c-5*s, 372+58*s+5*c, 118+330*c-22*s, 372+330*s+22*c, 118+330*c+22*s, 372+330*s-22*c, 118+58*c+5*s, 372+58*s-5*c)
		}
		d.circ(118, 372, 50, 0xFFF3C4, 1)
		for _, n := range [][4]float64{{52, 214, 54, 6}, {90, 222, 40, 5}, {190, 262, 46, 5}, {160, 254, 30, 4}, {40, 300, 34, 4}} {
			d.elip(n[0], n[1], n[2], n[3], 0xFFD9B0, .55)
		}
		d.casas(23, 130, 196, 22, 42, 0x7A3A55, 0, 0)
		d.casas(71, 92, 158, 26, 46, 0x3A1E3C, .1, .8)
		d.casas(5, 50, 100, 30, 54, 0x180F20, .12, .9)
		d.suelo(470, .7)
	}, mueve: func(d trazo, t float64) {
		for i := range 9 { // vuelven a casa en formación
			f := float64((i+1)/2) * []float64{1, -1}[i%2]
			x := 118 + f*19 + 6*math.Sin(t*.3)
			y := 118 + math.Abs(f)*15 + 5*math.Cos(t*.4+math.Abs(f)*.5)
			d.bati(x, y, 15-math.Abs(f)*1.4, f*.05, aleteo(t, math.Abs(f)*.9), 0x20122E)
		}
	}},

	"error": {fondo: func(d trazo) {
		d.cielo(0x0A0C13, 0x161B28, 0x232A3B, 0x1A2030)
		s := azar(3)
		for range 26 {
			d.elip(s.entre(-10, 246), s.entre(0, 84), s.entre(34, 70), s.entre(14, 28), mezcla(0x1C2230, 0x323B50, s.entre(0, 1)), .7)
		}
		d.casas(41, 180, 280, 24, 46, 0x1B2233, .08, .3)
		d.casas(12, 120, 180, 30, 50, 0x111622, .1, .5)
		d.poli(0x0D111B, 1, 0, 448, 236, 448, 236, 540, 0, 540)
		d.linea(0, 448, 236, 448, 1.6, 0x323B50, 1)
		d.elip(118, 470, 74, 10, 0x2A3347, .8)
		d.elip(118, 470, 40, 5, luz, .22)
		d.bati(118, 432, 22, 0, 1, 0x2F3850) // se resguarda y espera
		d.circ(113, 426, 1.6, luz, 1)
		d.circ(123, 426, 1.6, luz, 1)
		d.linea(118, 334, 118, 420, 3, 0x8A94AC, 1)
		p := []float64{}
		for i := range 25 {
			a := math.Pi + float64(i)*math.Pi/24
			p = append(p, 118+62*math.Cos(a), 392+58*math.Sin(a))
		}
		for i := range 4 { // las puntas de la tela
			p = append(p, arco(164.5-31*float64(i), 392, 15.5, -9, 0, math.Pi)...)
		}
		d.poli(luz, 1, p...)
		d.linea(118, 326, 118, 338, 3, luz, 1)
		for _, x := range []float64{87, 118, 149} {
			d.linea(118, 335, x, 391, 1.3, 0xB8860B, .6)
		}
	}, mueve: func(d trazo, t float64) {
		s := azar(17)
		for range 38 {
			x, v, l := s.entre(-10, 270), s.entre(300, 430), s.entre(12, 24)
			y := math.Mod(s.entre(0, 560)+t*v, 560) - 40
			if y > 306 && x-y*.12 > 56 && x-y*.12 < 172 && y < 446 {
				continue // debajo del paraguas no llueve
			}
			d.linea(x-y*.12, y, x-(y+l)*.12, y+l, 1.1, 0x9FB2D0, .4)
		}
		for i := range 4 {
			q := math.Mod(t*1.3+float64(i)*.27, 1)
			d.marco(30+float64(i*61%190)-12*q, 478-3*q, 24*q+2, 6*q+1, 3, .8, 0x9FB2D0, .5*(1-q))
		}
	}},

	"quitar": {fondo: func(d trazo) {
		d.cielo(0x05060B, 0x0B0F1F, 0x151930, 0x1E1C36)
		d.estrellas(64, 70, 330)
		d.luna(68, 286, 30)
		d.casas(33, 150, 236, 24, 46, 0x10142A, 0, 0)
		torres(d, afuera, nil)
		d.suelo(470, .8)
	}, mueve: func(d trazo, t float64) {
		quedan := (1 - d.parte) * max(.12, .62-t*.02) // se van apagando poco a poco
		torres(d, afuera, func(orden float64) bool { return orden < max(quedan, .006) })
		d.bati(168-t*1.2, 118-t*.5, max(6, 20-t*.2), .1, aleteo(t, 0), 0x1C2240)
	}},
}

func (d trazo) color(n int) uint32 {
	if len(d.colores) == 0 {
		return []uint32{luz, 0xFF2E93, 0x12E2FF, 0x8B5CF6}[n%4]
	}
	return d.colores[n%len(d.colores)]
}

var (
	centro = [][3]float64{{-4, 306, 62}, {54, 238, 58}, {108, 334, 48}, {152, 266, 90}}
	afuera = [][3]float64{{-6, 268, 48}, {38, 352, 66}, {100, 214, 50}, {146, 316, 44}, {186, 248, 54}}
)

// torres dibuja los edificios de delante. Sin «encendida» pinta las paredes; con ella, solo las ventanas que tocan.
func torres(d trazo, donde [][3]float64, encendida func(orden float64) bool) {
	s := azar(2024)
	for _, b := range donde {
		if encendida == nil {
			d.l.llena(b[0]*d.e, b[1]*d.e, b[2]*d.e, (eAlto-b[1])*d.e, 0x0C1024)
			d.l.llena(b[0]*d.e, b[1]*d.e, b[2]*d.e, 3*d.e, 0x232B52)
			d.linea(b[0]+b[2]*.7, b[1]-22, b[0]+b[2]*.7, b[1], 2, 0x0C1024, 1)
		}
		for y := b[1] + 14; y < 516; y += 17 {
			for x := b[0] + 9; x < b[0]+b[2]-9; x += 13 {
				orden, tono := s.entre(0, 1), s.entre(.65, 1)
				v := hueco2{x, y, 7, 9.5}
				if encendida == nil {
					d.ventana(v, 0x171D3A)
				} else if encendida(orden) { // abajo se apagan, para que se lea la firma
					d.ventana(v, mezcla(mezcla(0x171D3A, luz, tono), noche, min(.9, (y-430)/75)))
				}
			}
		}
	}
}
