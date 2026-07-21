"""
Standalone connectivity check for every configured LLM provider.

Unlike llm_factory.get_llm() (which picks one provider by priority order and
caches it), this hits each provider that has an API key configured in .env,
independently, so you can confirm all your keys actually work — not just
whichever one the app would pick first.

Run with: python scripts/check_llm_connections.py
"""
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config.settings import settings
from app.services.llm.llm_factory import build_llm

logging.basicConfig(level=logging.WARNING, format="%(asctime)s - %(levelname)s - %(message)s")

PROMPT = "Say hi in exactly one word."

PROVIDERS = [
    ("gemini", settings.gemini_api_key, settings.gemini_model),
    ("groq", settings.groq_api_key, settings.groq_model),
    ("openrouter", settings.openrouter_api_key, settings.openrouter_model),
]


def main():
    print("\n--- LLM Connectivity Check ---\n")
    results = []

    for provider, api_key, model in PROVIDERS:
        if not api_key:
            print(f"[{provider}] SKIPPED — no API key set in .env")
            results.append((provider, None))
            continue

        try:
            llm = build_llm(provider)
            response = llm.complete(PROMPT)
            text = response.text.strip()
            print(f"[{provider}] OK — model={model!r} response={text!r}")
            results.append((provider, True))
        except Exception as e:
            print(f"[{provider}] FAILED — model={model!r} error={str(e)[:200]}")
            results.append((provider, False))

    print("\n--- Summary ---")
    for provider, status in results:
        label = "SKIPPED" if status is None else ("PASS" if status else "FAIL")
        print(f"{provider}: {label}")


if __name__ == "__main__":
    main()
