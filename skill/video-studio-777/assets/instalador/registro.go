package main

import (
	"errors"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

const (
	firma     = "! Yzzzzz"
	gracias   = "¡Gracias por instalar Video Studio 777!"
	claveReal = `Software\Microsoft\Windows\CurrentVersion\Uninstall\VideoStudio777`
)

var adv = syscall.NewLazyDLL("advapi32.dll")

// claveDe dice dónde apuntarse en el registro de esta persona. En las pruebas, en otra clave o en ninguna.
func claveDe(pedida string, prueba bool) string {
	switch {
	case strings.HasPrefix(pedida, `Software\`) && len(pedida) > 12:
		return pedida
	case pedida != "" || prueba:
		return ""
	}
	return claveReal
}

func leeClave(clave, valor string) string {
	c, e1 := syscall.UTF16PtrFromString(clave)
	v, e2 := syscall.UTF16PtrFromString(valor)
	var h syscall.Handle
	if clave == "" || e1 != nil || e2 != nil || syscall.RegOpenKeyEx(syscall.HKEY_CURRENT_USER, c, 0, syscall.KEY_READ, &h) != nil {
		return ""
	}
	defer syscall.RegCloseKey(h)
	buf := make([]uint16, 2048)
	var tipo uint32
	n := uint32(len(buf)*2 - 2)
	if syscall.RegQueryValueEx(h, v, nil, &tipo, (*byte)(unsafe.Pointer(&buf[0])), &n) != nil || tipo != syscall.REG_SZ {
		return ""
	}
	return syscall.UTF16ToString(buf)
}

// escribeClave guarda textos y números en una clave de la persona; no hace falta ser administrador.
func escribeClave(clave string, valores map[string]any) error {
	c, err := syscall.UTF16PtrFromString(clave)
	if err != nil {
		return err
	}
	var h syscall.Handle
	if r, _, _ := adv.NewProc("RegCreateKeyExW").Call(uintptr(syscall.HKEY_CURRENT_USER), uintptr(unsafe.Pointer(c)), 0, 0, 0, syscall.KEY_WRITE, 0, uintptr(unsafe.Pointer(&h)), 0); r != 0 {
		return syscall.Errno(r)
	}
	defer syscall.RegCloseKey(h)
	pon := adv.NewProc("RegSetValueExW")
	for k, x := range valores {
		n, err := syscall.UTF16PtrFromString(k)
		if err != nil {
			return err
		}
		var r uintptr
		switch x := x.(type) {
		case string:
			u, err := syscall.UTF16FromString(x)
			if err != nil {
				return err
			}
			r, _, _ = pon.Call(uintptr(h), uintptr(unsafe.Pointer(n)), 0, syscall.REG_SZ, uintptr(unsafe.Pointer(&u[0])), uintptr(len(u)*2))
		case uint32:
			r, _, _ = pon.Call(uintptr(h), uintptr(unsafe.Pointer(n)), 0, syscall.REG_DWORD, uintptr(unsafe.Pointer(&x)), 4)
		}
		if r != 0 {
			return syscall.Errno(r)
		}
	}
	return nil
}

// borraClave quita solo esa clave. Si tuviera otras dentro, Windows se niega: así un error no se lleva nada más.
func borraClave(clave string) error {
	c, err := syscall.UTF16PtrFromString(clave)
	if err != nil || clave == "" {
		return err
	}
	if r, _, _ := adv.NewProc("RegDeleteKeyW").Call(uintptr(syscall.HKEY_CURRENT_USER), uintptr(unsafe.Pointer(c))); r != 0 && !errors.Is(syscall.Errno(r), os.ErrNotExist) {
		return syscall.Errno(r)
	}
	return nil
}

// pesa suma lo que ocupa una carpeta, sin seguir enlaces.
func pesa(dir string, fuera ...string) (n int64) {
	m, _ := archivos(dir, fuera...)
	for _, f := range m {
		n += max(0, tam(f))
	}
	return n
}

// enWindows apunta la aplicación en «Aplicaciones instaladas», para poder quitarla como cualquier otra.
func (i *Instalador) enWindows() {
	if i.clave == "" {
		return
	}
	yo := filepath.Join(i.raiz, exeYo)
	quita := `"` + yo + `" --quitar --ventana --destino "` + i.raiz + `"`
	v := map[string]any{"DisplayName": carpeta, "DisplayVersion": versionDe(filepath.Join(i.raiz, "skill", nombre)), "Publisher": firma, "DisplayIcon": filepath.Join(i.raiz, exeApp) + ",0",
		"InstallLocation": i.raiz, "UninstallString": quita, "QuietUninstallString": `"` + yo + `" --quitar --si --destino "` + i.raiz + `"`,
		"EstimatedSize": uint32(pesa(i.raiz, "proyectos") >> 10), "NoModify": uint32(1), "NoRepair": uint32(1)}
	nueva := leeClave(i.clave, "InstallLocation") != i.raiz
	if err := escribeClave(i.clave, v); err != nil {
		i.sal.aviso("No he podido apuntarme en «Aplicaciones instaladas»: " + err.Error())
		return
	}
	if i.ap.Clave = i.clave; nueva {
		i.cambiado("Entrada en «Aplicaciones instaladas»")
	}
}

// enUso dice si un programa está abierto: Windows no deja escribir en él.
func enUso(exe string) bool {
	f, err := os.OpenFile(exe, os.O_RDWR, 0)
	if err == nil {
		f.Close()
	}
	return errors.Is(err, syscall.Errno(32))
}

// datos cuenta lo que hizo la persona y vive en la carpeta: se conserva siempre, salvo que pida borrarlo.
func (i *Instalador) datos() (proyectos int, bytes int64) {
	v, _ := filepath.Glob(filepath.Join(i.raiz, "proyectos", "*", "proyecto.json"))
	for _, d := range carpetasPersona {
		bytes += pesa(filepath.Join(i.raiz, d))
	}
	return len(v), bytes
}

var carpetasPersona = []string{"proyectos", "voces", "perfiles"}

// queQuita lista lo que puso el instalador, con palabras de persona.
func (i *Instalador) queQuita() (v []string) {
	n := i.ap
	if n.Programa {
		v = append(v, "la aplicación y su motor")
	}
	if n.Skill != "" {
		v = append(v, "la skill de Claude Code")
	}
	for _, x := range ias {
		if n.MCP[x.id] != "" {
			v = append(v, "la conexión MCP con "+x.nombre)
		}
	}
	for _, f := range n.Archivos {
		v = append(v, "la conexión de "+filepath.Base(f))
	}
	if n.Acceso != "" {
		v = append(v, "el acceso directo del Escritorio")
	}
	if n.Inicio != "" {
		v = append(v, "el acceso del menú Inicio")
	}
	if n.Clave != "" {
		v = append(v, "la entrada en «Aplicaciones instaladas»")
	}
	return v
}

// quita es el modo de texto: enseña la lista, espera el sí y desinstala.
func (i *Instalador) quita() error {
	lista := i.queQuita()
	i.res["quitado"], i.res["queda"] = []string{}, i.raiz
	if len(lista) == 0 {
		i.sal.texto("\nNo hay nada puesto por este instalador desde %s", i.raiz)
		return nil
	}
	i.sal.titulo("Quitar")
	for _, x := range lista {
		i.sal.texto("  · %s", x)
	}
	n, b := i.datos()
	i.sal.texto("  Se quedan %s, las voces y los estilos: %s en %s", cuantos(n), mb(b), i.raiz)
	i.sal.linea("quitar", map[string]any{"lista": lista, "se_queda": carpetasPersona, "proyectos": n, "bytes": b, "carpeta": i.raiz})
	if !i.op.si && (i.op.json || !i.afirma("¿Lo quito?")) {
		return i.sinPermiso("no he quitado nada")
	}
	if err := i.desinstala(false); err != nil {
		return err
	}
	i.sal.texto("\nTus proyectos, las voces y los estilos siguen en %s", i.raiz)
	i.sal.texto("Para borrarlo todo, guarda lo que quieras y borra esa carpeta a mano.")
	return nil
}

// desinstala deshace lo apuntado y nada más. Los proyectos, las voces y los estilos solo se borran si la persona lo pide.
func (i *Instalador) desinstala(conDatos bool) error {
	n := i.ap
	if n.Programa && enUso(filepath.Join(i.raiz, exeApp)) {
		return fallo{"Video Studio 777 está abierto", "Ciérralo y vuelve a intentarlo.", 1}
	}
	i.res["queda"] = i.raiz
	quitado := []string{}
	va := func(t string) {
		quitado = append(quitado, t)
		i.sal.hecho("Quitado: " + t)
		_ = i.apunta()
	}
	for _, x := range ias {
		exe := n.MCP[x.id]
		if exe == "" || i.sinMCP {
			continue
		}
		if i.registrado(exe, x.ver) { // si ahora apunta a otro sitio, ya no es la nuestra
			if r, err := i.ejecuta(60e9, exe, x.quita...); err != nil {
				i.fallos = append(i.fallos, x.nombre+": "+ultima(r, err))
				continue
			}
			delete(i.ap.MCP, x.id)
			va("la conexión MCP con " + x.nombre)
		} else {
			i.sal.aviso("La conexión con " + x.nombre + " ya no es la de esta carpeta: no la he tocado.")
		}
		delete(i.ap.MCP, x.id)
	}
	if !i.sinMCP {
		quedan := []string{}
		for _, f := range n.Archivos {
			si, err := i.quitaConexion(f)
			if err != nil {
				i.fallos = append(i.fallos, f+": "+err.Error())
				quedan = append(quedan, f)
			} else if si {
				va("la conexión de " + filepath.Base(f))
			}
		}
		i.ap.Archivos = quedan
	}
	for _, a := range []struct {
		nota *string
		que  string
	}{{&i.ap.Acceso, "el acceso directo del Escritorio"}, {&i.ap.Inicio, "el acceso del menú Inicio"}} {
		f := *a.nota
		if f == "" || !atajoTiene(f, i.raiz) || !strings.EqualFold(filepath.Base(f), carpeta+".lnk") {
			*a.nota = ""
			continue
		}
		if err := os.Remove(f); err != nil {
			i.fallos = append(i.fallos, a.que+": "+err.Error())
			continue
		}
		*a.nota = ""
		va(a.que)
	}
	if n.Skill != "" {
		if err := i.quitaSkill(n.SkillYaEstaba); err != nil {
			i.fallos = append(i.fallos, "skill: "+err.Error())
		} else {
			i.ap.Skill, i.ap.SkillYaEstaba = "", false
			va("la skill de Claude Code")
		}
	}
	if conDatos && n.Programa {
		for _, d := range carpetasPersona {
			if err := os.RemoveAll(filepath.Join(i.raiz, d)); err != nil {
				i.fallos = append(i.fallos, d+": "+err.Error())
			}
		}
		quitado = append(quitado, "tus proyectos, voces y estilos")
	}
	if n.Programa {
		if resto := i.quitaPrograma(); resto > 0 {
			i.sal.aviso("Algunos archivos del motor están en uso y siguen en la carpeta. Cierra tu IA y bórralos cuando quieras.")
		}
		quitado = append(quitado, "la aplicación y su motor")
		i.sal.hecho("Quitado: la aplicación y su motor")
	}
	if n.Clave != "" && n.Clave == i.clave && strings.EqualFold(leeClave(n.Clave, "InstallLocation"), i.raiz) {
		if err := borraClave(n.Clave); err != nil {
			i.fallos = append(i.fallos, "entrada en «Aplicaciones instaladas»: "+err.Error())
		} else {
			quitado = append(quitado, "la entrada en «Aplicaciones instaladas»")
		}
	}
	i.res["quitado"] = quitado
	if len(i.fallos) == 0 {
		_ = os.Remove(filepath.Join(i.raiz, apuntes))
	}
	_ = os.Remove(i.raiz) // solo si se ha quedado vacía
	if !hay(i.raiz) {
		i.res["queda"] = ""
	}
	return nil
}

// quitaPrograma borra los archivos que copió el instalador, por su nombre. Devuelve cuántos no se han podido borrar.
func (i *Instalador) quitaPrograma() (resto int) {
	fuera := []string{exeApp, "LEEME.txt", "Instalar en Claude.cmd", "Quitar de Claude.cmd", "VideoStudio777.mcpb", filepath.Join("skill", nombre)}
	if hay(filepath.Join(i.raiz, "voces")) { // las voces se quedan, y con ellas su apunte: al reinstalar no se bajan otra vez
		for _, id := range []string{"python", "ffmpeg", "motor-voz", "subtitulos"} {
			fuera = append(fuera, filepath.Join("motor", "instalado", id+".json"))
		}
		v, _ := os.ReadDir(filepath.Join(i.raiz, "motor"))
		for _, d := range v {
			if d.Name() != "instalado" {
				fuera = append(fuera, filepath.Join("motor", d.Name()))
			}
		}
	} else {
		fuera = append(fuera, "motor")
	}
	if dentro(i.yo, i.raiz) {
		i.sal.aviso("Este instalador sigue en la carpeta: no puede borrarse a sí mismo mientras trabaja.")
	} else {
		fuera = append(fuera, exeYo)
	}
	for _, x := range fuera {
		p := filepath.Join(i.raiz, x)
		if os.RemoveAll(p) != nil {
			m, _ := archivos(p)
			resto += max(1, len(m))
		}
	}
	i.limpia()
	for _, d := range []string{"skill", filepath.Join("motor", "instalado"), "motor"} {
		_ = os.Remove(filepath.Join(i.raiz, d))
	}
	return resto
}
