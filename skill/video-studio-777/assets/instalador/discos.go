package main

import (
	"fmt"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"syscall"
	"time"
	"unsafe"
)

// Disco es una unidad fija del equipo. Interno es falso en los USB que Windows presenta como fijos y en los que no contestan.
type Disco struct {
	Letra       string `json:"letra"`
	Nombre      string `json:"nombre"`
	Libre       int64  `json:"libre"`
	Total       int64  `json:"total"`
	Tipo        string `json:"tipo,omitempty"` // SSD o disco duro, si Windows lo dice
	Interno     bool   `json:"interno"`
	Persona     bool   `json:"de_la_persona"` // donde está su carpeta de usuario
	Recomendado bool   `json:"recomendado"`
	Propone     string `json:"carpeta"`
}

const (
	gb          = 1 << 30
	leSobra     = 10 * gb // con esto libre después de instalar, el disco de la persona es buena idea
	pocoParaVer = 5 * gb  // con menos, editar vídeo se queda sin sitio enseguida
)

var discosVistos struct {
	sync.Mutex
	v []Disco
	t time.Time
}

// discosFijos pregunta a Windows por las unidades fijas. Se recuerda unos segundos: algunos discos tardan en despertar.
func discosFijos() []Disco {
	discosVistos.Lock()
	defer discosVistos.Unlock()
	if time.Since(discosVistos.t) < 20*time.Second {
		return slices.Clone(discosVistos.v)
	}
	var v []Disco
	letras := krn.llama("GetLogicalDrives")
	for k := range 26 {
		l := string(rune('A'+k)) + ":"
		if letras>>k&1 == 0 || krn.llama("GetDriveTypeW", uintptr(unsafe.Pointer(w16(l+`\`)))) != 3 {
			continue
		}
		destino := make([]uint16, 600) // las letras que solo son un atajo a otra carpeta no cuentan
		krn.llama("QueryDosDeviceW", uintptr(unsafe.Pointer(w16(l))), uintptr(unsafe.Pointer(&destino[0])), 600)
		if strings.HasPrefix(syscall.UTF16ToString(destino), `\??\`) {
			continue
		}
		d := Disco{Letra: l}
		var paraMi, total, libre uint64
		krn.llama("GetDiskFreeSpaceExW", uintptr(unsafe.Pointer(w16(l+`\`))), uintptr(unsafe.Pointer(&paraMi)), uintptr(unsafe.Pointer(&total)), uintptr(unsafe.Pointer(&libre)))
		if total == 0 {
			continue
		}
		n := make([]uint16, 300)
		krn.llama("GetVolumeInformationW", uintptr(unsafe.Pointer(w16(l+`\`))), uintptr(unsafe.Pointer(&n[0])), 300, 0, 0, 0, 0, 0)
		d.Libre, d.Total, d.Nombre = int64(paraMi), int64(total), si(syscall.UTF16ToString(n), "Disco local")
		d.Tipo, d.Interno = claseDeDisco(l)
		v = append(v, d)
	}
	discosVistos.v, discosVistos.t = v, time.Now()
	return slices.Clone(v)
}

// claseDeDisco pregunta al propio disco si es SSD y cómo está conectado. No hace falta ser administrador: no lee datos.
func claseDeDisco(letra string) (tipo string, interno bool) {
	h, err := syscall.CreateFile(w16(`\\.\`+letra), 0, syscall.FILE_SHARE_READ|syscall.FILE_SHARE_WRITE, nil, syscall.OPEN_EXISTING, 0, 0)
	if err != nil {
		return "", false
	}
	defer syscall.CloseHandle(h)
	pide := func(que uint32, r []byte) bool {
		q := [3]uint32{que, 0, 0}
		var n uint32
		return syscall.DeviceIoControl(h, 0x2D1400, (*byte)(unsafe.Pointer(&q)), 12, &r[0], uint32(len(r)), &n, nil) == nil && n >= 9
	}
	b := make([]byte, 1024)
	if pide(7, b) { // si al disco le cuesta moverse a buscar, es de platos
		tipo = "SSD"
		if b[8] != 0 {
			tipo = "disco duro"
		}
	}
	clear(b)
	if pide(0, b) {
		bus := b[28]
		interno = b[10] == 0 && slices.Contains([]byte{1, 2, 3, 8, 0x0A, 0x0B, 0x0E, 0x10, 0x11, 0x12}, bus) // IDE, SATA, RAID, NVMe…: ni USB ni tarjetas
	}
	return tipo, interno
}

// discosPara ordena los discos y marca el recomendado, con el porqué en una frase.
func (i *Instalador) discosPara(necesita int64) (v []Disco, porque string) {
	v = i.discos()
	suyo, mejor := -1, -1
	for k := range v {
		d := &v[k]
		d.Persona = strings.EqualFold(d.Letra, filepath.VolumeName(i.perfil))
		d.Propone = d.Letra + `\` + carpeta
		if d.Persona {
			d.Propone = filepath.Join(i.perfil, carpeta)
			suyo = k
		}
		if d.Interno && (mejor < 0 || d.Libre > v[mejor].Libre) {
			mejor = k
		}
	}
	elige := suyo
	switch {
	case suyo < 0 && mejor < 0:
		return v, ""
	case suyo >= 0 && (v[suyo].Libre-necesita >= leSobra || mejor < 0 || mejor == suyo || v[mejor].Libre-necesita < pocoParaVer):
		porque = "Es el disco donde ya están tus cosas y le sobra sitio."
		if v[suyo].Libre-necesita < leSobra {
			porque = "Es el mejor disco interno de este PC, aunque va justo de sitio."
		}
	default:
		elige = mejor
		porque = "Es el disco interno con más espacio libre"
		if suyo >= 0 {
			porque += ": " + v[suyo].Letra + " va justo"
		}
		porque += "."
	}
	v[elige].Recomendado = true
	slices.SortStableFunc(v, func(a, b Disco) int {
		if a.Recomendado != b.Recomendado {
			return map[bool]int{true: -1, false: 1}[a.Recomendado]
		}
		return strings.Compare(a.Letra, b.Letra)
	})
	return v, porque
}

// avisoDelSitio dice lo que conviene saber de una carpeta elegida a mano; no impide seguir.
func (i *Instalador) avisoDelSitio(d string, necesita int64) string {
	l := filepath.VolumeName(d)
	tipo := krn.llama("GetDriveTypeW", uintptr(unsafe.Pointer(w16(l+`\`))))
	k := slices.IndexFunc(i.discos(), func(x Disco) bool { return strings.EqualFold(x.Letra, l) })
	switch {
	case strings.HasPrefix(l, `\\`) || tipo == 4:
		return "Es una carpeta de red: editar irá a saltos y sin conexión no se abrirá. Mejor un disco de este PC."
	case tipo == 5:
		return "Es un lector de discos: ahí no se puede instalar."
	case tipo == 2 || k >= 0 && !i.discos()[k].Interno && !strings.EqualFold(l, filepath.VolumeName(i.perfil)):
		return "Parece un disco externo o de la nube: si se desconecta, la aplicación deja de funcionar. Mejor un disco interno."
	}
	if k >= 0 {
		if q := i.discos()[k].Libre - necesita; q < pocoParaVer {
			return fmt.Sprintf("En %s quedarían %s libres. Editar vídeo necesita sitio: con menos de 5 GB se llena enseguida.", l, gib(max(0, q)))
		}
	}
	return ""
}
