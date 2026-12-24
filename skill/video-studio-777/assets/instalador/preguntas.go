package main

import (
	"path/filepath"
	"strings"
	"unsafe"
)

const seQueda = "Tus respuestas se quedan en este equipo: no se envían a ningún sitio."

// tarjeta es una respuesta grande que se elige con un clic o con las flechas.
func (a *asistente) tarjeta(id int, texto string, x, y, w, h float64, primera, elegida bool, alElegir func(), dibuja func(l *Lienzo, w, h float64, elegida bool)) *control {
	return &control{id: id, clase: "tarjeta", texto: texto, x: x, y: y, w: w, alto: h, primera: primera, marca: verdad(elegida), alPulsar: alElegir, dibuja: dibuja}
}

// gib cuenta como el Explorador de Windows, para que la persona vea las mismas cifras.
func gib(b int64) string {
	if b >= 100*gb {
		return coma(float64(b)/gb, 0) + " GB"
	}
	return coma(float64(b)/gb, 1) + " GB"
}

// discosInternos son los que se enseñan: ni USB ni discos que no contestan, salvo el de la persona.
func discosInternos(v []Disco) (r []Disco) {
	for _, d := range v {
		if (d.Interno || d.Persona) && len(r) < 4 {
			r = append(r, d)
		}
	}
	return r
}

func (a *asistente) tarjetasDisco(y float64) (c []*control) {
	v := a.v
	letra := filepath.VolumeName(a.ruta)
	for k, d := range a.discos {
		x, w := xV+float64(k%2)*250, 242.0
		if len(a.discos) == 1 {
			w = contV
		}
		c = append(c, a.tarjeta(idDisco+k, "Disco "+d.Letra+" "+d.Nombre+", "+gib(d.Libre)+" libres", x, y+float64(k/2)*80, w, 74, k == 0, strings.EqualFold(d.Letra, letra), func() {
			usr.llama("SetWindowTextW", v.busca(idCarpeta).h, uintptr(unsafe.Pointer(w16(d.Propone))))
		}, func(l *Lienzo, w, h float64, elegida bool) {
			e := v.e
			l.texto(d.Letra, 14*e, 9*e, 40*e, 24*e, v.letras["medio"], cTexto, tUna)
			hasta := w - 58*e
			if d.Recomendado {
				l.forma(redondo(w-106*e, 11*e, 94*e, 20*e, 10*e), cAcento, 1)
				l.texto("Recomendado", w-106*e, 11*e, 94*e, 19*e, v.letras["rotulo"], cFondo, tUna|tMedio|tCentro)
				hasta -= 104 * e
			}
			l.texto(d.Nombre, 42*e, 11*e, hasta, 22*e, v.letras["normal"], cSuave, tUna|tPuntos)
			lleno := 1 - float64(d.Libre)/float64(max(1, d.Total))
			l.forma(redondo(14*e, 38*e, w-28*e, 7*e, 3.5*e), 0x2C3040, 1)
			color := uint32(0x7F8AB0)
			if d.Libre < pocoParaVer {
				color = cMalo
			}
			l.forma(redondo(14*e, 38*e, max(7*e, (w-28*e)*lleno), 7*e, 3.5*e), color, 1)
			l.texto(gib(d.Libre)+" libres de "+gib(d.Total), 14*e, 49*e, w-28*e, 20*e, v.letras["chica"], cTexto, tUna)
			l.texto(d.Tipo, 14*e, 49*e, w-28*e, 20*e, v.letras["chica"], cSuave, tUna|tDer)
		}))
	}
	return c
}

// marcaDisco enciende la tarjeta del disco de la ruta escrita.
func (a *asistente) marcaDisco() {
	letra := filepath.VolumeName(a.ruta)
	for k, d := range a.discos {
		if c := a.v.busca(idDisco + k); c != nil {
			usr.llama("SendMessageW", c.h, 0xF1, map[bool]uintptr{true: 1}[strings.EqualFold(d.Letra, letra)], 0)
		}
	}
}

func (a *asistente) uso() {
	v := a.v
	v.ir(pagina{escena: "uso", paso: 2, titulo: "¿Para qué lo vas a usar?", bajo: "Así se abre ya con el formato que te va. Puedes pasar de largo.",
		ctl: func() []*control {
			c := []*control{}
			for k, o := range usos {
				w := 242.0
				if k == len(usos)-1 && k%2 == 0 {
					w = contV
				}
				c = append(c, a.tarjeta(idLibre+k, o.Nombre+". "+o.Detalle, xV+float64(k%2)*250, 112+float64(k/2)*92, w, 84, k == 0, a.op.uso == o.ID, func() { a.op.uso = o.ID }, func(l *Lienzo, w, h float64, elegida bool) {
					e := v.e
					dibujaUso(l, o.ID, 14*e, 20*e, 44*e, map[bool]uint32{true: cAcento, false: cSuave}[elegida])
					l.texto(o.Nombre, 70*e, 18*e, w-78*e, 22*e, v.letras["fuerte"], cTexto, tUna|tPuntos)
					l.texto(o.Detalle, 70*e, 39*e, w-80*e, 38*e, v.letras["chica"], cSuave, tParrafo)
				}))
			}
			return append(c, a.botones("Siguiente", a.estilo, a.carpeta)...)
		},
		pinta: func(l *Lienzo) { v.escribe(l, seQueda, xV, 446, contV, 20, "chica", cSuave, tUna) }})
}

