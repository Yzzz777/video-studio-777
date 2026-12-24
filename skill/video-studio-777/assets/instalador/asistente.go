package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"time"
	"unsafe"
)

// Los pasos de la ventana: bienvenida, carpeta, opciones, resumen, progreso y final. Y los de desinstalar.
type asistente struct {
	v    *Ventana
	op   Opciones
	i    *Instalador // con lo elegido hasta ahora
	ruta string      // lo escrito en la caja

	turno         int    // cada comprobación de carpeta lleva número: solo vale la última
	aviso         string // impide seguir
	ojo           string // conviene saberlo, pero se puede seguir
	vale, mirando bool

	discos []Disco // los que se enseñan, con el recomendado primero
	porque string

	quiero                       map[string]bool // voces marcadas
	escritorio, inicio, ia, subs *bool
	abrir, conDatos              *bool
	cancela                      context.CancelFunc
	que                          string
	hechos                       []string
	muestras                     []muestra
	velocidad                    float64
}

type muestra struct {
	t time.Time
	n int64
}

func verdad(b bool) *bool { return &b }

func (a *asistente) empieza(v *Ventana, o Opciones) {
	a.v, a.op = v, o
	a.escritorio, a.inicio, a.ia, a.subs = verdad(!o.sinAcceso), verdad(!o.sinInicio), verdad(!o.sinIA), verdad(o.subtitulos)
	a.abrir, a.conDatos = verdad(!o.noAbrir), verdad(false)
	v.cerrar = func() { v.termina(0) }
	i, err := a.prepara(o, nil)
	a.i = i
	if o.quitar {
		if err != nil {
			a.error(err, nil)
			return
		}
		a.preguntaQuitar()
		return
	}
	if err == nil && tam(i.org.app) <= 0 {
		err = fallo{"falta " + exeApp + " junto al instalador", "Abre el instalador desde la carpeta completa.", 1}
	}
	if err == nil {
		err = i.equipo()
	}
	if err != nil {
		a.error(err, nil)
		return
	}
	uso, nivel, estilo := i.gustosPuestos()
	a.op.uso, a.op.nivel = si(o.uso, uso), si(o.nivel, nivel)
	if a.op.estilo == "" && slices.Contains(i.idsPerfiles(), estilo) {
		a.op.estilo = estilo
	}
	for _, p := range i.perfiles() { // la pared de carteles usa los colores de los estilos de verdad
		v.colores = append(v.colores, colorHex(p.Tema.Clave, luz), colorHex(p.Tema.A, luz), colorHex(p.Tema.B, luz))
	}
	falta := hueco(i.piezas()) << 20
	todos, porque := i.discosPara(falta)
	a.discos, a.porque = discosInternos(todos), porque
	a.ruta, a.vale, a.ojo = i.raiz, true, i.avisoDelSitio(i.raiz, falta)
	a.quiero = map[string]bool{}
	for _, id := range i.voces() {
		a.quiero[id] = slices.Contains(o.voces, id) || len(o.voces) == 0 && id == "davefx" && !o.sinVoces && !i.hayVoz()
	}
	a.bienvenida()
}

func (a *asistente) prepara(o Opciones, oye func(string, string)) (*Instalador, error) {
	s := &Salida{w: nada{}, oye: oye}
	i, err := a.v.nuevo(o, s)
	if err == nil {
		err = i.prepara()
	}
	return i, err
}

type nada struct{}

func (nada) Write(b []byte) (int, error) { return len(b), nil }

// elegido convierte lo marcado en las mismas opciones que se dan por escrito.
func (a *asistente) elegido() Opciones {
	o := a.op
	o.destino, o.si, o.sinAcceso, o.sinInicio, o.sinIA, o.subtitulos, o.voces = a.ruta, true, !*a.escritorio, !*a.inicio, !*a.ia, *a.subs, nil
	for _, id := range a.i.voces() {
		if a.quiero[id] && !a.i.cat[id].puesto(a.i.raiz, id) {
			o.voces = append(o.voces, id)
		}
	}
	o.sinVoces = len(o.voces) == 0 && !a.i.hayVoz()
	return o
}

