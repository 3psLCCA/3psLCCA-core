from .vehicle_operation_cost import core as VOC
from .congestion import core as congestion
from .value_of_time import main as value_of_time
from .accident_cost import core as accident_cost
from .total_carbon_emission import core as total_carbon_emission
from .calculate_total_ruc_per_day import calculate_total_ruc_per_day
from .vehicle_operation_cost.report import report_data as voc_report
from .accident_cost.report import report_data as accident_report
from .value_of_time.report import report_data as vot_report
from .total_carbon_emission.report import report_data as carbon_report


def calculate_road_user_costs(traffic_input, wpi, reports=None):
    """
    Coordinator for Road User Cost (RUC).
    Optimized to return only the final, congestion-adjusted VOC.
    If 'reports' is a dict, the report pages are added to it by name (e.g. "voc_calc_report").
    """
    report = reports is not None
    if traffic_input is None:
        # InputMetaData.from_dict keeps no traffic block when all counts are 0: the same as ADT = 0
        total_adt = 0
    else:
        total_adt = sum(v.get("vehicles_per_day", 0) for v in traffic_input["vehicle_data"].values())

    # Short-circuit: ADT = 0 means user opts out of all RUC → return zeros.
    # The road block is not read here, because with ADT = 0 it can be left out (VALIDATIONS.md, ADT gate)
    if total_adt == 0:
        return {
            "accident_cost": {
                "total_accident_cost_INR_per_day": 0.0,
                "human_cost_INR_per_day": 0.0,
                "vehicle_damage_cost_INR_per_day": 0.0,
                "calculated_total_daily_accidents": 0.0,
                "accident_severity_distribution_counts": {}
            },
            "vehicle_operation_cost": {
                "distance_total": {"IT": 0.0, "ET": 0.0},
                "time_total": {"IT": 0.0, "ET": 0.0},
                "total": {"IT": 0.0, "ET": 0.0},
                "unit": "Rs/km"
            },
            "value_of_time": {"total_Cost": 0.0, "unit": "Rs./day"},
            "total_carbon_emission": {
                "total_emission_kgCO2e": 0.0,
                "unit": "kgCO2e/day",
                "distance_per_day_km": 0.0
            },
            "total_daily_ruc": 0.0
        }

    additional_rerouting_distance_km = traffic_input["road_and_detour"]["additional_reroute_distance_km"]

    # 1. Accident Cost
    ac_tables = {} if report else None  # accident report tables
    ac = accident_cost.accident_cost(traffic_input, wpi, ac_tables)
    if report:
        reports["accident_calc_report"] = accident_report(ac_tables)

    # 2. Base VOC Calculation (Internal)
    # We need voc_raw to get the Rs/km per vehicle type based on road geometry
    voc_tables = {} if report else None  # VOC report tables, filled by each step
    voc_raw = VOC.main(traffic_input, wpi, voc_tables)

    # 3. Final VOC (Congestion Adjusted)
    # This is your true Vehicle Operating Cost including temporal traffic impacts
    voc_final = congestion.calculate_total_adjusted_costs(
        voc_raw, traffic_input, voc_tables)
    if report:
        reports["voc_calc_report"] = voc_report(voc_tables)

    # 4. Value of Time (VOT)
    vot_tables = {} if report else None  # VOT report tables
    vot = value_of_time.calculate_additional_time_cost(traffic_input, wpi, vot_tables)
    if report:
        reports["vot_calc_report"] = vot_report(vot_tables)

    # 5. Total Carbon Emission
    carbon_tables = {} if report else None  # carbon emission report tables
    tce = total_carbon_emission.calculate_total_carbon_emission(
        traffic_input["vehicle_data"], additional_rerouting_distance_km, carbon_tables)
    if report:
        reports["carbon_calc_report"] = carbon_report(carbon_tables)

    result = {
        "accident_cost": ac,
        "vehicle_operation_cost": voc_final,
        "value_of_time": vot,
        "total_carbon_emission": tce
    }
    return calculate_total_ruc_per_day(result, additional_rerouting_distance_km)