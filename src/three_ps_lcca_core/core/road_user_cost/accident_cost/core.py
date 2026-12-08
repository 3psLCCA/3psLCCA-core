from .IRCSP302019Table8_Table9 import (
    table8_Economic_Cost_for_Different_Type_of_Accidents,
    table9_Economic_Cost_of_Quantum_of_Vehicle_Damage_due_to_Accidents
)
from ... import standard_keys as c
from .report import table, inputs_rows, human_row, damage_row, final_rows


def severity_wpi_factor(vehicle_data, wpi_table, severity):
    """
    WPI factor for one severity: the average of the vehicle WPI rows, weighted by accident share.
    The same as the human cost of each vehicle type, added up. If all shares are 0, a plain average.
    """
    vehicle_keys = [v_key for v_key in vehicle_data if v_key in wpi_table]
    assert vehicle_keys, "WPI has no row for any vehicle type in the traffic data"

    shares = {v_key: vehicle_data[v_key].get("accident_share_percent", 0) for v_key in vehicle_keys}
    share_total = sum(shares.values())
    if share_total == 0:
        return sum(wpi_table[v_key][severity] for v_key in vehicle_keys) / len(vehicle_keys)

    weighted_sum = sum(shares[v_key] * wpi_table[v_key][severity] for v_key in vehicle_keys)
    return weighted_sum / share_total


def accident_cost(traffic_input, wpi, tables=None):
    """
    Calculates total accident cost (INR/day)
    - Uses exposure-based accident calculation
    - Uses severity distribution for human cost, with the severity WPI of each vehicle
      weighted by its accident share
    - Uses vehicle accident % distribution for vehicle damage cost
    If 'tables' is a dict, the report tables are added to it.
    """

    # ------------------------------------------------------------------
    # 1. Extract Inputs
    # ------------------------------------------------------------------
    add_in = traffic_input["road_and_detour"]
    vehicle_data = traffic_input["vehicle_data"]
    severity_dist_percent = traffic_input["accident_severity_distribution"]

    # ------------------------------------------------------------------
    # 2. Exposure-Based Total Accident Calculation
    # ------------------------------------------------------------------
    dist_km = add_in["additional_reroute_distance_km"]
    crash_rate_annual = add_in["crash_rate_accidents_per_million_road_km_per_day"]
    wz_multiplier = add_in["work_zone_multiplier"]

    # Annual crash rate per million vehicle-km → daily accidents
    total_daily_accidents = (
        crash_rate_annual * wz_multiplier * dist_km
    ) / 1_000_000

    # ------------------------------------------------------------------
    # 3. Human Cost Calculation
    # ------------------------------------------------------------------
    human_cost_table = table8_Economic_Cost_for_Different_Type_of_Accidents()
    human_cost = 0
    calculated_severity_counts = {}
    human_rows = []

    for key, weight in severity_dist_percent.items():
        severity = key.removesuffix("_percent")  # input minor_percent -> table key minor
        severity_count = total_daily_accidents * weight / 100
        calculated_severity_counts[severity] = severity_count

        base_cost = human_cost_table[severity]
        wpi_factor = severity_wpi_factor(vehicle_data, wpi["WPI"], severity)
        adjusted_cost = base_cost * wpi_factor

        total_sev_cost = severity_count * adjusted_cost
        human_cost += total_sev_cost

        human_rows.append(human_row(severity, weight, severity_count, base_cost,
                                    wpi_factor, adjusted_cost, total_sev_cost))

    # ------------------------------------------------------------------
    # 4. Vehicle Damage Cost (using accident % distribution)
    # ------------------------------------------------------------------
    damage_table = table9_Economic_Cost_of_Quantum_of_Vehicle_Damage_due_to_Accidents()
    vehicle_damage_cost = 0
    damage_rows = []

    for v_key, v_info in vehicle_data.items():
        lookup_key = c.O_BUSES if v_key == c.D_BUSES else v_key

        accident_pct = v_info.get("accident_share_percent", 0)  # missing share -> 0%

        veh_accident_count = total_daily_accidents * accident_pct / 100

        base_dmg_cost = damage_table[lookup_key]
        wpi_factor = wpi["WPI"][lookup_key]["property_damage"]
        adj_dmg_cost = base_dmg_cost * wpi_factor

        total_veh_dmg_cost = veh_accident_count * adj_dmg_cost
        vehicle_damage_cost += total_veh_dmg_cost

        damage_rows.append(damage_row(v_key, v_info.get("vehicles_per_day"), accident_pct,
                                      veh_accident_count, base_dmg_cost, wpi_factor,
                                      adj_dmg_cost, total_veh_dmg_cost))

    # ------------------------------------------------------------------
    # 5. Final Result
    # ------------------------------------------------------------------
    total_cost = human_cost + vehicle_damage_cost

    result = {
        "total_accident_cost_INR_per_day": total_cost,
        "human_cost_INR_per_day": human_cost,
        "vehicle_damage_cost_INR_per_day": vehicle_damage_cost,
        "calculated_total_daily_accidents": total_daily_accidents,
        "accident_severity_distribution_counts": calculated_severity_counts
    }

    if tables is not None:
        tables["inputs"] = table("inputs", inputs_rows(add_in, total_daily_accidents))
        tables["human_cost_by_severity"] = table("human_cost_by_severity", human_rows)
        tables["vehicle_damage_by_vehicle"] = table("vehicle_damage_by_vehicle", damage_rows)
        tables["final_accident_cost_per_day"] = table(
            "final_accident_cost_per_day", final_rows(total_daily_accidents, human_cost, vehicle_damage_cost))

    return result
