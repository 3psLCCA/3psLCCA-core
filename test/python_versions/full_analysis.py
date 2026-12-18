"""The program that test_python_versions.py runs on every Python version.

It runs the full analysis on the example inputs and prints the results as JSON on one line.
It uses the package installed in the venv, which test_python_versions.py reinstalls on every run.
"""
import json
import os
import sys

# The example inputs; the engine itself comes from the installed package
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "examples"))

from Input import Input  # noqa: E402
from Input_global import Input_global  # noqa: E402
from wpi import wpi  # noqa: E402
from three_ps_lcca_core import run_full_lcc_analysis  # noqa: E402

results = {
    "detailed": run_full_lcc_analysis(Input, wpi=wpi, cash_flow=True),
    "detailed_with_clashes": run_full_lcc_analysis(Input, wpi=wpi, cash_flow=True, detect_clashes=True),
    "global": run_full_lcc_analysis(Input_global, cash_flow=True),
}
# The analysis returns its input errors instead of raising: stop here, so the same
# errors on every version do not count as the same output
for name, output in results.items():
    if not output["success"]:
        sys.exit(f"{name}: the analysis did not run: {output['errors']}")

# default=str: any value JSON cannot hold is compared as text
print(json.dumps(results, sort_keys=True, default=str))
