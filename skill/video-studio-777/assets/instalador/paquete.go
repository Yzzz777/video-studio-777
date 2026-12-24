package main

import (
	"archive/zip"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path"
	"path/filepath"
	"strings"
	"syscall"
	"time"
)

const maxDescomprimido = 4 << 30

// extrae abre un paquete. Si una sola ruta intenta salirse de la carpeta, no se saca nada.
func extrae(paquete, dst string, solo map[string]string, m marcha) error {
	z, err := zip.OpenReader(paquete)
	if err != nil {
		if z != nil {
			z.Close()
		}
		if errors.Is(err, zip.ErrInsecurePath) {
			return no("el paquete contiene rutas no permitidas")
		}
		return fmt.Errorf("el paquete no se puede abrir: %w", err)
	}
	defer z.Close()
	var total uint64
	for _, f := range z.File {
		if !rutaSana(f.Name) || f.Mode().Type()&^fs.ModeDir != 0 {
			return no("el paquete contiene rutas no permitidas")
		}
		if total += f.UncompressedSize64; f.UncompressedSize64 > maxDescomprimido || total > maxDescomprimido {
			return no("el paquete ocupa demasiado al abrirse")
		}
	}
	vistos := 0
	for _, f := range z.File {
		n := strings.ReplaceAll(f.Name, `\`, "/")
		if strings.HasSuffix(n, "/") {
			continue
		}
		if solo != nil {
			cual := ""
			for patron, final := range solo {
				if ok, _ := path.Match(patron, n); ok {
					cual = final
				}
			}
			if cual == "" {
				continue
			}
			n = cual
			vistos++
		}
		if err := saca(f, filepath.Join(dst, filepath.FromSlash(n)), m); err != nil {
			return err
		}
	}
	if vistos < len(solo) {
		return no("al paquete le faltan archivos")
	}
	return nil
}

func rutaSana(n string) bool {
	n = strings.TrimSuffix(strings.ReplaceAll(n, `\`, "/"), "/")
	if n == "" || strings.ContainsAny(n, ":\x00") || !filepath.IsLocal(filepath.FromSlash(n)) {
		return false
	}
	for p := range strings.SplitSeq(n, "/") {
		if p == "" || strings.HasSuffix(p, ".") || strings.HasSuffix(p, " ") { // Windows se come los puntos y espacios del final
			return false
		}
	}
	return true
}

func saca(f *zip.File, ruta string, m marcha) error {
	r, err := f.Open()
	if err != nil {
		return err
	}
	defer r.Close()
	return escribe(ruta, lector{io.LimitReader(r, int64(f.UncompressedSize64)+1), m})
}

func escribe(ruta string, r io.Reader) error {
	if err := os.MkdirAll(filepath.Dir(ruta), 0o755); err != nil {
		return err
	}
	w, err := os.Create(ruta)
	if err != nil {
		return err
	}
	_, err = io.Copy(w, r)
	return errors.Join(err, w.Close())
}

func copia(de, a string) error { return copiaCon(de, a, marcha{context.Background(), nil}) }

func copiaCon(de, a string, m marcha) error {
	r, err := os.Open(de)
	if err != nil {
		return err
	}
	defer r.Close()
	return escribe(a, lector{r, m})
}

// marcha permite cancelar a mitad de un archivo grande y contar lo que se va escribiendo.
type marcha struct {
	ctx  context.Context
	suma func(n int64)
}

type lector struct {
	r io.Reader
	m marcha
}

func (l lector) Read(b []byte) (int, error) {
	if l.m.ctx.Err() != nil {
		return 0, errCancelado
	}
	n, err := l.r.Read(b)
	if l.m.suma != nil {
		l.m.suma(int64(n))
	}
	return n, err
}

// archivos lista lo que hay dentro de una carpeta: ruta corta -> ruta completa. No sigue enlaces.
func archivos(raiz string, fuera ...string) (map[string]string, error) {
	m := map[string]string{}
	err := filepath.WalkDir(raiz, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		for _, x := range fuera {
			if p != raiz && strings.EqualFold(d.Name(), x) {
				if d.IsDir() {
					return filepath.SkipDir
				}
				return nil
			}
		}
		if d.Type().IsRegular() {
			rel, err := filepath.Rel(raiz, p)
			if err != nil {
				return err
			}
			m[rel] = p
		}
		return nil
	})
	return m, err
}

func copiaTodo(mar marcha, m map[string]string, dst string) error {
	for rel, de := range m {
		if err := copiaCon(de, filepath.Join(dst, rel), mar); err != nil {
			return err
		}
	}
	return nil
}

func mismoContenido(a, b string) bool {
	if n := tam(a); n < 0 || n != tam(b) {
		return false
	}
	x, e1 := huella(a)
	y, e2 := huella(b)
	return e1 == nil && e2 == nil && x == y
}

// cambia pone los archivos de «listo» en «dst» y aparta los que sobran. Mueve uno a uno, así que funciona aunque
// la aplicación esté abierta, y si algo falla deja todo como estaba. Lo apartado se queda en «papelera».
func cambia(listo, dst string, sobran []string, papelera string) (err error) {
	type paso struct{ de, a string }
	var hechos []paso
	defer func() {
		if err != nil {
			for k := len(hechos) - 1; k >= 0; k-- {
				_ = renombra(hechos[k].a, hechos[k].de)
			}
		}
	}()
	mueve := func(de, a string) error {
		if err := os.MkdirAll(filepath.Dir(a), 0o755); err != nil {
			return err
		}
		if err := renombra(de, a); err != nil {
			return err
		}
		hechos = append(hechos, paso{de, a})
		return nil
	}
	nuevos := map[string]string{}
	if listo != "" {
		if nuevos, err = archivos(listo); err != nil {
			return err
		}
	}
	fuera := append([]string{}, sobran...)
	for rel := range nuevos {
		fuera = append(fuera, rel)
	}
	for _, rel := range fuera {
		if d := filepath.Join(dst, rel); hay(d) {
			if err = mueve(d, filepath.Join(papelera, rel)); err != nil {
				return err
			}
		}
	}
	for rel, de := range nuevos {
		if err = mueve(de, filepath.Join(dst, rel)); err != nil {
			return err
		}
	}
	for _, rel := range sobran { // las carpetas que se han quedado vacías
		for d := filepath.Dir(rel); d != "." && os.Remove(filepath.Join(dst, d)) == nil; d = filepath.Dir(d) {
		}
	}
	return nil
}

// renombra insiste un poco: el antivirus suele retener un momento los archivos recién escritos.
func renombra(de, a string) (err error) {
	for k := range 10 {
		if err = os.Rename(de, a); err == nil || !(errors.Is(err, syscall.ERROR_ACCESS_DENIED) || errors.Is(err, syscall.Errno(32))) {
			return err
		}
		time.Sleep(time.Duration(k) * 40 * time.Millisecond)
	}
	return err
}

func hay(p string) bool   { _, err := os.Lstat(p); return err == nil }
func esDir(p string) bool { i, err := os.Stat(p); return err == nil && i.IsDir() }
func misma(a, b string) bool {
	x, e1 := os.Stat(a)
	y, e2 := os.Stat(b)
	return e1 == nil && e2 == nil && os.SameFile(x, y)
}

// dentro dice si a está en la carpeta b o es ella misma.
func dentro(a, b string) bool {
	r, err := filepath.Rel(b, a)
	return err == nil && filepath.IsLocal(r)
}

func leeJSON(ruta string, v any) error {
	b, err := os.ReadFile(ruta)
	if err != nil {
		return err
	}
	return json.Unmarshal([]byte(strings.TrimPrefix(string(b), "\ufeff")), v)
}

// guardaJSON escribe primero al lado: un corte de luz no deja el archivo a medias.
func guardaJSON(ruta string, v any) error {
	b, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(ruta), 0o755); err != nil {
		return err
	}
	if err := os.WriteFile(ruta+".tmp", b, 0o644); err != nil {
		return err
	}
	return renombra(ruta+".tmp", ruta)
}