func (a *asistente) botones(siguiente string, alSeguir, atras func()) []*control {
	c := []*control{{id: idSiguiente, clase: "principal", texto: siguiente, x: 540, y: 492, w: 112, alto: 34, alPulsar: alSeguir}}
	if atras != nil {
		c = append(c, &control{id: idAtras, clase: "boton", texto: "Atrás", x: 428, y: 492, w: 104, alto: 34, alPulsar: atras})
	}
	return append(c, &control{id: idCancela, clase: "boton", texto: "Cancelar", x: 660, y: 492, w: 104, alto: 34, alPulsar: a.v.cerrar})
}

func (a *asistente) bienvenida() {
	v, i := a.v, a.i
	version, antes := versionDe(i.org.skill), versionDe(filepath.Join(i.raiz, "skill", nombre))
	titulo, frase := "Instalar Video Studio 777", "Un editor de vídeo para tu PC que trabaja con tu propia IA. Todo se hace en este equipo."
	if antes != "" && i.completa(i.raiz) {
		titulo, frase = "Poner al día Video Studio 777", "Ya tienes la versión "+antes+" en este equipo. Solo se cambia lo que falte o sea distinto."
	}
	v.ir(pagina{escena: "bienvenida", titulo: titulo, bajo: "Versión " + version + "  ·  " + firma,
		ctl: func() []*control { return a.botones("Siguiente", a.carpeta, nil) },
		pinta: func(l *Lienzo) {
			e := v.e
			l.logo(xV*e, 118*e, 84*e)
			v.parrafo(l, frase, 374, 124, 390, "medio", cTexto)
			y := 232.0
			for _, t := range [][2]string{{"La aplicación", "con su línea de tiempo, efectos y chat"}, {"Su motor", "Python y FFmpeg, solo para ella: no toca los tuyos"}, {"Voces en español", "y subtítulos automáticos, si quieres"}, {"La conexión con tu IA", "la skill y el MCP, con la sesión que ya tengas"}} {
				l.forma(murcielago(281*e, (y+10)*e, 9*e, 0), cAcento, 1)
				v.escribe(l, t[0], 302, y, 170, 22, "fuerte", cTexto, tUna)
				v.escribe(l, t[1], 462, y+1, 304, 22, "chica", cSuave, tUna|tPuntos)
				y += 34
			}
			v.parrafo(l, "No hace falta ser administrador. Antes de descargar nada verás la lista y podrás decir que no.", xV, 396, contV, "chica", cSuave)
		}})
}

func (a *asistente) carpeta() {
	v := a.v
	y0 := 108.0
	yRuta := y0 + float64((len(a.discos)+1)/2)*80 + 28
	v.ir(pagina{escena: "disco", paso: 1, titulo: "¿Dónde lo instalo?", bajo: "Ahí van la aplicación, su motor, las voces y tus proyectos.",
		ctl: func() []*control {
			b := a.botones("Siguiente", a.trasCarpeta, a.bienvenida)
			b[0].apagado = !a.vale
			c := a.tarjetasDisco(y0)
			c = append(c, &control{id: idCarpeta, clase: "ruta", texto: a.ruta, x: xV + 14, y: yRuta + 10, w: contV - 150, alto: 20},
				&control{id: idExaminar, clase: "boton", texto: "Examinar…", x: xV + contV - 117, y: yRuta - 1, w: 118, alto: 42, alPulsar: func() {
					if d := elegirCarpeta(v.h, a.ruta); d != "" {
						usr.llama("SetWindowTextW", v.busca(idCarpeta).h, uintptr(unsafe.Pointer(w16(d))))
					}
				}})
			return append(c, b...)
		},
		pinta: func(l *Lienzo) {
			e := v.e
			if a.porque != "" {
				v.escribe(l, a.porque, xV, yRuta-26, contV, 20, "chica", cSuave, tUna|tPuntos)
			}
			l.forma(redondo(xV*e, yRuta*e, (contV-126)*e, 40*e, 8*e), cCampo, 1)
			l.borde(xV*e, yRuta*e, (contV-126)*e, 40*e, 8*e, max(1, e), cBorde, 1)
			y := yRuta + 54
			fila := func(k, t string, c uint32) {
				v.escribe(l, k, xV, y, 110, 22, "normal", cSuave, tUna)
				v.escribe(l, t, xV+110, y, contV-110, 22, "normal", c, tUna|tRuta)
				y += 25
			}
			if a.vale {
				fila("Se instala en", a.i.raiz, cTexto)
			}
			n := hueco(a.i.piezas())
			if a.mirando || a.aviso != "" { // de esa carpeta aún no se sabe nada
				fila("Hace falta", "unos "+mb(n<<20)+" libres", cTexto)
			} else {
				fila("Hace falta", "unos "+mb(n<<20)+" y hay "+gib(a.i.eq.Disco<<20)+" libres en "+filepath.VolumeName(a.i.raiz), map[bool]uint32{true: cTexto, false: cMalo}[a.i.eq.Disco > n])
			}
			if a.mirando {
				v.escribe(l, "Mirando la carpeta y buscando Claude…", xV, y+6, contV, 22, "normal", cSuave, tUna)
			} else if a.aviso != "" {
				v.parrafo(l, a.aviso, xV, y+6, contV, "normal", cMalo)
			} else if a.ojo != "" {
				v.parrafo(l, a.ojo, xV, y+6, contV, "normal", cAcento)
			}
		}})
}

