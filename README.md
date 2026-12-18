<div align="center">

<img src="docs/title.svg" alt="3psLCCA Core" width="640">

**Life cycle cost analysis (LCCA) of bridges, in Python and in the browser**

[![Release workflow](https://github.com/3psLCCA/3psLCCA-core/actions/workflows/release.yml/badge.svg)](https://github.com/3psLCCA/3psLCCA-core/actions/workflows/release.yml)
[![Conda](https://img.shields.io/badge/conda-swas02-blue)](https://anaconda.org/channels/swas02)
[![Python](https://img.shields.io/badge/python-3.8%20to%203.15-blue)](#requirements)
[![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)](pyproject.toml)

[Installation](#installation) · [Input](#input) · [Python](#use-in-python) · [JavaScript](#use-in-javascript) · [Tests](#run-the-tests)
<br>
[VALIDATIONS.md](VALIDATIONS.md) · [Examples](examples/) · [Releases](https://github.com/3psLCCA/3psLCCA-core/releases)

</div>

## Overview

The package calculates the cost of each stage of the bridge life. Each stage is split into three
pillars: **economic**, **environmental** and **social**.

| Stage | What it covers |
|---|---|
| Initial | Construction |
| Use | Maintenance, repair, and the road user cost while work is done |
| Reconstruction | Reconstruction of the bridge |
| End of life | Demolition and disposal |

### Highlights

- **Two modes for the road user cost:** the engine calculates it from the traffic data (detailed),
  or you give the daily value (global).
- **Strict input checks:** a wrong input stops the run with an error that gives the full path of
  the wrong key.
- **Calculation report:** the result can include each calculation step, page by page.
- **Python and browser:** the same engine runs in Python and, through Brython, in JavaScript.
- **No dependencies.**

## Requirements

- Python 3.8 or later. Tested on 3.8, 3.9, 3.10, 3.11, 3.12, 3.13, 3.14 and 3.15.

## Installation

### With pip

The package is not on PyPI. pip installs the latest code of the `main` branch from GitHub, so git
must be installed.

```bash
pip install --upgrade "git+https://github.com/3psLCCA/3psLCCA-core.git"
```

Run the same command again to update. To install one release, add its tag from the
[releases](https://github.com/3psLCCA/3psLCCA-core/releases) to the URL:

```bash
pip install "git+https://github.com/3psLCCA/3psLCCA-core.git@<tag>"
```

To use the package in another project, add it to `requirements.txt`:

```
three-ps-lcca-core @ git+https://github.com/3psLCCA/3psLCCA-core.git
```

or to `pyproject.toml`:

```toml
dependencies = [
    "three-ps-lcca-core @ git+https://github.com/3psLCCA/3psLCCA-core.git",
]
```

> [!WARNING]
> Do not install from the GitHub "Download ZIP" file. It has no git data, so the install cannot find
> the version number and fails.

### With conda

The package is on anaconda.org, in the [`swas02`](https://anaconda.org/channels/swas02) channel.
conda installs the latest release.

```bash
conda create -n lcca -c swas02 -c conda-forge python=3.12 three-ps-lcca-core
conda activate lcca
```

To update:

```bash
conda update -c swas02 -c conda-forge three-ps-lcca-core
```

To use the package in another project, add it to `environment.yml`:

```yaml
channels:
  - swas02
  - conda-forge
dependencies:
  - python=3.12
  - three-ps-lcca-core
```

### Check the installation

```bash
python -c "import three_ps_lcca_core; print(three_ps_lcca_core.__version__)"
```

This prints the installed version.

## Input

> [!IMPORTANT]
> **Read [VALIDATIONS.md](VALIDATIONS.md) before you make an input.** It applies to all cases: Python
> and JavaScript, detailed and global mode. It gives each required key, its unit, the allowed values,
> and the errors and warnings of the engine. A wrong input stops the run with an error that gives the
> full path of the wrong key.

The input has two parts:

- `input_data`: the bridge, the costs, the traffic and the maintenance plan.
- `wpi`: the wholesale price index data.

`general_parameters.use_global_road_user_calculations` selects the mode:

| Value | Mode | What you give |
|---|---|---|
| `False` | Detailed: the engine calculates the road user cost | `traffic_and_road_data`, and `wpi` when there is traffic |
| `True` | Global: you give the daily road user cost | `daily_road_user_cost_with_vehicular_emissions`. No `wpi`. |

[examples/](examples/) has a complete input for each mode. Start from one of them.

## Use in Python

```python
from three_ps_lcca_core import run_full_lcc_analysis

output = run_full_lcc_analysis(input_data, wpi=wpi)   # in global mode: wpi=None
if output["success"]:
    results = output["result"]
else:
    print(output["errors"])   # every problem in the input, one line each
```

It returns `{"success", "errors", "result", "warnings"}`. It does not raise for a bad
input: `success` is False, `errors` lists every problem and `result` is None.
`warnings` lists values to check that did not stop the run.

`input_data` and `wpi` can be plain dictionaries or the typed classes of the package
(`InputMetaData`, `InputGlobalMetaData`, `WPIMetaData`). See [examples/](examples/) for both.

| Argument | Default | What it does |
|---|---|---|
| `input_data` | (required) | The input |
| `wpi` | `None` | The WPI data. Required in detailed mode when there is traffic. |
| `report` | `True` | Adds the report pages to `results["report"]` |
| `debug` | `False` | Writes the inputs and the report pages to JSON files |
| `debug_dir` | `"."` | The folder for the `debug/` and `report/` folders |

`results` has these keys:

| Key | What it holds |
|---|---|
| `initial_stage`, `use_stage`, `reconstruction`, `end_of_life` | The costs of each stage, split into `economic`, `environmental` and `social` |
| `cash_flow` | The costs of each year |
| `warnings` | Warnings about the input. The run continued. |
| `notes` | Information about the input |
| `report` | The calculation steps, page by page (only when `report=True`) |

## Use in JavaScript

The engine also runs in the browser, with no server and no Python install. It uses
[Brython](https://brython.info), which runs Python code in JavaScript.

### Download

Download `three-ps-lcca-core-web-<version>.zip` from the [latest release](https://github.com/3psLCCA/3psLCCA-core/releases/latest).
Unzip it and put the folder on your own web server, next to
your app. GitHub serves release files only as downloads, so a page cannot load them from GitHub
directly.

| File | What it is |
|---|---|
| `three-ps-lcca-core.js` | One script with all parts: Brython 3.15.1 (the Python runtime), only the Python standard library modules that the engine uses, the minified engine and the JavaScript API |
| `LICENSE`, `LICENSE-brython` | Licenses. Keep them with the script. |

To update, replace the whole folder.

### Run

Load the script, then wait for `threePsLcca.ready`:

```html
<!-- This page and the unzipped folder three-ps-lcca-core-web-<version>/ are in the same folder -->
<script defer src="three-ps-lcca-core-web-<version>/three-ps-lcca-core.js"></script>

<script>
  // A deferred script runs before DOMContentLoaded, so threePsLcca exists here
  addEventListener("DOMContentLoaded", function () {
    threePsLcca.ready.then(function (lcca) {
      console.log(lcca.version);                  // the package version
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

- `input` and `wpi` are plain JavaScript objects with the same structure as the Python dictionaries.
  The same rules apply: see [VALIDATIONS.md](VALIDATIONS.md).
- The result has the same structure as the Python result, with the report pages in
  `result.report`. `lcca.run(input, wpi, false)` gives the result without them: about 24 KB of JSON
  for the example input in place of about 88 KB.
- The values go between JavaScript and Python as JSON. A dictionary key that is a number in Python
  is text in the result, as with Python's `json` (for example the cash flow year `1.0` becomes `"1.0"`).
- Use `defer` (or add the script later with JavaScript). The script is about 1.8 MB; without `defer`
  in `<head>`, the page waits for it before it shows.
- If your site already uses Brython, do not load this script: it has its own copy of Brython.
- `run()` is synchronous: the page waits until the analysis is finished.
- The browser version never writes debug files.

### Server settings

- **Compression:** turn on gzip or Brotli for `.js` files. The script is about 1.8 MB
  without compression, about 440 KB with gzip and about 360 KB with Brotli.
- **Content-Security-Policy:** Brython runs the Python code with `eval`. If your site sets a
  Content-Security-Policy, `script-src` must allow `'unsafe-eval'`.
- **First visit:** the first load compiles the engine in the browser. Brython keeps the compiled
  standard library in the browser cache, so later visits start faster.

## Build the browser version

The release workflow (`.github/workflows/release.yml`) builds the archive from the same wheel that
pip users get, so the browser runs the same code and shows the same version. `web/build.py` does
the work:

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

## Run the tests

In a clone of this repository:

```bash
pip install -e . pytest
python -m pytest -q
```

To check that every Python version gives the same results, make one venv per version in `.venvs/` (see the top of `test/test_python_versions.py`), then run:

```bash
python test/test_python_versions.py
```

## Public API

### Python

| Name | Import from | What it does |
|---|---|---|
| `run_full_lcc_analysis(input_data, wpi=None, cash_flow=False, detect_clashes=False)` | `three_ps_lcca_core` | Runs the analysis. Returns `{"success", "errors", "result", "warnings"}`: on failure `errors` lists every problem and `result` is None. |
| `get_IRC_standard_suggestions()` | `three_ps_lcca_core` | Returns the IRC standard values for the input form |
| `__version__` | `three_ps_lcca_core` | The package version |
| `validate_input(data, wpi=None)` | `three_ps_lcca_core.inputs.input` | Checks the input dict (detailed or global), and the WPI in India mode with traffic. Returns `{"success", "errors", "inputs"}`: on failure `errors` lists every problem and `inputs` is None. |
| `validate_wpi(data)` | `three_ps_lcca_core.inputs.validate.ruc.india` | The same for the WPI data; `inputs` is `{"WPI", "year"}` |

### JavaScript

| Name | What it does |
|---|---|
| `threePsLcca.ready` | A promise. It resolves with `threePsLcca` when the engine is loaded. |
| `lcca.run(input, wpi, report = true)` | Runs the analysis and returns the results. `wpi` is `null` in global mode. |
| `lcca.suggestions()` | Returns the IRC standard values for the input form |
| `lcca.version` | The package version |
