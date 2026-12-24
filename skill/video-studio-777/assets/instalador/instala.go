package main

import (
	"archive/zip"
	"context"
	"errors"
	"fmt"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"slices"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
)

type Recurso struct {
	Tipo     string    `json:"tipo"`
	Titulo   string    `json:"titulo"`
	Version  string    `json:"version"`
	Destino  string    `json:"destino"`
	Licencia string    `json:"licencia"`
	Necesita []string  `json:"necesita"`
	Archivos []Archivo `json:"archivos"`
}

// Marca es el mismo apunte que deja resources.py en motor/instalado.
type Marca struct {
	Recurso  string   `json:"recurso"`
	Version  string   `json:"version,omitempty"`
	Archivos []string `json:"archivos"`
	Licencia string   `json:"licencia"`
}

type Pieza struct {
	id    string
	r     Recurso
	local string // si ya está en otra carpeta de este equipo, se copia de ahí
}

// Apuntes dice qué ha puesto el instalador fuera de su carpeta, para poder quitarlo.
type Apuntes struct {
	Version       string            `json:"version"`
	Fecha         string            `json:"fecha"`
	Carpeta       string            `json:"carpeta"`
	Skill         string            `json:"skill,omitempty"`
	SkillYaEstaba bool              `json:"skill_ya_estaba,omitempty"`
	MCP           map[string]string `json:"mcp,omitempty"`
	Archivos      []string          `json:"archivos,omitempty"` // ajustes de Claude donde está apuntada la conexión
	Acceso        string            `json:"acceso,omitempty"`
	Inicio        string            `json:"inicio,omitempty"`
	Clave         string            `json:"clave,omitempty"`
	Programa      bool              `json:"programa,omitempty"` // la aplicación la copió aquí el instalador, así que puede quitarla
}

// Origen es de dónde se copian la aplicación y la skill.
type Origen struct {
	skill, app, carpeta string
	mia                 string // la skill en la que vive este programa, si está dentro de una
}

func (r Recurso) bytes() (n int64) {
	for _, a := range r.Archivos {
		n += a.Bytes
	}
	return n
}

func (r Recurso) dominios() string {
	var v []string
	for _, a := range r.Archivos {
		if u, err := url.Parse(a.URL); err == nil && !slices.Contains(v, u.Host) {
			v = append(v, u.Host)
		}
	}
	return strings.Join(v, ", ")
}

// nombre evita dar por buena una versión que no consta: el motor puede venir de otra carpeta sin apuntar.
func (p Pieza) nombre() string {
	if p.local != "" && p.r.Tipo == "base" && !hay(marca(p.local, p.id)) {
		return strings.Fields(p.r.Titulo)[0]
	}
	return p.r.Titulo
}

func marca(raiz, id string) string { return filepath.Join(raiz, "motor", "instalado", id+".json") }

// puesto dice si un recurso está entero y es el de la lista.
func (r Recurso) puesto(raiz, id string) bool {
	dir, m := filepath.Join(raiz, filepath.FromSlash(r.Destino)), Marca{}
	apuntado := leeJSON(marca(raiz, id), &m) == nil
	if r.Tipo == "base" {
		for _, f := range r.Necesita {
			if tam(filepath.Join(dir, f)) <= 0 {
				return false
			}
		}
		return !apuntado || m.Version == r.Version
	}
	if !apuntado || len(m.Archivos) != len(r.Archivos) || !esDir(dir) {
		return false
	}
	for k, a := range r.Archivos {
		if m.Archivos[k] != a.Nombre || !a.comprimido() && tam(filepath.Join(dir, a.Nombre)) != a.Bytes {
			return false
		}
	}
	return true
}

func esSkill(d string) bool {
	return tam(filepath.Join(d, "SKILL.md")) > 0 && tam(filepath.Join(d, "scripts", "vs777.py")) > 0 && tam(filepath.Join(d, "assets", "recursos.json")) > 0
}

func buscaOrigen(exe string) Origen {
	dir := filepath.Dir(exe)
	if s := filepath.Join(dir, "skill", nombre); esSkill(s) {
		return Origen{skill: s, app: filepath.Join(dir, exeApp), carpeta: dir}
	}
	for range 3 { // dentro de la skill: en app/ o en assets/instalador/
		if esSkill(dir) {
			o := Origen{skill: dir, app: filepath.Join(dir, "app", exeApp), mia: dir}
			if b, err := os.ReadFile(filepath.Join(dir, "carpeta.txt")); err == nil && esDir(strings.TrimSpace(string(b))) {
				o.carpeta = strings.TrimSpace(string(b))
			} else if c := filepath.Dir(filepath.Dir(dir)); tam(filepath.Join(c, exeApp)) > 0 {
				o.carpeta = c
			}
			if o.carpeta != "" { // la carpeta completa manda, salvo que esta skill sea más nueva
				if s := filepath.Join(o.carpeta, "skill", nombre); esSkill(s) && !masNueva(versionDe(dir), versionDe(s)) {
					o.skill, o.app = s, filepath.Join(o.carpeta, exeApp)
				}
			}
			return o
		}
		dir = filepath.Dir(dir)
	}
	dentroDe.Do(func() { dentroOrg = sacaDeSi(exe) })
	return dentroOrg
}

var (
	dentroDe  sync.Once
	dentroOrg Origen
)

const prefijoTemporal = "VideoStudio777-"

