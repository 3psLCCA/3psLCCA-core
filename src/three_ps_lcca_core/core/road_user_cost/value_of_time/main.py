from . import IRCSP302019Table6_Table7 as IRC
from ..carriage_width_info.carriagewayStandards import CarriagewayStandards
from .report import table, inputs_rows, vehicle_row, final_rows


def calculate_additional_time_cost(traffic_input, wpi, tables=None):
    """
    Calculate additional travel time cost (Rs./day) using ADTD.
    If 'tables' is a dict, the report tables are added to it.
    """

    # Extract vehicle data
    vehicle_input = traffic_input['vehicle_data']
    road = traffic_input['road_and_detour']
    additional_hours = road['additional_travel_time_min'] / 60  # convert minutes to hours

    # Set up travel time and occupancy values
    travel_time_values = IRC.valueofTravelTime(CarriagewayStandards.get_velocity_class(
        road["alternate_road_lane_type"]))
    occupancy = IRC.average_occupancy()

    wpi_block = wpi["WPI"]

    total_cost = 0
    vehicle_rows = []

    # Loop through each vehicle type in the input data
    for vehicle, vehicle_info in vehicle_input.items():
        if vehicle not in travel_time_values:
            raise ValueError(f"Unknown vehicle type: '{vehicle}'")

        # Extract vehicle-specific data
        count = vehicle_info["vehicles_per_day"]
        base_vot = travel_time_values[vehicle]  # Rs./hour
        persons = occupancy.get(vehicle, 1)     # persons/vehicle

        # Adjust based on WPI factor
        wpi_factor = wpi_block.get(vehicle, {}).get("vot_cost")
        if wpi_factor is None:
            raise ValueError(
                f"Missing WPI factor for vehicle type: '{vehicle}'")

        adjusted_vot = base_vot * wpi_factor  # Rs./hour
        cost = adjusted_vot * additional_hours * persons * count

        total_cost += cost

        vehicle_rows.append(vehicle_row(vehicle, count, persons, base_vot, wpi_factor,
                                        adjusted_vot, additional_hours, cost))

    if tables is not None:
        total_adt = sum(v["vehicles_per_day"] for v in vehicle_input.values())
        tables["inputs"] = table("inputs", inputs_rows(road, additional_hours))
        tables["vot_by_vehicle"] = table("vot_by_vehicle", vehicle_rows)
        tables["final_vot_per_day"] = table("final_vot_per_day",
                                            final_rows(total_adt, additional_hours, total_cost))

    return {"total_Cost": total_cost, "unit": "Rs./day"}
