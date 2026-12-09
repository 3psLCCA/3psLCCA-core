# Input Validations & GUI Specification

Complete field-by-field reference for all inputs. Covers types, rules, units, labels, conditional visibility, and cross-field dependencies. Intended as the single source of truth for GUI development.

---

## Modes of Operation

The entire input is governed by one flag:

**`general_parameters.use_global_road_user_calculations`** (`bool`)

| Value | Meaning | What the user provides |
|-------|---------|----------------------|
| `False` | Detailed mode — engine computes Road User Cost from traffic data | `traffic_and_road_data` + `WPI` |
| `True` | Global mode — user provides pre-computed Road User Cost | `daily_road_user_cost_with_vehicular_emissions` |

This flag controls which sections are shown and which are validated.

---

## Validation Layers

| Layer | Where | Triggered by |
|-------|-------|-------------|
| **Structural** | `inputs/input.py`, `inputs/input_global.py` | `InputMetaData.from_dict()` / `InputGlobalMetaData.from_dict()` |
| **Ecosystem** | `core/utils/input_validator.py` | `ironclad_validator()` after structural validation |
| **Calculation** | Sub-calculators | Not validated — input trusted after layers 1 & 2 |

---

## ADT Gate

> **If the sum of all `vehicles_per_day` = 0**, the user is opting out of road user cost.
> The following are **entirely skipped** — no validation, no calculation:
> - All `traffic_and_road_data` sub-blocks (`vehicle_data`, `accident_severity_distribution`, `road_and_detour`)
> - All ecosystem checks (carriageway sync, vehicle sync, WPI mapping)
> - All RUC calculations → `total_daily_ruc` returns `0`
>
> GUI implication: When all vehicle counts are 0, grey out / hide all road and WPI fields.

---

## Section 1 — General Parameters

`general_parameters` | Always required | Always shown

| Field | Label | Type | Unit | Rule | Notes |
|-------|-------|------|------|------|-------|
| `service_life_years` | Service Life | `int` | years | > 0 | Design life of the structure |
| `analysis_period_years` | Analysis Period | `int` | years | > 0; >= `service_life_years` | Total LCCA horizon |
| `discount_rate_percent` | Discount Rate | `float` | % | >= 0 | Time value of money |
| `inflation_rate_percent` | Inflation Rate | `float` | % | >= 0 | General price inflation |
| `interest_rate_percent` | Interest Rate | `float` | % | >= 0 | Loan/financing rate |
| `investment_ratio` | Investment Ratio | `float` | — | 0 to 1 (inclusive) | Proportion of public investment |
| `social_cost_of_carbon_per_tco2e` | Social Cost of Carbon | `float` | project currency / tCO₂e | >= 0 | Prices every kgCO₂e: maintenance, repair and demolition carbon, and vehicular emissions during closures |
| `construction_period_months` | Construction Period | `float` | months | >= 0; <= `analysis_period_years × 12` | Duration of initial construction (0 allowed) |
| `use_global_road_user_calculations` | RUC Mode | `bool` | — | Must be `True` or `False` | **Master switch** — controls entire form layout |

**Cross-field rules:**
- `analysis_period_years` >= `service_life_years`
- `construction_period_months` <= `analysis_period_years × 12`
- Detailed traffic mode computes road user cost in INR, so the project currency (and SCC) must be INR there

---

## Section 1b — Construction Costs

`construction_costs` | Always required | Always shown

> Part of `input_data`: the engine is called as `run_full_lcc_analysis(input_data, wpi=None, debug=False)`.

| Field | Label | Type | Unit | Rule | Notes |
|-------|-------|------|------|------|-------|
| `initial_construction.cost` | Initial Construction Cost | `float` | project currency | >= 0 | Also used for reconstruction |
| `initial_construction.emissions_in_kgCO2e` | Initial Construction Emissions | `float` | kgCO₂e | >= 0 | Carbon **mass**, not a cost: total for the structure (materials, transport, machinery). The engine prices it as kg / 1000 × `social_cost_of_carbon_per_tco2e`; also used for reconstruction |
| `total_scrap_value_after_demolition` | Total Scrap Value After Demolition | `float` | project currency | >= 0 | A credit, always entered as a positive amount. The engine reports it as entered; subtract it when you total the life cycle cost |

