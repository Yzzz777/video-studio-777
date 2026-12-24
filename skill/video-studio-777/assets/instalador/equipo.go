package main

import (
	"bytes"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"syscall"
	"unsafe"
)

var (
	k32   = syscall.NewLazyDLL("kernel32.dll")
	ntdll = syscall.NewLazyDLL("ntdll.dll")
	sh32  = syscall.NewLazyDLL("shell32.dll")
	ole   = syscall.NewLazyDLL("ole32.dll")
)

type Equipo struct {
	Windows    string            `json:"windows"`
	Compatible bool              `json:"compatible"`
	RAM        int64             `json:"ram_mb"`
	Libre      int64             `json:"ram_libre_mb"`
	Perfil     string            `json:"perfil"`
	Disco      int64             `json:"disco_libre_mb"`
	Navegador  string            `json:"navegador"`
	VisualC    bool              `json:"visual_c"`
	IA         map[string]string `json:"ia"`
}

// mira comprueba el equipo. No cambia nada.
func (i *Instalador) mira(carpeta string) Equipo {
	var v struct {
		size, mayor, menor, build, plataforma uint32
		csd                                   [128]uint16
	}
	v.size = uint32(unsafe.Sizeof(v))
	_, _, _ = ntdll.NewProc("RtlGetVersion").Call(uintptr(unsafe.Pointer(&v)))
	n := v.mayor
	if v.build >= 22000 {
		n = 11
	}
	e := Equipo{Windows: fmt.Sprintf("Windows %d de 64 bits (compilación %d)", n, v.build), Compatible: v.mayor >= 10, IA: map[string]string{}}
	if p := k32.NewProc("IsWow64Process2"); p.Find() == nil {
		var proceso, nativa uint16
		yo, _ := syscall.GetCurrentProcess()
		_, _, _ = p.Call(uintptr(yo), uintptr(unsafe.Pointer(&proceso)), uintptr(unsafe.Pointer(&nativa)))
		if nativa == 0xAA64 {
			e.Windows += " con procesador ARM"
		}
	}
	var m struct {
		size, carga                      uint32
		total, libre, a, b, c, d, extend uint64
	}
	m.size = uint32(unsafe.Sizeof(m))
	_, _, _ = k32.NewProc("GlobalMemoryStatusEx").Call(uintptr(unsafe.Pointer(&m)))
	e.RAM, e.Libre, e.Perfil = int64(m.total>>20), int64(m.libre>>20), perfilRAM(int64(m.total>>20))
	for !esDir(carpeta) && filepath.Dir(carpeta) != carpeta {
		carpeta = filepath.Dir(carpeta)
	}
	var libre uint64
	if p, err := syscall.UTF16PtrFromString(carpeta); err == nil {
		_, _, _ = k32.NewProc("GetDiskFreeSpaceExW").Call(uintptr(unsafe.Pointer(p)), uintptr(unsafe.Pointer(&libre)), 0, 0)
	}
	e.Disco = int64(libre >> 20)
	for _, n := range [][2]string{{"Chrome", `Google\Chrome\Application\chrome.exe`}, {"Edge", `Microsoft\Edge\Application\msedge.exe`}} {
		for _, d := range []string{os.Getenv("ProgramFiles"), os.Getenv("ProgramFiles(x86)"), os.Getenv("LOCALAPPDATA")} {
			if e.Navegador == "" && d != "" && tam(filepath.Join(d, n[1])) > 0 {
				e.Navegador = n[0]
			}
		}
	}
	e.VisualC = true
	for _, f := range []string{"msvcp140.dll", "msvcp140_1.dll", "vcomp140.dll"} {
		e.VisualC = e.VisualC && tam(filepath.Join(os.Getenv("SystemRoot"), "System32", f)) > 0
	}
	for _, x := range ias {
		if r := i.busca(x.id); r != "" {
			e.IA[x.id] = r
		}
	}
	return e
}

// perfilRAM usa los mismos límites que el motor (hw.py): Windows se reserva parte de la memoria.
func perfilRAM(total int64) string {
	switch {
	case total < 6000:
		return "4gb"
	case total < 12000:
		return "8gb"
	case total < 24000:
		return "16gb"
	}
	return "32gb"
}

// busca un programa en el PATH y en las carpetas donde suelen instalarse las IA.
func (i *Instalador) busca(exe string) string {
	if p, err := exec.LookPath(exe); err == nil && !strings.Contains(strings.ToLower(p), "\\windowsapps\\") { // ahí está la ventana de Claude, no Claude Code
		return p
	}
	for _, d := range i.sitios() {
		for _, x := range []string{".exe", ".cmd"} {
			if p := filepath.Join(d, exe+x); tam(p) >= 0 {
				return p
			}
		}
	}
	if exe == "claude" {
		if p := i.claudeDentro(); p != "" {
			return p
		}
		return i.claudeAFondo()
	}
	return ""
}

func activaColores(f *os.File) bool {
	var modo uint32
	h := syscall.Handle(f.Fd())
	if syscall.GetConsoleMode(h, &modo) != nil {
		return false
	}
	r, _, _ := k32.NewProc("SetConsoleMode").Call(uintptr(h), uintptr(modo|4))
	return r != 0 && os.Getenv("NO_COLOR") == ""
}

// recogida dice si alguien recibe lo que se escribe: un archivo, una tubería o una consola ya conectada.
func recogida(f *os.File) bool {
	t, err := syscall.GetFileType(syscall.Handle(f.Fd()))
	return err == nil && t != syscall.FILE_TYPE_UNKNOWN
}

