"""Bundle a self-hosted Pyodide runtime and the generator's Python modules."""

import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from importlib.metadata import distribution
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

WEB = Path(__file__).resolve().parent
CDN = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/"
CORE = {
    "pyodide.mjs": "04c052c815abb0bf2981fa38c2dfa58e3120ee5288c956df2b2a15e301782c5f",
    "pyodide.asm.js": "6b4c90de5b7172873f04f21884d0e9d2274e305fe32116558fe3e4fbe3618d51",
    "pyodide.asm.wasm": "a50dd1843f805a0b7c45b61037ee0d7b26dfe85efe0e18ef95a34ad24e401f5f",
    "python_stdlib.zip": "16611534726e5d8ac2bd8f926410b2dcb8d6f49aa24913463533b457a2115c16",
    "pyodide-lock.json": "9c45b916001a750f4102fc287494f3eab215909c7535c626a20db80fd6333e2c",
}
LICENSES = {
    "Pyodide-LICENSE.txt": (
        "https://raw.githubusercontent.com/pyodide/pyodide/0.27.7/LICENSE",
        "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5",
    ),
    "Python-LICENSE.txt": (
        "https://raw.githubusercontent.com/python/cpython/v3.12.7/LICENSE",
        "3b2f81fe21d181c499c59a256c8e1968455d6689d269aa85373bfb6af41da3bf",
    ),
}
MODULES = (
    "__init__",
    "analytics",
    "config",
    "employee",
    "exports",
    "generator",
    "models",
    "monthly",
    "practice",
    "presets",
    "results",
)


def _fetch(path: Path, url: str, digest: str) -> None:
    if path.is_file() and sha256(path.read_bytes()).hexdigest() == digest:
        return
    with urlopen(url, timeout=90) as response:
        data = response.read()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Invalid checksum for {path.name}")
    path.write_bytes(data)


def _bundle(path: Path) -> None:
    # Use the same pure Python packages as the static samples. Never copy
    # arbitrary project directories or the environment into the public site.
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.write(WEB / "bridge.py", "bridge.py")
        for module in MODULES:
            file = Path("hr_generator") / f"{module}.py"
            archive.write(WEB.parent / file, file)
        for package in ("faker", "openpyxl", "et_xmlfile"):
            for file in distribution(package).files:
                source = file.parts[0] == package and file.suffix == ".py"
                license_file = file.parts[0].endswith(
                    ".dist-info"
                ) and file.name.startswith("LICEN")
                if source or license_file:
                    archive.write(file.locate(), str(file))


def prepare_runtime(destination: Path) -> None:
    """Fetch only Pyodide core, pandas, time zone data and their dependencies."""
    directory = destination / "runtime"
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / "pyodide-lock.json"
    _fetch(lock, CDN + lock.name, CORE[lock.name])
    packages = json.loads(lock.read_text(encoding="utf-8"))["packages"]
    files = {name: (CDN + name, digest) for name, digest in CORE.items()}
    files.update(LICENSES)
    pending = ["pandas", "tzdata"]
    while pending:
        package = packages[pending.pop()]
        name = package["file_name"]
        if name not in files:
            files[name] = (CDN + name, package["sha256"])
            pending.extend(package["depends"])
    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = [
            pool.submit(_fetch, directory / name, url, digest)
            for name, (url, digest) in files.items()
        ]
        _bundle(directory / "generator.zip")
        for task in tasks:
            task.result()
    (directory / "NOTICE.txt").write_text(
        "Pyodide 0.27.7 (MPL 2.0, see Pyodide-LICENSE.txt)\n"
        "Source: https://github.com/pyodide/pyodide/tree/0.27.7\n"
        "Python 3.12.7 (see Python-LICENSE.txt)\n"
        "Source: https://github.com/python/cpython/tree/v3.12.7\n"
        "Third-party Python licenses are included in the wheels and generator.zip.\n",
        encoding="utf-8",
    )
