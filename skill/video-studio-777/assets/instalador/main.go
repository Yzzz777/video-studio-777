// Instalador777 deja Video Studio 777 listo en este equipo y lo pone al día. Solo usa la biblioteca estándar de Go.
package main

import (
	"bufio"
	"context"
	_ "embed"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"time"
)

const (
	nombre  = "video-studio-777"
	exeApp  = "VideoStudio777.exe"
	exeYo   = "Instalador777.exe"
	carpeta = "Video Studio 777"
	apuntes = "instalacion.json"
)

//go:embed motor.json
var motorJSON []byte

const ayuda = `Instalador777.exe [opciones]

Sin opciones abre la ventana del instalador.

  --comprobar          mira el equipo y lo que falta, sin cambiar nada
  --si                 no pregunta; cuenta como permiso para descargar la lista
  --json               escribe solo líneas JSON, para que lo use una IA
  --destino CARPETA    dónde instalar (por defecto, «Video Studio 777» en tu carpeta de usuario)
  --voces davefx,ald   voces que quieres (por defecto davefx): davefx, sharvard, ald, daniela
  --sin-voces          sin voces ni motor de voz
  --subtitulos         añade los subtítulos automáticos
  --uso                para qué: tiktok, youtube, juegos, negocio o todo
  --estilo             perfil de estilo, por ejemplo gotham; --json dice cuáles hay
  --nivel              experiencia editando: nuevo, medio o experto
  --sin-ia             no pone la skill ni la conexión MCP
  --sin-acceso         no crea el acceso directo del Escritorio
  --sin-inicio         no crea el acceso del menú Inicio
  --no-abrir           no abre la aplicación al terminar
  --quitar             desinstala lo que puso este programa; deja tus proyectos, voces y estilos
  --ventana            abre la ventana con las opciones dadas (con --quitar, la de desinstalar)
  --mcp                habla MCP por la entrada y salida estándar, para Claude Desktop y otras IA
  --ayuda              esta ayuda

Códigos de salida: 0 bien, 1 fallo, 2 opción no válida, 3 falta tu permiso.
Con --json y sin --si enseña la lista y termina con 3, sin cambiar nada.`

type Opciones struct {
	si, json, comprobar, sinVoces, subtitulos, sinIA, sinAcceso, sinInicio, noAbrir, quitar, ayuda, ventana, mcp bool

	destino            string
	voces              []string // vacío: no se ha dicho ninguna
	uso, estilo, nivel string   // vacíos: la persona no ha respondido
}

func lee(args []string) (o Opciones, err error) {
	si := map[string]*bool{"--si": &o.si, "--sí": &o.si, "--json": &o.json, "--comprobar": &o.comprobar, "--sin-voces": &o.sinVoces, "--subtitulos": &o.subtitulos,
		"--sin-ia": &o.sinIA, "--sin-acceso": &o.sinAcceso, "--sin-inicio": &o.sinInicio, "--ventana": &o.ventana, "--mcp": &o.mcp, "--no-abrir": &o.noAbrir, "--quitar": &o.quitar, "--ayuda": &o.ayuda, "--help": &o.ayuda, "-h": &o.ayuda}
	for k := 0; k < len(args); k++ {
		n, v, con := strings.Cut(args[k], "=")
		if p := si[n]; p != nil && !con {
			*p = true
			continue
		}
		textos := map[string]*string{"--destino": &o.destino, "--uso": &o.uso, "--estilo": &o.estilo, "--nivel": &o.nivel}
		if textos[n] == nil && n != "--voces" {
			err = errors.Join(err, fmt.Errorf("no conozco la opción %s", args[k]))
			continue
		}
		if !con && k+1 < len(args) {
			k++
			v = args[k]
		}
		if v = strings.TrimSpace(v); v == "" || strings.HasPrefix(v, "--") {
			err = errors.Join(err, fmt.Errorf("a %s le falta el valor", n))
		} else if n == "--destino" {
			o.destino = v
		} else if textos[n] != nil {
			*textos[n] = strings.ToLower(v)
		} else {
			for x := range strings.SplitSeq(v, ",") {
				if x = strings.ToLower(strings.TrimSpace(x)); x != "" && !slices.Contains(o.voces, x) {
					o.voces = append(o.voces, x)
				}
			}
		}
	}
	if o.sinVoces && len(o.voces) > 0 {
		err = errors.Join(err, errors.New("elige entre --voces y --sin-voces"))
	}
	if o.quitar && o.comprobar {
		err = errors.Join(err, errors.New("elige entre --quitar y --comprobar"))
	}
	return o, err
}