// sacaDeSi abre lo que el propio .exe lleva detrás: así basta con descargar un solo archivo.
func sacaDeSi(exe string) Origen {
	z, err := zip.OpenReader(exe)
	if err != nil {
		return Origen{}
	}
	z.Close()
	viejas, _ := filepath.Glob(filepath.Join(os.TempDir(), prefijoTemporal+"*"))
	for _, v := range viejas { // restos de otras veces
		if st, err := os.Stat(v); err == nil && st.IsDir() && time.Since(st.ModTime()) > 24*time.Hour {
			os.RemoveAll(v)
		}
	}
	t, err := os.MkdirTemp("", prefijoTemporal)
	if err != nil {
		return Origen{}
	}
	s := filepath.Join(t, nombre)
	if err := extrae(exe, t, nil, marcha{context.Background(), func(int64) {}}); err != nil || !esSkill(s) {
		os.RemoveAll(t)
		return Origen{}
	}
	return Origen{skill: s, app: filepath.Join(s, "app", exeApp)}
}

var reVersion = regexp.MustCompile(`(?m)^VERSION\s*=\s*"([\d.]+)"`)

func versionDe(skill string) string {
	b, _ := os.ReadFile(filepath.Join(skill, "scripts", "vscore", "__init__.py"))
	if m := reVersion.FindSubmatch(b); m != nil {
		return string(m[1])
	}
	return ""
}

func masNueva(a, b string) bool {
	x, y := strings.Split(a, "."), strings.Split(b, ".")
	for k := range max(len(x), len(y)) {
		var n, m int
		if k < len(x) {
			n, _ = strconv.Atoi(x[k])
		}
		if k < len(y) {
			m, _ = strconv.Atoi(y[k])
		}
		if n != m {
			return n > m
		}
	}
	return false
}

func (i *Instalador) prepara() error {
	i.org = buscaOrigen(i.yo)
	if i.org.skill == "" {
		if i.op.comprobar || i.op.quitar {
			return i.fijaDestino(i.op.destino)
		}
		return fallo{"no encuentro los archivos de Video Studio 777 al lado de este programa", "Si viene en un .zip, descomprímelo entero y abre el instalador desde esa carpeta.", 1}
	}
	if err := leeJSON(filepath.Join(i.org.skill, "assets", "recursos.json"), &i.cat); err != nil {
		return fallo{"la lista de recursos de la skill está dañada: " + err.Error(), "Vuelve a copiar la carpeta original.", 1}
	}
	voces := i.voces()
	for _, v := range i.op.voces {
		if !slices.Contains(voces, v) {
			return fallo{"no conozco la voz " + v, "Hay estas: " + strings.Join(voces, ", ") + ".", 2}
		}
	}
	if err := i.compruebaGustos(); err != nil {
		return err
	}
	return i.fijaDestino(i.op.destino)
}

func ordenados(m map[string]Recurso) (v []string) {
	for k := range m {
		v = append(v, k)
	}
	sort.Strings(v)
	return v
}

func (i *Instalador) completa(d string) bool {
	return d != "" && tam(filepath.Join(d, exeApp)) > 0 && esSkill(filepath.Join(d, "skill", nombre)) && i.base["python"].puesto(d, "python") && i.base["ffmpeg"].puesto(d, "ffmpeg")
}

// porDefecto es la carpeta que se propone: donde ya esté instalado o, si no, una en la carpeta de la persona.
func (i *Instalador) porDefecto() string {
	if o := i.org.carpeta; o != "" && (i.org.mia != "" || i.completa(o)) {
		return o
	}
	if d := leeClave(i.clave, "InstallLocation"); d != "" && hay(filepath.Join(d, apuntes)) {
		return d
	}
	if d := filepath.Join(i.perfil, carpeta); hay(filepath.Join(d, apuntes)) {
		return d
	}
	v, _ := i.discosPara(hueco(i.basicas()) << 20)
	for _, d := range v {
		if d.Recomendado {
			return d.Propone
		}
	}
	return filepath.Join(i.perfil, carpeta)
}

// basicas son las piezas de una instalación normal, para calcular el sitio antes de saber la carpeta.
func (i *Instalador) basicas() (ps []Pieza) {
	for _, id := range []string{"python", "ffmpeg", "motor-voz", "davefx"} {
		ps = append(ps, Pieza{id: id, r: i.recurso(id)})
	}
	return ps
}

// delSistema dice si una carpeta es de Windows o de los datos ocultos de los programas: ahí no se instala nada.
func (i *Instalador) delSistema(d string) bool {
	for _, x := range []string{os.Getenv("SystemRoot"), os.Getenv("ProgramFiles"), os.Getenv("ProgramFiles(x86)"), os.Getenv("ProgramData"), filepath.Join(i.perfil, "AppData"), i.roaming, i.local} {
		if x != "" && dentro(d, x) {
			return true
		}
	}
	return false
}

// libreONuestra dice si una carpeta está vacía, es una instalación o es lo que quedó de una al desinstalar.
func libreONuestra(d string) bool {
	v, _ := os.ReadDir(d)
	for _, x := range []string{apuntes, exeApp, filepath.Join("skill", nombre), filepath.Join("motor", "instalado")} {
		if hay(filepath.Join(d, x)) {
			return true
		}
	}
	for _, x := range v {
		if !slices.Contains(carpetasPersona, x.Name()) && x.Name() != exeYo {
			return false
		}
	}
	p, _ := filepath.Glob(filepath.Join(d, "proyectos", "*", "proyecto.json"))
	return len(v) == 0 || len(p) > 0 || strings.EqualFold(filepath.Base(d), carpeta)
}

