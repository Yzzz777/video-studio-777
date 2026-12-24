# Formato del plan

```json
{
  "preset": "vertical1080p30",
  "encaje": "recortar",
  "segmentos": [
    {"medio": "m1", "inicio": 12.4, "fin": 18.0, "motivo": "gancho"},
    {"medio": "m2", "inicio": 0, "fin": 7.25, "motivo": "demostración"}
  ],
  "audio": {"normalizar": true, "lufs": -14, "reducir_ruido": false},
  "notas": "Clip corto para TikTok"
}
```

| Campo | Valores | Por defecto |
|---|---|---|
| `preset` | ver SKILL.md | `1080p30` |
| `encaje` | `bandas` (se ve todo) o `recortar` (llena el cuadro) | `bandas` |
| `segmentos` | lista en el orden final; se puede repetir o reordenar un medio | obligatorio |
| `segmentos[].inicio`, `fin` | segundos del original; mínimo 0.1 s | obligatorio |
| `segmentos[].motivo` | por qué se conserva; sirve para revisar | vacío |
| `audio.normalizar` | ajusta el volumen del conjunto a `lufs` | `true` |
| `audio.lufs` | de -40 a -8; -14 es habitual en plataformas | `-14` |
| `audio.reducir_ruido` | filtro de ruido constante; puede ensuciar la voz, pruébalo antes | `false` |
| `color` | `{brillo, contraste, saturacion, temperatura}`, de -1 a 1 | sin cambios |

Cualquier otro campo da error. Los segmentos son solo de vídeo: las fotos y los sonidos se usan como [capas](capas.md).

## Consejos
- No cortes pegado a la palabra: deja unos 0.12 s antes y después.
- Usa los cambios de plano de `analisis/<medio>.json` para no dejar restos de un plano al principio de otro.
- Un clip corto necesita el momento fuerte en los primeros segundos: puedes ponerlo primero y repetirlo después.
