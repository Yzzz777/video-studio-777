package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
)

// Las preguntas sobre la persona. Se guardan en su equipo, para que la aplicación se abra a su gusto; no se envían a nadie.
type opcion struct {
	ID, Nombre, Detalle string
	formato             string
}

var usos = []opcion{
	{"tiktok", "TikTok, Reels y Shorts", "Vídeos verticales y cortos", "vertical"},
	{"youtube", "YouTube", "Vídeos largos en horizontal", "horizontal"},
	{"juegos", "Juegos", "Partidas, clips y mejores momentos", "horizontal"},
	{"negocio", "Mi negocio o proyecto", "Presentar algo tuyo y que se entienda", "vertical"},
	{"todo", "Un poco de todo", "Ya iré viendo", "vertical"},
}

var niveles = []opcion{
	{"nuevo", "Es la primera vez", "Con ayuda en cada paso", ""},
	{"medio", "He editado algo", "Lo básico ya lo conozco", ""},
	{"experto", "Sí, bastante", "Quiero ir al grano", ""},
}

// Perfil es un estilo de assets/perfiles.json. Se guarda entero, tal como viene.
type Perfil struct {
	ID          string `json:"id"`
	Nombre      string `json:"nombre"`
	Inspiracion string `json:"inspiracion"`
	Tema        struct{ Fondo, A, B, Clave string }
	entero      json.RawMessage
}

var reID = regexp.MustCompile(`^[a-z0-9-]{1,30}$`)

func (i *Instalador) perfiles() (v []Perfil) {
	var crudos []json.RawMessage
	if leeJSON(filepath.Join(i.org.skill, "assets", "perfiles.json"), &crudos) != nil {
		return nil
	}
	for _, c := range crudos {
		p := Perfil{entero: c}
		if json.Unmarshal(c, &p) == nil && reID.MatchString(p.ID) {
			p.Nombre = si(p.Nombre, p.ID)
			v = append(v, p)
		}
	}
	return v
}

func ids(v []opcion) (r []string) {
	for _, o := range v {
		r = append(r, o.ID)
	}
	return r
}

func (i *Instalador) idsPerfiles() (r []string) {
	for _, p := range i.perfiles() {
		r = append(r, p.ID)
	}
	return r
}

// compruebaGustos rechaza respuestas que no existen antes de tocar nada.
func (i *Instalador) compruebaGustos() error {
	for _, x := range []struct {
		que, dicho string
		hay        []string
	}{{"el uso", i.op.uso, ids(usos)}, {"el nivel", i.op.nivel, ids(niveles)}, {"el estilo", i.op.estilo, i.idsPerfiles()}} {
		if x.dicho != "" && !slices.Contains(x.hay, x.dicho) {
			return fallo{"no conozco " + x.que + " " + x.dicho, "Hay estos: " + strings.Join(x.hay, ", ") + ".", 2}
		}
	}
	return nil
}

func (i *Instalador) notaApp() string { return filepath.Join(i.raiz, "motor", "app.json") }
func (i *Instalador) notaEstilo() string {
	return filepath.Join(i.raiz, "perfiles", "activo.txt")
}

// gustosPuestos lee lo que se respondió otro día.
func (i *Instalador) gustosPuestos() (uso, nivel, estilo string) {
	var m map[string]any
	_ = leeJSON(i.notaApp(), &m)
	uso, _ = m["uso"].(string)
	nivel, _ = m["nivel"].(string)
	b, _ := os.ReadFile(i.notaEstilo())
	return uso, nivel, strings.TrimSpace(string(b))
}

// gustos guarda las respuestas sin tocar lo demás: la aplicación también escribe en app.json.
func (i *Instalador) gustos() error {
	if i.op.uso != "" || i.op.nivel != "" {
		m := map[string]any{}
		if err := leeJSON(i.notaApp(), &m); err != nil && !errors.Is(err, os.ErrNotExist) || m == nil {
			i.sal.aviso("motor/app.json no se puede leer: no he guardado tus respuestas. Puedes elegirlo en la aplicación.")
		} else {
			antes, _ := json.Marshal(m)
			if k := slices.Index(ids(usos), i.op.uso); k >= 0 {
				m["uso"], m["formato"] = usos[k].ID, usos[k].formato
			}
			if i.op.nivel != "" {
				m["nivel"] = i.op.nivel
			}
			if ahora, _ := json.Marshal(m); !bytes.Equal(antes, ahora) {
				if err := guardaJSON(i.notaApp(), m); err != nil {
					return err
				}
				i.cambiado("Tus respuestas")
			}
		}
	}
	return i.ponEstilo()
}

// ponEstilo añade los perfiles que falten, sin tocar los que la persona haya cambiado, y deja activo el elegido.
func (i *Instalador) ponEstilo() error {
	v, dir := i.perfiles(), filepath.Join(i.raiz, "perfiles")
	for _, p := range v {
		f := filepath.Join(dir, p.ID+".json")
		if hay(f) {
			continue
		}
		var b bytes.Buffer
		if json.Indent(&b, p.entero, "", "  ") != nil {
			continue
		}
		if err := errors.Join(os.MkdirAll(dir, 0o755), os.WriteFile(f, b.Bytes(), 0o644)); err != nil {
			return err
		}
	}
	_, _, antes := i.gustosPuestos()
	estilo := i.op.estilo
	if estilo == "" && antes == "" && len(v) > 0 { // el primero de la lista es el de la casa
		return os.WriteFile(i.notaEstilo(), []byte(v[0].ID), 0o644)
	}
	if estilo == "" || estilo == antes {
		return nil
	}
	if err := os.WriteFile(i.notaEstilo(), []byte(estilo), 0o644); err != nil {
		return err
	}
	k := slices.IndexFunc(v, func(p Perfil) bool { return p.ID == estilo })
	i.cambiado("Estilo " + v[k].Nombre)
	return nil
}

// queEsperar dice con sinceridad cómo irá en este equipo. Solo está medido con 4 GB; de los demás no se dan cifras.
func queEsperar(perfil string) string {
	if perfil == "4gb" {
		return "Tienes unos 4 GB de memoria. Funciona, pero con calma: la vista previa va en versión ligera y exportar tarda varios minutos por cada minuto de vídeo. Ayuda cerrar el navegador mientras exporta."
	}
	return "Tienes " + strings.TrimSuffix(perfil, "gb") + " GB de memoria o cerca: irá más holgado que en un equipo de 4 GB, que es donde está medido. Cuánto más rápido, no te lo puedo decir: depende también del procesador."
}
