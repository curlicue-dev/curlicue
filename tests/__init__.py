"""The tests never depend on which models this computer has: they use the made-up ones of the example."""
import os
from pathlib import Path

os.environ["CURLICUE_MODELS"] = str(Path(__file__).resolve().parent.parent / "profiles" / "example.toml")
