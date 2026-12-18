"""Publish only public assets and route application requests to Flask."""
import os
from pathlib import Path
import re
import shutil

origin = os.environ.get("FLASK_ORIGIN", "").rstrip("/")
if not re.fullmatch(r"https://[a-zA-Z0-9.-]+", origin):
    raise SystemExit("Set FLASK_ORIGIN to the HTTPS origin of the deployed Flask service.")
output = Path("dist")
shutil.copytree("static", output / "static", dirs_exist_ok=True)
(output / "_redirects").write_text(f"/*  {origin}/:splat  200\n", encoding="utf-8")
