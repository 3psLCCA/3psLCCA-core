# Value of Time (VOT) Calculation Report

## 1. Inputs

| Param | Key | Value | Unit |
| :--- | :--- | :---: | :--- |
| Alternate Road Lane Type | `alternate_road_lane_type` | `2L` | - |
| Additional Travel Time | `additional_travel_time_min` | `15.0` | min |
| Additional Travel Time (Hours) | `additional_hours` | `0.25` | hr |

> **Notes:** Route lane class and additional travel time caused by the detour. Additional travel time in minutes is divided by 60 to obtain Additional Hours. Base hourly travel time values and average vehicle occupancies are taken from IRC SP 30:2019 Tables 6 & 7.

---

## 2. Step 1: VOT Cost by Vehicle Class (`Rs/day`)

| Vehicle | ADT | Occupancy | Base VOT (Rs/hr) | WPI Factor | Adj VOT (Rs/hr) | Add Hours | Daily VOT Cost (Rs/day) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `small_cars` | `1000` | `2.0` | `0.0` | `1.0` | `0.0` | `0.25` | `0.0` |
| `two_wheelers` | `1000` | `1.5` | `0.0` | `1.0` | `0.0` | `0.25` | `0.0` |
| `hcv` | `500` | `1.0` | `0.0` | `1.0` | `0.0` | `0.25` | `0.0` |

> **Notes:** Daily Value of Time cost per vehicle class (Rs/day). Adjusted VOT (Rs/hr) = Base VOT (Rs/hr) × WPI Factor. Daily VOT Cost = Adjusted VOT × Additional Hours × Occupancy (persons/vehicle) × ADT (vehicles/day).

---

## 3. Step 2: Final `vot_daily` (`Rs/day`)

| Total ADT | Additional Hours | Total VOT (`Rs/day`) |
| :---: | :---: | :---: |
| `2500` | `0.25` | **`0.0`** |

> **Notes:** Total daily Value of Time cost (Rs/day) summed across all vehicle classes. This total is added directly into the daily Road User Cost.
