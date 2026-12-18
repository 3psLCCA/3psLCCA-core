"""
3psLCCA Example Execution Script
--------------------------------
This script demonstrates how to run the Life Cycle Cost Analysis (LCCA)
using the 3psLCCA core engine.

IMPORTANT:
The execution mode is controlled inside:

Input["general_parameters"]["use_global_road_user_calculations"]

If False  -> traffic_and_road_data must be provided
If True   -> daily_road_user_cost_with_vehicular_emissions must be provided
"""

import json
import os
from three_ps_lcca_core import run_full_lcc_analysis, get_IRC_standard_suggestions


# Import user-defined structured inputs
from Input import Input
from Input_global import Input_global
from wpi import wpi


# ============================================================
# 1. RUN ANALYSIS FUNCTION
# ============================================================


def execute_analysis(input_data):
    """
    Runs the LCCA analysis using provided input dictionary.
    """

    # stage costs are inside input_data: initial_stage, use_stage and end_of_life
    output = run_full_lcc_analysis(input_data, wpi=wpi)
    # output = {"success": bool, "errors": [...], "result": {...} or None, "warnings": [...]}
    print("success:", output["success"])
    print("warnings:", json.dumps(output["warnings"], indent=2))
    print("errors:", json.dumps(output["errors"], indent=2))

    if not output["success"]:
        return None

    print("LCC analysis completed.")
    return output["result"]


# ============================================================
# 2. MAIN EXECUTION
# ============================================================

# python examples/example.py
if __name__ == "__main__":
# =======================================================================
    # run file from project root with:
    # python examples/example.py   (needs the package installed)
# ======================================================================
    print("--------------------------------------------------")
    print("Running 3psLCCA Analysis")
    print("--------------------------------------------------")

    # ----------------------------------------------------------
    # Choose which Input to use:
    #
    # Option 1 -> Input (Detailed traffic mode)
    # Option 2 -> Input_global (Global RUC mode)
    #
    # NOTE:
    # The actual calculation mode is controlled INSIDE
    # general_parameters["use_global_road_user_calculations"]
    # ----------------------------------------------------------

    results = execute_analysis(Input)

    # To use global mode instead, comment above and uncomment:
    # results = execute_analysis(Input_global)

    if results:
        # Full results go to output.txt next to this file
        output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output.txt")
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        print(f"Results written to {output_path}")
    else:
        print("No results generated due to error.")

    print("\n--- IRC STANDARD SUGGESTIONS ---")
    suggestions = get_IRC_standard_suggestions()
    print(json.dumps(suggestions, indent=2))
