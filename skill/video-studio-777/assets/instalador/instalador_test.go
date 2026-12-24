package main

import (
	"archive/zip"
	"bufio"
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"testing"
	"time"
)

// Todo se prueba con un servidor propio y carpetas temporales: ni internet, ni el perfil real, ni las IA instaladas.

func sha(b []byte) string { h := sha256.Sum256(b); return hex.EncodeToString(h[:]) }

func vale(t *testing.T, bien bool, f string, a ...any) {
	t.Helper()
	if !bien {
		t.Fatalf(f, a...)
	}
}

func pon(t *testing.T, ruta, texto string) {
	t.Helper()
	if err := os.MkdirAll(filepath.Dir(ruta), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(ruta, []byte(texto), 0o644); err != nil {
		t.Fatal(err)
	}
}

func lee1(ruta string) string { b, _ := os.ReadFile(ruta); return string(b) }

func paquete(nombres map[string]string) []byte {
	var b bytes.Buffer
	z := zip.NewWriter(&b)
	for n, c := range nombres {
		w, _ := z.Create(n)
		_, _ = io.WriteString(w, c)
	}
	_ = z.Close()
	return b.Bytes()
}

// tienda sirve archivos por HTTPS; «trampa» puede cambiar una respuesta.
type tienda struct {
	*httptest.Server
	mu      sync.Mutex
	datos   map[string][]byte
	pedidos []string
	trampa  func(w http.ResponseWriter, r *http.Request, n int) bool
}

func abreTienda(t *testing.T) *tienda {
	s := &tienda{datos: map[string][]byte{}}
	s.Server = httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		s.pedidos = append(s.pedidos, r.URL.Path+" "+r.Header.Get("Range"))
		n := len(s.pedidos)
		s.mu.Unlock()
		if s.trampa != nil && s.trampa(w, r, n) {
			return
		}
		if b, ok := s.datos[r.URL.Path]; ok {
			http.ServeContent(w, r, "", time.Time{}, bytes.NewReader(b))
			return
		}
		http.NotFound(w, r)
	}))
	s.Config.ErrorLog = nil
	t.Cleanup(s.Close)
	return s
}

func (s *tienda) cliente() *http.Client {
	c := *s.Server.Client()
	c.CheckRedirect = soloHTTPS
	return &c
}

func (s *tienda) archivo(nombre string, b []byte) Archivo {
	s.datos["/"+nombre] = b
	return Archivo{Nombre: nombre, URL: s.URL + "/" + nombre, Bytes: int64(len(b)), SHA256: sha(b)}
}

func bajador(t *testing.T, s *tienda) *Descargador {
	return &Descargador{ctx: context.Background(), cli: s.cliente(), dir: t.TempDir(), aLaVez: 2, sal: &Salida{w: io.Discard}, espera: func(int) time.Duration { return 0 }, va: map[string]int64{}}
}

var sinPrisa = marcha{ctx: context.Background()}

var gordo = bytes.Repeat([]byte("video studio 777 "), 40000)

func TestDescargaCorrecta(t *testing.T) {
	s := abreTienda(t)
	d := bajador(t, s)
	rutas, fallos := d.todas([]Archivo{s.archivo("a.bin", gordo), s.archivo("b.bin", []byte("hola"))})
	vale(t, len(fallos) == 0 && len(rutas) == 2, "fallos: %v", fallos)
	vale(t, lee1(rutas[sha(gordo)]) == string(gordo), "el contenido no coincide")
}

func TestDescargaRechazada(t *testing.T) {
	s := abreTienda(t)
	mala := s.archivo("mala.bin", gordo)
	mala.SHA256 = sha([]byte("otra cosa"))
	grande := s.archivo("grande.bin", gordo)
	grande.Bytes -= 10
	corta := s.archivo("corta.bin", gordo)
	corta.Bytes += 10
	sinHTTPS := s.archivo("plano.bin", gordo)
	sinHTTPS.URL = strings.Replace(sinHTTPS.URL, "https", "http", 1)
	fuera := s.archivo("fuera.bin", gordo)
	fuera.Nombre = `..\fuera.bin`
	falta := Archivo{Nombre: "no-esta.bin", URL: s.URL + "/no-esta.bin", Bytes: 4, SHA256: sha([]byte("hola"))}
	for _, c := range []struct {
		a     Archivo
		texto string
	}{{mala, "huella"}, {grande, "se esperaban"}, {corta, "se esperaban"}, {sinHTTPS, "HTTPS"}, {fuera, "ficha"}, {falta, "404"}} {
		d := bajador(t, s)
		_, err := d.baja(c.a)
		vale(t, err != nil && strings.Contains(err.Error(), c.texto), "%s: %v", c.a.Nombre, err)
		v, _ := os.ReadDir(d.dir)
		vale(t, len(v) == 0, "%s: se ha quedado algo rechazado en el disco", c.a.Nombre)
	}
}

// Un servidor que no dice cuánto mide y no para de mandar datos.
func TestTamanoMayorSinAvisar(t *testing.T) {
	s := abreTienda(t)
	a := s.archivo("a.bin", gordo)
	s.trampa = func(w http.ResponseWriter, r *http.Request, _ int) bool {
		for range 4 {
			_, _ = w.Write(gordo)
			w.(http.Flusher).Flush()
		}
		return true
	}
	d := bajador(t, s)
	_, err := d.baja(a)
	vale(t, err != nil && strings.Contains(err.Error(), "más grande"), "error: %v", err)
	v, _ := os.ReadDir(d.dir)
	vale(t, len(v) == 0, "se ha quedado en el disco")
}

