"""Input: the project, its road user cost data, and the amounts of the three stages
(initial stage, use stage and end of life), as in the 3psLCCA paper.
The road user cost data is either the traffic and the WPI (India mode) or the daily
road user cost itself (global mode).

The schema of each block is in inputs/validate/, one small file per block.
validate_input() checks an input dict against them and returns a clean copy for the calculation.

Amounts are in the project currency; emissions are in kgCO2e and are priced
with social_cost_of_carbon_per_tco2e.

Sign rule: see validate/stages.py and VALIDATIONS.md, section 7.
"""
import warnings

from three_ps_lcca_core.inputs.input_validation import shown, validate_at
from three_ps_lcca_core.inputs.validate.general import GENERAL_PARAMETERS, check_general_parameters
from three_ps_lcca_core.inputs.validate.ruc.global_ruc import DAILY_RUC, validate_global_ruc_input
from three_ps_lcca_core.inputs.validate.stages import (END_OF_LIFE, INITIAL_STAGE, USE_STAGE,
                                                       check_build_and_demolish, check_occurrences,
                                                       use_stage_warnings)
from three_ps_lcca_core.inputs.validate.ruc.india import validate_india_ruc_input, validate_wpi


def validate_stages(data, errors):
    """The blocks shared by the detailed and the global input."""
    clean = {
        "general_parameters": validate_at(data, "general_parameters", GENERAL_PARAMETERS, errors,
                                          check_general_parameters),
        "initial_stage": validate_at(data, "initial_stage", INITIAL_STAGE, errors),
        "use_stage": validate_at(data, "use_stage", USE_STAGE, errors),
        "end_of_life": validate_at(data, "end_of_life", END_OF_LIFE, errors),
    }
    if clean["general_parameters"] and clean["use_stage"]:
        errors.extend(check_occurrences(clean["general_parameters"], clean["use_stage"]))
        for message in use_stage_warnings(clean["general_parameters"], clean["use_stage"]):
            warnings.warn(message, UserWarning, stacklevel=2)
    if clean["general_parameters"] and clean["end_of_life"]:
        errors.extend(check_build_and_demolish(clean["general_parameters"], clean["end_of_life"]))
    return clean


def global_mode_flag(general):
    """use_global_road_user_calculations as sent, or None when it is missing.
    general is the raw general_parameters block (not the clean one), so the road user
    cost block is still checked when another general parameter is wrong."""
    return general.get("use_global_road_user_calculations") if isinstance(general, dict) else None


def validate_input(data, wpi=None):
    """Check the input (detailed or global), and in India mode with traffic the WPI too.

    Returns a dict:
        success: True when the input has no problems.
        errors:  every problem found, one line each (empty on success).
        inputs:  the clean copy for the calculation, or None when success is False.
                 It has daily_road_user_cost_with_vehicular_emissions in global mode, and
                 traffic_and_road_data and wpi in India mode (both None when there is no traffic).
    """
    if not isinstance(data, dict):
        return {"success": False, "errors": [f"input: must be a dict of values, got {shown(data)}"], "inputs": None}

    errors = []
    clean = validate_stages(data, errors)
    flag = global_mode_flag(data.get("general_parameters"))
    if flag is True:
        clean[DAILY_RUC] = validate_global_ruc_input(data, errors)
    elif flag is False:
        clean["traffic_and_road_data"] = validate_india_ruc_input(data.get("traffic_and_road_data"), errors)
        clean["wpi"] = None
        # The WPI is used only when there is traffic
        if clean["traffic_and_road_data"] is not None:
            checked_wpi = validate_wpi(wpi)
            errors.extend(checked_wpi["errors"])
            clean["wpi"] = checked_wpi["inputs"]
    # Any other value: the mode is unknown, so neither block is checked.
    # The flag's own error is already listed under general_parameters.

    if errors:
        return {"success": False, "errors": errors, "inputs": None}
    return {"success": True, "errors": [], "inputs": clean}
