"""Configuration loader for ZKT attendance integration."""

# pylint: disable=too-few-public-methods
import os
from pathlib import Path

from dotenv import dotenv_values

DEFAULT_FILE_NAME = ".env"
DEFAULT_DIR = "cll_zkt_attendance"


class ZKTConfig:
    """Load configuration strictly from .env file (hidden, not exposed in Odoo UI)."""

    def __init__(self, file_name=DEFAULT_FILE_NAME):
        """Initialize and load configuration from .env file."""
        config_path = os.path.join(
            Path(os.path.dirname(__file__)).parent.parent.absolute(),
            DEFAULT_DIR,
            file_name,
        )

        self.config = dotenv_values(config_path)

        self.url = f"http://{self.config.get('HOST')}:{self.config.get('PORT')}"

        if not all(
            [
                self.config.get("HOST"),
                self.config.get("PORT"),
                self.config.get("USERNAME"),
                self.config.get("PASSWORD"),
            ]
        ):
            raise ValueError(f"Missing required configuration values in {config_path}")

    def as_dict(self):
        """Return configuration as a dictionary."""
        return {
            "host": self.config.get("HOST"),
            "port": self.config.get("PORT"),
            "username": self.config.get("USERNAME"),
            "password": self.config.get("PASSWORD"),
        }
