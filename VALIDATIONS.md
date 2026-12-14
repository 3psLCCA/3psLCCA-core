# Input Validations

```python
run_full_lcc_analysis(input_data, wpi=None, debug=False, report=True, debug_dir=".")
```

## General rules

| Rule | Result |
|------|--------|
| A number field gets a bool, a string, `None`, NaN or infinity | Error |
| A bool field gets anything other than `True` or `False` (for example `"yes"` or `1`) | Error |
| A required key is missing | Error |
| An unknown key is in a block of values (for example `routine.inspection`, `vehicle_data`, `WPI`) | Error |
| An unknown key is in a block that holds other blocks (for example the top level, `traffic_and_road_data`, `stage_costs`, `routine`, the top level of `wpi`) | Ignored |
| An error | The run stops |
| A warning or a note | The run continues; the message is in the results |

"Number" in the tables below means `int` or `float`. A decimal is accepted also where a whole number is expected (years, days, vehicles, capacity).

## Modes

`general_parameters.use_global_road_user_calculations` must be `True` or `False`.

| Value | Mode | Required blocks |
|-------|------|-----------------|
| `False` | Detailed: the engine calculates the road user cost | `traffic_and_road_data`, and `wpi` when ADT > 0 |
| `True` | Global: the user gives the daily road user cost | `daily_road_user_cost_with_vehicular_emissions` |

ADT = sum of all `vehicles_per_day`.

| Block | Required when |
|-------|---------------|
| `general_parameters`, `construction_costs`, `maintenance_and_stage_parameters` | Always |
| `traffic_and_road_data.vehicle_data` | Detailed mode |
| `accident_severity_distribution`, `road_and_detour`, `wpi` | Detailed mode and ADT > 0 |
| `daily_road_user_cost_with_vehicular_emissions` | Global mode |

When ADT = 0, the road user cost is 0. The 8 vehicles are still required and checked. `accident_severity_distribution`, `road_and_detour` and `wpi` are ignored: they are not needed and not checked.
In global mode, `traffic_and_road_data` is ignored (warning), and `wpi` is ignored.

## 1. `general_parameters`

| Field | Type | Unit | Rule |
|-------|------|------|------|
| `service_life_years` | number | years | > 0 |
| `analysis_period_years` | number | years | > 0 |
| `discount_rate_percent` | number | % | >= 0 |
| `inflation_rate_percent` | number | % | >= 0 |
| `interest_rate_percent` | number | % | >= 0 |
| `investment_ratio` | number | share, 0 to 1 | 0 to 1 |
| `social_cost_of_carbon_per_tco2e` | number | currency / tCO₂e | >= 0 |
| `construction_period_months` | number | months | >= 0 |
| `use_global_road_user_calculations` | bool | | `True` or `False` |

| Cross-field rule | Result |
|------------------|--------|
| `construction_period_months` + demolition `duration_in_months` > `analysis_period_years` × 12 | Error |
| `analysis_period_years` / `service_life_years` > 10,000 | Error |

In detailed mode the road user cost is in INR. Give all costs in INR there. The engine does not check the currency.

## 2. `construction_costs`

| Field | Type | Unit | Rule |
|-------|------|------|------|
| `initial_construction.cost` | number | currency | >= 0 |
| `initial_construction.emissions_in_kgCO2e` | number | kgCO₂e | >= 0 |
| `total_scrap_value_after_demolition` | number | currency | >= 0 |

The construction cost and emissions are also used for each reconstruction.
The scrap value is a credit. The results show it as a positive amount; subtract it in a total.

## 3. `traffic_and_road_data`

### 3a. `vehicle_data`

All 8 keys are required: `small_cars`, `big_cars`, `two_wheelers`, `ordinary_buses`, `deluxe_buses`, `lcv`, `hcv`, `mcv`.

