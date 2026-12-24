package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

type Archivo struct {
	Nombre string            `json:"nombre"`
	URL    string            `json:"url"`
	Bytes  int64             `json:"bytes"`
	SHA256 string            `json:"sha256"`
	Extrae map[string]string `json:"extrae"` // si está, solo se saca esto del paquete
	titulo string            // lo que lee la persona mientras se baja
}

func (a Archivo) comprimido() bool {
	return strings.HasSuffix(a.Nombre, ".zip") || strings.HasSuffix(a.Nombre, ".whl")
}

// definitivo es un error que no se arregla volviendo a intentarlo.
type definitivo struct{ error }

func no(f string, a ...any) error { return definitivo{fmt.Errorf(f, a...)} }

// clienteSeguro solo habla HTTPS, también cuando el servidor manda a otra dirección.
func clienteSeguro() *http.Client {
	t := http.DefaultTransport.(*http.Transport).Clone()
	t.ResponseHeaderTimeout = 60 * time.Second
	return &http.Client{Transport: t, CheckRedirect: soloHTTPS}
}

func soloHTTPS(r *http.Request, antes []*http.Request) error {
	if r.URL.Scheme != "https" {
		return no("el servidor manda a una dirección sin HTTPS")
	}
	if len(antes) > 8 {
		return no("demasiados saltos entre servidores")
	}
	return nil
}

var errCancelado = fallo{"has cancelado la instalación", "Lo descargado se guarda: si repites, sigue por donde iba.", 1}

type Descargador struct {
	ctx    context.Context
	cli    *http.Client
	dir    string // aquí se quedan los archivos a medias, para seguir otro día
	aLaVez int
	sal    *Salida
	espera func(int) time.Duration
	mu     sync.Mutex
	va     map[string]int64
	total  int64
	oye    func(va, red int64) // lo que hay ya, contando lo de otros días, y lo que ha llegado ahora por la red
	red    int64
}

func (d *Descargador) apunta(a Archivo, n, red int64) {
	d.mu.Lock()
	d.va[a.SHA256] = n
	d.red += red
	r := d.red
	var s int64
	for _, v := range d.va {
		s += v
	}
	d.mu.Unlock()
	if d.oye != nil {
		d.oye(s, r)
	}
	d.sal.progreso("descargando", s, d.total)
}

// todas baja los archivos y devuelve, por huella, dónde está cada uno o qué le pasó.
func (d *Descargador) todas(as []Archivo) (map[string]string, map[string]error) {
	rutas, fallos, turno := map[string]string{}, map[string]error{}, make(chan struct{}, max(1, d.aLaVez))
	var wg sync.WaitGroup
	for _, a := range as {
		wg.Go(func() {
			turno <- struct{}{}
			defer func() { <-turno }()
			if d.ctx.Err() == nil && a.titulo != "" {
				d.sal.paso("Descargando " + a.titulo)
			}
			r, err := d.baja(a)
			d.mu.Lock()
			defer d.mu.Unlock()
			if err != nil {
				fallos[a.SHA256] = err
			} else {
				rutas[a.SHA256] = r
			}
		})
	}
	wg.Wait()
	return rutas, fallos
}

// baja descarga un archivo y solo lo da por bueno si coinciden tamaño y huella.
func (d *Descargador) baja(a Archivo) (string, error) {
	u, err := url.Parse(a.URL)
	if err != nil || u.Scheme != "https" {
		return "", no("%s: solo se descarga por HTTPS", a.Nombre)
	}
	if len(a.SHA256) != 64 || a.Bytes <= 0 || filepath.Base(a.Nombre) != a.Nombre || !filepath.IsLocal(a.Nombre) {
		return "", no("%s: la ficha del archivo no es válida", a.Nombre)
	}
	if err := os.MkdirAll(d.dir, 0o755); err != nil {
		return "", err
	}
	ruta := filepath.Join(d.dir, a.SHA256[:12]+"-"+a.Nombre)
	repetida := false
	for intento, mudos := 0, 0; ; intento++ {
		if d.ctx.Err() != nil {
			return "", errCancelado
		}
		antes := tam(ruta)
		err := d.trozo(a, ruta)
		if err == nil {
			h, err := huella(ruta)
			if err != nil {
				return "", err
			}
			if strings.EqualFold(h, a.SHA256) {
				return ruta, nil
			}
			os.Remove(ruta)
			if antes <= 0 || repetida { // si venía a medias de otro día, se le da una segunda oportunidad desde cero
				return "", no("%s: no coincide con la huella esperada. Descarga rechazada", a.Nombre)
			}
			repetida = true
			continue
		}
		var def definitivo
		if errors.As(err, &def) {
			return "", fmt.Errorf("%s: %w", a.Nombre, def.error)
		}
		if mudos++; tam(ruta) > antes {
			mudos = 0
		}
		if mudos >= 5 || intento >= 40 {
			return "", fmt.Errorf("%s: la conexión falla (%w). Repite la orden y seguirá donde se quedó", a.Nombre, err)
		}
		select {
		case <-time.After(d.espera(mudos)):
		case <-d.ctx.Done():
		}
	}
}

