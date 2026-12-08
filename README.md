# 3psLCCA Core

Python package for performing **Life Cycle Cost Analysis (LCCA)** on bridge structures, with support for road user cost, carbon emission cost, maintenance, and end-of-life stage costs.

## Requirements

- Python >= 3.12

## Installation with pip

The package is not on PyPI. pip installs it directly from GitHub, so git must be installed.

```bash
pip install "git+https://github.com/3psLCCA/3psLCCA-core.git@v1.4.0"   # a release (recommended)
pip install "git+https://github.com/3psLCCA/3psLCCA-core.git@main"     # the latest code
```

To update, run the command again with the new release tag. The list of releases is on the
[Releases](https://github.com/3psLCCA/3psLCCA-core/releases) page.

To use the package in another project, add this line to its `requirements.txt`:

```
three-ps-lcca-core @ git+https://github.com/3psLCCA/3psLCCA-core.git@v1.4.0
```

or to the `dependencies` list in its `pyproject.toml`:

```toml
dependencies = [
    "three-ps-lcca-core @ git+https://github.com/3psLCCA/3psLCCA-core.git@v1.4.0",
]
```

Do not install from the GitHub "Download ZIP" file. It has no git data, so the install cannot find the
version number and fails.

## Installation with conda

Each release is on anaconda.org, in the `<anaconda-user>` channel.

```bash
conda create -n lcca -c <anaconda-user> -c conda-forge python=3.12 three-ps-lcca-core
conda activate lcca
```

To install a specific version, or to update:

```bash
conda install -c <anaconda-user> -c conda-forge three-ps-lcca-core=1.4.0
conda update  -c <anaconda-user> -c conda-forge three-ps-lcca-core
```

Pre-releases (for example `1.4.0rc1`) are in the `rc` label. Install them with
`-c <anaconda-user>/label/rc`.

To use the package in another project, add it to its `environment.yml`:

```yaml
channels:
  - <anaconda-user>
  - conda-forge
dependencies:
  - python=3.12
  - three-ps-lcca-core=1.4.*
```

Each GitHub release also has the `.conda` file attached. You can install that file directly. Use the
name of the file that you downloaded: the part after the version (the build string) changes from build to build.

```bash
conda install ./three-ps-lcca-core-1.4.0-<build>.conda
```

## Check the installation

```bash
python -c "import three_ps_lcca_core; print(three_ps_lcca_core.__version__)"
```

This prints the installed version, for example `1.4.0`.

## Usage

```python
from three_ps_lcca_core.core.main import run_full_lcc_analysis

# input_data holds every input, including construction_costs;
# wpi is required in detailed traffic mode
results = run_full_lcc_analysis(input_data, wpi=wpi)
```

See `src/examples/` for complete input examples.

## Using with JavaScript

The engine also runs in the browser, with no server and no Python install. It uses
[Brython](https://brython.info), which runs Python code in JavaScript.

### Download

Each release on the [Releases](https://github.com/3psLCCA/3psLCCA-core/releases) page has
`three-ps-lcca-core-web-<version>.zip`. Unzip it and put the folder on your own web server, next to
your app. GitHub serves release files only as downloads, so a page cannot load them from GitHub directly.

| File | What it is |
|---|---|
| `three-ps-lcca-core.js` | One script with all parts: Brython 3.15.1 (the Python runtime), only the Python standard library modules that the engine uses, the minified engine and the JavaScript API |
| `LICENSE`, `LICENSE-brython` | Licenses. Keep them with the script. |

To update, replace the whole folder.

### Use

Load the script, then wait for `threePsLcca.ready`:

```html
<script defer src="three-ps-lcca-core-web-1.4.0/three-ps-lcca-core.js"></script>

<script>
  // A deferred script runs before DOMContentLoaded, so threePsLcca exists here
  addEventListener("DOMContentLoaded", function () {
    threePsLcca.ready.then(function (lcca) {
      console.log(lcca.version);                  // "1.4.0"
      const suggestions = lcca.suggestions();     // IRC standard values for the input form
      try {
        const result = lcca.run(input, wpi);      // same input and wpi as in Python; wpi is null in global mode
        console.log(result);
      } catch (error) {
        console.error(error.message);             // for example "ValueError: ..." for a wrong input
      }
    });
  });
</script>
```

- Use `defer` (or add the script later with JavaScript). The script is about 1.8 MB; without `defer`
  in `<head>`, the page waits for it before it shows.
- If your site already uses Brython, do not load this script: it has its own copy of Brython.
- `input` and `wpi` are plain JavaScript objects with the same structure as the Python dictionaries
  (see `src/examples/`). The result has the same structure as the Python result, with the report
  pages in `result.report`. `lcca.run(input, wpi, false)` gives the result without them: about 24 KB
  of JSON for the example input in place of about 88 KB.
- The values go between JavaScript and Python as JSON. A dictionary key that is a number in Python
  is text in the result, as with Python's `json` (for example the cash flow year `1.0` becomes `"1.0"`).
- The browser version never writes debug files.
- `run()` is synchronous: the page waits until the analysis is finished.

### Server settings

- **Compression:** turn on gzip or Brotli for `.js` files. The script is about 1.8 MB
  without compression, about 440 KB with gzip and about 360 KB with Brotli.
- **Content-Security-Policy:** Brython runs the Python code with `eval`. If your site sets a
  Content-Security-Policy, `script-src` must allow `'unsafe-eval'`.
- **First visit:** the first load compiles the engine in the browser. Brython keeps the compiled
  standard library in the browser cache, so later visits start faster.

### How the archive is made

The release workflow (`.github/workflows/release.yml`) builds it from the same wheel that pip users
get, so the browser runs the same code and shows the same version. `web/build.py` does the work:

1. Takes the `three_ps_lcca_core` package from the wheel.
2. Checks that each standard library module the engine imports is in `web/stdlib_modules.txt`.
   If one is missing, the build stops and names it.
3. Minifies the engine and packs it for Brython.
4. Packs only the standard library modules in `web/stdlib_modules.txt`.
5. Downloads `brython.min.js` 3.15.1 and checks its SHA-256.
6. Joins the runtime, the modules, the engine and `web/three-ps-lcca-core.js` (the JavaScript API)
   into one `three-ps-lcca-core.js`.

To build it on your own computer:

```bash
pip install build -r web/requirements.txt
python -m build --wheel
python web/build.py --wheel dist/three_ps_lcca_core-<version>-py3-none-any.whl
```

The archive is written to `dist-web/`. `web/build.py` needs Python 3.15, because it reads the
Brython 3.15 standard library.