| Field (for each vehicle) | Type | Unit | Rule |
|--------------------------|------|------|------|
| `vehicles_per_day` | number | vehicles/day | >= 0 |
| `kgCO2e_per_km` | number | kgCO₂e/km | >= 0 |
| `accident_share_percent` | number | % | >= 0 |
| `power_weight_ratio` | number | | > 0. Optional: it can be `None` or left out. Required for `hcv` and `mcv` when their `vehicles_per_day` > 0. Not used for other vehicles |

| Cross-field rule | Result |
|------------------|--------|
| Sum of `accident_share_percent` is not 100 (±0.1), when ADT > 0 | Error |

### 3b. `accident_severity_distribution`

| Field | Type | Unit | Rule |
|-------|------|------|------|
| `fatal_percent` | number | % | >= 0 |
| `major_percent` | number | % | >= 0 |
| `minor_percent` | number | % | >= 0 |

| Cross-field rule | Result |
|------------------|--------|
| Sum is not 100 (±0.1) | Error |

### 3c. `road_and_detour`

| Field | Type | Unit | Rule |
|-------|------|------|------|
| `alternate_road_lane_type` | str | | A code from the lane table |
| `carriage_width_in_m` | number | m | > 0 |
| `road_roughness_mm_per_km` | number | mm/km | > 0 |
| `road_rise_m_per_km` | number | m/km | >= 0 |
| `road_fall_m_per_km` | number | m/km | >= 0 |
| `additional_reroute_distance_km` | number | km | >= 0 |
| `additional_travel_time_min` | number | minutes per trip | >= 0 |
| `crash_rate_accidents_per_million_road_km_per_day` | number | accidents / million road-km / day | >= 0 |
| `work_zone_multiplier` | number | | >= 0. Warning when < 1 or > 3 |
| `hourly_capacity` | number | PCU/hour | > 0. Note when it is not the standard for the lane type |
| `peak_hour_traffic_fraction_per_hour` | list of numbers | share of daily traffic, for each peak hour | See below |
| `force_free_flow_off_peak` | bool | | `True`: no congestion off-peak |

`peak_hour_traffic_fraction_per_hour`:

| Rule | Result |
|------|--------|
| A value is <= 0 or > 1 | Error |
| Sum > 1 | Error |
| More than 24 values | Error |
| Exactly 24 values and sum is not 1 | Error |
| `[]` | Accepted: no peak hours |

**Speed check.** For each vehicle with `vehicles_per_day` > 0, the engine works out the IRC SP:30 speed from the lane type, roughness, rise and fall (and width for expressways). On a very rough or hilly road it can be 0 or below.

| Rule | Result |
|------|--------|
| Speed of a vehicle <= 0 | Error: no vehicle operation cost can be found |

During the calculation these IRC equations can also go below 0. The value is set to 0 and the run continues with a warning:

| Value | When | Result |
|-------|------|--------|
| Tyre life (all vehicles) | Very rough or hilly road | Warning: tyre life and tyre cost are 0 |
| Diesel (buses, `hcv`, `mcv`) | Steep fall, or a high `power_weight_ratio` | Warning: diesel and its fuel cost are 0 |
| Other oil (buses) | Wide, smooth road | Warning: other oil and its cost are 0 |

`additional_travel_time_min`: IRC SP:30 already counts time cost per km in the vehicle operation cost. If you give detour distance ÷ speed, part of the time is counted twice. The engine does not correct this.

**Lane table.** The engine always uses the user's width. The standard width is a suggestion only.

| Code | Name | Standard width (m) | Standard capacity (PCU/hour) |
|------|------|--------------------|------------------------------|
| `SL` | Single lane | 3.75 | 435 |
| `IL` | Intermediate lane | 5.50 | 1158 |
| `2L` | Two lane, two way | 7.00 | 2400 |
| `2L_1W` | Two lane, one way | 7.00 | 2700 |
| `3L_1W` | Three lane, one way | 10.50 | 4200 |
| `4L` | Four lane, two way | 7.00 | 5400 |
| `6L` | Six lane, two way | 10.50 | 8400 |
| `8L` | Eight lane, two way | 14.00 | 13600 |
| `EW4` | 4-lane expressway | none | 5000 |
| `EW6` | 6-lane expressway | none | 7500 |
| `EW8` | 8-lane expressway | none | 9200 |