// escribeRuta espera a que la persona deje de teclear y entonces comprueba la carpeta.
func (a *asistente) escribeRuta() {
	if t := a.v.escrito(idCarpeta); t != a.ruta {
		a.ruta, a.vale, a.mirando, a.aviso, a.ojo = t, false, true, "", ""
		a.marcaDisco()
		a.v.enciende(idSiguiente, false)
		usr.llama("SetTimer", a.v.h, 2, 350, 0)
	}
}

func (a *asistente) reloj(n int) {
	switch n {
	case 1:
		a.muestrea()
	case 2:
		usr.llama("KillTimer", a.v.h, 2)
		a.miraCarpeta()
	}
}

func (a *asistente) miraCarpeta() {
	a.turno++
	turno, o := a.turno, a.elegido()
	go func() {
		i, err, ojo := a.i, error(nil), ""
		if o.destino = strings.Trim(strings.TrimSpace(o.destino), `"`); !filepath.IsAbs(o.destino) || strings.ContainsAny(o.destino[2:], `<>:"|?*`) {
			err = errors.New("escribe la ruta entera, por ejemplo " + filepath.Join(a.i.perfil, carpeta))
		} else if i, err = a.prepara(o, nil); err == nil {
			i.eq = i.mira(i.raiz)
			ojo = i.avisoDelSitio(i.raiz, hueco(i.piezas())<<20)
			if !escribible(i.raiz) {
				err = errors.New("no puedo escribir ahí. Elige otra carpeta: no hace falta ser administrador")
			}
		}
		a.v.enVentana(func() {
			if turno != a.turno {
				return
			}
			a.aviso, a.ojo, a.vale, a.mirando = "", ojo, err == nil, false
			if err != nil {
				a.aviso = mayuscula(err.Error()) + "."
			} else {
				a.i = i
			}
			a.v.enciende(idSiguiente, a.vale)
			a.v.repintaTodo()
		})
	}()
}

// escribible prueba a crear una carpeta en el sitio que ya exista más cerca.
func escribible(d string) bool {
	for !esDir(d) && filepath.Dir(d) != d {
		d = filepath.Dir(d)
	}
	t, err := os.MkdirTemp(d, ".vs777-")
	return err == nil && os.Remove(t) == nil
}

func (a *asistente) trasCarpeta() {
	if !escribible(a.i.raiz) {
		a.aviso, a.vale = "No puedo escribir en esa carpeta. Elige otra: no hace falta ser administrador.", false
		a.v.enciende(idSiguiente, false)
		a.v.repintaTodo()
		return
	}
	a.uso()
}

