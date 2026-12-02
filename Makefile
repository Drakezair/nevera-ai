SHELL := /bin/bash
COMPOSE_DEV := docker compose -f docker-compose.dev.yml
VISION_MODEL ?= qwen3-vl:4b-instruct
TEXT_MODEL ?= qwen2.5:3b
PY := backend/.venv/bin/python

.DEFAULT_GOAL := help
.PHONY: help dev dev-mock down logs ps test lint typecheck e2e screenshots eval eval-mock doctor models setup-mac venv prod-build prod-up \
	train-venv data eval-real sft train export eval-ft snapshot hf-dataset adapter-pull hf-gguf pull-model hf-cards

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

dev: ## Start api + redis + frontend using the host Ollama
	LLM_MODE=ollama $(COMPOSE_DEV) up -d --build
	@echo "→ Front: http://localhost:3000  ·  API: http://localhost:8000/docs"

dev-mock: ## Same as dev with LLM_MODE=mock (no Ollama)
	LLM_MODE=mock $(COMPOSE_DEV) up -d --build
	@echo "→ Front: http://localhost:3000  ·  API: http://localhost:8000/docs  (mock mode)"

down: ## Stop the local stack
	$(COMPOSE_DEV) down

logs: ## Follow local logs
	$(COMPOSE_DEV) logs -f --tail=100

ps: ## Local container status
	$(COMPOSE_DEV) ps

venv: ## Create backend/.venv with dev dependencies
	@if command -v uv >/dev/null; then cd backend && uv venv -q -p 3.12 .venv && uv pip install -q -p .venv/bin/python -r requirements-dev.txt; \
	else cd backend && python3.12 -m venv .venv && .venv/bin/pip install -q -r requirements-dev.txt; fi

test: ## Backend tests and lint, frontend lint and typecheck
	@test -x $(PY) || $(MAKE) venv
	cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy app && .venv/bin/pytest -q
	cd frontend && npm run lint && npx next typegen && npx tsc --noEmit

e2e: ## Playwright e2e (needs `make dev-mock`)
	cd frontend && npx playwright test

screenshots: ## Regenerate docs/screenshots (needs `make dev-mock`)
	cd frontend && SCREENSHOTS=1 npx playwright test e2e/screenshots.spec.ts

eval: ## Run evals against local Ollama (MODEL=... to compare)
	@test -x $(PY) || $(MAKE) venv
	$(PY) evals/run_eval.py --mode ollama --ollama-url http://localhost:11434 $(if $(MODEL),--model $(MODEL),)

eval-mock: ## Run evals in mock mode
	@test -x $(PY) || $(MAKE) venv
	$(PY) evals/run_eval.py --mode mock

# fine-tuning
TPY := training/.venv/bin/python
BASE_HF ?= training/data/models/qwen3-vl-4b-instruct
FT_NAME ?= nevera-vision:4b
HF_USER ?= luisandrademe
HF_DATASET ?= $(HF_USER)/nevera-ingredients
HF_ADAPTER ?= $(HF_USER)/nevera-vision-4b-lora
HF_GGUF ?= $(HF_USER)/nevera-vision-4b-GGUF
ADAPTER ?= training/runs/lora/adapter

train-venv: ## Create the training venv (PyTorch, transformers, PEFT)
	cd training && uv venv -p 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt

data: ## Download the CC BY Open Images subset
	@test -x $(PY) || $(MAKE) venv
	$(PY) training/prepare_openimages.py

snapshot: ## Refresh the /evals fallback copy from evals/results
	@$(PY) evals/snapshot.py

compare: ## Rebuild the before/after fine-tuning page data and photos
	$(PY) evals/compare.py

eval-real: ## Vision evals on real Open Images photos (MODEL=...)
	$(PY) evals/run_eval.py --dataset evals/dataset/openimages --skip-recipes $(if $(MODEL),--model $(MODEL),)

sft: ## Build the SFT set (teacher outputs corrected with verified labels)
	$(PY) training/build_sft.py

train: ## LoRA fine-tune Qwen3-VL on Apple Silicon
	@test -d $(BASE_HF) || uvx --from huggingface_hub hf download Qwen/Qwen3-VL-4B-Instruct --local-dir $(BASE_HF)
	$(TPY) training/train_lora.py --model $(BASE_HF)

hf-dataset: ## Publish the dataset to the Hugging Face Hub
	$(TPY) training/publish_hf.py dataset --repo $(HF_DATASET)

adapter-pull: ## Download the adapter trained on Colab
	training/.venv/bin/hf download $(HF_ADAPTER) --local-dir $(ADAPTER)

export: ## Merge LoRA, convert to GGUF Q4_K_M and create $(FT_NAME) in Ollama
	training/export_ollama.sh $(BASE_HF) $(ADAPTER) $(FT_NAME)

pull-model: ## Download the GGUF built on Colab and create $(FT_NAME) in Ollama
	training/.venv/bin/hf download $(HF_GGUF) --local-dir training/runs/hub-gguf
	cd training/runs/hub-gguf && ollama create $(FT_NAME) -f Modelfile

hf-cards: ## Refresh the model cards with the latest eval results
	$(TPY) training/publish_hf.py cards --user $(HF_USER)

hf-gguf: ## Publish the exported GGUF and Modelfile to the Hub
	$(TPY) training/publish_hf.py gguf --repo $(HF_GGUF) --export training/runs/export/$(subst :,_,$(FT_NAME))

eval-ft: ## Evaluate the fine-tuned model on real photos
	$(PY) evals/run_eval.py --dataset evals/dataset/openimages --skip-recipes --model $(FT_NAME)

doctor: ## Check Ollama, models, Docker, ports and Tailscale
	@VISION_MODEL=$(VISION_MODEL) TEXT_MODEL=$(TEXT_MODEL) bash scripts/doctor.sh

models: ## Pull the Ollama models
	ollama pull $(VISION_MODEL)
	ollama pull $(TEXT_MODEL)

setup-mac: ## Configure this Mac as the model server
	@VISION_MODEL=$(VISION_MODEL) TEXT_MODEL=$(TEXT_MODEL) bash scripts/setup-mac.sh

prod-build: ## Build the production image locally
	OLLAMA_URL=http://example:11434 ALLOWED_ORIGINS=http://localhost:3000 docker compose -f docker-compose.yml build