```python
"construction_costs": {
    "initial_construction": {"cost": 12843979.44, "emissions_in_kgCO2e": 269418.42},
    "total_scrap_value_after_demolition": 2164095.02,
}
```

**Rules:**
- Unknown keys are rejected, as in every other section
- `total_scrap_value_after_demolition` must be >= 0. A negative value is rejected with `ValueError: total_scrap_value_after_demolition must be >= 0`. Enter the scrap value as a positive amount, not as a negative cost.
- The results show `total_scrap_value` as a positive amount in `reconstruction.economic` and `end_of_life.economic`. A sum of the `economic` block does not subtract it: subtract it yourself when you total the life cycle cost. The `stages` report table already subtracts it.

---

## Section 2 — Traffic & Road Data

`traffic_and_road_data` | Required when `use_global_road_user_calculations = False`

> All sub-sections below are validated only when **ADT > 0**.
> GUI: Show this entire section only in detailed mode.

---

### 2a — Vehicle Data

`traffic_and_road_data.vehicle_data`

Eight vehicle types are always required. Each has the same fields:

| Vehicle Key | Display Name | Fuel |
|-------------|-------------|------|
| `small_cars` | Small Car | Petrol / Diesel |
| `big_cars` | Big Car | Petrol / Diesel |
| `two_wheelers` | Two Wheeler | Petrol |
| `ordinary_buses` | Ordinary Buses | Diesel |
| `deluxe_buses` | Deluxe Buses | Diesel |
| `lcv` | Light Commercial Vehicle (LCV) | Diesel |
| `hcv` | Heavy Commercial Vehicle (HCV) | Diesel |
| `mcv` | Multi-Axle Commercial Vehicle (MCV) | Diesel |

**Per-vehicle fields:**

| Field | Label | Type | Unit | Rule | Conditional |
|-------|-------|------|------|------|-------------|
| `vehicles_per_day` | Daily Count (ADT) | `int` | vehicles/day | >= 0 | Always shown |
| `kgCO2e_per_km` | Carbon Emission Factor | `float` | kgCO₂e/km | >= 0 | Always shown |
| `accident_share_percent` | Accident Share | `float` | % | >= 0 | Always shown |
| `power_weight_ratio` | Power-to-Weight Ratio | `float` | — | > 0 | **Only for `hcv` and `mcv`; required only when `vehicles_per_day > 0`; hidden for all other vehicle types** |

**Cross-field rule:**
- Sum of `accident_share_percent` across all 8 vehicles must equal **100** (tolerance ±0.1)

---

### 2b — Accident Severity Distribution

`traffic_and_road_data.accident_severity_distribution`

| Field | Label | Type | Unit | Rule |
|-------|-------|------|------|------|
| `fatal_percent` | Fatal Accidents | `float` | % | >= 0; part of sum |
| `major_percent` | Major Injury Accidents | `float` | % | >= 0; part of sum |
| `minor_percent` | Minor Injury Accidents | `float` | % | >= 0; part of sum |

**Cross-field rule:**
- `fatal_percent + major_percent + minor_percent` must equal **100** (tolerance ±0.1); all 0 is not accepted

---

### 2c — Additional Inputs

`traffic_and_road_data.road_and_detour`