// fijaDestino elige la carpeta. Nunca reparte archivos por una que ya tenga otras cosas.
func (i *Instalador) fijaDestino(d string) error {
	if d == "" {
		d = i.porDefecto()
	}
	d, err := filepath.Abs(d)
	if err != nil {
		return err
	}
	if tam(d) >= 0 {
		return fallo{d + " es un archivo, no una carpeta", "Elige otra carpeta con --destino.", 2}
	}
	if filepath.Dir(d) == d || !libreONuestra(d) {
		d = filepath.Join(d, carpeta)
	}
	if i.org.mia != "" && dentro(d, i.org.mia) || dentro(d, filepath.Join(i.perfil, ".claude")) {
		return fallo{"la aplicación no puede instalarse dentro de la carpeta de la skill", "Elige otra carpeta con --destino.", 2}
	}
	if i.delSistema(d) {
		return fallo{"esa carpeta es del sistema o de los datos ocultos de los programas", "Elige otra, por ejemplo " + filepath.Join(i.perfil, carpeta) + ".", 2}
	}
	i.raiz, i.ap = d, Apuntes{}
	if err := leeJSON(filepath.Join(d, apuntes), &i.ap); err != nil && !errors.Is(err, os.ErrNotExist) {
		i.sal.aviso(apuntes + " no se puede leer: se hará de nuevo.")
	}
	i.res["carpeta"] = d
	return nil
}

func (i *Instalador) recurso(id string) Recurso {
	if r, ok := i.base[id]; ok {
		return r
	}
	return i.cat[id]
}

func (i *Instalador) hayVoz() bool {
	for id, r := range i.cat {
		if r.Tipo == "voz" && r.puesto(i.raiz, id) {
			return true
		}
	}
	return false
}

// piezas dice qué falta o ha cambiado, y si se puede copiar de este equipo en vez de descargarlo.
func (i *Instalador) piezas() (ps []Pieza) {
	ids := []string{"python", "ffmpeg"}
	if i.cat != nil {
		voces := i.op.voces
		if len(voces) == 0 && !i.hayVoz() {
			voces = []string{"davefx"}
		}
		if !i.op.sinVoces { // sin voces nuevas, el motor hace falta igual para las que ya estén
			ids = append(append(ids, "motor-voz"), voces...)
		}
		if i.op.subtitulos {
			ids = append(ids, "subtitulos")
		}
		for _, id := range ordenados(i.cat) { // lo que ya se instaló y tiene versión nueva
			if !slices.Contains(ids, id) && hay(marca(i.raiz, id)) && !(i.op.sinVoces && id != "subtitulos") {
				ids = append(ids, id)
			}
		}
	}
	for _, id := range ids {
		r := i.recurso(id)
		if r.puesto(i.raiz, id) {
			continue
		}
		p := Pieza{id: id, r: r}
		if c := i.org.carpeta; c != "" && !misma(c, i.raiz) && r.puesto(c, id) {
			p.local = c
		}
		ps = append(ps, p)
	}
	return ps
}

func (i *Instalador) equipo() error {
	i.eq = i.mira(i.raiz)
	e, s := i.eq, i.sal
	b := map[string]any{"equipo": e, "que_esperar": queEsperar(e.Perfil), "carpeta": i.raiz, "version": versionDe(i.org.skill), "version_instalada": versionDe(filepath.Join(i.raiz, "skill", nombre))}
	s.linea("diagnostico", b)
	s.titulo("Tu equipo")
	fila := func(bien bool, t string) {
		if bien {
			s.texto("  %s %s", s.color("32", "√"), t)
		} else {
			s.texto("  %s %s", s.color("33", "!"), t)
		}
	}
	fila(e.Compatible, e.Windows)
	fila(true, fmt.Sprintf("Memoria: %s GB, %s libres. Perfil de %s", coma(float64(e.RAM)/1024, 1), coma(float64(e.Libre)/1024, 1), strings.ToUpper(strings.Replace(e.Perfil, "gb", " gb", 1))))
	fila(true, fmt.Sprintf("Disco: %s GB libres en %s", coma(float64(e.Disco)/1024, 1), filepath.VolumeName(i.raiz)))
	fila(e.Navegador != "", "Navegador: "+si(e.Navegador, "ninguno"))
	var ia []string
	for _, x := range ias {
		if e.IA[x.id] != "" {
			ia = append(ia, x.nombre)
		}
	}
	fila(len(ia) > 0, "IA: "+si(strings.Join(ia, ", "), "no la encuentro. La conexión con Claude se deja lista igualmente"))
	s.texto("  %s Carpeta: %s", s.color("36", "·"), i.raiz)
	s.texto("  %s %s", s.color("36", "·"), queEsperar(e.Perfil))
	if a := i.avisoDelSitio(i.raiz, hueco(i.piezas())<<20); a != "" {
		s.aviso(a)
	}
	if !e.Compatible {
		return fallo{"hace falta Windows 10 u 11 de 64 bits", "En este equipo no se puede instalar.", 1}
	}
	if e.Navegador == "" {
		s.aviso("Hace falta Edge o Chrome para dibujar las animaciones. Instala uno antes de usar la aplicación.")
	}
	if !e.VisualC && !(i.op.sinVoces && !i.op.subtitulos) {
		s.aviso("Las voces y los subtítulos necesitan Microsoft Visual C++ x64, que falta en este equipo. Descárgalo de Microsoft: https://aka.ms/vc14/vc_redist.x64.exe")
	}
	return nil
}