func (a *asistente) opciones() {
	v, i := a.v, a.i
	con := i.nombresIA()
	v.ir(pagina{escena: "opciones", paso: 5, titulo: "¿Qué quieres poner?", bajo: "Puedes volver a abrir este instalador para añadir lo que falte.",
		ctl: func() []*control {
			b := a.botones("Siguiente", a.resumen, a.nivel)
			c := []*control{{clase: "casilla", texto: "Acceso en el Escritorio", x: xV, y: 132, w: 240, alto: 28, marca: a.escritorio},
				{clase: "casilla", texto: "Acceso en el menú Inicio", x: 520, y: 132, w: 244, alto: 28, marca: a.inicio}}
			for k, id := range i.voces() {
				r, m := i.cat[id], verdad(a.quiero[id])
				x := &control{clase: "casilla", texto: r.Titulo, detalle: mb(r.bytes()), x: xV + float64(k%2)*248, y: 202 + float64(k/2)*30, w: 240, alto: 28, marca: m}
				if x.alPulsar = func() { a.quiero[id] = *m }; r.puesto(i.raiz, id) {
					*m, x.apagado, x.detalle = true, true, "ya está"
				}
				c = append(c, x)
			}
			s := &control{clase: "casilla", texto: "Subtítulos automáticos (Whisper)", detalle: mb(i.cat["subtitulos"].bytes()), x: xV, y: 302, w: contV - 4, alto: 28, marca: a.subs}
			if i.cat["subtitulos"].puesto(i.raiz, "subtitulos") {
				s.marca, s.apagado, s.detalle = verdad(true), true, "ya está"
			}
			t := &control{clase: "casilla", texto: "Conectar con " + strings.Join(con, ", "), x: xV, y: 372, w: contV - 4, alto: 28, marca: a.ia}
			if len(con) == 0 {
				t.texto = "Dejar la conexión lista para Claude"
			}
			c = append(c, s, t)
			for k := range c {
				c[k].id = idLibre + k
			}
			return append(c, b...)
		},
		pinta: func(l *Lienzo) {
			rotulo := func(t string, y float64) { v.escribe(l, t, xV, y, contV, 18, "rotulo", cAcento, tUna) }
			rotulo("ACCESOS", 112)
			rotulo("VOCES EN ESPAÑOL", 182)
			v.escribe(l, "el motor de voz pesa "+mb(i.cat["motor-voz"].bytes()), 400, 181, 364, 18, "chica", cSuave, tUna|tDer)
			rotulo("SUBTÍTULOS", 282)
			rotulo("TU IA", 352)
			t := "Pone la skill y la conexión MCP con la sesión que ya tengas. No pide ni guarda contraseñas."
			if len(con) == 0 {
				t = "He buscado en tus discos y no veo Claude Code. Dejo puestas la skill y la conexión: aparecerán cuando lo abras."
			}
			if i.eq.IA["opencode"] != "" {
				t += " OpenCode se conecta a mano."
			}
			y := v.parrafo(l, t, xV+30, 402, contV-34, "chica", cSuave)
			if !i.eq.VisualC {
				v.parrafo(l, "Las voces y los subtítulos necesitan Microsoft Visual C++ x64, que falta aquí: aka.ms/vc14/vc_redist.x64.exe", xV+30, y+2, contV-34, "chica", cAcento)
			}
		}})
}

func (a *asistente) resumen() {
	v := a.v
	i, err := a.prepara(a.elegido(), nil)
	if err != nil {
		a.error(err, a.opciones)
		return
	}
	i.eq = a.i.eq
	ps := i.piezas()
	lista, total, copias := i.lista(ps)
	n := hueco(ps)
	bajo := "Al pulsar Instalar das permiso para estas descargas."
	if total == 0 {
		bajo = "No hace falta descargar nada: ya está todo en este equipo."
	}
	v.ir(pagina{escena: "resumen", paso: 6, titulo: "Esto es lo que se va a descargar", bajo: bajo,
		ctl: func() []*control {
			b := a.botones("Instalar", func() { a.instala(ps) }, a.opciones)
			b[0].apagado = i.eq.Disco > 0 && i.eq.Disco < n
			return b
		},
		pinta: func(l *Lienzo) {
			e, y, alto := v.e, 108.0, 41.0
			if len(lista) > 6 {
				alto = 36
			}
			for _, x := range lista {
				v.escribe(l, x["nombre"].(string), xV, y, contV-90, 20, "normal", cTexto, tUna|tPuntos)
				v.escribe(l, x["tamano"].(string), xV+contV-90, y, 90, 20, "fuerte", cTexto, tUna|tDer)
				v.escribe(l, x["dominio"].(string)+"  ·  "+x["licencia"].(string), xV, y+18, contV, 18, "chica", cSuave, tUna|tPuntos)
				y += alto
			}
			if len(lista) > 0 {
				l.llena(xV*e, y*e, contV*e, max(1, e), cBorde)
				v.escribe(l, "Total", xV, y+7, 200, 22, "medio", cTexto, tUna)
				v.escribe(l, mb(total), xV+200, y+7, contV-200, 22, "medio", cAcento, tUna|tDer)
				y += 34
			}
			if len(copias) > 0 && y < 420 {
				y = v.parrafo(l, "Se copia de este equipo: "+strings.Join(copias, ", ")+".", xV, y+2, contV, "chica", cSuave) + 4
			}
			if i.eq.Disco > 0 && i.eq.Disco < n {
				v.parrafo(l, fmt.Sprintf("No hay sitio: hacen falta unos %s y quedan %s. Elige otra carpeta.", mb(n<<20), gib(i.eq.Disco<<20)), xV, y+2, contV, "normal", cMalo)
			} else {
				if t := a.dicho(); t != "" && y < 424 {
					v.escribe(l, t, xV, 430, contV, 18, "chica", cSuave, tUna|tPuntos)
				}
				v.escribe(l, "Se instala en "+i.raiz, xV, 450, contV, 18, "chica", cSuave, tUna|tRuta)
			}
		}})
}