func TestReanuda(t *testing.T) {
	s := abreTienda(t)
	a := s.archivo("a.bin", gordo)
	s.trampa = func(w http.ResponseWriter, r *http.Request, n int) bool {
		if n > 1 {
			return false
		}
		w.Header().Set("Content-Length", fmt.Sprint(len(gordo)))
		_, _ = w.Write(gordo[:300000]) // y se corta
		return true
	}
	d := bajador(t, s)
	r, err := d.baja(a)
	vale(t, err == nil && lee1(r) == string(gordo), "error: %v", err)
	vale(t, len(s.pedidos) == 2 && strings.Contains(s.pedidos[1], "bytes=") && !strings.Contains(s.pedidos[1], "bytes=0-"), "pedidos: %v", s.pedidos)

	// De un día para otro, y con lo guardado estropeado: se detecta y se baja de nuevo.
	s.trampa, s.pedidos = nil, nil
	roto := bytes.Repeat([]byte("x"), 1000)
	pon(t, filepath.Join(d.dir, a.SHA256[:12]+"-a.bin"), string(roto))
	r, err = d.baja(a)
	vale(t, err == nil && lee1(r) == string(gordo) && len(s.pedidos) == 2, "error: %v, pedidos: %v", err, s.pedidos)
	vale(t, strings.Contains(s.pedidos[0], "bytes=1000-"), "no ha seguido: %v", s.pedidos)
}

func TestReintentaYSeRinde(t *testing.T) {
	s := abreTienda(t)
	a := s.archivo("a.bin", gordo)
	s.trampa = func(w http.ResponseWriter, r *http.Request, n int) bool {
		if n < 3 {
			w.WriteHeader(503)
		}
		return n < 3
	}
	_, err := bajador(t, s).baja(a)
	vale(t, err == nil && len(s.pedidos) == 3, "error: %v, pedidos: %d", err, len(s.pedidos))
	s.pedidos, s.trampa = nil, func(w http.ResponseWriter, r *http.Request, n int) bool { w.WriteHeader(503); return true }
	_, err = bajador(t, s).baja(a)
	vale(t, err != nil && len(s.pedidos) == 5, "error: %v, pedidos: %d", err, len(s.pedidos))
}

func TestSaltoSinHTTPS(t *testing.T) {
	s := abreTienda(t)
	a := s.archivo("a.bin", gordo)
	s.trampa = func(w http.ResponseWriter, r *http.Request, _ int) bool {
		http.Redirect(w, r, "http://127.0.0.1:9/a.bin", http.StatusFound)
		return true
	}
	_, err := bajador(t, s).baja(a)
	vale(t, err != nil && strings.Contains(err.Error(), "HTTPS") && len(s.pedidos) == 1, "error: %v", err)
}

