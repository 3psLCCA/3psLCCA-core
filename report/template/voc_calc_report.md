# VOC Calculation Report (`voc_per_km`)

## 1. Inputs

| Param | Key | Value | Unit |
| :--- | :--- | :--- | :--- |
| Alternate Road Lane Type | `alternate_road_lane_type` | `2L` | - |
| Carriageway Width | `carriage_width_in_m` | `7.0` | m |
| Road Roughness (RG) | `road_roughness_mm_per_km` | `2500` | mm/km |
| Road Rise (RS) | `road_rise_m_per_km` | `10.0` | m/km |
| Road Fall (FL) | `road_fall_m_per_km` | `10.0` | m/km |
| Rise and Fall (RF) | `rf_rise_and_fall_factor` | `20.0` | m/km |
| Hourly Capacity | `hourly_capacity` | `1500` | PCU/hr |
| Force Free-Flow | `force_free_flow_off_peak` | `false` | bool |
| Peak Distribution | `peak_hourly_distribution` | `[0.10, 0.08]` | - |

> **Notes:** Road geometry, hourly traffic capacity, and peak-hour traffic distribution inputs for the alternate route. Total Rise and Fall (RF) = Road Rise (RS) + Road Fall (FL). Standard unit prices, tyre lives, and fuel/lubricant rates are taken from IRC SP 30:2019 Table C1; PCU factors are taken from IRC 106:1990.

---

## 2. Step 1: Component Breakdown (`Rs/km/veh`)

| Vehicle | Type | Component | Raw Qty | Unit | Base IT | Base ET | WPI | Adj IT | Adj ET |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| `small_cars` | Dist | `tyre_cost` | `0.0` | km/tyre | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Dist | `fuel_cost` | `0.0` | L/1000km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Dist | `engine_oil` | `0.0` | L/1000km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Dist | `other_oil` | `0.0` | L/10000km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Dist | `grease` | `0.0` | kg/10000km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Dist | `spare_parts` | `0.0` | paise/km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Dist | `maintenance_labour` | `0.0` | paise/km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Time | `fixed_cost` | `0.0` | Rs/km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Time | `depreciation_cost` | `0.0` | Rs/km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Time | `crew_cost` | `0.0` | Rs/km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Time | `passenger_time_cost` | `0.0` | Rs/km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |
| `small_cars` | Time | `commodity_holding_cost` | `0.0` | Rs/km | `0.0` | `0.0` | `1.0` | `0.0` | `0.0` |

> **Notes:** Per-component unit costs (Rs/km/veh) for each active vehicle class (ADT > 0). Costs are shown Including Tax (IT) and Excluding Tax (ET). For each component: Adjusted Cost = Base Cost × WPI. Distance conversions from Raw Qty: Tyre Cost = (Tyre Price × Number of Wheels) / Tyre Life (0 if Tyre Life is 0 or negative, with a warning); Fuel Cost = weighted sum of (Petrol/Diesel Consumption × Fuel Price / 1000) by petrol-diesel ratio; Engine Oil = (Consumption × Oil Price) / 1000; Other Oil & Grease = (Consumption × Price) / 10000; Spare Parts & Maintenance Labour = Raw Value / 100 (Maintenance Labour uses the same base value for both IT and ET and is scaled by the Spare Parts WPI). Time costs (Fixed, Depreciation, Crew, Passenger Time, Commodity Holding) are already in Rs/km/veh before multiplying by their respective WPI.

---

## 3. Step 2: Vehicle VOC & PCU Summary

| Vehicle | ADT | Share (%) | PCU | Daily PCU | Speed (km/hr) | Dist IT | Dist ET | Time IT | Time ET |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `small_cars` | `1000` | `40.0` | `1.00` | `1000.0` | `75.2` | `0.0` | `0.0` | `0.0` | `0.0` |
| `two_wheelers` | `1000` | `40.0` | `0.75` | `750.0` | `0.0` | `0.0` | `0.0` | `0.0` | `0.0` |
| `hcv` | `500` | `20.0` | `3.70` | `1850.0` | `0.0` | `0.0` | `0.0` | `0.0` | `0.0` |
| **Total** | **`2500`** | **`100.0`** | `-` | **`3600.0`** | `-` | `-` | `-` | `-` | `-` |

