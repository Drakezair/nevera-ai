# Evals

Miden lo que corre en producción: `run_eval.py` importa el código del backend
(preprocesado de imagen, pipeline, normalización y validación).

## Qué se mide

**Visión** (por foto y global, emparejamiento 1-a-1 con nombres normalizados:
acentos, plurales, alias como `jitomate → tomate`, subconjunto de palabras):
precisión, recall, F1 (micro y macro), latencia p50/p95 y tokens/s.

**Recetas** (casos en `dataset/recipe_cases.json`):
- % de recetas cuyo `missing` es consistente con la lista del usuario, **antes y
  después** de la validación determinista (lo que aporta ese paso).
- % que respeta tiempo máximo y dieta, antes y después.

## Uso

```bash
make eval                               # modelos por defecto, Ollama en localhost
make eval MODEL=qwen3-vl:2b-instruct    # comparar otro modelo/cuantización
make eval-mock                          # sin Ollama (prueba el pipeline)
backend/.venv/bin/python evals/run_eval.py --help
backend/.venv/bin/python evals/run_eval.py --table   # tabla Markdown de lo guardado
```

Cada run guarda `results/<modelo>-<fecha>.json`. La API sirve los más recientes en
`GET /api/evals` y la web los muestra en `/evals`.

## Tus fotos

1. Copia tus fotos a `dataset/photos/` (no se suben a git: ver `.gitignore`).
2. Edita `dataset/photos/labels.json` con lo que **realmente se ve** en cada una:
   ```json
   { "nevera-lunes.jpg": ["huevo", "leche", "tomate", "queso"] }
   ```
   Singular, minúsculas, en español. Borra la clave `_instrucciones` y el ejemplo.
3. `make eval` usa `dataset/photos` automáticamente en cuanto exista alguna foto
   listada. También: `--dataset evals/dataset/photos`.

Con 15–30 fotos variadas (luz, ángulos, neveras llenas y vacías) los números ya
dicen algo útil.

## Dataset sintético

`dataset/synthetic/` son ilustraciones simples dibujadas con Pillow
(`make_synthetic.py`), sin imágenes con copyright. Sirven para probar el pipeline
de punta a punta, **no** para medir calidad real: son más fáciles que una foto.
