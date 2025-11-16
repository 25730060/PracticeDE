# src/pipelines/helpers/log_helpers.py
import logging
import os

def set_log_level():
    level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(level=level, format="%(asctime)s [%(levelname)s] %(message)s")
    logging.info(f"Logging level set to {level_name}")