## 4. `maintenance_and_stage_parameters`

Each cost is in currency for one event. Each carbon value is in kgCO₂e for one event.

| Block | Field | Type | Unit | Rule |
|-------|-------|------|------|------|
| `stage_costs.routine.inspection` | `cost_per_inspection` | number | currency | >= 0 |
| | `interval_in_years` | number | years | > 0 |
| `stage_costs.routine.maintenance` | `cost_per_maintenance` | number | currency | >= 0 |
| | `kgCO2e_per_maintenance` | number | kgCO₂e | >= 0 |
| | `interval_in_years` | number | years | > 0 |
| `stage_costs.major.inspection` | `cost_per_inspection` | number | currency | >= 0 |
| | `interval_in_years` | number | years | > 0 |
| `stage_costs.major.repair` | `cost_per_repair` | number | currency | >= 0 |
| | `kgCO2e_per_repair` | number | kgCO₂e | >= 0 |
| | `interval_in_years` | number | years | > 0 |
| | `duration_in_months` | number | months | > 0 |
| `stage_costs.replacement_of_bearings` | `cost_per_replacement` | number | currency | >= 0 |
| | `interval_in_years` | number | years | > 0 |
| | `duration_in_days` | number | days | > 0 |
| `stage_costs.replacement_of_expansion_joints` | `cost_per_replacement` | number | currency | >= 0 |
| | `interval_in_years` | number | years | > 0 |
| | `duration_in_days` | number | days | > 0 |
| `end_of_life_stage_costs.demolition_and_disposal` | `cost_per_demolition` | number | currency | >= 0 |
| | `kgCO2e_per_demolition` | number | kgCO₂e | >= 0 |
| | `duration_in_months` | number | months | >= 0 |

| Cross-field rule | Result |
|------------------|--------|
| An interval >= `service_life_years` | Warning: the event never happens; its cost is 0 |
| `analysis_period_years` / an interval > 10,000 | Error |
| Repair `duration_in_months` > repair interval × 12 | Warning: a repair that starts during the previous repair is dropped |

## 5. `daily_road_user_cost_with_vehicular_emissions` (global mode)

| Field | Type | Unit | Rule |
|-------|------|------|------|
| `total_daily_ruc` | number | currency/day | >= 0 |
| `total_carbon_emission.total_emission_kgCO2e` | number | kgCO₂e/day | >= 0 |

## 6. `wpi` (detailed mode, ADT > 0; otherwise ignored)

```python
wpi = {"year": 2024, "WPI": {"small_cars": {"petrol": 1.72, ...}, ...}}
```

| Field | Type | Rule |
|-------|------|------|
| `year` | number | Optional. Not used in the calculation. Warning when it is missing or not a whole number > 0 |
| `WPI` | dict | All 8 vehicle keys of 3a are required |
| `WPI.<vehicle>.<index>` | number | > 0. All 16 indices are required |

Each index is current price ÷ base-year price (no unit).

| Group | Indices |
|-------|---------|
| Fuel and oil | `petrol`, `diesel`, `engine_oil`, `other_oil`, `grease` |
| Vehicle | `property_damage`, `tyre_cost`, `spare_parts`, `fixed_depreciation` |
| Time | `commodity_holding_cost`, `passenger_cost`, `crew_cost`, `vot_cost` |
| Accident | `fatal`, `major`, `minor` |

For `deluxe_buses`, only `vot_cost`, `fatal`, `major` and `minor` are used. The other indices come from `ordinary_buses`.