| Field | Label | Type | Unit | Rule | Notes |
|-------|-------|------|------|------|-------|
| `alternate_road_lane_type` | Alternate Road Type | `string` (dropdown) | — | Must be a valid IRC carriageway code | See carriageway options below |
| `carriage_width_in_m` | Carriageway Width | `float` | m | >= 0 | Auto-filled from IRC standard; user can override; **required as custom input for Expressway types** |
| `road_roughness_mm_per_km` | Road Roughness (IRI) | `float` | mm/km | > 0 | International Roughness Index of alternate road |
| `road_rise_m_per_km` | Road Rise | `float` | m/km | >= 0 | Vertical rise per km |
| `road_fall_m_per_km` | Road Fall | `float` | m/km | >= 0 | Vertical fall per km |
| `additional_reroute_distance_km` | Additional Reroute Distance | `float` | km | >= 0 | Extra distance users travel due to detour |
| `additional_travel_time_min` | Additional Travel Time | `float` | minutes | >= 0 | Extra travel time per trip due to detour. Note: VOC already includes a time cost per km (passenger time, commodity holding), so a value equal to detour km ÷ speed counts part of the time twice. Unresolved, see the note below the table |
| `crash_rate_accidents_per_million_road_km_per_day` | Crash Rate | `float` | accidents/million road-km/day | >= 0 | Daily crash rate per million road-km (traffic volume already included) |
| `work_zone_multiplier` | Work Zone Multiplier | `float` | — | >= 0 (warning below 1 and above 3; the message does not state 3) | Crash rate multiplier for work zone conditions (FHWA crash modification factor; typical 1.2 to 1.9) |
| `hourly_capacity` | Hourly Capacity | `int` | PCU/hour | > 0 | Auto-filled from IRC standard; GUI should show info note if user changes it |
| `peak_hour_traffic_fraction_per_hour` | Peak Hour Distribution | `list[float]` | — | Each value in (0, 1]; sum of list <= 1.0; at most 24 entries; if exactly 24 entries, sum must equal 1.0; empty list is valid | Each entry = fraction of daily traffic in that peak hour; empty list = no peak hours defined |
| `force_free_flow_off_peak` | Force Free Flow (Off-Peak) | `bool` | — | `True` or `False` | If `True`, off-peak congestion is ignored (V/C treated as 0) |

> **Unresolved: time cost in VOC and in VOT.** IRC SP:30 puts passenger time (`PT`) and commodity holding (`CHC`) inside the VOC equations, per km. The VOT module adds `additional_travel_time_min` × value of time on top. If the input is detour km ÷ speed, the same time is counted twice. The engine follows IRC as written and cannot fix this by itself: IRC gives no rule for it, and the engine cannot tell which part of the input is detour time and which part is queue delay. The user must choose the input value.

**Carriageway Options** (`alternate_road_lane_type` dropdown):

| Code | Display Name | Standard Width (m) | Standard Capacity (PCU/hr) |
|------|--------------|--------------------|---------------------------|
| `SL` | Single Lane | 3.75 | 435 |
| `IL` | Intermediate Lane | 5.50 | 1158 |
| `2L` | Two Lane (Two Way) | 7.00 | 2400 |
| `2L_1W` | Two Lane (One Way) | 7.00 | 2700 |
| `3L_1W` | Three Lane (One Way) | 10.50 | 4200 |
| `4L` | Four Lane (Two Way) | 7.00 | 5400 |
| `6L` | Six Lane (Two Way) | 10.50 | 8400 |
| `8L` | Eight Lane (Two Way) | 14.00 | 13600 |
| `EW4` | 4 Lane Expressway | *custom required* | 5000 |
| `EW6` | 6 Lane Expressway | *custom required* | 7500 |
| `EW8` | 8 Lane Expressway | *custom required* | 9200 |

> When `EW4`, `EW6`, or `EW8` is selected, `carriage_width_in_m` becomes mandatory (no standard default).
> When any other code is selected, `carriage_width_in_m` is auto-filled but editable; show an info note if it differs from the standard.
> `hourly_capacity` is auto-filled from the standard; show an info note if the user provides a different value.

---

## Section 3 — Maintenance & Stage Parameters

`maintenance_and_stage_parameters` | Always required | Always shown

> Costs are amounts in the project currency, charged once per event (per inspection, per repair, ...), whatever the interval.
> Carbon is in kgCO2e per event; the engine converts it with `social_cost_of_carbon_per_tco2e / 1000`.
> GUI: if the user prefers to enter a % (e.g. % of initial construction cost), compute the amount in the GUI and send only the amount.

---

### 3a — Routine Inspection

`stage_costs.routine.inspection`

| Field | Label | Type | Unit | Rule |
|-------|-------|------|------|------|
| `cost_per_inspection` | Routine Inspection Cost | `float` | currency | >= 0 |
| `interval_in_years` | Inspection Interval | `int` | years | > 0 |

---

### 3b — Routine Maintenance

`stage_costs.routine.maintenance`