// consola conecta con la consola desde la que se ha llamado: este programa es de ventana y no trae una propia.
func consola() {
	if recogida(os.Stdout) {
		return
	}
	if r, _, _ := k32.NewProc("AttachConsole").Call(^uintptr(0)); r == 0 {
		return
	}
	if f, err := os.OpenFile("CONOUT$", os.O_RDWR, 0); err == nil {
		os.Stdout, os.Stderr = f, f
		fmt.Fprintln(f)
	}
	if f, err := os.OpenFile("CONIN$", os.O_RDWR, 0); err == nil {
		os.Stdin = f
	}
}

// unicoAbierto evita que dos instaladores trabajen a la vez. Windows lo suelta solo al cerrar.
func unicoAbierto() bool {
	n, _ := syscall.UTF16PtrFromString(`Local\VideoStudio777Instalador`)
	h, _, err := k32.NewProc("CreateMutexW").Call(0, 0, uintptr(unsafe.Pointer(n)))
	if errors.Is(err, syscall.ERROR_ALREADY_EXISTS) {
		_ = syscall.CloseHandle(syscall.Handle(h))
		return false
	}
	mutex = syscall.Handle(h)
	return true
}

var mutex syscall.Handle

func cierraMutex() { _ = syscall.CloseHandle(mutex); mutex = 0 }

var (
	esEscritorio = syscall.GUID{Data1: 0xB4BFCC3A, Data2: 0xDB2C, Data3: 0x424C, Data4: [8]byte{0xB0, 0x29, 0x7F, 0xE9, 0x9A, 0x87, 0xC6, 0x41}}
	esMenuInicio = syscall.GUID{Data1: 0xA77F5D77, Data2: 0x2E2B, Data3: 0x44C3, Data4: [8]byte{0xA6, 0xA2, 0xAB, 0xA6, 0x01, 0x05, 0x4A, 0x51}}
)

// carpetaDeWindows pregunta dónde está de verdad el Escritorio o el menú Inicio: pueden estar en OneDrive o en otro disco.
func carpetaDeWindows(id syscall.GUID) (string, error) {
	var p *uint16
	r, _, _ := sh32.NewProc("SHGetKnownFolderPath").Call(uintptr(unsafe.Pointer(&id)), 0, 0, uintptr(unsafe.Pointer(&p)))
	if r != 0 || p == nil {
		return "", fmt.Errorf("Windows no dice dónde está")
	}
	defer func() { _, _, _ = ole.NewProc("CoTaskMemFree").Call(uintptr(unsafe.Pointer(p))) }()
	return deUTF16(p), nil
}

func deUTF16(p *uint16) string {
	var u []uint16
	for q := p; q != nil && *q != 0; q = (*uint16)(unsafe.Add(unsafe.Pointer(q), 2)) {
		u = append(u, *q)
	}
	return syscall.UTF16ToString(u)
}

type com struct{ vt *[24]uintptr }

//go:uintptrescapes
func (c *com) llama(n int, a ...uintptr) error {
	r, _, _ := syscall.SyscallN(c.vt[n], append([]uintptr{uintptr(unsafe.Pointer(c))}, a...)...)
	if int32(r) < 0 {
		return fmt.Errorf("Windows responde 0x%08x", uint32(r))
	}
	return nil
}

// atajo crea un acceso directo (.lnk) con las funciones de Windows, sin pasar por scripts.
func atajo(ruta, programa, carpeta, texto string) error {
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	if r, _, _ := ole.NewProc("CoInitializeEx").Call(0, 2); int32(r) >= 0 {
		defer func() { _, _, _ = ole.NewProc("CoUninitialize").Call() }()
	}
	clase := syscall.GUID{Data1: 0x00021401, Data4: [8]byte{0xC0, 0, 0, 0, 0, 0, 0, 0x46}}
	enlace := syscall.GUID{Data1: 0x000214F9, Data4: [8]byte{0xC0, 0, 0, 0, 0, 0, 0, 0x46}}
	archivo := syscall.GUID{Data1: 0x0000010B, Data4: [8]byte{0xC0, 0, 0, 0, 0, 0, 0, 0x46}}
	var l, f *com
	r, _, _ := ole.NewProc("CoCreateInstance").Call(uintptr(unsafe.Pointer(&clase)), 0, 1, uintptr(unsafe.Pointer(&enlace)), uintptr(unsafe.Pointer(&l)))
	if int32(r) < 0 || l == nil {
		return fmt.Errorf("Windows responde 0x%08x", uint32(r))
	}
	defer func() { _ = l.llama(2) }()
	for _, x := range []struct {
		n int
		t string
	}{{20, programa}, {9, carpeta}, {7, texto}} {
		p, err := syscall.UTF16PtrFromString(x.t)
		if err != nil {
			return err
		}
		if err := l.llama(x.n, uintptr(unsafe.Pointer(p))); err != nil {
			return err
		}
	}
	if err := l.llama(0, uintptr(unsafe.Pointer(&archivo)), uintptr(unsafe.Pointer(&f))); err != nil {
		return err
	}
	defer func() { _ = f.llama(2) }()
	p, err := syscall.UTF16PtrFromString(ruta)
	if err != nil {
		return err
	}
	return f.llama(6, uintptr(unsafe.Pointer(p)), 1)
}

// atajoTiene dice si un acceso directo menciona un texto, sea en letra de un byte o de dos.
func atajoTiene(ruta, texto string) bool {
	b, err := os.ReadFile(ruta)
	u, _ := syscall.UTF16FromString(texto)
	var dos []byte
	for _, c := range u[:max(0, len(u)-1)] {
		dos = append(dos, byte(c), byte(c>>8))
	}
	return err == nil && (bytes.Contains(b, []byte(texto)) || bytes.Contains(b, dos))
}