// dicho resume las respuestas de la persona.
func (a *asistente) dicho() string {
	t := []string{}
	for _, o := range append(append([]opcion{}, usos...), niveles...) {
		if o.ID == a.op.uso || o.ID == a.op.nivel {
			t = append(t, o.Nombre)
		}
	}
	for _, p := range a.i.perfiles() {
		if p.ID == a.op.estilo {
			t = append(t, "estilo "+p.Nombre)
		}
	}
	return strings.Join(t, "  ·  ")
}

func (a *asistente) instala(ps []Pieza) {
	v := a.v
	a.que, a.hechos, a.muestras, a.velocidad = "Empezando", nil, nil, 0
	ctx, cancela := context.WithCancel(context.Background())
	a.cancela = cancela
	i, err := a.prepara(a.elegido(), func(tipo, t string) {
		v.enVentana(func() {
			switch tipo {
			case "paso":
				a.que = t
			case "hecho":
				a.hechos = append(a.hechos, t)
			}
			v.repintaTodo()
		})
	})
	if err != nil {
		a.error(err, a.opciones)
		return
	}
	i.ctx, i.eq = ctx, a.i.eq
	a.i, v.parte = i, 0
	para := func() {
		a.que = "Cancelando: termino lo que está a medias"
		v.enciende(idCancela, false)
		v.repintaTodo()
		cancela()
	}
	v.cerrar = para
	v.ir(pagina{escena: "progreso", paso: 7, titulo: "Instalando", bajo: "Puedes seguir con lo tuyo: no hace falta mirar esta ventana.",
		ctl: func() []*control {
			return []*control{{id: idCancela, clase: "boton", texto: "Cancelar", x: 660, y: 492, w: 104, alto: 34, alPulsar: para}}
		},
		pinta: func(l *Lienzo) {
			e, p := v.e, i.av.parte()
			v.escribe(l, fmt.Sprintf("%d %%", int(p*100)), xV-2, 100, 200, 60, "enorme", cTexto, tUna)
			v.escribe(l, a.ritmo(), xV+140, 128, contV-140, 22, "chica", cSuave, tUna|tDer)
			l.forma(redondo(xV*e, 168*e, contV*e, 12*e, 6*e), 0x1D2030, 1)
			if p > .01 {
				l.forma(redondo(xV*e, 168*e, max(12, contV*p)*e, 12*e, 6*e), cAcento, 1)
			}
			v.escribe(l, a.que, xV, 194, contV, 24, "fuerte", cTexto, tUna|tPuntos)
			a.lista(l, a.hechos, 238, 456)
		}})
	usr.llama("SetTimer", v.h, 1, 200, 0)
	go func() {
		err := i.haz(ps)
		i.termina(err)
		v.enVentana(func() {
			usr.llama("KillTimer", v.h, 1)
			v.cerrar = func() { v.termina(1) }
			cancela()
			switch {
			case errors.Is(err, errCancelado):
				a.cancelado(ps)
			case err != nil:
				a.error(err, func() { a.instala(i.piezas()) })
			default:
				a.final()
			}
		})
	}()
}

// lista enseña lo último que se ha hecho, con su marca.
func (a *asistente) lista(l *Lienzo, t []string, y, fin float64) float64 {
	e := a.v.e
	if caben := int((fin - y) / 26); len(t) > caben {
		t = t[len(t)-caben:]
	}
	for _, x := range t {
		l.visto(xV*e, (y+2)*e, 18*e, cAcento)
		a.v.escribe(l, x, xV+28, y, contV-28, 22, "normal", cSuave, tUna|tPuntos)
		y += 26
	}
	return y
}

