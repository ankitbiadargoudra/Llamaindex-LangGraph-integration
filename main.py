"""
Entrypoint for the F8 Conversational AI POC terminal test app.

Run with: python main.py
"""
import logging
import sys

# Windows consoles default to a legacy codepage (e.g. cp1252) that can't
# encode characters LLM responses commonly produce (em dashes, arrows, etc.),
# crashing print() with UnicodeEncodeError. Force UTF-8 on stdout/stderr.
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from app.terminal.cli import main

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

if __name__ == "__main__":
    main()