| Field | Label | Type | Unit | Rule |
|-------|-------|------|------|------|
| `cost_per_maintenance` | Routine Maintenance Cost | `float` | currency | >= 0 |
| `kgCO2e_per_maintenance` | Maintenance Carbon Emission | `float` | kgCO2e | >= 0 |
| `interval_in_years` | Maintenance Interval | `int` | years | > 0 |

---

### 3c — Major Inspection

`stage_costs.major.inspection`

| Field | Label | Type | Unit | Rule |
|-------|-------|------|------|------|
| `cost_per_inspection` | Major Inspection Cost | `float` | currency | >= 0 |
| `interval_in_years` | Major Inspection Interval | `int` | years | > 0 |

---

### 3d — Major Repair

`stage_costs.major.repair`

| Field | Label | Type | Unit | Rule |
|-------|-------|------|------|------|
| `cost_per_repair` | Major Repair Cost | `float` | currency | >= 0 |
| `kgCO2e_per_repair` | Repair Carbon Emission | `float` | kgCO2e | >= 0 |
| `interval_in_years` | Major Repair Interval | `int` | years | > 0 |
| `duration_in_months` | Repair Duration | `float` | months | > 0 |

---

### 3e — Bearing Replacement

`stage_costs.replacement_of_bearings`

| Field | Label | Type | Unit | Rule |
|-------|-------|------|------|------|
| `cost_per_replacement` | Replacement Cost | `float` | currency | >= 0 |
| `interval_in_years` | Replacement Interval | `int` | years | > 0 |
| `duration_in_days` | Replacement Duration | `int` | days | > 0 |

### 3f — Expansion Joint Replacement

`stage_costs.replacement_of_expansion_joints`

| Field | Label | Type | Unit | Rule |
|-------|-------|------|------|------|
| `cost_per_replacement` | Replacement Cost | `float` | currency | >= 0 |
| `interval_in_years` | Replacement Interval | `int` | years | > 0 |
| `duration_in_days` | Replacement Duration | `int` | days | > 0 |

---

### 3g — Demolition & Disposal

`end_of_life_stage_costs.demolition_and_disposal`

| Field | Label | Type | Unit | Rule |
|-------|-------|------|------|------|
| `cost_per_demolition` | Demolition Cost | `float` | currency | >= 0 |
| `kgCO2e_per_demolition` | Demolition Carbon Emission | `float` | kgCO2e | >= 0 |
| `duration_in_months` | Demolition Duration | `float` | months | > 0 |

---

## Section 4 — Global RUC Block

`daily_road_user_cost_with_vehicular_emissions` | Only when `use_global_road_user_calculations = True`

> GUI: Show this section only in global mode. Hide entirely in detailed mode.

| Field | Label | Type | Unit | Rule |
|-------|-------|------|------|------|
| `total_daily_ruc` | Total Daily Road User Cost | `float` | INR/day | >= 0; must be numeric |
| `total_carbon_emission.total_emission_kgCO2e` | Total Daily Carbon Emission | `float` | kgCO₂e/day | >= 0; must be numeric |

---

## Section 5 — WPI (Wholesale Price Index)

`WPI` | Only when `use_global_road_user_calculations = False` **and ADT > 0**

> All WPI values are price indices — ratio of current year price to base year price.
> **All must be > 0** (a value of 1.0 means no price change from base year).
> GUI: Show this section only in detailed mode and only when at least one vehicle has count > 0.

### 5a — Fuel Cost Index

`WPI.fuel_cost`

| Field | Label | Rule |
|-------|-------|------|
| `petrol` | Petrol Price Index | > 0 |
| `diesel` | Diesel Price Index | > 0 |
| `engine_oil` | Engine Oil Price Index | > 0 |
| `other_oil` | Other Oil Price Index | > 0 |
| `grease` | Grease Price Index | > 0 |

---

### 5b — Vehicle Cost Indices

`WPI.vehicle_cost` — Three sub-blocks, each indexed by vehicle type.

**Vehicle keys in WPI:** `small_cars`, `big_cars`, `two_wheelers`, `ordinary_buses`, `deluxe_buses`, `lcv`, `hcv`, `mcv`