// muestrea mide la velocidad con lo recibido de verdad en los últimos segundos.
func (a *asistente) muestrea() {
	t := time.Now()
	a.muestras = append(a.muestras, muestra{t, a.i.av.red.Load()})
	for len(a.muestras) > 2 && t.Sub(a.muestras[0].t) > 6*time.Second {
		a.muestras = a.muestras[1:]
	}
	if m := a.muestras[0]; t.Sub(m.t) > time.Second {
		a.velocidad = float64(a.i.av.red.Load()-m.n) / t.Sub(m.t).Seconds()
	}
	if v := a.v; int(v.parte*100) != int(a.i.av.parte()*100) {
		if v.parte = a.i.av.parte(); v.quieta { // sin animaciones, las ventanas se encienden igual
			v.anima()
			v.repinta(0, 0, franjaV, altoV)
		}
	}
	a.v.repinta(xV, 96, contV, 124)
}

func (a *asistente) ritmo() string {
	av := &a.i.av
	va, total := av.bajado.Load(), av.porBajar.Load()
	if total == 0 || va >= total {
		return ""
	}
	t := mb(va) + " de " + mb(total)
	if a.velocidad > 1000 {
		t += "  ·  " + strings.TrimSpace(coma(a.velocidad/1e6, 1)) + " MB/s  ·  " + falta(float64(total-va)/a.velocidad)
	}
	return t
}

func falta(s float64) string {
	switch {
	case s < 10:
		return "quedan unos segundos"
	case s < 60:
		return fmt.Sprintf("quedan %d s", int(s/5+1)*5)
	case s < 3600:
		return fmt.Sprintf("quedan %d min %02d s", int(s)/60, int(s)%60/10*10)
	}
	return "queda más de una hora"
}

func (a *asistente) final() {
	v, i := a.v, a.i
	abre := func() {
		if *a.abrir {
			i.abre()
		}
		v.termina(0)
	}
	v.cerrar = func() { v.termina(0) }
	puesto := i.cambios
	if len(puesto) == 0 {
		puesto = []string{"Todo estaba ya al día"}
	}
	avisos := append(append([]string{}, i.fallos...), i.sal.avisos...)
	if i.opencode != "" {
		avisos = append(avisos, "OpenCode se conecta a mano: pulsa «Copiar para OpenCode» y pégalo en "+filepath.Join(i.perfil, ".config", "opencode", "opencode.json")+".")
	}
	v.ir(pagina{escena: "final", titulo: gracias, bajo: firma + "  ·  versión " + i.ap.Version,
		ctl: func() []*control {
			c := []*control{{id: idLibre, clase: "casilla", texto: "Abrir " + carpeta, x: xV, y: 440, w: 260, alto: 28, marca: a.abrir}}
			c = append(c, &control{id: idSiguiente, clase: "principal", texto: "Finalizar", x: 652, y: 492, w: 112, alto: 34, alPulsar: abre})
			if i.opencode != "" {
				c = append(c, &control{id: idLibre + 1, clase: "boton", texto: "Copiar para OpenCode", x: xV, y: 492, w: 176, alto: 34, alPulsar: func() { alPortapapeles(v.h, i.opencode) }})
			} else {
				c = append(c, &control{id: idLibre + 1, clase: "boton", texto: "Copiar conexión MCP", x: xV, y: 492, w: 176, alto: 34, alPulsar: func() { alPortapapeles(v.h, i.conexionTexto()) }})
			}
			if len(i.fallos) > 0 {
				c = append(c, &control{id: idAtras, clase: "boton", texto: "Reintentar", x: 540, y: 492, w: 104, alto: 34, alPulsar: func() { a.instala(i.piezas()) }})
			}
			return c
		},
		pinta: func(l *Lienzo) {
			tope := 412.0
			if len(avisos) > 0 {
				tope = 306
			}
			y := a.lista(l, puesto, 112, tope)
			y = 4 + y + v.escribe(l, "En "+i.raiz, xV, y+4, contV, 20, "chica", cSuave, tUna|tRuta)
			if len(avisos) > 0 {
				v.recuadro(l, strings.Join(avisos, "\n"), y+10, 430-y, "chica", 0x1A1B22, cAcento)
			}
		}})
}

