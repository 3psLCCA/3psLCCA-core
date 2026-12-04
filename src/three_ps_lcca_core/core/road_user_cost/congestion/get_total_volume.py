from ... import standard_keys as c
from ...utils.dump_to_file import dump_to_file
from ..vehicle_operation_cost.report import table, r

def calculate_total_pcu(vehicle_data, debug=True):
    """
    Calculate PCU factors, total daily PCU, and PCU per hour
    based on IRC 106:1990 using vehicle counts per day.

    Parameters
    ----------
    vehicle_data : dict
        Vehicle type -> {"vehicles_per_day": count}
    debug : bool
        If True, dumps the PCU table to the debug folder.

    Returns
    -------
    dict
        {
            "pcu_values": {vehicle_type: PCU factor},
            "total_daily_pcu": float,
            "total_pcu_per_hour": float
        }
    """
    
    # PCU values for 5% and >=10% composition as per IRC 106:1990
    pcu_table = {
        c.TWO_WHEELERS:      (0.5, 0.75),
        c.SMALL_CARS:        (1.0, 1.0),
        c.BIG_CARS:          (1.0, 1.0),
        "auto_rickshaw":     (1.2, 2.0),
        c.LCV:               (1.4, 2.0),
        c.MCV:               (2.2, 3.7),
        c.HCV:               (2.2, 3.7),
        c.O_BUSES:           (2.2, 3.7),
        c.D_BUSES:           (2.2, 3.7),
        "cycle":             (0.4, 0.5),
        "cycle_rickshaw":    (1.5, 2.0),
        "tonga":             (1.5, 2.0),
        "hand_cart":         (2.0, 3.0)
    }
    
    # 1️⃣ Calculate total vehicles to compute composition
    total_vehicles = sum(v.get("vehicles_per_day", 0) for v in vehicle_data.values())

    if total_vehicles == 0:
        return {
            "pcu_values": {},
            "total_daily_pcu": 0.0,
            "total_pcu_per_hour": 0.0
        }
    
    # 2️⃣ Compute traffic composition (%) per vehicle type
    traffic_composition = {}
    for vt, v in vehicle_data.items():
        traffic_composition[vt] = (v.get("vehicles_per_day", 0) / total_vehicles) * 100

    # 3️⃣ Calculate PCU factors based on composition
    pcu_values = {}
    for vt, percent in traffic_composition.items():
        percent = float(percent)
        if vt not in pcu_table:
            raise ValueError(f"PCU data not available for vehicle type: {vt}")
        pcu_5, pcu_10 = pcu_table[vt]
        if percent < 5:
            pcu = pcu_5
        elif 5 <= percent < 10:
            pcu = pcu_5 + (pcu_10 - pcu_5) * (percent - 5) / (10 - 5)
        else:  # >=10%
            pcu = pcu_10
        pcu = round(pcu, 2)
        pcu_values[vt] = pcu

    # 4️⃣ Compute total daily PCU
    total_daily_pcu = sum(
        v.get("vehicles_per_day", 0) * pcu_values.get(vt, 0)
        for vt, v in vehicle_data.items()
    )

    # 5️⃣ Compute PCU per hour (assuming uniform distribution over 24 hours)
    total_pcu_per_hour = total_daily_pcu / 24

    # Round results
    total_daily_pcu = round(total_daily_pcu, 2)
    total_pcu_per_hour = round(total_pcu_per_hour, 2)

    result = {
        "pcu_values": pcu_values,
        "total_daily_pcu": total_daily_pcu,
        "total_pcu_per_hour": total_pcu_per_hour
    }

    if debug:
        rows = [
            {
                "Vehicle": vt, "ADT": v.get("vehicles_per_day", 0),
                "Share_Pct": r(traffic_composition[vt]),
                "PCU_5": pcu_table[vt][0], "PCU_10": pcu_table[vt][1], "PCU": pcu_values[vt],
                "Daily_PCU": r(v.get("vehicles_per_day", 0) * pcu_values[vt]),
            }
            for vt, v in vehicle_data.items()
        ]
        rows.append({
            "Vehicle": "Total", "ADT": total_vehicles, "Share_Pct": 100.0,
            "PCU_5": None, "PCU_10": None, "PCU": None, "Daily_PCU": total_daily_pcu,
        })
        dump_to_file("ruc-voc-2b-pcu.json", table("pcu", rows))
        
    return result