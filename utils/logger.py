import os
import logging
from logging import FileHandler, StreamHandler

import colorlog

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

LOG_DIR = os.path.join(BASE_DIR, "../logs")
os.makedirs(LOG_DIR, exist_ok=True)


def setup_logger(name: str = "demo_agent", log_filename: str = "app.log"):
   logger = logging.getLogger(name)

   # Prevent duplicate logs if logger is reloaded
   if logger.hasHandlers():
       logger.handlers.clear()

   logger.setLevel(logging.DEBUG)

   log_file_path = os.path.join(LOG_DIR, log_filename)
   print(f"Logger writing to: {log_file_path}")

   try:
       file_handler = FileHandler(log_file_path)
       file_handler.setLevel(logging.DEBUG)

       file_formatter = logging.Formatter(
           "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
       )
       file_handler.setFormatter(file_formatter)

       stream_handler = StreamHandler()
       stream_handler.setLevel(logging.DEBUG)

       stream_formatter = colorlog.ColoredFormatter(
           "%(log_color)s%(asctime)s - %(name)s - %(levelname)s - %(message)s",
           log_colors={
               "DEBUG": "cyan",
               "INFO": "green",
               "WARNING": "yellow",
               "ERROR": "red",
               "CRITICAL": "bold_red",
           },
       )
       stream_handler.setFormatter(stream_formatter)

       logger.addHandler(file_handler)
       logger.addHandler(stream_handler)

       logger.propagate = False

   except Exception as e:
       print(f"Logger setup failed: {e}")

   return logger

logger = setup_logger()