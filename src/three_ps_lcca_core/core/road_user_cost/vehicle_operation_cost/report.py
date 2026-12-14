"""
Tables for the VOC calculation (voc_per_km), laid out as report/template/voc_calc_report.json.
Each VOC step adds its table to a shared 'tables' dict as {"_notes": ..., "rows": [...]};
report_data() builds the report page (written to report/voc_calc_report.json in debug mode).
"""

from ... import standard_keys as c

NOTES = {
    "inputs": "Road geometry, hourly traffic capacity, and peak-hour traffic distribution inputs for the alternate route. Total Rise and Fall (RF) = Road Rise (RS) + Road Fall (FL). Standard unit prices, tyre lives, and fuel/lubricant rates are taken from IRC SP 30:2019 Table C1; PCU factors are taken from IRC 106:1990.",
    "vehicle_speed": "Speed (km/hr) for each active vehicle class (ADT > 0), computed from lane type, Roughness (RG), Rise & Fall (RF), and carriageway width. The time costs in Step 1 depend on this speed.",
    "component_breakdown": "Step 1 — Per-component unit costs (Rs/km/veh) for each active vehicle class (ADT > 0). Costs are shown Including Tax (IT) and Excluding Tax (ET). For each component: Adjusted Cost = Base Cost × WPI. Distance conversions from Raw Qty: Tyre Cost = (Tyre Price × Number of Wheels) / Tyre Life (0 if Tyre Life is 0 or negative, with a warning); Fuel Cost = weighted sum of (Petrol/Diesel Consumption × Fuel Price / 1000) by petrol-diesel ratio (WPI shown is the effective petrol/diesel blend); Engine Oil = (Consumption × Oil Price) / 1000; Other Oil & Grease = (Consumption × Price) / 10000; Spare Parts & Maintenance Labour = Raw Value / 100 (Maintenance Labour uses the same base value for both IT and ET and is scaled by the Spare Parts WPI). Time costs (Fixed, Depreciation, Crew, Passenger Time, Commodity Holding) are already in Rs/km/veh before multiplying by their respective WPI.",
    "vehicle_voc": "Step 2a — Base VOC per vehicle class (ordinary and deluxe buses combined as buses). Speed (km/hr) is computed from lane type, Roughness (RG), Rise & Fall (RF), and carriageway width. Dist_IT/ET = sum of Adjusted Distance Costs from Step 1; Time_IT/ET = sum of Adjusted Time Costs from Step 1 (Rs/km/veh).",
    "pcu": "Step 2b — Traffic PCU per vehicle class. Traffic Share (%) = (ADT / Total ADT) × 100. PCU factor (IRC 106:1990): uses the 5% value if Share < 5%, the 10% value if Share >= 10%, or linearly interpolates as PCU_5 + (PCU_10 - PCU_5) × (Share - 5) / 5 when 5% <= Share < 10%. Daily PCU = ADT × PCU.",
    "vehicle_voc_and_pcu": "Step 2 — Traffic PCU & Base VOC Summary per vehicle class. Traffic Share (%) = (ADT / Total ADT) × 100. PCU factor (IRC 106:1990): uses the 5% value if Share < 5%, the 10% value if Share >= 10%, or linearly interpolates as PCU_5 + (PCU_10 - PCU_5) × (Share - 5) / 5 when 5% <= Share < 10%. Daily PCU = ADT × PCU. Speed (km/hr) is computed from lane type, Roughness (RG), Rise & Fall (RF), and carriageway width; ordinary and deluxe buses share the bus model. Dist_IT/ET = sum of Adjusted Distance Costs from Step 1; Time_IT/ET = sum of Adjusted Time Costs from Step 1 (Rs/km/veh).",
    "congestion_states_and_voc": "Step 3 — Temporal Congestion Adjustment across peak hours and the remaining off-peak hours of the 24-hour day. For each peak hour, Hourly PCU = Total Daily PCU × peak traffic share. For the off-peak period (Hrs = 24 minus number of peak hours; Share = 1 minus sum of peak shares), Hourly PCU = (Total Daily PCU × off-peak share) / off-peak Hrs. V/C (Calculated) = Hourly PCU / Hourly Capacity, and V/C (Used) = minimum of V/C (Calculated) and 1.0. Raw congestion factors (cd_Calc for distance, ct_Calc for time) are computed from IRC SP 30:2019 Tables 10 & 11 equations using road lane class and V/C (Used), and then clamped between 1.0 and 2.0 to get cd and ct (values below 1.0 become 1.0; values above 2.0 become 2.0). If Free-Flow is enabled during off-peak, cd and ct are set to 1.0. Effective Vehicles (Eff_Veh) = ADT × Share. Adjusted Distance Cost (Adj_Dist_IT/ET) = Dist_IT/ET × cd × Eff_Veh; Adjusted Time Cost (Adj_Time_IT/ET) = Time_IT/ET × ct × Eff_Veh (Rs/km).",
    "final_voc_per_km": "Step 4 — Final VOC per km (Rs/km). Dist_IT, Dist_ET, Time_IT, and Time_ET are the sums of Adj_Dist_IT, Adj_Dist_ET, Adj_Time_IT, and Adj_Time_ET across all periods and vehicle classes in Step 3. Total_IT = Dist_IT + Time_IT; Total_ET = Dist_ET + Time_ET. The final voc_per_km is Total_ET (Economic Total, Excluding Tax), which is multiplied by the additional rerouting distance (km) to obtain the daily VOC component of Road User Cost.",
}