func (a *asistente) error(err error, repite func()) {
	v := a.v
	f := fallo{err.Error(), "Lo que tenías sigue igual. Al reintentar, las descargas siguen por donde iban.", 1}
	errors.As(err, &f)
	v.codigo = 1
	v.cerrar = func() { v.termina(1) }
	v.ir(pagina{escena: "error", titulo: "No he podido terminar", bajo: "Esto es lo que ha pasado:",
		ctl: func() []*control {
			c := []*control{{id: idCancela, clase: "boton", texto: "Cerrar", x: 660, y: 492, w: 104, alto: 34, alPulsar: v.cerrar}}
			if repite != nil {
				c = append([]*control{{id: idSiguiente, clase: "principal", texto: "Reintentar", x: 540, y: 492, w: 112, alto: 34, alPulsar: repite}}, c...)
			}
			return c
		},
		pinta: func(l *Lienzo) {
			y := v.recuadro(l, mayuscula(f.que), 116, 180, "normal", 0x1F1619, cMalo)
			v.escribe(l, "Qué puedes hacer", xV, y+24, contV, 22, "fuerte", cAcento, tUna)
			v.parrafo(l, f.haz, xV, y+50, contV, "normal", cTexto)
		}})
}

func (a *asistente) cancelado(ps []Pieza) {
	v, i := a.v, a.i
	b := pesa(filepath.Join(i.raiz, "motor", ".descargas"))
	v.ir(pagina{escena: "progreso", titulo: "Instalación cancelada", bajo: "No se ha quedado nada a medias.",
		ctl: func() []*control {
			c := []*control{{id: idSiguiente, clase: "principal", texto: "Seguir", x: 540, y: 492, w: 112, alto: 34, alPulsar: func() { a.instala(i.piezas()) }},
				{id: idCancela, clase: "boton", texto: "Cerrar", x: 660, y: 492, w: 104, alto: 34, alPulsar: v.cerrar}}
			if b > 0 || !i.completa(i.raiz) {
				c = append(c, &control{id: idAtras, clase: "boton", texto: "Borrar lo descargado", x: xV, y: 200, w: 190, alto: 36, alPulsar: func() {
					i.deshaz()
					v.termina(1)
				}})
			}
			return c
		},
		pinta: func(l *Lienzo) {
			t := "Si pulsas Seguir, continúa por donde iba."
			if b > 0 {
				t = "Hay " + mb(b) + " descargados y guardados. " + t
			}
			v.parrafo(l, t+" También puedes cerrar y volver otro día, o borrar lo descargado y dejarlo todo como estaba.", xV, 118, contV, "normal", cTexto)
		}})
}

// deshaz borra lo descargado y, si la aplicación no llegó a instalarse, también lo que se hubiera preparado.
func (i *Instalador) deshaz() {
	_ = os.RemoveAll(filepath.Join(i.raiz, "motor", ".descargas"))
	i.limpia()
	if !hay(filepath.Join(i.raiz, exeApp)) {
		for _, id := range []string{"python", "ffmpeg"} {
			if hay(marca(i.raiz, id)) || i.ap.Programa {
				_ = os.RemoveAll(filepath.Join(i.raiz, filepath.FromSlash(i.base[id].Destino)))
				_ = os.Remove(marca(i.raiz, id))
			}
		}
		_ = os.Remove(filepath.Join(i.raiz, apuntes))
	}
	for _, d := range []string{filepath.Join("motor", "instalado"), "motor", ""} {
		_ = os.Remove(filepath.Join(i.raiz, d))
	}
}

