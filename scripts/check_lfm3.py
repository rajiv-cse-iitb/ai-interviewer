#!/usr/bin/env python3
"""Diagnose LFM3 files, runtimes, and backend configuration. Secrets are never printed."""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.llm import find_llama_server_bin, llm_catalog, resolve_provider
from app.speech import speech_base_url


def main() -> int:
    print("Local AI Interviewer - LFM3 check")
    print(f"Hub dir: {settings.hf_hub_dir}")
    catalog = llm_catalog()
    all_exist = True
    for variant in catalog["lfm3_variants"]:
        all_exist = all_exist and variant["exists"]
        size = f"{variant['size_bytes'] / 1e9:.2f} GB" if variant["size_bytes"] else "-"
        state = "found" if variant["exists"] else "MISSING"
        print(f"- {variant['label']}: {state} ({size}) {variant['path']}")
        print(f"  ollama name: {variant['ollama_model']} | capabilities: {', '.join(variant['capabilities'])}")
    binary = find_llama_server_bin()
    print(f"llama-server: {binary or 'not found (set LLAMA_SERVER_BIN)'}")
    print(f"ollama: {shutil.which('ollama') or 'not found'}")
    print(f"Default LLM provider: {resolve_provider(None)}")
    for provider in catalog["providers"]:
        state = "configured" if provider["available"] else "not configured"
        print(f"- {provider['id']}: {state} | {provider['detail']}")
    print(f"Custom API base URL: {settings.custom_api_base_url or '(not set)'}")
    print(f"Custom API key: {'set' if settings.custom_api_key else '(not set)'}")
    print(f"Speech gateway: {speech_base_url() or '(demo fallback)'}")
    if not all_exist:
        print("Warning: at least one LFM3 GGUF file is missing. Download from Hugging Face (LiquidAI/LFM3-*-GGUF; links in README.md), then set HF_HOME/HF_HUB_DIR or the LFM3_*_MODEL_PATH variables.")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
