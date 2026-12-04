from .report import table, inputs_rows, vehicle_row, final_rows


def calculate_total_carbon_emission(vehicle_data: dict, distance_per_day_km: float, tables=None) -> dict[str, float | str]:
    """
    Calculate total carbon emissions (kgCO2e) for all vehicles over a given distance per day.

    Total = sum(vehicles_per_day * kgCO2e_per_km * distance_per_day_km)

    Parameters
    ----------
    vehicle_data : dict
        traffic_input["vehicle_data"]
    distance_per_day_km : float
        Additional distance each vehicle travels per day (km)
    tables : dict, optional
        If given, the report tables are added to it.

    Returns
    -------
    dict
        Total carbon emissions in kgCO2e for the given distance per day
    """

    total_emission = 0.0
    vehicle_rows = []

    # Process each vehicle type
    for vehicle_type, data in vehicle_data.items():
        count = data.get("vehicles_per_day")
        emission_factor = data.get("kgCO2e_per_km")

        try:
            vehicle_total = float(count) * float(emission_factor) * float(distance_per_day_km)
        except (ValueError, TypeError):
            continue

        total_emission += vehicle_total

        vehicle_rows.append(vehicle_row(vehicle_type, count, emission_factor, distance_per_day_km, vehicle_total))

    if tables is not None:
        total_adt = sum(r["ADT"] for r in vehicle_rows)
        tables["inputs"] = table("inputs", inputs_rows(distance_per_day_km))
        tables["emission_by_vehicle"] = table("emission_by_vehicle", vehicle_rows)
        tables["final_emission_per_day"] = table("final_emission_per_day",
                                                 final_rows(total_adt, distance_per_day_km, total_emission))

    return {
        "total_emission_kgCO2e": total_emission,
        "unit": "kgCO2e/day",
        "distance_per_day_km": distance_per_day_km,
        "Note": "This value represents the total carbon emissions per day for the given distance traveled. "
        "To get total emissions over multiple days or different distances, multiply accordingly."
    }