# component -> (raw quantity key in the model output, unit); None = no single raw quantity
DIST_COMPONENTS = {
    "tyre_cost": (c.TYRE_LIFE, "km/tyre"),
    "fuel_cost": (c.FUEL_COST, "L/1000km"),
    c.ENGINE_OIL: (c.ENGINE_OIL, "L/1000km"),
    c.OTHER_OIL: (c.OTHER_OIL, "L/10000km"),
    c.GREASE: (c.GREASE, "kg/10000km"),
    c.SP: (None, "paise/km"),
    c.ML: (c.ML, "paise/km"),
}
TIME_COMPONENTS = ["fixed_cost", "depreciation_cost", "crew_cost",
                   "passenger_time_cost", "commodity_holding_cost"]


def r(x, n=4):
    return None if x is None else round(x, n)


def table(name, rows):
    return {"_notes": NOTES[name], "rows": rows}


def inputs_rows(road):
    return [
        {"Param": "Alternate Road Lane Type", "Key": "alternate_road_lane_type", "Value": road.get("alternate_road_lane_type"), "Unit": "-"},
        {"Param": "Carriageway Width", "Key": "carriage_width_in_m", "Value": road.get("carriage_width_in_m"), "Unit": "m"},
        {"Param": "Road Roughness (RG)", "Key": "road_roughness_mm_per_km", "Value": road.get("road_roughness_mm_per_km"), "Unit": "mm/km"},
        {"Param": "Road Rise (RS)", "Key": "road_rise_m_per_km", "Value": road.get("road_rise_m_per_km"), "Unit": "m/km"},
        {"Param": "Road Fall (FL)", "Key": "road_fall_m_per_km", "Value": road.get("road_fall_m_per_km"), "Unit": "m/km"},
        {"Param": "Rise and Fall (RF)", "Key": "rf_rise_and_fall_factor", "Value": road.get("road_rise_m_per_km") + road.get("road_fall_m_per_km"), "Unit": "m/km"},
        {"Param": "Hourly Capacity", "Key": c.HOURLY_CAPACITY, "Value": road.get(c.HOURLY_CAPACITY), "Unit": "PCU/hr"},
        {"Param": "Force Free-Flow", "Key": c.FORCE_FREE_FLOW_OFF_PEAK, "Value": road.get(c.FORCE_FREE_FLOW_OFF_PEAK, False), "Unit": "bool"},
        {"Param": "Peak Distribution", "Key": c.PEAK_HOURLY_DISTRIBUTION, "Value": road.get(c.PEAK_HOURLY_DISTRIBUTION), "Unit": "-"},
    ]


