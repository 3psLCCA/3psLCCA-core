# Vehicle Carbon Emission Calculation Report

## 1. Inputs

| Param | Key | Value | Unit |
| :--- | :--- | :---: | :--- |
| Additional Reroute Distance | `additional_reroute_distance_km` | `2.5` | km |

> **Notes:** Extra distance each vehicle travels per day because of the detour. Emission factors (kgCO2e/km) are given per vehicle class in the traffic input.

---

## 2. Step 1: Emission by Vehicle Class (`kgCO2e/day`)

| Vehicle | ADT | Emission Factor (kgCO2e/km) | Distance (km) | Daily Emission (kgCO2e) |
| :--- | :---: | :---: | :---: | :---: |
| `small_cars` | `1000` | `0.1` | `2.5` | `250.0` |
| `two_wheelers` | `1000` | `0.04` | `2.5` | `100.0` |
| `hcv` | `500` | `0.6` | `2.5` | `750.0` |

> **Notes:** Daily carbon emission per vehicle class (kgCO2e/day). Daily Emission = ADT (vehicles/day) × Emission Factor (kgCO2e/km) × Additional Reroute Distance (km). Vehicle classes without a numeric ADT or emission factor are left out.

---

## 3. Step 2: Final Daily Emission (`kgCO2e/day`)

| Total ADT | Distance (km) | Total Emission (`kgCO2e/day`) |
| :---: | :---: | :---: |
| `2500` | `2.5` | **`1100.0`** |

> **Notes:** Total daily vehicle carbon emission (kgCO2e/day) summed across the vehicle classes above. It is priced with the social cost of carbon in the stage costs.