func TestZipMalicioso(t *testing.T) {
	for _, n := range []string{"../fuera.txt", `..\fuera.txt`, "a/../../fuera.txt", "/fuera.txt", `C:\fuera.txt`, "C:fuera.txt", "a/.. /fuera.txt", "bien.txt:oculto", "NUL", `\\equipo\c\x`} {
		raiz := t.TempDir()
		z, dst := filepath.Join(raiz, "x.zip"), filepath.Join(raiz, "dentro")
		pon(t, z, string(paquete(map[string]string{"bien.txt": "hola", n: "mal"})))
		err := extrae(z, dst, nil, sinPrisa)
		vale(t, err != nil, "%q se ha aceptado", n)
		vale(t, !hay(filepath.Join(raiz, "fuera.txt")) && !hay(dst), "%q: ha salido algo", n)
	}
	// Un enlace que apunta fuera.
	var b bytes.Buffer
	z := zip.NewWriter(&b)
	h := &zip.FileHeader{Name: "enlace"}
	h.SetMode(os.ModeSymlink | 0o777)
	w, _ := z.CreateHeader(h)
	_, _ = io.WriteString(w, `..\..\`)
	_ = z.Close()
	f := filepath.Join(t.TempDir(), "x.zip")
	pon(t, f, b.String())
	vale(t, extrae(f, t.TempDir(), nil, sinPrisa) != nil, "se ha aceptado un enlace")
}

func TestExtraeSoloLoNecesario(t *testing.T) {
	raiz := t.TempDir()
	z := filepath.Join(raiz, "x.zip")
	pon(t, z, string(paquete(map[string]string{"ff-9/bin/ffmpeg.exe": "f", "ff-9/bin/ffplay.exe": "p", "ff-9/LICENSE": "l"})))
	solo := map[string]string{"*/bin/ffmpeg.exe": "ffmpeg.exe", "*/LICENSE": "LICENSE"}
	vale(t, extrae(z, filepath.Join(raiz, "d"), solo, sinPrisa) == nil, "no extrae")
	v, _ := archivos(filepath.Join(raiz, "d"))
	vale(t, len(v) == 2 && lee1(filepath.Join(raiz, "d", "ffmpeg.exe")) == "f", "ha sacado %v", v)
	solo["*/bin/ffprobe.exe"] = "ffprobe.exe"
	vale(t, extrae(z, filepath.Join(raiz, "e"), solo, sinPrisa) != nil, "no avisa de que falta un archivo")
}

func TestCambiaDeshaceSiFalla(t *testing.T) {
	d := t.TempDir()
	pon(t, filepath.Join(d, "dst", "a.txt"), "viejo")
	pon(t, filepath.Join(d, "dst", "sobra.txt"), "sobra")
	pon(t, filepath.Join(d, "dst", "b.txt", "es-carpeta.txt"), "viejo") // aquí no se puede poner un archivo b.txt
	pon(t, filepath.Join(d, "listo", "a.txt"), "nuevo")
	pon(t, filepath.Join(d, "listo", "b.txt"), "nuevo")
	bloqueo, err := os.Open(filepath.Join(d, "dst", "b.txt", "es-carpeta.txt")) // en uso: no se puede mover la carpeta
	vale(t, err == nil, "%v", err)
	defer bloqueo.Close()
	err = cambia(filepath.Join(d, "listo"), filepath.Join(d, "dst"), []string{"sobra.txt"}, filepath.Join(d, "anterior"))
	vale(t, err != nil, "tenía que fallar")
	vale(t, lee1(filepath.Join(d, "dst", "a.txt")) == "viejo" && lee1(filepath.Join(d, "dst", "sobra.txt")) == "sobra", "no ha dejado lo anterior")
}

// monta una carpeta completa de mentira y una tienda con todas las piezas.
type banco struct {
	t             *testing.T
	s             *tienda
	origen, casa  string
	base, recurso map[string]Recurso
	discos        []Disco
}

func nuevoBanco(t *testing.T) *banco {
	b := &banco{t: t, s: abreTienda(t), casa: filepath.Join(t.TempDir(), "Ana Pérez")}
	b.origen = filepath.Join(t.TempDir(), "Descargas", carpeta)
	py := b.s.archivo("py.zip", paquete(map[string]string{"python.exe": "py", "python314.dll": "dll"}))
	ff := b.s.archivo("ff.zip", paquete(map[string]string{"ff-9/bin/ffmpeg.exe": "ff", "ff-9/LICENSE": "gpl"}))
	ff.Extrae = map[string]string{"*/bin/ffmpeg.exe": "ffmpeg.exe", "*/LICENSE": "LICENSE"}
	b.base = map[string]Recurso{
		"python": {Tipo: "base", Titulo: "Python", Version: "3.14.1", Destino: "motor/python", Necesita: []string{"python.exe", "python314.dll"}, Archivos: []Archivo{py}},
		"ffmpeg": {Tipo: "base", Titulo: "FFmpeg", Version: "9", Destino: "motor/ffmpeg", Necesita: []string{"ffmpeg.exe"}, Archivos: []Archivo{ff}}}
	b.recurso = map[string]Recurso{
		"motor-voz":  {Tipo: "motor", Titulo: "Motor de voz", Destino: "motor/voz", Licencia: "MIT", Archivos: []Archivo{b.s.archivo("piper.whl", paquete(map[string]string{"piper/__init__.py": "p"}))}},
		"subtitulos": {Tipo: "motor", Titulo: "Subtítulos", Destino: "motor/whisper", Archivos: []Archivo{b.s.archivo("modelo.bin", []byte("modelo"))}},
		"davefx":     {Tipo: "voz", Titulo: "Davefx", Destino: "voces", Licencia: "CC0", Archivos: []Archivo{b.s.archivo("davefx.onnx", []byte("voz")), b.s.archivo("davefx.onnx.json", []byte("{}"))}},
		"ald":        {Tipo: "voz", Titulo: "Ald", Destino: "voces", Archivos: []Archivo{b.s.archivo("ald.onnx", []byte("voz de ald"))}}}
	b.discos = []Disco{{Letra: filepath.VolumeName(b.casa), Nombre: "Windows", Libre: 80 * gb, Total: 237 * gb, Tipo: "SSD", Interno: true}}
	b.version("0.3.0")
	pon(t, filepath.Join(b.origen, exeApp), "app 1")
	pon(t, filepath.Join(b.origen, exeYo), "instalador")
	pon(t, filepath.Join(b.origen, "LEEME.txt"), "léeme")
	return b
}

const perfilesDePrueba = `[{"id":"casa","nombre":"De la casa","inspiracion":"Uno. Dos.","tema":{"fondo":"#06050E","a":"#8B5CF6","b":"#22D3EE","clave":"#FFC93C"},"extra":7},
 {"id":"gotham","nombre":"Gotham","inspiracion":"Noche.","tema":{"fondo":"#07090D","a":"#4A6FA5","b":"#8FA3BF","clave":"#FFD21F"}},{"id":"../fuera","nombre":"Malo"}]`

func (b *banco) version(v string) {
	s := filepath.Join(b.origen, "skill", nombre)
	pon(b.t, filepath.Join(s, "SKILL.md"), "skill "+v)
	pon(b.t, filepath.Join(s, "scripts", "vs777.py"), "print()")
	pon(b.t, filepath.Join(s, "scripts", "vscore", "__init__.py"), "import os\nVERSION = \""+v+"\"\n")
	pon(b.t, filepath.Join(s, "app", exeApp), "app 1")
	pon(b.t, filepath.Join(s, "assets", "perfiles.json"), perfilesDePrueba)
	j, _ := json.Marshal(b.recurso)
	pon(b.t, filepath.Join(s, "assets", "recursos.json"), string(j))
}

// lanza el instalador como lo haría una IA y devuelve el resultado.
func (b *banco) lanza(yo string, args ...string) map[string]any {
	b.t.Helper()
	b.entorno()
	o, err := lee(append([]string{"--json", "--no-abrir"}, args...))
	vale(b.t, err == nil, "opciones: %v", err)
	var salida bytes.Buffer
	i, err := b.nuevo(yo)(o, &Salida{w: &salida, json: true})
	vale(b.t, err == nil, "%v", err)
	i.termina(i.corre())
	var ultimo map[string]any
	for l := range strings.Lines(salida.String()) {
		ultimo = nil
		vale(b.t, json.Unmarshal([]byte(l), &ultimo) == nil && ultimo["tipo"] != nil, "línea que no es JSON: %s", l)
	}
	vale(b.t, ultimo["tipo"] == "resultado", "no acaba con un resultado: %v", ultimo)
	return ultimo
}

// entorno aparta el perfil y el registro de verdad: las pruebas escriben en una clave suya, que se borra al acabar.
func (b *banco) entorno() {
	clave := fmt.Sprintf(`Software\VideoStudio777-prueba-%d`, os.Getpid())
	b.t.Setenv("VS777_PERFIL", b.casa)
	b.t.Setenv("VS777_CLAVE", clave)
	b.t.Cleanup(func() { _ = borraClave(clave) })
}

func (b *banco) nuevo(yo string) func(Opciones, *Salida) (*Instalador, error) {
	return func(o Opciones, s *Salida) (*Instalador, error) {
		i, err := nuevo(o, s)
		i.yo, i.cli, i.base, i.espera = yo, b.s.cliente(), b.base, func(int) time.Duration { return 0 }
		i.ent = bufio.NewReader(strings.NewReader(""))
		i.prueba = func(string, string) error { return nil }
		i.discos = func() []Disco { return slices.Clone(b.discos) }
		return i, err
	}
}

// foto es el contenido de una carpeta, para comparar antes y después.
func foto(t *testing.T, d string) string {
	m, err := archivos(d)
	vale(t, err == nil, "%v", err)
	var v []string
	for rel, r := range m {
		i, _ := os.Stat(r)
		h, _ := huella(r)
		v = append(v, fmt.Sprint(rel, " ", h, " ", i.ModTime().UnixNano()))
	}
	slices.Sort(v)
	return strings.Join(v, "\n")
}

// iaFalsa pone un claude.cmd que guarda lo que le piden y recuerda la conexión.
func (b *banco) iaFalsa() (registro string) {
	d := filepath.Join(b.t.TempDir(), "con espacio")
	registro = filepath.Join(d, "ordenes.txt")
	pon(b.t, filepath.Join(d, "claude.cmd"), "@echo off\r\nchcp 65001 >nul\r\n>>\"%~dp0ordenes.txt\" echo %*\r\nif \"%2\"==\"get\" (if exist \"%~dp0puesta.txt\" (type \"%~dp0puesta.txt\" & exit /b 0) else exit /b 1)\r\n"+
		"if \"%2\"==\"add\" >\"%~dp0puesta.txt\" echo %*\r\nif \"%2\"==\"remove\" del \"%~dp0puesta.txt\" 2>nul\r\nexit /b 0\r\n")
	b.t.Setenv("PATH", d+";"+filepath.Join(os.Getenv("SystemRoot"), "System32"))
	return registro
}

func TestInstalaRepiteYQuita(t *testing.T) {
	b := nuevoBanco(t)
	ordenes := b.iaFalsa()
	yo := filepath.Join(b.origen, exeYo)

	r := b.lanza(yo) // sin --si no cambia nada
	vale(t, r["codigo"] == 3.0 && r["ok"] == false && !hay(b.casa) && len(b.s.pedidos) == 0, "sin permiso: %v", r)

	r = b.lanza(yo, "--si", "--subtitulos")
	raiz := filepath.Join(b.casa, carpeta)
	skill := filepath.Join(b.casa, ".claude", "skills", nombre)
	vale(t, r["ok"] == true && r["carpeta"] == raiz, "resultado: %v", r)
	for f, c := range map[string]string{"motor/python/python.exe": "py", "motor/ffmpeg/ffmpeg.exe": "ff", "motor/ffmpeg/LICENSE": "gpl", "motor/voz/piper/__init__.py": "p", "motor/whisper/modelo.bin": "modelo",
		"voces/davefx.onnx": "voz", exeApp: "app 1", exeYo: "instalador", "LEEME.txt": "léeme", "skill/video-studio-777/SKILL.md": "skill 0.3.0", "skill/video-studio-777/app/" + exeYo: "instalador"} {
		vale(t, lee1(filepath.Join(raiz, f)) == c, "%s: %q", f, lee1(filepath.Join(raiz, f)))
	}
	vale(t, lee1(filepath.Join(skill, "carpeta.txt")) == raiz && lee1(filepath.Join(skill, "SKILL.md")) == "skill 0.3.0", "la skill no está en Claude")
	vale(t, esDir(filepath.Join(raiz, "proyectos")) && !hay(filepath.Join(raiz, "motor", ".descargas")), "carpetas de trabajo")
	m := Marca{}
	vale(t, leeJSON(marca(raiz, "davefx"), &m) == nil && fmt.Sprint(m) == "{davefx  [davefx.onnx davefx.onnx.json] CC0}", "marca: %v", m)
	menu := filepath.Join(b.casa, `AppData\Roaming\Microsoft\Windows\Start Menu\Programs`, carpeta+".lnk")
	vale(t, atajoTiene(filepath.Join(b.casa, "Desktop", carpeta+".lnk"), raiz) && atajoTiene(menu, raiz), "los accesos directos no apuntan a la carpeta")
	clave := os.Getenv("VS777_CLAVE")
	vale(t, leeClave(clave, "DisplayName") == carpeta && leeClave(clave, "InstallLocation") == raiz && leeClave(clave, "Publisher") == firma && strings.Contains(leeClave(clave, "UninstallString"), "--quitar --ventana"), "entrada de Windows")
	vale(t, strings.HasPrefix(fmt.Sprint(r["gracias"]), "¡Gracias") && r["carpeta_por_defecto"] == raiz && len(r["pregunta"].([]any)) == 7, "resultado para la IA: %v", r)
	o := lee1(ordenes)
	vale(t, strings.Contains(o, "mcp add --scope user video-studio-777 -- \""+filepath.Join(raiz, `motor\python\python.exe`)+"\" \""+filepath.Join(raiz, `skill\video-studio-777\scripts\mcp_server.py`)+"\""), "MCP: %s", o)

	antes, n := foto(t, b.casa), len(b.s.pedidos)
	r = b.lanza(yo, "--si", "--subtitulos")
	vale(t, r["ok"] == true && len(r["cambios"].([]any)) == 0 && r["mcp"].(map[string]any)["claude"] == "ya estaba", "segunda vez: %v", r)
	vale(t, foto(t, b.casa) == antes && len(b.s.pedidos) == n, "la segunda vez ha tocado algo")

	pon(t, filepath.Join(raiz, "proyectos", "mio", "proyecto.json"), "{}")
	pon(t, filepath.Join(b.casa, ".claude", "skills", "otra", "SKILL.md"), "otra")
	pon(t, filepath.Join(b.casa, "Desktop", "foto.txt"), "mía")
	dentroDeClaude := filepath.Join(skill, "app", exeYo)
	r = b.lanza(dentroDeClaude, "--quitar")
	vale(t, r["codigo"] == 3.0 && hay(skill), "quitar sin permiso: %v", r)
	r = b.lanza(dentroDeClaude, "--quitar", "--si")
	vale(t, r["ok"] == true && len(r["quitado"].([]any)) == 6 && r["queda"] == raiz, "quitar: %v", r)
	vale(t, !hay(skill) && !hay(filepath.Join(b.casa, "Desktop", carpeta+".lnk")) && !hay(filepath.Join(raiz, apuntes)), "no lo ha quitado todo")
	vale(t, !hay(menu) && leeClave(clave, "DisplayName") == "", "siguen el acceso del menú o la entrada de Windows")
	for _, f := range []string{exeApp, exeYo, "skill", `motor\python`, `motor\voz`, "LEEME.txt"} {
		vale(t, !hay(filepath.Join(raiz, f)), "no ha quitado %s", f)
	}
	vale(t, strings.Contains(lee1(ordenes), "mcp remove --scope user video-studio-777"), "MCP sin quitar")
	for _, f := range []string{`proyectos\mio\proyecto.json`, `voces\davefx.onnx`, `motor\instalado\davefx.json`, `..\.claude\skills\otra\SKILL.md`, `..\Desktop\foto.txt`} {
		vale(t, hay(filepath.Join(raiz, f)), "ha borrado %s", f)
	}
	r = b.lanza(yo, "--quitar", "--si")
	vale(t, r["ok"] == true && len(r["quitado"].([]any)) == 0, "quitar otra vez: %v", r)

	_ = os.MkdirAll(skill, 0o755) // la carpeta vacía que queda si alguien la tenía abierta no estorba
	n = len(b.s.pedidos)
	r = b.lanza(yo, "--si")
	vale(t, r["ok"] == true && lee1(filepath.Join(skill, "carpeta.txt")) == raiz, "volver a instalar: %v", r)
	for _, p := range b.s.pedidos[n:] {
		vale(t, !strings.Contains(p, "davefx"), "ha vuelto a bajar una voz que ya estaba")
	}
	vale(t, hay(filepath.Join(raiz, `motor\voz\piper\__init__.py`)), "las voces se han quedado sin motor")
}

// Con solo la aplicación de Claude para Windows no hay «claude» en el PATH: está dentro de ella.
func TestClaudeDeLaAplicacion(t *testing.T) {
	b := nuevoBanco(t)
	b.entorno()
	t.Setenv("PATH", filepath.Join(os.Getenv("SystemRoot"), "System32"))
	mira := func() string {
		i, err := nuevo(Opciones{}, &Salida{w: &bytes.Buffer{}})
		vale(t, err == nil, "%v", err)
		return i.busca("claude")
	}
	vale(t, mira() == "", "no hay ninguno y dice %q", mira())
	raro := filepath.Join(b.casa, "Juegos", "otra carpeta", "claude.exe") // un archivo cualquiera con ese nombre no vale
	pon(t, raro, "x")
	vale(t, mira() == "", "ha aceptado un claude.exe sin firmar")
	pon(t, filepath.Join(b.casa, "App", "resources", "app.asar"), "x")
	pon(t, filepath.Join(b.casa, "App", "claude.exe"), "la ventana")
	vale(t, misma(recorre([]string{b.casa}, time.Now().Add(time.Minute), func(string) bool { return true }), raro), "no lo encuentra recorriendo las carpetas")
	vale(t, recorre([]string{b.casa}, time.Now().Add(-time.Second), func(string) bool { return true }) == "", "no respeta el tiempo")
	pon(t, filepath.Join(b.casa, "AppData/Local/Microsoft/WindowsApps/claude.exe"), "la ventana")
	vale(t, mira() == "", "ha tomado la ventana de Claude por Claude Code")
	for _, d := range []string{".vscode/extensions/anthropic.claude-code-2.1.0-win32-x64/resources/native-binary", "AppData/Local/Packages/Claude_abc/LocalCache/Roaming/Claude/claude-code/2.1.1",
		"AppData/Roaming/Claude/claude-code/2.1.2/3a05", ".local/bin"} {
		f := filepath.Join(b.casa, filepath.FromSlash(d), "claude.exe")
		pon(t, f, "x")
		vale(t, misma(mira(), f), "esperaba %s y dice %s", f, mira())
	}
}

// Sin el programa de Claude, la conexión queda apuntada en sus ajustes sin perder nada de lo que hubiera.
func TestConectaSinPrograma(t *testing.T) {
	b := nuevoBanco(t)
	t.Setenv("PATH", filepath.Join(os.Getenv("SystemRoot"), "System32"))
	yo := filepath.Join(b.origen, exeYo)
	raiz := filepath.Join(b.casa, carpeta)
	cc, esc := filepath.Join(b.casa, ".claude.json"), filepath.Join(b.casa, "AppData/Roaming/Claude/claude_desktop_config.json")
	pon(t, cc, "\xef\xbb\xbf{\"grande\":12345678901234567890,\"mcpServers\":{\"otro\":{\"command\":\"a&b\"}}}")
	pon(t, esc, "{\"preferences\":{\"x\":true}}")
	r := b.lanza(yo, "--si", "--sin-voces")
	m := r["mcp"].(map[string]any)
	vale(t, r["ok"] == true && m["claude"] == "puesto" && m["claude-escritorio"] == "puesto", "resultado: %v", r)
	for _, f := range []string{cc, esc} {
		var c struct {
			McpServers map[string]struct {
				Command string
				Args    []string
			}
		}
		vale(t, leeJSON(f, &c) == nil && c.McpServers[nombre].Command == filepath.Join(raiz, "motor", "python", "python.exe") && len(c.McpServers[nombre].Args) == 1, "%s: %s", f, lee1(f))
	}
	vale(t, strings.Contains(lee1(cc), "12345678901234567890") && strings.Contains(lee1(cc), "a&b") && strings.Contains(lee1(esc), "preferences"), "ha perdido ajustes: %s", lee1(cc))
	antes := lee1(cc) + lee1(esc)
	r = b.lanza(yo, "--si", "--sin-voces")
	vale(t, len(r["cambios"].([]any)) == 0 && lee1(cc)+lee1(esc) == antes, "la segunda vez ha tocado algo: %v", r)
	r = b.lanza(yo, "--quitar", "--si")
	vale(t, r["ok"] == true && !strings.Contains(lee1(cc)+lee1(esc), nombre) && strings.Contains(lee1(cc), "a&b") && strings.Contains(lee1(esc), "preferences"), "quitar: %s %s", lee1(cc), lee1(esc))

	pon(t, esc, "{roto")
	r = b.lanza(yo, "--si", "--sin-voces")
	vale(t, r["ok"] == true && lee1(esc) == "{roto" && len(r["avisos"].([]any)) > 0, "ha tocado un archivo que no entiende: %v", r)
}

func TestNoPisaUnaSkillAjena(t *testing.T) {
	b := nuevoBanco(t)
	t.Setenv("VS777_SIN_MCP", "1")
	ajena := filepath.Join(b.casa, ".claude", "skills", nombre, "SKILL.md")
	lnk := filepath.Join(b.casa, "Desktop", carpeta+".lnk")
	pon(t, ajena, "de otra persona")
	pon(t, lnk, "otro acceso")
	r := b.lanza(filepath.Join(b.origen, exeYo), "--si", "--sin-voces")
	vale(t, r["ok"] == true && len(r["avisos"].([]any)) >= 2, "resultado: %v", r)
	vale(t, !hay(filepath.Join(b.casa, carpeta, "voces")), "ha instalado voces")
	b.lanza(filepath.Join(b.origen, exeYo), "--quitar", "--si")
	v, _ := os.ReadDir(filepath.Dir(ajena))
	vale(t, lee1(ajena) == "de otra persona" && len(v) == 1 && lee1(lnk) == "otro acceso", "ha tocado lo ajeno")
}

// La persona ya tiene la skill puesta y ejecuta el instalador que trae dentro.
func TestDesdeLaPropiaSkill(t *testing.T) {
	b := nuevoBanco(t)
	t.Setenv("VS777_SIN_MCP", "1")
	skill := filepath.Join(b.casa, ".claude", "skills", nombre)
	m, _ := archivos(filepath.Join(b.origen, "skill", nombre))
	vale(t, copiaTodo(sinPrisa, m, skill) == nil, "copia")
	yo := filepath.Join(skill, "app", exeYo)
	pon(t, yo, "instalador")
	r := b.lanza(yo, "--si")
	raiz := filepath.Join(b.casa, carpeta)
	vale(t, r["ok"] == true && lee1(filepath.Join(skill, "carpeta.txt")) == raiz && lee1(filepath.Join(raiz, exeApp)) == "app 1", "resultado: %v", r)
	r = b.lanza(yo, "--quitar", "--si")
	vale(t, r["ok"] == true && hay(filepath.Join(skill, "SKILL.md")) && !hay(filepath.Join(skill, "carpeta.txt")), "ha borrado una skill que ya estaba: %v", r)
}

func TestActualizaYNoRetrocede(t *testing.T) {
	b := nuevoBanco(t)
	t.Setenv("VS777_SIN_MCP", "1")
	yo, raiz := filepath.Join(b.origen, exeYo), filepath.Join(b.casa, carpeta)
	b.lanza(yo, "--si", "--voces", "ald")
	vale(t, hay(filepath.Join(raiz, "voces", "ald.onnx")) && !hay(filepath.Join(raiz, "voces", "davefx.onnx")), "voces equivocadas")

	b.version("0.10.0")
	pon(t, filepath.Join(b.origen, exeApp), "app 2")
	py := b.base["python"]
	py.Version, py.Archivos = "3.14.2", []Archivo{b.s.archivo("py2.zip", paquete(map[string]string{"python.exe": "py2", "python314.dll": "dll2"}))}
	b.base["python"] = py
	pon(t, filepath.Join(raiz, "motor", "python", "viejo.pyd"), "ya no hace falta")
	r := b.lanza(yo, "--si")
	vale(t, r["ok"] == true && r["version"] == "0.10.0" && len(r["cambios"].([]any)) == 4, "actualizar: %v", r)
	vale(t, lee1(filepath.Join(raiz, exeApp)) == "app 2" && lee1(filepath.Join(raiz, "motor", "python", "python.exe")) == "py2" && !hay(filepath.Join(raiz, "motor", "python", "viejo.pyd")), "no ha actualizado")
	vale(t, lee1(filepath.Join(b.casa, ".claude", "skills", nombre, "SKILL.md")) == "skill 0.10.0", "la skill de Claude sigue vieja")

	b.version("0.9.0")
	r = b.lanza(yo, "--si")
	vale(t, r["ok"] == true && r["version"] == "0.10.0", "ha vuelto atrás: %v", r)
}

func TestSiFallaDejaLoAnterior(t *testing.T) {
	b := nuevoBanco(t)
	t.Setenv("VS777_SIN_MCP", "1")
	yo, raiz := filepath.Join(b.origen, exeYo), filepath.Join(b.casa, carpeta)
	b.lanza(yo, "--si")
	py := b.base["python"]
	bueno := b.s.archivo("py3.zip", paquete(map[string]string{"python.exe": "py3", "python314.dll": "dll3"}))
	malo := bueno
	malo.SHA256 = sha([]byte("no es este"))
	py.Version, py.Archivos = "3.14.3", []Archivo{malo}
	b.base["python"] = py
	r := b.lanza(yo, "--si")
	vale(t, r["ok"] == false && r["codigo"] == 1.0 && strings.Contains(r["error"].(string), "huella") && r["que_hacer"] != "", "resultado: %v", r)
	vale(t, lee1(filepath.Join(raiz, "motor", "python", "python.exe")) == "py", "ha perdido el motor que funcionaba")

	delete(b.s.datos, "/ald.onnx") // una voz que falla no impide lo demás
	py.Archivos = []Archivo{bueno}
	b.base["python"] = py
	r = b.lanza(yo, "--si", "--voces", "ald")
	vale(t, r["ok"] == false && lee1(filepath.Join(raiz, "motor", "python", "python.exe")) == "py3" && r["aplicacion"] != nil, "resultado: %v", r)
}

func TestDestino(t *testing.T) {
	b := nuevoBanco(t)
	t.Setenv("VS777_SIN_MCP", "1")
	d := t.TempDir()
	pon(t, filepath.Join(d, "mis cosas.txt"), "hola")
	r := b.lanza(filepath.Join(b.origen, exeYo), "--destino", d) // carpeta con otras cosas: se hace una dentro
	vale(t, r["carpeta"] == filepath.Join(d, carpeta), "carpeta: %v", r["carpeta"])
	r = b.lanza(filepath.Join(b.origen, "skill", nombre, "app", exeYo), "--destino", filepath.Join(b.origen, "skill", nombre, "aqui"))
	vale(t, r["codigo"] == 2.0, "se ha dejado instalar dentro de la skill: %v", r)
	r = b.lanza(filepath.Join(b.origen, exeYo), "--voces", "pepito")
	vale(t, r["codigo"] == 2.0, "voz que no existe: %v", r)
	r = b.lanza(filepath.Join(t.TempDir(), exeYo), "--si")
	vale(t, r["codigo"] == 1.0 && strings.Contains(r["que_hacer"].(string), "descomprímelo"), "instalador suelto: %v", r)

	// Si ya está todo en la carpeta de origen, se copia sin descargar.
	b.lanza(filepath.Join(b.origen, exeYo), "--si", "--destino", b.origen)
	b.s.pedidos = nil
	r = b.lanza(filepath.Join(b.origen, exeYo), "--si", "--destino", filepath.Join(d, "copia"))
	vale(t, r["ok"] == true && len(b.s.pedidos) == 0 && lee1(filepath.Join(d, "copia", "voces", "davefx.onnx")) == "voz", "copia: %v %v", r, b.s.pedidos)
	r = b.lanza(filepath.Join(b.origen, exeYo))
	vale(t, r["carpeta"] == b.origen, "la carpeta completa se usa donde está: %v", r["carpeta"])
}

func TestOpciones(t *testing.T) {
	o, err := lee([]string{"--si", "--voces=davefx, ald,ald", "--destino", `D:\Mi carpeta`})
	vale(t, err == nil && o.si && len(o.voces) == 2 && o.destino == `D:\Mi carpeta`, "%v %v", o, err)
	for _, a := range [][]string{{"--nada"}, {"--destino"}, {"--voces", "--si"}, {"--sin-voces", "--voces", "ald"}, {"suelto"}, {"--si=no"}, {"--uso"}, {"--nivel="}} {
		_, err := lee(a)
		vale(t, err != nil, "%v se ha aceptado", a)
	}
	vale(t, masNueva("0.10.0", "0.9.9") && !masNueva("0.3.0", "0.3.0") && !masNueva("", "0.1"), "comparación de versiones")
	vale(t, perfilRAM(3900) == "4gb" && perfilRAM(8000) == "8gb" && perfilRAM(16000) == "16gb" && perfilRAM(32000) == "32gb", "perfiles")
}

func TestMotorOficial(t *testing.T) {
	var m map[string]Recurso
	vale(t, json.Unmarshal(motorJSON, &m) == nil && len(m) == 2, "motor.json no se lee")
	for id, r := range m {
		vale(t, r.Tipo == "base" && r.Version != "" && len(r.Necesita) > 0 && r.Licencia != "", "%s incompleto", id)
		for _, a := range r.Archivos {
			_, err := hex.DecodeString(a.SHA256)
			vale(t, strings.HasPrefix(a.URL, "https://") && a.Bytes > 0 && len(a.SHA256) == 64 && err == nil && strings.HasSuffix(a.URL, a.Nombre), "%s: ficha no válida", a.Nombre)
		}
	}
}

// Con VS777_RED=1 pregunta a los servidores oficiales si cada archivo sigue ahí y mide lo apuntado, sin bajarlo.
// Solo descarga de verdad los que pesan menos de 200 KB.
func TestServidoresOficiales(t *testing.T) {
	if os.Getenv("VS777_RED") != "1" {
		t.Skip("sin VS777_RED=1 no se usa internet")
	}
	var base, voces map[string]Recurso
	vale(t, json.Unmarshal(motorJSON, &base) == nil && leeJSON(filepath.Join("..", "recursos.json"), &voces) == nil, "listas")
	d := &Descargador{ctx: context.Background(), cli: clienteSeguro(), dir: t.TempDir(), sal: &Salida{w: io.Discard}, espera: func(n int) time.Duration { return time.Second }, va: map[string]int64{}}
	for _, m := range []map[string]Recurso{base, voces} {
		for id, r := range m {
			for _, a := range r.Archivos {
				q, _ := http.NewRequest("HEAD", a.URL, nil)
				q.Header.Set("User-Agent", nombre)
				q.Header.Set("Accept-Encoding", "identity")
				w, err := d.cli.Do(q)
				if err != nil {
					t.Errorf("%s: %v", a.Nombre, err)
					continue
				}
				w.Body.Close()
				if w.StatusCode != 200 || w.ContentLength != a.Bytes {
					t.Errorf("%s: responde %d y mide %d, no %d", a.Nombre, w.StatusCode, w.ContentLength, a.Bytes)
				}
				if a.Bytes < 200000 {
					_, err = d.baja(a)
				}
				t.Logf("%-10s %-45s %10d %s descargado=%v error=%v", id, a.Nombre, w.ContentLength, w.Request.URL.Host, a.Bytes < 200000, err)
				if err != nil {
					t.Error(err)
				}
			}
		}
	}
}

// Descargado él solo, el instalador saca de sí mismo la skill y la aplicación.
func TestSacaDeSiLoQueLlevaDetras(t *testing.T) {
	d := t.TempDir()
	t.Setenv("TMP", d)
	t.Setenv("TEMP", d)
	s := nombre + "/"
	exe := filepath.Join(d, exeYo)
	pon(t, exe, "MZ programa"+string(paquete(map[string]string{s + "SKILL.md": "skill", s + "scripts/vs777.py": "py", s + "assets/recursos.json": "{}", s + "app/" + exeApp: "app"})))
	o := sacaDeSi(exe)
	vale(t, esSkill(o.skill) && lee1(o.app) == "app" && o.carpeta == "", "no saca lo que lleva dentro: %+v", o)
	b, _ := os.ReadFile(exe) // una firma de Windows se añade detrás del paquete
	pon(t, exe, string(b)+strings.Repeat("\x30\x82", 6000))
	vale(t, esSkill(sacaDeSi(exe).skill), "firmado, no encuentra lo que lleva dentro")
	pon(t, exe, "MZ programa")
	vale(t, sacaDeSi(exe) == Origen{}, "inventa un origen")
	pon(t, exe, "MZ"+string(paquete(map[string]string{"../fuera.txt": "x"})))
	vale(t, sacaDeSi(exe) == Origen{} && !hay(filepath.Join(filepath.Dir(d), "fuera.txt")), "acepta rutas peligrosas")
}