> Note: the `deluxe_buses` block is required, but the engine reads only `vot_cost`, `fatal`, `major` and `minor` from it. For VOC and vehicle damage, deluxe buses use the `ordinary_buses` values, because IRC gives one VOC table for buses. The other `deluxe_buses` values have no effect.

| Sub-block | Label | Rule |
|-----------|-------|------|
| `property_damage` | Property Damage Index (per vehicle type) | > 0 for each vehicle key |
| `tyre_cost` | Tyre Cost Index (per vehicle type) | > 0 for each vehicle key |
| `spare_parts` | Spare Parts Index (per vehicle type) | > 0 for each vehicle key |
| `fixed_depreciation` | Fixed Depreciation Index (per vehicle type) | > 0 for each vehicle key |

---

### 5c — Commodity Holding Cost Index

`WPI.commodity_holding_cost` — Indexed by vehicle type (same 7 keys as above)

| Rule |
|------|
| > 0 for each vehicle key |

---

### 5d — Value of Time Cost Index

`WPI.vot_cost` — Indexed by vehicle type (same 7 keys as above)

| Rule | Note |
|------|------|
| > 0 for each vehicle key | Used as a multiplier — zero causes division by zero |

---

### 5e — Passenger & Crew Cost Index

`WPI.passenger_crew_cost`

| Field | Label | Rule |
|-------|-------|------|
| `passenger_cost` | Passenger Cost Index | > 0 |
| `crew_cost` | Crew Cost Index | > 0 |

---

### 5f — Medical Cost Index

`WPI.medical_cost`

| Field | Label | Rule |
|-------|-------|------|
| `fatal` | Medical Cost Index — Fatal | > 0 |
| `major` | Medical Cost Index — Major Injury | > 0 |
| `minor` | Medical Cost Index — Minor Injury | > 0 |

---

### 5g — WPI Year

`WPI.year`

| Field | Label | Type | Rule |
|-------|-------|------|------|
| `year` | WPI Reference Year | `int` | > 0 |

---

## Ecosystem / Cross-block Rules

Enforced in `core/utils/input_validator.py` — runs after structural validation, only when `use_global_road_user_calculations = False` **and ADT > 0**.

| Rule | Severity | GUI Behaviour |
|------|----------|---------------|
| `traffic_and_road_data` block must be present | Error | Block whole submission |
| `traffic_and_road_data` present but `use_global = True` | Warning | Show notice; allow submission |
| `alternate_road_lane_type` must be a valid IRC code | Error | Dropdown enforces this automatically |
| `hourly_capacity` differs from IRC standard | Info | Show info note next to field |
| `work_zone_multiplier` below 1 or above 3 (limit not shown to the user) | Warning | Show notice; allow submission |
| All 8 vehicle types must be present in `vehicle_data` | Error | GUI always renders all 8 rows |
| Unknown vehicle type in `vehicle_data` | Warning | Show notice |
| WPI `medical_cost` must have `fatal`, `major`, `minor` keys | Error | Block submission |
| WPI `property_damage` must have an entry for every vehicle type present | Error | Block submission |
| `wpi` must be provided when `use_global = False` and ADT > 0 | Error | Block submission |

---

## GUI Conditional Visibility Summary

| Section / Field | Show when |
|-----------------|-----------|
| `traffic_and_road_data` (entire section) | `use_global_road_user_calculations = False` |
| `daily_road_user_cost_with_vehicular_emissions` (entire section) | `use_global_road_user_calculations = True` |
| `WPI` (entire section) | `use_global_road_user_calculations = False` AND at least one `vehicles_per_day > 0` |
| `vehicle_data` field validations, `accident_severity_distribution`, `road_and_detour` validations | ADT (sum of all `vehicles_per_day`) > 0 |
| `power_weight_ratio` field for `hcv` | `hcv.vehicles_per_day > 0` |
| `power_weight_ratio` field for `mcv` | `mcv.vehicles_per_day > 0` |
| `carriage_width_in_m` as mandatory input | `alternate_road_lane_type` is `EW4`, `EW6`, or `EW8` |
| Info note on `carriage_width_in_m` | User value differs from IRC standard |
| Info note on `hourly_capacity` | User value differs from IRC standard for selected carriageway |