func si(a, b string) string {
	if a != "" {
		return a
	}
	return b
}

// ensena dice qué se va a descargar, de dónde, cuánto pesa y con qué licencia.
func (i *Instalador) ensena(ps []Pieza) (total int64) {
	lista, total, copias := i.lista(ps)
	i.sal.titulo("Descargas")
	for _, p := range ps {
		if p.local == "" {
			i.sal.texto("  %-38s %7s  %s", p.r.Titulo, mb(p.r.bytes()), i.sal.color("90", p.r.dominios()+" · "+p.r.Licencia))
		}
	}
	if total > 0 {
		i.sal.texto("  %-38s %7s", "Total", i.sal.color("1", mb(total)))
	} else {
		i.sal.texto("  Nada: ya está todo en este equipo.")
	}
	if len(copias) > 0 {
		i.sal.texto("  Se copia de %s: %s", i.org.carpeta, strings.Join(copias, ", "))
	}
	i.sal.linea("descargas", map[string]any{"lista": lista, "total_bytes": total, "se_copia": copias})
	return total
}

func (i *Instalador) comprueba() error {
	if err := i.equipo(); err != nil {
		return err
	}
	if i.org.skill == "" {
		i.sal.aviso("Este programa está solo: para instalar necesita la carpeta completa o la skill.")
	} else if tam(i.org.app) <= 0 {
		i.sal.aviso("Falta " + exeApp + " en " + filepath.Dir(i.org.app) + ": desde aquí no se puede instalar.")
	}
	ps, falta := i.piezas(), []string{}
	i.ensena(ps)
	for _, p := range ps {
		falta = append(falta, p.id)
	}
	i.res["falta"] = falta
	i.sal.texto("\nSolo he mirado: no he cambiado nada.")
	return nil
}

func (i *Instalador) pregunta(t string) (string, bool) {
	fmt.Fprintf(i.sal.w, "\n%s ", t)
	r, err := i.ent.ReadString('\n')
	return strings.TrimSpace(strings.TrimPrefix(r, "\ufeff")), err == nil || r != ""
}

func (i *Instalador) afirma(t string) bool {
	r, _ := i.pregunta(t + " [s/N]")
	return slices.Contains([]string{"s", "si", "sí", "y"}, strings.ToLower(r))
}

// asistente hace las preguntas que no se han respondido con opciones.
func (i *Instalador) asistente() error {
	if i.op.destino == "" && i.ap.Carpeta == "" && !i.completa(i.raiz) {
		if r, _ := i.pregunta("¿Lo instalo en esa carpeta? Intro para sí, o escribe otra:"); r != "" && !slices.Contains([]string{"s", "si", "sí"}, strings.ToLower(r)) {
			if err := i.fijaDestino(strings.Trim(r, `"`)); err != nil {
				return err
			}
			i.sal.texto("  Carpeta: %s", i.raiz)
		}
	}
	if !i.op.sinVoces && len(i.op.voces) == 0 && !i.hayVoz() {
		v := i.voces()
		for k, id := range v {
			i.sal.texto("  %d. %s, %s", k+1, i.cat[id].Titulo, mb(i.cat[id].bytes()))
		}
		r, _ := i.pregunta("¿Qué voces quieres? Intro para la 1, números separados por comas, o «no»:")
		if strings.EqualFold(r, "no") {
			i.op.sinVoces = true
		} else {
			for n := range strings.FieldsFuncSeq(r, func(c rune) bool { return c == ',' || c == ' ' }) {
				if k, err := strconv.Atoi(n); err == nil && k >= 1 && k <= len(v) && !slices.Contains(i.op.voces, v[k-1]) {
					i.op.voces = append(i.op.voces, v[k-1])
				}
			}
		}
	}
	if r := i.cat["subtitulos"]; !i.op.subtitulos && !r.puesto(i.raiz, "subtitulos") {
		i.op.subtitulos = i.afirma("¿Añado los subtítulos automáticos? Son " + mb(r.bytes()) + " más.")
	}
	return nil
}

func (i *Instalador) instala() error {
	if tam(i.org.app) <= 0 {
		return fallo{"falta " + exeApp + " en " + filepath.Dir(i.org.app), "Usa la carpeta completa o una skill que traiga la aplicación en app/.", 1}
	}
	if err := i.equipo(); err != nil {
		return err
	}
	if !i.op.si && !i.op.json {
		if err := i.asistente(); err != nil {
			return err
		}
	}
	ps := i.piezas()
	total := i.ensena(ps)
	if !i.op.si {
		if i.op.json || !i.afirma(si(map[bool]string{true: "¿Lo descargo e instalo?"}[total > 0], "¿Lo instalo?")) {
			return i.sinPermiso("no he descargado ni cambiado nada")
		}
	}
	if err := i.haz(ps); err != nil {
		return err
	}
	if len(i.cambios) == 0 {
		i.sal.hecho("Todo estaba al día.")
	}
	if !i.op.noAbrir {
		i.abre()
	}
	if len(i.fallos) == 0 {
		i.sal.texto("\n%s Está en %s", i.sal.color("1;32", gracias), i.raiz)
		if !i.op.sinIA {
			i.sal.texto("Cierra Claude del todo, abre una sesión nueva de tu IA y pídele: «abre Video Studio 777».")
		}
	}
	return nil
}

// Avance mide el trabajo: bajar cuenta lo que pesa, y copiar y montar, una parte. Se lee desde otras gorutinas.
type Avance struct {
	total, porBajar, bajado, red, montado atomic.Int64
	base                                  int64 // lo montado al empezar la pieza de ahora
}