func (a *asistente) preguntaQuitar() {
	v, i := a.v, a.i
	lista := i.queQuita()
	n, b := i.datos()
	if len(lista) == 0 {
		a.error(fallo{"aquí no hay nada puesto por este instalador", "Si quieres quitar la carpeta " + i.raiz + ", guarda tus proyectos y bórrala a mano.", 1}, nil)
		return
	}
	v.ir(pagina{escena: "quitar", titulo: "¿Quitar Video Studio 777?", bajo: "De " + i.raiz,
		ctl: func() []*control {
			c := []*control{{id: idSiguiente, clase: "principal", texto: "Quitar", x: 540, y: 492, w: 112, alto: 34, alPulsar: func() {
				if *a.conDatos {
					a.seguroQueSi(n, b)
				} else {
					a.quita()
				}
			}}, {id: idCancela, clase: "boton", texto: "Cancelar", x: 660, y: 492, w: 104, alto: 34, alPulsar: v.cerrar}}
			if i.ap.Programa && b > 0 {
				c = append(c, &control{id: idLibre, clase: "casilla", texto: "Borrar también mis proyectos, voces y estilos", x: xV, y: 420, w: contV - 4, alto: 28, marca: a.conDatos})
			}
			return c
		},
		pinta: func(l *Lienzo) {
			v.escribe(l, "SE QUITA", xV, 112, contV, 18, "rotulo", cAcento, tUna)
			y := 136.0
			for _, t := range lista {
				v.escribe(l, "·  "+mayuscula(t), xV, y, contV, 22, "normal", cTexto, tUna|tPuntos)
				y += 25
			}
			v.escribe(l, "SE QUEDA", xV, y+14, contV, 18, "rotulo", cAcento, tUna)
			v.parrafo(l, mayuscula(cuantos(n))+", las voces y tus estilos: "+mb(b)+". Si vuelves a instalar en la misma carpeta, estarán ahí.", xV, y+36, contV, "normal", cTexto)
		}})
}

func cuantos(n int) string {
	if n == 1 {
		return "un proyecto"
	}
	return fmt.Sprintf("%d proyectos", n)
}

func (a *asistente) seguroQueSi(n int, b int64) {
	v := a.v
	v.ir(pagina{escena: "quitar", titulo: "¿Borrar también tus proyectos?", bajo: "Esto no se puede deshacer.",
		ctl: func() []*control {
			return []*control{{id: idSiguiente, clase: "principal", texto: "Volver", x: 540, y: 492, w: 112, alto: 34, alPulsar: a.preguntaQuitar},
				{id: idAtras, clase: "boton", texto: "Borrarlo todo", x: 404, y: 492, w: 128, alto: 34, alPulsar: a.quita},
				{id: idCancela, clase: "boton", texto: "Cancelar", x: 660, y: 492, w: 104, alto: 34, alPulsar: v.cerrar}}
		},
		pinta: func(l *Lienzo) {
			y := v.recuadro(l, "Se borran para siempre "+cuantos(n)+" con sus vídeos exportados, las voces y tus estilos: "+mb(b)+". No pasan por la Papelera.", 116, 180, "normal", 0x1F1619, cMalo)
			v.parrafo(l, "Si quieres conservar algún vídeo, pulsa Volver y desmarca la casilla, o cópialo antes. Están en "+filepath.Join(a.i.raiz, "proyectos")+".", xV, y+22, contV, "normal", cSuave)
		}})
}

func (a *asistente) quita() {
	v, i, datos := a.v, a.i, *a.conDatos
	v.cerrar = func() {}
	v.ir(pagina{escena: "quitar", titulo: "Quitando", bajo: "Un momento…", ctl: func() []*control { return nil }})
	go func() {
		err := i.desinstala(datos)
		cod := i.termina(err)
		v.enVentana(func() {
			v.cerrar = func() { v.termina(cod) }
			if err != nil {
				a.error(err, func() { a.i, _ = a.prepara(a.op, nil); a.quita() })
				return
			}
			quitado, _ := i.res["quitado"].([]string)
			avisos := append(append([]string{}, i.fallos...), i.sal.avisos...)
			v.parte = 1
			v.ir(pagina{escena: "quitar", titulo: "Video Studio 777 se ha quitado", bajo: "Gracias por haberlo usado.  " + firma,
				ctl: func() []*control {
					return []*control{{id: idSiguiente, clase: "principal", texto: "Cerrar", x: 652, y: 492, w: 112, alto: 34, alPulsar: v.cerrar}}
				},
				pinta: func(l *Lienzo) {
					var t []string
					for _, x := range quitado {
						t = append(t, mayuscula(x))
					}
					y := a.lista(l, t, 112, 340)
					if q, _ := i.res["queda"].(string); q != "" {
						y = v.parrafo(l, "Lo tuyo sigue en "+q, xV, y+8, contV, "normal", cTexto)
					}
					if len(avisos) > 0 {
						v.escribe(l, strings.Join(avisos, "\n"), xV, y+12, contV, 460-y-12, "chica", cAcento, tParrafo|tPuntos)
					}
				}})
		})
	}()
}
