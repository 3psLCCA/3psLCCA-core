"""Build the browser archive of three_ps_lcca_core from a built wheel.

    pip install -r web/requirements.txt
    python -m build --wheel
    python web/build.py --wheel dist/three_ps_lcca_core-1.4.0-py3-none-any.whl --out dist-web

The archive has one script, three-ps-lcca-core.js, with the Brython runtime, only the stdlib
modules in web/stdlib_modules.txt, the minified engine and the JavaScript API, and the two
license files. The engine comes from the wheel, so the
browser runs the same files as pip and gets the version from the release tag.
"""

import argparse
import ast
import hashlib
import json
import pathlib
import shutil
import tempfile
import urllib.request
import zipfile

import brython
import python_minifier
from brython import make_package

WEB_DIR = pathlib.Path(__file__).resolve().parent
PACKAGE_NAME = "three_ps_lcca_core"
ARCHIVE_PREFIX = "three-ps-lcca-core-web"

BRYTHON_VERSION = "3.15.1"
# The pip package of Brython has no brython.min.js; download it from npm and check the hash
RUNTIME_URL = f"https://cdn.jsdelivr.net/npm/brython@{BRYTHON_VERSION}/brython.min.js"
RUNTIME_SHA256 = "73b0829c3c05e2282258d73adff7fe9e4687540889a5e110ecc740bc4014c12a"
DOWNLOAD_TIMEOUT_SECONDS = 60

# Keep annotations: dataclasses read them at run time
MINIFY_OPTIONS = {
    "remove_annotations": False,
    "hoist_literals": False,
    "remove_literal_statements": True,
    "rename_globals": False,
    "rename_locals": True,
}


def read_module_list():
    lines = (WEB_DIR / "stdlib_modules.txt").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def load_brython_stdlib():
    """Return the module table of the brython_stdlib.js that comes with the brython pip package."""
    stdlib_file = pathlib.Path(brython.__file__).parent / "data" / "brython_stdlib.js"
    text = stdlib_file.read_text(encoding="utf-8")
    table_start = text.index("var scripts = ") + len("var scripts = ")
    table_end = text.rindex("}") + 1
    return json.loads(text[table_start:table_end])


def extract_package(wheel_path, destination):
    """Unzip the package folder of the wheel and return its path and the wheel version."""
    with zipfile.ZipFile(wheel_path) as wheel:
        members = [name for name in wheel.namelist() if name.startswith(PACKAGE_NAME + "/")]
        wheel.extractall(destination, members)
    # Wheel file names are <name>-<version>-<tags>.whl
    version = pathlib.Path(wheel_path).name.split("-")[1]
    return pathlib.Path(destination) / PACKAGE_NAME, version