func (a *Avance) parte() float64 {
	if a.total.Load() == 0 {
		return 0
	}
	return min(1, float64(a.bajado.Load()+a.montado.Load())/float64(a.total.Load()))
}

const pesoMontar, pesoPaso = 4, 6_000_000 // montar una pieza es un cuarto de bajarla; cada paso suelto, como 6 MB

// marcha reparte lo que cuenta una pieza entre los bytes que se van escribiendo.
func (i *Instalador) marcha(p Pieza, total int64) marcha {
	peso, va := p.r.bytes()/pesoMontar, int64(0)
	return marcha{i.ctx, func(n int64) {
		va += n
		i.av.montado.Store(i.av.base + int64(float64(peso)*min(1, float64(va)/float64(max(1, total)))))
	}}
}

func (i *Instalador) mide(ps []Pieza) {
	var bajar, montar int64
	for _, p := range ps {
		if montar += p.r.bytes() / pesoMontar; p.local == "" {
			bajar += p.r.bytes()
		}
	}
	i.av.porBajar.Store(bajar)
	i.av.total.Store(bajar + montar + 6*pesoPaso)
}

// hueco son los MB que hacen falta: el paquete, lo que sale de él y un margen.
func hueco(ps []Pieza) int64 {
	var n int64 = 100
	for _, p := range ps {
		n += p.r.bytes() * 3 >> 20
	}
	return n
}

// para corta la instalación entre un paso y otro si la persona ha cancelado.
func (i *Instalador) para() error {
	if i.ctx.Err() != nil {
		return errCancelado
	}
	return nil
}

// haz instala de verdad. Antes hay que haber enseñado la lista y tener el sí de la persona.
func (i *Instalador) haz(ps []Pieza) error {
	if n := hueco(ps); i.eq.Disco > 0 && i.eq.Disco < n {
		return fallo{fmt.Sprintf("no hay sitio: hacen falta unos %d MB libres y hay %d", n, i.eq.Disco), "Libera espacio o elige otra carpeta.", 1}
	}
	i.mide(ps)
	i.sal.titulo("Instalando")
	if err := i.apunta(); err != nil {
		return fallo{"no puedo escribir en " + i.raiz, "Elige otra carpeta. No hace falta ser administrador.", 1}
	}
	i.limpia()
	d := i.descargador()
	if err := i.trae(d, ps, true); err != nil {
		return err
	}
	i.sal.paso("Copiando la aplicación")
	for _, f := range []func() error{i.programa, i.gustos, func() error { return i.trae(d, ps, false) }, i.responde, i.conecta, i.accesos} {
		if err := f(); err != nil {
			return err
		}
		i.av.base += pesoPaso
		i.av.montado.Store(i.av.base)
		if err := i.para(); err != nil {
			return err
		}
	}
	i.enWindows()
	if err := i.apunta(); err != nil {
		return err
	}
	i.res["cambios"], i.res["version"], i.res["aplicacion"] = append([]string{}, i.cambios...), i.ap.Version, filepath.Join(i.raiz, exeApp)
	i.res["abierta"], i.res["gracias"] = false, gracias+" Firmado: "+firma
	i.av.montado.Store(i.av.total.Load())
	return nil
}

func (i *Instalador) sinPermiso(t string) error {
	if i.op.json {
		return fallo{"falta el sí de la persona: " + t, "Enséñale la lista. Si acepta, repite la misma orden con --si.", 3}
	}
	return fallo{"de acuerdo, " + t, "Vuelve a abrir este programa cuando quieras.", 3}
}

// apunta guarda qué hay puesto. Se llama en cada paso, para poder deshacerlo aunque se corte.
func (i *Instalador) apunta() error {
	antes := Apuntes{}
	n := i.ap
	n.Carpeta, n.Version = i.raiz, versionDe(filepath.Join(i.raiz, "skill", nombre))
	if leeJSON(filepath.Join(i.raiz, apuntes), &antes) == nil && fmt.Sprint(antes) == fmt.Sprint(n) {
		return nil
	}
	n.Fecha = time.Now().Format("2006-01-02T15:04:05")
	i.ap = n
	return guardaJSON(filepath.Join(i.raiz, apuntes), n)
}

func (i *Instalador) cambiado(t string) {
	i.cambios = append(i.cambios, t)
	i.sal.hecho(t)
}

// taller es una carpeta de trabajo en el mismo disco que dst: preparar ahí permite cambiar de golpe.
func (i *Instalador) taller(dst string) (string, error) {
	d := i.raiz
	if !strings.EqualFold(filepath.VolumeName(d), filepath.VolumeName(dst)) {
		d = filepath.Dir(dst)
	}
	if err := os.MkdirAll(d, 0o755); err != nil {
		return "", err
	}
	return os.MkdirTemp(d, ".vs777-")
}

// limpia borra los restos de una instalación anterior que se cortara.
func (i *Instalador) limpia() {
	for _, d := range []string{i.raiz, filepath.Join(i.perfil, ".claude", "skills")} {
		v, _ := filepath.Glob(filepath.Join(d, ".vs777-*"))
		for _, x := range v {
			_ = os.RemoveAll(x)
		}
	}
	i.limpiaCopias()
}

