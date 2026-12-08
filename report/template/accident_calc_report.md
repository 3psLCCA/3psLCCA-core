# Accident Cost Calculation Report

## 1. Inputs & Exposure

| Param | Key | Value | Unit |
| :--- | :--- | :---: | :--- |
| Additional Reroute Distance | `additional_reroute_distance_km` | `2.5` | km |
| Crash Rate | `crash_rate_accidents_per_million_road_km_per_day` | `0.0` | accidents / $10^6$ km / day |
| Work Zone Multiplier | `work_zone_multiplier` | `1.0` | - |
| Total Daily Accidents | `calculated_total_daily_accidents` | `0.0` | accidents/day |

> **Notes:** Exposure inputs for daily accident estimation. Total Daily Accidents = (Crash Rate × Work Zone Multiplier × Additional Reroute Distance) / 1,000,000. Base human injury costs and vehicle damage costs are taken from IRC SP 30:2019 Tables 8 & 9.

---

## 2. Step 1: Human Cost by Severity (`INR/day`)

| Severity | Severity (%) | Accident Count | Base Cost | WPI Factor | Adj Cost | Total Human Cost (`INR/day`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `fatal` | `0.0` | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `major` | `0.0` | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `minor` | `0.0` | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |

> **Notes:** Human accident cost by severity level (INR/day). Accident Count = Total Daily Accidents × (Severity % / 100). Adjusted Cost = Base Cost (Table 8) × WPI Factor for that severity. The WPI Factor is the average of the vehicle WPI rows for that severity, weighted by accident share (a plain average if all shares are 0). Total Human Cost = Accident Count × Adjusted Cost.

---

## 3. Step 2: Vehicle Damage Cost by Vehicle Class (`INR/day`)

| Vehicle | ADT | Accident Share (%) | Accident Count | Base Damage Cost | WPI Factor | Adj Damage Cost | Total Damage Cost (`INR/day`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `small_cars` | `1000` | `0.0` | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `two_wheelers` | `1000` | `0.0` | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `hcv` | `500` | `0.0` | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |

> **Notes:** Vehicle property damage cost by vehicle class (INR/day). Accident Count = Total Daily Accidents × (Accident Share % / 100); missing accident share defaults to 0%. Deluxe buses use ordinary bus damage rates. Adjusted Damage Cost = Base Damage Cost (Table 9) × Property Damage WPI Factor. Total Damage Cost = Accident Count × Adjusted Damage Cost.

---

## 4. Step 3: Final `accident_daily` (`INR/day`)

| Total Daily Accidents | Human Cost (`INR/day`) | Vehicle Damage Cost (`INR/day`) | Total Accident Cost (`INR/day`) |
| :---: | :---: | :---: | :---: |
| `0.0` | `0.0` | `0.0` | **`0.0`** |

> **Notes:** Total daily Accident Cost (INR/day) = Human Cost (sum across severities) + Vehicle Damage Cost (sum across vehicle classes). This total is added directly into the daily Road User Cost.