def imported_top_level_names(package_dir):
    """Top-level names of all absolute imports in the package, other than the package itself."""
    names = set()
    for source_file in package_dir.rglob("*.py"):
        tree = ast.parse(source_file.read_text(encoding="utf-8"), filename=str(source_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names.add(node.module.split(".")[0])
    names.discard(PACKAGE_NAME)
    return names


def check_module_list(package_dir, module_list, stdlib):
    """Stop the build when the engine imports a stdlib module that the archive does not ship."""
    unlisted = sorted(
        name for name in imported_top_level_names(package_dir)
        if name in stdlib and name not in module_list
    )
    if unlisted:
        raise SystemExit(f"error: the engine imports {unlisted}, which web/stdlib_modules.txt does not list. "
                         "Add them and the modules they load in Brython.")
    not_in_brython = sorted(name for name in module_list if name not in stdlib)
    if not_in_brython:
        raise SystemExit(f"error: web/stdlib_modules.txt lists {not_in_brython}, which Brython "
                         f"{BRYTHON_VERSION} does not have.")


def minify_package(package_dir):
    for source_file in package_dir.rglob("*.py"):
        source = source_file.read_text(encoding="utf-8")
        source_file.write_text(python_minifier.minify(source, **MINIFY_OPTIONS), encoding="utf-8")


def write_stdlib_bundle(stdlib, module_list, output_file):
    """Write brython_modules.min.js with only the listed modules, Python ones minified."""
    table = {"$timestamp": stdlib["$timestamp"]}
    for name in module_list:
        entry = list(stdlib[name])
        if entry[0] == ".py":
            entry[1] = python_minifier.minify(entry[1], **MINIFY_OPTIONS)
        table[name] = entry
    module_table = json.dumps(table, separators=(",", ":"))
    output_file.write_text(
        f"__BRYTHON__.use_VFS=true;__BRYTHON__.update_VFS({module_table})\n", encoding="utf-8"
    )


def download_runtime(output_file):
    with urllib.request.urlopen(RUNTIME_URL, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:
        content = response.read()
    digest = hashlib.sha256(content).hexdigest()
    if digest != RUNTIME_SHA256:
        raise SystemExit(f"error: {RUNTIME_URL} has SHA-256 {digest}, expected {RUNTIME_SHA256}.")
    output_file.write_bytes(content)


def join_scripts(part_files, output_file):
    """Write the parts one after the other into one script."""
    # A part can end with ")" and the next start with "(": without ";" JavaScript reads one call
    parts = [part.read_text(encoding="utf-8") for part in part_files]
    output_file.write_text(";\n".join(parts), encoding="utf-8")


def build_folder(wheel_path, folder):
    """Write all files of the archive into folder and return the package version."""
    stdlib = load_brython_stdlib()
    module_list = read_module_list()
    with tempfile.TemporaryDirectory() as staging:
        staging_dir = pathlib.Path(staging)
        package_dir, version = extract_package(wheel_path, staging_dir / "wheel")
        check_module_list(package_dir, module_list, stdlib)
        minify_package(package_dir)
        # Load order: runtime, stdlib modules, engine, JavaScript API
        part_files = [staging_dir / "brython.min.js", staging_dir / "brython_modules.min.js",
                      staging_dir / f"{PACKAGE_NAME}.brython.js", WEB_DIR / "three-ps-lcca-core.js"]
        download_runtime(part_files[0])
        write_stdlib_bundle(stdlib, module_list, part_files[1])
        make_package.make(PACKAGE_NAME, str(package_dir), output_path=str(part_files[2]))
        join_scripts(part_files, folder / "three-ps-lcca-core.js")
    shutil.copy2(WEB_DIR.parent / "LICENSE", folder / "LICENSE")
    shutil.copy2(WEB_DIR / "LICENSE-brython", folder / "LICENSE-brython")
    return version


def main():
    parser = argparse.ArgumentParser(description="Build the browser archive of three_ps_lcca_core.")
    parser.add_argument("--wheel", required=True, help="Path to the built three_ps_lcca_core wheel.")
    parser.add_argument("--out", default="dist-web", help="Output folder. Default: dist-web.")
    args = parser.parse_args()

    if brython.__version__ != BRYTHON_VERSION:
        raise SystemExit(f"error: brython {brython.__version__} is installed; this build needs "
                         f"{BRYTHON_VERSION} (pip install -r web/requirements.txt).")
    out_dir = pathlib.Path(args.out)
    with tempfile.TemporaryDirectory() as work:
        version = build_folder(args.wheel, pathlib.Path(work))
        archive_name = f"{ARCHIVE_PREFIX}-{version}"
        folder = out_dir / archive_name
        if folder.exists():
            shutil.rmtree(folder)
        shutil.copytree(work, folder)
    archive = shutil.make_archive(str(out_dir / archive_name), "zip", root_dir=out_dir, base_dir=archive_name)
    for file in sorted(folder.iterdir()):
        print(f"{file.stat().st_size / 1024:8.0f} KB  {file.name}")
    print(f"archive: {archive}")


if __name__ == "__main__":
    main()