// limpiaCopias borra las copias temporales que dejaron otras desinstalaciones, menos la que esté trabajando.
func (i *Instalador) limpiaCopias() {
	v, _ := filepath.Glob(filepath.Join(os.TempDir(), copiaQuitar+"*"))
	for _, d := range v {
		if !dentro(i.yo, d) {
			_ = os.RemoveAll(d)
		}
	}
}

func (i *Instalador) descargador() *Descargador {
	d := &Descargador{ctx: i.ctx, cli: i.cli, dir: filepath.Join(i.raiz, "motor", ".descargas"), aLaVez: 3, sal: i.sal, espera: i.espera, va: map[string]int64{}, total: i.av.porBajar.Load()}
	d.oye = func(va, red int64) { i.av.bajado.Store(va); i.av.red.Store(red) }
	if i.eq.RAM < 6000 {
		d.aLaVez = 1
	}
	return d
}

// trae descarga o copia las piezas y las monta. Un fallo en el motor base detiene la instalación; si falla una voz,
// lo demás sigue y queda apuntado en i.fallos.
func (i *Instalador) trae(d *Descargador, ps []Pieza, base bool) error {
	var tanda []Pieza
	var bajar []Archivo
	for _, p := range ps {
		if (p.r.Tipo == "base") != base {
			continue
		}
		if tanda = append(tanda, p); p.local == "" {
			for n, a := range p.r.Archivos {
				if a.titulo = p.r.Titulo; len(p.r.Archivos) > 1 {
					a.titulo += fmt.Sprintf(" (%d de %d)", n+1, len(p.r.Archivos))
				}
				bajar = append(bajar, a)
			}
		}
	}
	rutas, fallos := d.todas(bajar)
	for _, p := range tanda {
		if err := i.para(); err != nil {
			return err
		}
		var err error
		if p.local == "" {
			for _, a := range p.r.Archivos {
				err = errors.Join(err, fallos[a.SHA256])
			}
		}
		if err == nil {
			err = i.monta(p, rutas)
		}
		i.av.montado.Store(i.av.base + p.r.bytes()/pesoMontar)
		i.av.base = i.av.montado.Load()
		if errors.Is(err, errCancelado) {
			return err
		}
		if err != nil {
			if base {
				return fmt.Errorf("%s: %w", p.r.Titulo, err)
			}
			i.fallos = append(i.fallos, p.r.Titulo+": "+strings.ReplaceAll(err.Error(), "\n", ". "))
			continue
		}
		i.cambiado(p.nombre())
	}
	_ = os.Remove(d.dir) // solo si se ha quedado vacía
	return nil
}

// monta prepara una pieza aparte, la prueba y solo entonces la pone en su sitio.
func (i *Instalador) monta(p Pieza, rutas map[string]string) error {
	dst := filepath.Join(i.raiz, filepath.FromSlash(p.r.Destino))
	t, err := i.taller(dst)
	if err != nil {
		return err
	}
	defer os.RemoveAll(t)
	listo := filepath.Join(t, "listo")
	m := Marca{Recurso: p.id, Version: p.r.Version, Licencia: p.r.Licencia, Archivos: []string{}}
	for _, a := range p.r.Archivos {
		m.Archivos = append(m.Archivos, a.Nombre)
	}
	if p.local != "" {
		i.sal.paso("Copiando " + p.nombre())
		de := filepath.Join(p.local, filepath.FromSlash(p.r.Destino))
		var conj map[string]string
		if p.r.Tipo == "voz" {
			conj = map[string]string{}
			for _, a := range p.r.Archivos {
				conj[a.Nombre] = filepath.Join(de, a.Nombre)
				if h, _ := huella(conj[a.Nombre]); !strings.EqualFold(h, a.SHA256) {
					return fmt.Errorf("%s está dañado en %s", a.Nombre, de)
				}
			}
		} else if conj, err = archivos(de, "__pycache__"); err != nil {
			return err
		}
		var total int64
		for _, f := range conj {
			total += tam(f)
		}
		if err := copiaTodo(i.marcha(p, total), conj, listo); err != nil {
			return err
		}
		if p.r.Tipo == "base" && !hay(marca(p.local, p.id)) {
			m.Version = "" // venía sin apuntar: no se sabe la versión exacta
		}
	} else {
		i.sal.paso("Preparando " + p.r.Titulo)
		paso := i.marcha(p, 3*p.r.bytes()) // al abrirlos ocupan unas tres veces más
		for _, a := range p.r.Archivos {
			if a.comprimido() {
				err = extrae(rutas[a.SHA256], listo, a.Extrae, paso)
			} else if err = os.MkdirAll(listo, 0o755); err == nil {
				err = renombra(rutas[a.SHA256], filepath.Join(listo, a.Nombre))
			}
			if err != nil {
				return err
			}
		}
	}
	if err := i.prueba(p.id, listo); err != nil {
		return err
	}
	var sobran []string
	if p.r.Tipo != "voz" { // la carpeta de voces es común: ahí no sobra nada
		if sobran, err = sobrantes(listo, dst); err != nil {
			return err
		}
	}
	nota := marca(i.raiz, p.id)
	antes, _ := os.ReadFile(nota)
	if err := guardaJSON(nota, Marca{Recurso: p.id, Version: "a medias", Archivos: []string{}}); err != nil {
		return err
	}
	if err = cambia(listo, dst, sobran, filepath.Join(t, "anterior")); err == nil && m.Version == "" && p.r.Tipo == "base" {
		err = os.Remove(nota)
	} else if err == nil {
		err = guardaJSON(nota, m)
	} else if antes != nil {
		_ = os.WriteFile(nota, antes, 0o644)
	} else {
		_ = os.Remove(nota)
	}
	if err == nil {
		for _, a := range p.r.Archivos {
			_ = os.Remove(rutas[a.SHA256])
		}
	}
	return err
}