// Instalador reúne lo que hace falta para trabajar. Las pruebas cambian el cliente, el perfil y las comprobaciones.
type Instalador struct {
	op                         Opciones
	sal                        *Salida
	ent                        *bufio.Reader
	cli                        *http.Client
	espera                     func(int) time.Duration
	prueba                     func(id, dir string) error
	firmado                    func(ruta string) bool // dice si un programa es de verdad de Anthropic
	perfil, roaming, local, yo string
	perfilDePrueba, sinMCP     bool
	discos                     func() []Disco
	base, cat                  map[string]Recurso
	org                        Origen
	raiz                       string // carpeta donde se instala
	clave                      string // dónde se apunta en «Aplicaciones instaladas»; vacía, en ningún sitio
	ctx                        context.Context
	av                         Avance
	eq                         Equipo
	ap                         Apuntes
	cambios                    []string
	fallos                     []string
	opencode                   string // lo que hay que añadir a mano en OpenCode
	res                        map[string]any
}

func nuevo(o Opciones, s *Salida) (*Instalador, error) {
	i := &Instalador{op: o, sal: s, ent: bufio.NewReader(os.Stdin), cli: clienteSeguro(), sinMCP: os.Getenv("VS777_SIN_MCP") == "1", res: map[string]any{}, ctx: context.Background(), discos: discosFijos,
		espera: func(n int) time.Duration { return time.Second << min(n, 4) }}
	i.prueba, i.firmado = i.pruebaReal, firmadoPorAnthropic
	var err error
	if i.yo, err = os.Executable(); err != nil {
		return i, err
	}
	if i.perfil = os.Getenv("VS777_PERFIL"); i.perfil != "" {
		i.perfilDePrueba = true
		if i.perfil, err = filepath.Abs(i.perfil); err != nil {
			return i, err
		}
		i.roaming, i.local = filepath.Join(i.perfil, "AppData", "Roaming"), filepath.Join(i.perfil, "AppData", "Local")
	} else {
		if i.perfil, err = os.UserHomeDir(); err != nil {
			return i, err
		}
		i.roaming, i.local = os.Getenv("APPDATA"), os.Getenv("LOCALAPPDATA")
	}
	i.clave = claveDe(os.Getenv("VS777_CLAVE"), i.perfilDePrueba)
	return i, json.Unmarshal(motorJSON, &i.base)
}

// fallo es un error con lo que puede hacer la persona.
type fallo struct {
	que, haz string
	cod      int
}

func (f fallo) Error() string { return f.que }

func main() {
	o, err := lee(os.Args[1:])
	if o.mcp && err == nil {
		os.Exit(sirveMCP(o, os.Stdin, os.Stdout))
	}
	// Sin opciones, o si hay que preguntar algo y nadie recoge el texto, se abre la ventana.
	if err == nil && (len(os.Args) == 1 || o.ventana || !(o.si || o.json || o.comprobar || o.ayuda || recogida(os.Stdout))) {
		os.Exit(abreVentana(o))
	}
	consola()
	s := nuevaSalida(os.Stdout, o.json)
	i, e2 := nuevo(o, s)
	switch {
	case err != nil:
		err = fallo{err.Error(), "Mira las opciones con --ayuda.", 2}
	case e2 != nil:
		err = e2
	case o.ayuda && !o.json:
		s.texto("%s", ayuda)
		return
	case o.ayuda:
		i.res["ayuda"] = ayuda
	case !o.comprobar && !unicoAbierto():
		err = fallo{"ya hay otro instalador trabajando", "Espera a que termine o cierra su ventana.", 1}
	default:
		s.texto("%s  %s", s.color("1;36", "VIDEO STUDIO 777 · instalador"), s.color("90", firma))
		err = i.corre()
	}
	os.Exit(i.termina(err))
}

func (i *Instalador) corre() error {
	if err := i.prepara(); err != nil {
		return err
	}
	if i.op.comprobar {
		return i.comprueba()
	}
	if i.op.quitar {
		return i.quita()
	}
	return i.instala()
}

