"""Run the same program on every Python version and check that the outputs agree.

The program is python_versions/full_analysis.py: the full analysis on the example inputs.
Before it runs, the package is built once into a wheel and installed into every venv, so
each venv always runs the current code. Each Python version needs a venv in
.venvs/ at the repo root (the folder is git-ignored). On Windows, to make them:

    py install 3.8 3.9 3.10 3.11 3.12 3.13 3.14 3.15
    py -V:3.8 -m venv .venvs/py38        (and the same for each version)

On Linux or macOS, use python3.8 -m venv .venvs/py38 and so on.

Run with pytest, or directly to see each version's result:

    python test/test_python_versions.py

Numbers are compared with a small tolerance: Python 3.12 adds floats a little more
exactly, so the last digit can differ between versions.
"""
import glob
import json
import math
import os
import subprocess
import sys
import tempfile

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRAM = os.path.join(REPO, "test", "python_versions", "full_analysis.py")

RELATIVE_TOLERANCE = 1e-9


def venv_pythons():
    """The python of each venv in .venvs/, oldest version first, as {name: path}."""
    pythons = {}
    for venv in glob.glob(os.path.join(REPO, ".venvs", "*")):
        for python in ("Scripts/python.exe", "bin/python"):
            path = os.path.join(venv, python)
            if os.path.exists(path):
                pythons[os.path.basename(venv)] = path
    return dict(sorted(pythons.items(), key=lambda item: version_of(item[1])))


def version_of(python):
    output = subprocess.run([python, "-c", "import sys; print(sys.version_info[:3])"],
                            capture_output=True, text=True, check=True).stdout
    return tuple(int(part) for part in output.strip("()\n").split(","))


def install_current_package(pythons):
    """Build the package once into a wheel and install it into every venv, so none is stale."""
    with tempfile.TemporaryDirectory() as wheel_dir:
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--quiet", "--disable-pip-version-check", "--no-deps", "--wheel-dir", wheel_dir, REPO],
                       check=True)
        wheel = glob.glob(os.path.join(wheel_dir, "*.whl"))[0]
        for python in pythons.values():
            subprocess.run([python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-deps", "--force-reinstall", wheel],
                           check=True)


def run_program(python):
    """Run the program with this python and return its JSON output."""
    result = subprocess.run([python, PROGRAM], capture_output=True, text=True, cwd=REPO)
    if result.returncode != 0:
        raise AssertionError(f"{python} failed:\n{result.stderr}")
    return json.loads(result.stdout)


def differences(a, b, path="output"):
    """Every place where a and b differ, as text. Floats may differ by RELATIVE_TOLERANCE."""
    if isinstance(a, dict) and isinstance(b, dict):
        found = []
        for key in sorted(set(a) | set(b)):
            if key not in a or key not in b:
                found.append(f"{path}.{key}: only in one output")
            else:
                found += differences(a[key], b[key], f"{path}.{key}")
        return found
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{path}: lists have {len(a)} and {len(b)} items"]
        found = []
        for index, (item_a, item_b) in enumerate(zip(a, b)):
            found += differences(item_a, item_b, f"{path}[{index}]")
        return found
    if isinstance(a, float) or isinstance(b, float):
        both_numbers = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (a, b))
        if both_numbers and math.isclose(a, b, rel_tol=RELATIVE_TOLERANCE, abs_tol=1e-12):
            return []
    elif a == b and type(a) is type(b):
        # The type check keeps True and 1 apart
        return []
    return [f"{path}: {a!r} vs {b!r}"]


def test_all_python_versions_give_the_same_output():
    pythons = venv_pythons()
    if len(pythons) < 2:
        pytest.skip("needs at least two venvs in .venvs/ (see the top of this file)")
    install_current_package(pythons)

    names = list(pythons)
    newest = names[-1]
    expected = run_program(pythons[newest])
    problems = []
    for name in names[:-1]:
        for difference in differences(run_program(pythons[name]), expected):
            problems.append(f"{name} vs {newest}: {difference}")
    assert not problems, "\n".join(problems)


if __name__ == "__main__":
    pythons = venv_pythons()
    install_current_package(pythons)
    newest = list(pythons)[-1]
    expected = run_program(pythons[newest])
    for name, python in pythons.items():
        found = differences(run_program(python), expected)
        print(f"{name:6} {'same as ' + newest if not found else 'DIFFERS'}")
        for difference in found:
            print("   ", difference)