// sobrantes lista lo que hay en dst y no está en la versión nueva.
func sobrantes(listo, dst string) (v []string, err error) {
	if !esDir(dst) {
		return nil, nil
	}
	nuevos, err := archivos(listo)
	if err != nil {
		return nil, err
	}
	return resta(nuevos, dst)
}

func resta(nuevos map[string]string, dst string) (v []string, err error) {
	if !esDir(dst) {
		return nil, nil
	}
	esta := map[string]bool{"carpeta.txt": true}
	for rel := range nuevos {
		esta[strings.ToLower(rel)] = true
	}
	hay, err := archivos(dst)
	for rel := range hay {
		if !esta[strings.ToLower(rel)] {
			v = append(v, rel)
		}
	}
	return v, err
}

func (i *Instalador) pruebaReal(id, dir string) error {
	switch id {
	case "python":
		r, err := i.ejecuta(time.Minute, filepath.Join(dir, "python.exe"), "-c", "import sys,ssl,ctypes,sqlite3,zipfile;print('%d.%d'%sys.version_info[:2])")
		if err != nil || strings.TrimSpace(r) != "3.14" {
			return fmt.Errorf("Python no arranca en este equipo (%s)", ultima(r, err))
		}
	case "ffmpeg":
		for _, f := range []string{"ffmpeg.exe", "ffprobe.exe"} {
			if r, err := i.ejecuta(time.Minute, filepath.Join(dir, f), "-version"); err != nil {
				return fmt.Errorf("%s no arranca en este equipo (%s)", f, ultima(r, err))
			}
		}
	case "motor":
		r, err := i.ejecuta(90*time.Second, i.python(), filepath.Join(dir, "skill", nombre, "scripts", "vs777.py"), "resources", "list")
		if err != nil || !strings.Contains(r, `"ok": true`) {
			return errors.New(ultima(r, err))
		}
	}
	return nil
}

func ultima(r string, err error) string {
	v := strings.Split(strings.TrimSpace(r), "\n")
	if t := strings.TrimSpace(v[len(v)-1]); t != "" {
		return t
	}
	if err != nil {
		return err.Error()
	}
	return "sin respuesta"
}

func (i *Instalador) orden(ctx context.Context, exe string, args ...string) *exec.Cmd {
	c := exec.CommandContext(ctx, exe, args...)
	c.Dir = i.raiz
	for _, v := range os.Environ() {
		n, _, _ := strings.Cut(strings.ToUpper(v), "=")
		if n == "CLAUDECODE" || i.perfilDePrueba && slices.Contains([]string{"USERPROFILE", "HOME", "CLAUDE_CONFIG_DIR", "CODEX_HOME"}, n) {
			continue
		}
		c.Env = append(c.Env, v)
	}
	if i.perfilDePrueba { // en las pruebas, los programas que se llaman tampoco ven el perfil real
		c.Env = append(c.Env, "USERPROFILE="+i.perfil, "HOME="+i.perfil)
	}
	return c
}

// ejecuta lanza un programa sin ventana y devuelve lo que escribe.
func (i *Instalador) ejecuta(limite time.Duration, exe string, args ...string) (string, error) {
	ctx, corta := context.WithTimeout(context.Background(), limite)
	defer corta()
	c := i.orden(ctx, exe, args...)
	c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}
	if e := strings.ToLower(filepath.Ext(exe)); e == ".cmd" || e == ".bat" {
		// Con espacios en la ruta del .cmd y en los datos, cmd.exe se lía con las comillas: con /s no toca las de dentro.
		linea := `"` + exe + `"`
		for _, a := range args {
			linea += " " + syscall.EscapeArg(a)
		}
		c.Path = filepath.Join(os.Getenv("SystemRoot"), "System32", "cmd.exe")
		c.SysProcAttr.CmdLine = `cmd.exe /d /s /c "` + linea + `"`
	}
	c.WaitDelay = 3 * time.Second
	b, err := c.CombinedOutput()
	if errors.Is(err, exec.ErrWaitDelay) {
		err = nil
	}
	return string(b), err
}

// conjunto reúne los archivos de la skill y se asegura de que lleve dentro la aplicación y este instalador.
func (i *Instalador) conjunto(skill string) (map[string]string, error) {
	m, err := archivos(skill, "__pycache__", "carpeta.txt")
	if err != nil {
		return nil, err
	}
	for rel, de := range map[string]string{filepath.Join("app", exeApp): i.org.app, filepath.Join("app", exeYo): i.yo} {
		if m[rel] == "" && tam(de) > 0 {
			m[rel] = de
		}
	}
	return m, nil
}

func iguales(conj map[string]string, dst string) bool {
	v, err := archivos(dst, "__pycache__", "carpeta.txt")
	if err != nil || len(v) != len(conj) {
		return false
	}
	for rel, de := range conj {
		if v[rel] == "" || !mismoContenido(de, v[rel]) {
			return false
		}
	}
	return true
}

func (i *Instalador) pone(conj map[string]string, dst string, sobran []string) error {
	t, err := i.taller(dst)
	if err != nil {
		return err
	}
	defer os.RemoveAll(t)
	if err := copiaTodo(marcha{i.ctx, nil}, conj, filepath.Join(t, "listo")); err != nil {
		return err
	}
	return cambia(filepath.Join(t, "listo"), dst, sobran, filepath.Join(t, "anterior"))
}

