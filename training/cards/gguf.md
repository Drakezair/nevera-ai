---
base_model: {{adapter}}
base_model_relation: quantized
library_name: gguf
license: apache-2.0
language:
  - es
pipeline_tag: image-text-to-text
datasets:
  - {{dataset}}
tags:
  - gguf
  - ollama
  - llama.cpp
  - qwen3-vl
  - vision-language
  - food
  - ingredients
---

# Nevera AI vision · Qwen3-VL-4B GGUF

GGUF build of [{{adapter}}](https://huggingface.co/{{adapter}}), a LoRA fine-tune of
[Qwen/Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct) that
lists the ingredients in a fridge or food photo as JSON with Spanish names. This is
the file [Nevera AI](https://neveraai.ownlab.cloud) serves with Ollama.

Training data, procedure, loss curve and full details are in the
[adapter card](https://huggingface.co/{{adapter}}). Code and notebook:
<https://github.com/Drakezair/nevera-ai>.

## Files

{{files}}

The layout mirrors the official `qwen3-vl:4b-instruct` Ollama model: text weights and
vision projector as separate GGUF files, and a Modelfile with
`RENDERER`/`PARSER qwen3-vl-instruct`. Converted with llama.cpp at commit
`08dc1ce`; the adapter was merged in bf16 before conversion.

## Run with Ollama

```bash
hf download {{gguf}} --local-dir nevera-vision-4b
ollama create nevera-vision:4b -f nevera-vision-4b/Modelfile
ollama run nevera-vision:4b "Lista los ingredientes" ./fridge.jpg
```

For JSON output as in the app, pass a JSON schema in `format` with `temperature` 0.1
and `repeat_penalty` 1.1, and use the prompts in
[`backend/app/services/prompts.py`](https://github.com/Drakezair/nevera-ai/blob/main/backend/app/services/prompts.py).

```json
{"ingredients": [
  {"name": "tomate", "quantity": "4 unidades", "confidence": "alta"}
]}
```

## Results

{{results}}

## Limitations

Same as the [adapter](https://huggingface.co/{{adapter}}#intended-use-and-limitations):
Spanish names, recall measured on 34 Open Images classes, rough quantities, and a 4 B
model still confuses similar foods.

## License

Apache 2.0, as the base model.
