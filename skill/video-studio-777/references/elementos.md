# Elementos: formas, pegatinas, máscaras, mezclas y texto animado

Son capas ([capas.md](capas.md)): comparten `ini`, `fin`, `x`, `y`, `ancho`, `giro`, `opacidad`, `entrada`, `salida`, `sombra` y
`claves`. Las listas con nombre, descripción y categoría salen de `elements.info()`.

```json
{"id": "c1", "tipo": "forma", "figura": "flecha", "ini": 1, "fin": 3, "x": 0.6, "y": 0.4, "ancho": 0.3, "giro": 90, "trazo": true}
{"id": "c2", "tipo": "pegatina", "pegatina": "suscribete", "texto": "Sígueme", "ini": 5, "fin": 8, "ancho": 0.55, "entrada": "rebota"}
{"id": "c3", "tipo": "video", "medio": "m2", "ini": 0, "fin": 4, "mascara": "corazon", "suave": 0.2, "mezcla": "pantalla"}
{"id": "c4", "tipo": "texto", "texto": "Antes: 20 €", "ini": 2, "fin": 4, "anima_texto": "tachado", "letra": "negrita"}
```

| Capa | Campos propios |
|---|---|
| `forma` | `figura`; `color` (si falta, el color clave); `borde` `{color, grosor 1-60}`; `relleno`; `alto` (0.02 a 3 veces el ancho); `trazo` (se dibuja sola en 0.5 s) |
| `pegatina` | `pegatina`; `color`; `anima` (true); `texto`, solo en suscribete, nuevo, oferta y directo (16 letras), calendario y teclado (3) |
| `imagen`, `video` | `mascara`; `suave` 0 a 1 difumina su borde. No va con `cubre`. Pone sola la `forma` que necesita |
| `texto` | `anima_texto`; `letra`: normal, fina, negrita, mono |
| todas menos `audio` | `mezcla`: normal, pantalla, multiplicar, superponer, luz, diferencia |

- **figura:** rectangulo, circulo, linea, flecha, estrella, corazon, bocadillo, marco, subrayado, resalte, corchetes, onda, estallido, cinta.
  Linea, flecha, marco, subrayado, corchetes y onda van a trazo: no admiten `relleno: true`; `borde.grosor` es su grosor y `borde.color`, un filo.
- **pegatina:** fuego, estrella, corazon, risa, sorpresa, enfado, llorar, pulgar_arriba, aplauso, corona, trofeo, rayo, cohete, bombilla,
  lupa, candado, campana, megafono, calendario, reloj, dinero, regalo, globo, confeti, check, equis, exclamacion, pregunta, flecha_curva,
  clic, suscribete, nuevo, oferta, directo, murcielago, luna, mando, bloque, teclado, wifi.
- **mascara:** circulo, estrella y corazon (recortan un cuadrado del centro); rectangulo, bocadillo, diagonal y tira.
- **anima_texto:** maquina, palabra, letra, onda, rebote, brillo, contorno, tachado, ninguna.

## Criterio
- Una pegatina cada vez, de 0.2 a 0.35 de ancho, y que diga lo mismo que la voz en ese segundo. Los botones, 0.5 o más.
- `resalte` y `subrayado` van debajo del texto en la lista de capas, o con `mezcla: multiplicar` sobre algo claro.
- Sobre fondo oscuro, `multiplicar` casi no se ve; sobre claro, tampoco `pantalla` ni `luz`.
- `onda` y `maquina` no paran: para textos cortos. `brillo`, para un precio o un nombre.

## Coste medido (Celeron N4120, 1080x1920, por fotograma)
Con nueve a la vez, a un tercio del ancho, y repartido entre nueve: pegatina animada 4 ms, forma 2 ms, vídeo con máscara 1 ms y
texto en onda menos de 1 ms. Lo que está quieto se dibuja una vez y se pega.