// programa copia la aplicación, la skill y sus documentos si han cambiado, y crea la carpeta de proyectos.
func (i *Instalador) programa() error {
	skill := filepath.Join(i.raiz, "skill", nombre)
	v := versionDe(i.org.skill)
	i.ap.Programa = i.ap.Programa || !hay(filepath.Join(i.raiz, exeApp))
	if masNueva(versionDe(skill), v) {
		i.sal.aviso("En la carpeta ya hay una versión más nueva (" + versionDe(skill) + "): no la cambio por la " + v + ".")
	} else {
		sueltos := map[string]string{exeApp: i.org.app, exeYo: i.yo}
		if o := filepath.Dir(i.org.app); i.org.mia == "" {
			for _, f := range []string{"LEEME.txt", "Instalar en Claude.cmd", "Quitar de Claude.cmd", "VideoStudio777.mcpb"} {
				sueltos[f] = filepath.Join(o, f)
			}
			if !hay(filepath.Join(i.raiz, "perfiles")) {
				p, _ := archivos(filepath.Join(o, "perfiles"))
				for rel, de := range p {
					sueltos[filepath.Join("perfiles", rel)] = de
				}
			}
		}
		for rel, de := range sueltos {
			if a := filepath.Join(i.raiz, rel); tam(de) < 0 || mismoContenido(de, a) {
				delete(sueltos, rel)
			}
		}
		if len(sueltos) > 0 {
			if err := i.pone(sueltos, i.raiz, nil); err != nil {
				return fmt.Errorf("no puedo copiar la aplicación: %w", err)
			}
			i.cambiado("Aplicación " + v)
		}
		conj, err := i.conjunto(i.org.skill)
		if err != nil {
			return err
		}
		if !iguales(conj, skill) {
			sobran, err := resta(conj, skill)
			if err == nil {
				err = i.pone(conj, skill, sobran)
			}
			if err != nil {
				return fmt.Errorf("no puedo copiar la skill: %w", err)
			}
			_, _ = i.ejecuta(time.Minute, i.python(), "-m", "compileall", "-q", "--invalidation-mode", "checked-hash", filepath.Join(skill, "scripts")) // arranca antes
			i.cambiado("Skill " + v)
		}
	}
	if p := filepath.Join(i.raiz, "proyectos"); !esDir(p) && !esDir(filepath.Join(filepath.Dir(i.raiz), "proyectos")) {
		if err := os.MkdirAll(p, 0o755); err != nil {
			return err
		}
	}
	return i.apunta()
}

func (i *Instalador) python() string { return filepath.Join(i.raiz, "motor", "python", "python.exe") }
func (i *Instalador) servidor() string {
	return filepath.Join(i.raiz, "skill", nombre, "scripts", "mcp_server.py")
}

// responde comprueba que el motor de la skill arranca de verdad con lo instalado.
func (i *Instalador) responde() error {
	if err := i.prueba("motor", i.raiz); err != nil {
		return fallo{"el motor no responde: " + err.Error(), "Repite la orden. Si sigue igual, borra la carpeta motor/python y repite.", 1}
	}
	i.sal.hecho("El motor responde.")
	return nil
}

// conecta pone la skill y la conexión MCP en las IA que haya.
func (i *Instalador) conecta() error {
	if !i.op.sinIA {
		i.sal.paso("Conectando con tu IA")
		i.enClaude()
		i.conectaIA()
	}
	return nil
}

func (i *Instalador) accesos() error {
	if !i.op.sinAcceso {
		i.acceso(esEscritorio, "Desktop", "el Escritorio", &i.ap.Acceso)
	}
	if !i.op.sinInicio {
		i.acceso(esMenuInicio, `AppData\Roaming\Microsoft\Windows\Start Menu\Programs`, "el menú Inicio", &i.ap.Inicio)
	}
	return nil
}

func (i *Instalador) acceso(sitio syscall.GUID, prueba, donde string, nota *string) {
	d, err := filepath.Join(i.perfil, prueba), error(nil)
	if !i.perfilDePrueba {
		d, err = carpetaDeWindows(sitio)
	} else {
		err = os.MkdirAll(d, 0o755)
	}
	f, programa := filepath.Join(d, carpeta+".lnk"), filepath.Join(i.raiz, exeApp)
	if err == nil && hay(f) {
		if !atajoTiene(f, exeApp) {
			i.sal.aviso("En " + donde + " ya hay otro acceso directo con ese nombre. No lo he tocado.")
			return
		}
		if atajoTiene(f, i.raiz) {
			return // ya abre esta carpeta
		}
	}
	if err == nil {
		err = atajo(f, programa, i.raiz, "Editor de vídeo con IA")
	}
	if err != nil {
		i.sal.aviso("No he podido crear el acceso directo en " + donde + ": " + err.Error())
		return
	}
	*nota = f
	_ = i.apunta()
	i.cambiado("Acceso directo en " + donde)
}

func (i *Instalador) abre() {
	c := i.orden(context.Background(), filepath.Join(i.raiz, exeApp))
	c.SysProcAttr = &syscall.SysProcAttr{CreationFlags: 0x208} // aparte de esta consola: sigue abierta al cerrarla
	if err := c.Start(); err != nil {
		i.sal.aviso("No he podido abrir la aplicación: " + err.Error())
		return
	}
	_ = c.Process.Release()
	i.res["abierta"] = true
	i.sal.hecho("Aplicación abierta.")
}