// trozo pide lo que falta del archivo y lo añade al final.
func (d *Descargador) trozo(a Archivo, ruta string) error {
	ya := max(0, tam(ruta))
	if ya > a.Bytes {
		os.Remove(ruta)
		ya = 0
	}
	d.apunta(a, ya, 0)
	if ya == a.Bytes {
		return nil
	}
	ctx, corta := context.WithCancel(d.ctx)
	defer corta()
	reloj := time.AfterFunc(60*time.Second, corta) // un minuto sin recibir nada: se corta y se reintenta
	defer reloj.Stop()
	req, err := http.NewRequestWithContext(ctx, "GET", a.URL, nil)
	if err != nil {
		return no("%v", err)
	}
	req.Header.Set("User-Agent", nombre)
	req.Header.Set("Accept-Encoding", "identity")
	if ya > 0 {
		req.Header.Set("Range", fmt.Sprintf("bytes=%d-", ya))
	}
	r, err := d.cli.Do(req)
	if err != nil {
		return err
	}
	defer r.Body.Close()
	switch c := r.StatusCode; {
	case c == 200:
		ya = 0 // no sabe seguir por la mitad: se empieza de nuevo
	case c == 206 && ya > 0 && strings.HasPrefix(r.Header.Get("Content-Range"), fmt.Sprintf("bytes %d-", ya)):
	case c == 206 || c == 416:
		os.Remove(ruta)
		return fmt.Errorf("el servidor no ha seguido por donde iba")
	case c == 408 || c == 429 || c >= 500:
		return fmt.Errorf("el servidor responde %d", c)
	default:
		return no("el servidor responde %d", c)
	}
	if n := r.ContentLength; n >= 0 && ya+n != a.Bytes {
		return no("mide %d bytes y se esperaban %d. Descarga rechazada", ya+n, a.Bytes)
	}
	modo := os.O_CREATE | os.O_WRONLY | os.O_APPEND
	if ya == 0 {
		modo = os.O_CREATE | os.O_WRONLY | os.O_TRUNC
	}
	f, err := os.OpenFile(ruta, modo, 0o644)
	if err != nil {
		return no("%v", err)
	}
	buf := make([]byte, 1<<17)
	for err == nil {
		var n int
		n, err = r.Body.Read(buf)
		reloj.Reset(60 * time.Second)
		if ya += int64(n); ya > a.Bytes {
			f.Close()
			os.Remove(ruta)
			d.apunta(a, 0, 0)
			return no("es más grande de lo esperado. Descarga rechazada")
		}
		if _, e := f.Write(buf[:n]); e != nil {
			f.Close()
			return no("no se puede escribir en el disco: %v", e)
		}
		d.apunta(a, ya, int64(n))
	}
	if e := f.Close(); e != nil {
		return no("no se puede escribir en el disco: %v", e)
	}
	if ya == a.Bytes {
		return nil
	}
	if err == io.EOF {
		err = fmt.Errorf("la descarga se ha cortado")
	}
	return err
}

func huella(ruta string) (string, error) {
	f, err := os.Open(ruta)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

// tam devuelve el tamaño de un archivo, o -1 si no existe o es una carpeta.
func tam(ruta string) int64 {
	i, err := os.Stat(ruta)
	if err != nil || i.IsDir() {
		return -1
	}
	return i.Size()
}