// termina enseña el resultado y devuelve el código de salida.
func (i *Instalador) termina(err error) int {
	cod := 0
	if err == nil && len(i.fallos) > 0 {
		err = fallo{strings.Join(i.fallos, ". "), "Lo demás ha quedado puesto. Repite la misma orden: solo hará lo que falta.", 1}
	}
	if err != nil {
		f := fallo{err.Error(), "Lo que tenías sigue igual. Repite la misma orden: las descargas siguen por donde iban.", 1}
		errors.As(err, &f)
		cod = f.cod
		i.res["error"], i.res["que_hacer"] = f.que, f.haz
		i.sal.texto("\n%s %s", i.sal.color("31", "x"), mayuscula(f.que))
		i.sal.texto("  %s", f.haz)
	}
	i.res["ok"], i.res["codigo"], i.res["avisos"] = err == nil, cod, append([]string{}, i.sal.avisos...)
	if i.cat != nil && !i.op.quitar {
		i.res["carpeta_por_defecto"], i.res["pregunta"] = i.porDefecto(), i.preguntas()
	}
	i.sal.linea("resultado", i.res)
	return cod
}

// preguntas es lo que una IA tiene que preguntar a la persona antes de instalar.
func (i *Instalador) preguntas() []map[string]any {
	voces := []map[string]any{}
	for _, id := range i.voces() {
		voces = append(voces, map[string]any{"id": id, "nombre": i.cat[id].Titulo, "mb": i.cat[id].bytes() / 1e6, "puesta": i.cat[id].puesto(i.raiz, id)})
	}
	discos, porque := i.discosPara(hueco(i.piezas()) << 20)
	estilos, elige := []map[string]any{}, func(v []opcion) (r []map[string]any) {
		for _, o := range v {
			r = append(r, map[string]any{"id": o.ID, "nombre": o.Nombre, "detalle": o.Detalle})
		}
		return r
	}
	for _, p := range i.perfiles() {
		estilos = append(estilos, map[string]any{"id": p.ID, "nombre": p.Nombre, "detalle": primeraFrase(p.Inspiracion)})
	}
	uso, nivel, estilo := i.gustosPuestos()
	return []map[string]any{
		{"id": "carpeta", "texto": "¿En qué disco y carpeta lo instalo?", "por_defecto": i.porDefecto(), "discos": discos, "por_que": porque, "opcion": "--destino CARPETA"},
		{"id": "acceso_directo", "texto": "¿Creo un acceso directo en el Escritorio?", "por_defecto": true, "opcion": "--sin-acceso si dice que no"},
		{"id": "voces", "texto": "¿Qué voces quieres?", "por_defecto": []string{"davefx"}, "hay": voces, "opcion": "--voces id,id o --sin-voces"},
		{"id": "subtitulos", "texto": "¿Añado los subtítulos automáticos?", "por_defecto": false, "mb": i.cat["subtitulos"].bytes() / 1e6, "opcion": "--subtitulos"},
		{"id": "uso", "texto": "¿Para qué lo vas a usar?", "ya_dicho": uso, "hay": elige(usos), "opcion": "--uso id", "se_puede_saltar": true},
		{"id": "estilo", "texto": "¿Qué estilo te gusta?", "ya_dicho": estilo, "hay": estilos, "opcion": "--estilo id", "se_puede_saltar": true},
		{"id": "nivel", "texto": "¿Has editado vídeos antes?", "ya_dicho": nivel, "hay": elige(niveles), "opcion": "--nivel id", "se_puede_saltar": true},
	}
}

func primeraFrase(t string) string {
	if a, _, bien := strings.Cut(t, ". "); bien {
		return a + "."
	}
	return t
}

// voces lista las voces del catálogo, con la recomendada primero.
func (i *Instalador) voces() []string {
	v := []string{"davefx"}
	for _, id := range ordenados(i.cat) {
		if i.cat[id].Tipo == "voz" && id != "davefx" {
			v = append(v, id)
		}
	}
	return v
}

func mayuscula(t string) string {
	r := []rune(t)
	if len(r) == 0 {
		return t
	}
	return strings.ToUpper(string(r[0])) + string(r[1:])
}