def _component_row(vehicle, kind, comp, raw, unit, entry):
    dbg = entry["WPI_Debugger"]
    base_it = dbg.get("base_it", dbg.get("base"))
    base_et = dbg.get("base_et", dbg.get("base"))
    adj_it = entry.get(c.IT, entry.get(c.VALUE))
    adj_et = entry.get(c.ET, entry.get(c.VALUE))
    # fuel blends petrol and diesel WPI: show the effective multiplier
    wpi = dbg["multiplier"] if "multiplier" in dbg else (adj_et / base_et if base_et else None)
    return {
        "Vehicle": vehicle, "Type": kind, "Component": comp,
        "Raw_Qty": r(raw), "Unit": unit,
        "Base_IT": r(base_it), "Base_ET": r(base_et), "WPI": r(wpi),
        "Adj_IT": r(adj_it), "Adj_ET": r(adj_et),
    }


def speed_rows(base, adjusted):
    """Speed (km/hr) of each vehicle that has a row in the component breakdown."""
    return [{"Vehicle": vt, "Speed_kmph": r(base[vt]["velocity"][c.VALUE])}
            for vt in adjusted["distanceCost"]]


def component_rows(base, adjusted):
    """base: model output before WPI; adjusted: WPI-adjusted components (with WPI_Debugger)."""
    rows = []
    for vt, dc in adjusted["distanceCost"].items():
        dist = base[vt]["VOC_summary"]["distance_related"]
        for comp, (raw_key, unit) in DIST_COMPONENTS.items():
            raw = None
            if comp == "fuel_cost":
                dbg = dc[comp]["WPI_Debugger"]
                raw = dbg["petrol_ratio"] * dist[raw_key][c.PETROL] + dbg["diesel_ratio"] * dist[raw_key][c.DIESEL]
            elif raw_key:
                raw = dist[raw_key][c.VALUE]
                if comp == c.ML:
                    raw *= 100  # stored in Rs/km; raw value is paise/km
            rows.append(_component_row(vt, "Dist", comp, raw, unit, dc[comp]))
        tc = adjusted["timeCost"][vt]
        for comp in TIME_COMPONENTS:
            rows.append(_component_row(vt, "Time", comp, None, "Rs/km", tc[comp]))
    return rows


def vehicle_rows(base, summary, vehicle_info):
    """Per model vehicle: ADT, speed, and WPI-adjusted distance/time cost (Rs/km/veh)."""
    rows = []
    for vt, adt in vehicle_info.items():
        if vt not in base:
            continue
        d, t = summary["distanceCost"][vt], summary["timeCost"][vt]
        rows.append({
            "Vehicle": vt, "ADT": adt, "Speed_kmph": r(base[vt]["velocity"][c.VALUE]),
            "Dist_IT": r(d[c.IT]), "Dist_ET": r(d[c.ET]),
            "Time_IT": r(t[c.IT]), "Time_ET": r(t[c.ET]),
        })
    return rows


def report_data(tables):
    """The report page for the VOC tables collected during the calculation."""
    voc = {row["Vehicle"]: row for row in tables["vehicle_voc"]["rows"]}
    step2 = []
    for row in tables["pcu"]["rows"]:
        model = "buses" if row["Vehicle"] in ("ordinary_buses", "deluxe_buses") else row["Vehicle"]
        v = voc.get(model, {})
        step2.append({
            "Vehicle": row["Vehicle"], "ADT": row["ADT"], "Share_Pct": row["Share_Pct"],
            "PCU": row["PCU"], "Daily_PCU": row["Daily_PCU"], "Speed_kmph": v.get("Speed_kmph"),
            "Dist_IT": v.get("Dist_IT"), "Dist_ET": v.get("Dist_ET"),
            "Time_IT": v.get("Time_IT"), "Time_ET": v.get("Time_ET"),
        })

    return {
        "report_title": "VOC Calculation Report (voc_per_km)",
        "tables": {
            "inputs": tables["inputs"],
            "vehicle_speed": tables["vehicle_speed"],
            "component_breakdown": tables["component_breakdown"],
            "vehicle_voc_and_pcu": table("vehicle_voc_and_pcu", step2),
            "congestion_states_and_voc": tables["congestion_states_and_voc"],
            "final_voc_per_km": tables["final_voc_per_km"],
        },
    }