> **Notes:** Traffic PCU & Base VOC Summary per vehicle class. Traffic Share (%) = (ADT / Total ADT) × 100. PCU factor (IRC 106:1990): uses the 5% value if Share < 5%, the 10% value if Share >= 10%, or linearly interpolates as PCU_5 + (PCU_10 - PCU_5) × (Share - 5) / 5 when 5% <= Share < 10%. Daily PCU = ADT × PCU. Speed (km/hr) is computed from lane type, Roughness (RG), Rise & Fall (RF), and carriageway width. Dist IT/ET = sum of Adjusted Distance Costs from Step 1; Time IT/ET = sum of Adjusted Time Costs from Step 1 (Rs/km/veh).

---

## 4. Step 3: Congestion States & Adjusted VOC (`Rs/km`)

| State | Hrs | Share | Hourly PCU | V/C Calc | V/C Used | Free-Flow | Vehicle | Eff. Veh | $c_d$ Calc | $c_d$ | $c_t$ Calc | $c_t$ | Adj Dist IT | Adj Dist ET | Adj Time IT | Adj Time ET |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Peak_Hour_1` | `1` | `0.10` | `360.0` | `0.24` | `0.24` | `false` | `small_cars` | `100.0` | `1.0` | `1.0` | `1.0` | `1.0` | `0.0` | `0.0` | `0.0` | `0.0` |
| `Peak_Hour_1` | `1` | `0.10` | `360.0` | `0.24` | `0.24` | `false` | `two_wheelers` | `100.0` | `1.0` | `1.0` | `1.0` | `1.0` | `0.0` | `0.0` | `0.0` | `0.0` |
| `Off_Peak_Period` | `22` | `0.82` | `134.18` | `0.0895` | `0.0895` | `false` | `small_cars` | `820.0` | `1.0` | `1.0` | `1.0` | `1.0` | `0.0` | `0.0` | `0.0` | `0.0` |

> **Notes:** Temporal Congestion Adjustment across peak hours and the remaining off-peak hours of the 24-hour day. For each peak hour, Hourly PCU = Total Daily PCU × peak traffic share. For the off-peak period (Hrs = 24 minus number of peak hours; Share = 1 minus sum of peak shares), Hourly PCU = (Total Daily PCU × off-peak share) / off-peak Hrs. V/C (Calculated) = Hourly PCU / Hourly Capacity, and V/C (Used) = minimum of V/C (Calculated) and 1.0. Raw congestion factors ($c_d$ Calc for distance, $c_t$ Calc for time) are computed from IRC SP 30:2019 Tables 10 & 11 equations using road lane class and V/C (Used), and then clamped between 1.0 and 2.0 to get $c_d$ and $c_t$ (values below 1.0 become 1.0; values above 2.0 become 2.0). If Free-Flow is enabled during off-peak, $c_d$ and $c_t$ are set to 1.0. Effective Vehicles (Eff. Veh) = ADT × Share. Adjusted Distance Cost = Dist × $c_d$ × Eff. Veh; Adjusted Time Cost = Time × $c_t$ × Eff. Veh (Rs/km).

---

## 5. Step 4: Final `voc_per_km` (`Rs/km`)

| Dist IT | Dist ET | Time IT | Time ET | Total IT | Total ET | `voc_per_km` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `0.0` | `0.0` | `0.0` | `0.0` | `0.0` | `0.0` | **`0.0`** |

> **Notes:** Final VOC per km (Rs/km). Dist IT, Dist ET, Time IT, and Time ET are the sums of Adjusted Distance and Time Costs across all periods and vehicle classes in Step 3. Total IT = Dist IT + Time IT; Total ET = Dist ET + Time ET. The final `voc_per_km` is Total ET (Economic Total, Excluding Tax), which is multiplied by the additional rerouting distance (km) to obtain the daily VOC component of Road User Cost.
