"""Stage third-party notices for Inno Setup from the build environment."""
import sys
import shutil
from importlib.metadata import distribution
from pathlib import Path

dest = Path(__file__).resolve().parents[1] / "build" / "installer-licenses"
dest.mkdir(parents=True, exist_ok=True)
runtime = Path(sys.base_prefix)
shutil.copy2(runtime / "LICENSE.txt", dest / "Python.txt")
shutil.copy2(runtime / "tcl/tk8.6/license.terms", dest / "Tk.txt")
for name in ("pytchat", "httpx", "websockets", "protobuf", "certifi", "pyinstaller",
             "anyio", "typing_extensions", "h11", "h2", "idna", "httpcore", "hpack", "hyperframe"):
    package = distribution(name)
    notices = [p for p in package.files if p.name.lower().startswith(("license", "copying", "notice"))]
    if not notices:
        raise FileNotFoundError(name)
    directory = dest / f"{name}-{package.version}"
    directory.mkdir(exist_ok=True)
    for path in notices:
        shutil.copy2(package.locate_file(path), directory / path.name)