// dibujaUso pone un icono sencillo en un cuadro de lado s.
func dibujaUso(l *Lienzo, id string, x, y, s float64, c uint32) {
	d := trazo{l: l, e: s / 44}
	p := func(v float64) float64 { return v + x/d.e }
	q := func(v float64) float64 { return v + y/d.e }
	switch id {
	case "tiktok":
		d.marco(p(11), q(2), 22, 40, 5, 2.6, c, 1)
		d.poli(c, 1, p(18), q(15), p(29), q(22), p(18), q(29))
	case "youtube":
		d.marco(p(1), q(8), 42, 28, 5, 2.6, c, 1)
		d.poli(c, 1, p(17), q(15), p(29), q(22), p(17), q(29))
	case "juegos":
		d.poli(c, 1, p(10), q(12), p(34), q(12), p(40), q(18), p(43), q(32), p(39), q(36), p(35), q(35), p(29), q(29), p(15), q(29), p(9), q(35), p(5), q(36), p(1), q(32), p(4), q(18))
		d.linea(p(10), q(20.5), p(19), q(20.5), 3, 0x161923, 1)
		d.linea(p(14.5), q(16), p(14.5), q(25), 3, 0x161923, 1)
		d.circ(p(29), q(23.5), 2.2, 0x161923, 1)
		d.circ(p(33.5), q(18.5), 2.2, 0x161923, 1)
	case "negocio":
		for k, h := range []float64{12, 20, 30} {
			d.red(p(3+float64(k)*13), q(40-h), 9, h, 2, c, 1)
		}
		d.linea(p(4), q(20), p(17), q(12), 2.6, c, 1)
		d.linea(p(17), q(12), p(30), q(2), 2.6, c, 1)
	default:
		for k := range 4 {
			d.marco(p(3+float64(k%2)*21), q(3+float64(k/2)*21), 17, 17, 4, 2.6, c, 1)
		}
		d.red(p(3), q(3), 17, 17, 4, c, 1)
	}
}

func (a *asistente) estilo() {
	v, ps := a.v, a.i.perfiles()
	if len(ps) == 0 {
		a.nivel()
		return
	}
	const cols, sitio = 3, 15
	if len(ps) > sitio {
		ps = ps[:sitio]
	}
	filas := (len(ps) + cols - 1) / cols
	alto := min(68, 320/float64(filas))
	v.ir(pagina{escena: "estilo", paso: 3, titulo: "¿Qué estilo te gusta?", bajo: "La IA editará con él. Podrás cambiarlo o crear el tuyo en la aplicación.",
		ctl: func() []*control {
			c := []*control{}
			for k, p := range ps {
				c = append(c, a.tarjeta(idLibre+k, p.Nombre, xV+float64(k%cols)*167, 108+float64(k/cols)*alto, 158, alto-7, k == 0, a.op.estilo == p.ID, func() { a.op.estilo = p.ID; v.repintaTodo() }, func(l *Lienzo, w, h float64, elegida bool) {
					e := v.e
					fondo := colorHex(p.Tema.Fondo, noche)
					l.forma(redondo(9*e, 9*e, w-18*e, 21*e, 5*e), fondo, 1)
					l.borde(9*e, 9*e, w-18*e, 21*e, 5*e, max(1, e), mezcla(fondo, 0xFFFFFF, .22), 1)
					for n, t := range []string{p.Tema.Clave, p.Tema.A, p.Tema.B} {
						l.forma(circulo((22+float64(n)*17)*e, 19.5*e, 5.6*e), colorHex(t, cSuave), 1)
					}
					l.texto(p.Nombre, 11*e, 32*e, w-22*e, h-35*e, v.letras["normal"], cTexto, tUna|tMedio|tPuntos)
				}))
			}
			return append(c, a.botones("Siguiente", a.nivel, a.uso)...)
		},
		pinta: func(l *Lienzo) {
			y := 108 + float64(filas)*alto + 6
			for _, p := range ps {
				if p.ID == a.op.estilo && y < 400 {
					v.escribe(l, primeraFrase(p.Inspiracion), xV, y, contV, min(74, 440-y), "normal", cSuave, tParrafo|tPuntos)
				}
			}
			v.escribe(l, seQueda, xV, 446, contV, 20, "chica", cSuave, tUna)
		}})
}

func (a *asistente) nivel() {
	v := a.v
	v.ir(pagina{escena: "nivel", paso: 4, titulo: "¿Has editado vídeos antes?", bajo: "Para enseñarte más o menos ayuda.",
		ctl: func() []*control {
			c := []*control{}
			for k, o := range niveles {
				c = append(c, a.tarjeta(idLibre+k, o.Nombre+". "+o.Detalle, xV, 108+float64(k)*56, contV, 49, k == 0, a.op.nivel == o.ID, func() { a.op.nivel = o.ID }, func(l *Lienzo, w, h float64, elegida bool) {
					e := v.e
					for n := range 3 {
						c := uint32(0x3A3F52)
						if n <= k {
							c = map[bool]uint32{true: cAcento, false: cSuave}[elegida]
						}
						l.forma(redondo((16+float64(n)*9)*e, (30-float64(n)*7)*e, 6*e, (6+float64(n)*7)*e, 2*e), c, 1)
					}
					l.texto(o.Nombre, 56*e, 0, w*.46, h, v.letras["fuerte"], cTexto, tUna|tMedio)
					l.texto(o.Detalle, w*.5, 0, w*.5-16*e, h, v.letras["chica"], cSuave, tUna|tMedio|tDer)
				}))
			}
			return append(c, a.botones("Siguiente", a.opciones, a.estilo)...)
		},
		pinta: func(l *Lienzo) {
			v.escribe(l, "QUÉ ESPERAR DE ESTE PC", xV, 296, contV, 18, "rotulo", cAcento, tUna)
			v.parrafo(l, queEsperar(a.i.eq.Perfil), xV, 320, contV, "normal", cTexto)
			v.escribe(l, seQueda, xV, 446, contV, 20, "chica", cSuave, tUna)
		}})
}
