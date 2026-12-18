# Input Validations

```python
run_full_lcc_analysis(input_data, wpi=None, cash_flow=False, detect_clashes=False)
# -> {"success", "errors", "result", "warnings"}
```

## General rules

| Rule | Result |
|------|--------|
| A number field gets a bool, a string, `None`, NaN or infinity | Error |
| A number is bigger than 1e15 either way (`MAX_NUMBER`): bigger values make the results overflow to infinity | Error |
| A text field is longer than 100 characters (`MAX_TEXT_LENGTH`) | Error |
| A bool field gets anything other than `True` or `False` (for example `"yes"` or `1`) | Error |
| A required key is missing | Error |
| An unknown key is in a block of values (for example `routine.inspection`, `vehicle_data`, `WPI`) | Error |
| An unknown key is in a block that holds other blocks (for example the top level, `traffic_and_road_data`, `stage_costs`, `routine`, the top level of `wpi`) | Ignored |
| An error | The run stops |
| A warning or a note | The run continues; the message is in the results |

Error messages show the bad value cut to 50 characters (`SHOWN_LENGTH`), so a very long value does not flood the list.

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
| `social_cost_of_carbon_per_tco2e` | number | currency / tCO₂e | Any. Can be negative (see 7f) |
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

## 7. Sign of amounts

Status: the error rules (7a) are in the input code. The warnings (7d and 7f) are not in the code yet.

The engine never adds results into a total LCCA. It returns each amount × PWF, and the app that uses the engine decides whether to add or subtract it. So the engine should not decide the sign either.

**Sign rule, for every field:** positive = a cost or an emission. Negative = a credit, a revenue or a removal of CO₂.

### 7a. Summary of the rules

| Field | Rule | Result when broken |
|-------|------|--------------------|
| Construction, inspection, maintenance, repair, replacement and demolition `cost` | >= 0 | Error. A negative value there is almost always a typo |
| Reuse, scrap and dumping `cost` | Any finite number | None |
| Every `emissions_in_kgCO2e` and `kgCO2e_per_*` in `initial_stage`, `use_stage` and `end_of_life` | Any finite number | Warning when the value is negative where that is unusual (see 7d) |
| Vehicle `kgCO2e_per_km` and global `total_emission_kgCO2e` | >= 0 | Error |
| `social_cost_of_carbon_per_tco2e` | Any finite number | Warning when < 0 (see 7f) |
| Durations and intervals | Unchanged | |

"Finite number" means not NaN and not infinity. These stay errors everywhere.

### 7b. Reuse, scrap and dumping: cost can be negative or positive

An app may treat reuse and scrap as credits (negative) and dumping as a cost (positive). But that does not always hold. For example, in some projects reuse costs more than it saves, so it becomes a cost (positive). A rule of ">= 0" or "<= 0" would reject one of these cases. So the engine accepts any sign and keeps it. A negative value gets no warning or note: it is often on purpose, so a message would only be noise.

If a demolition contractor pays for the salvaged material, enter that money under scrap, not as a negative demolition cost.

### 7c. Carbon emissions can be negative

Wood, bamboo and other bio-based materials take up CO₂ while they grow. Under biogenic carbon accounting (EN 15804+A2, ISO 21930), this uptake is counted as a negative emission when the material is made. This is not only unprocessed wood: processed timber also stores biogenic carbon; processing only adds fossil emissions on top.

The carbon is counted again as a positive emission when it is released at end of life, for example when the wood is burnt or rots (the "-1/+1" rule). If the wood is reused, the carbon is passed on to the next use instead. Over the whole life the uptake and release almost cancel, unless the wood is reused.

Concrete also takes up a little CO₂ over time (carbonation). Many studies report fossil emissions only; then all values stay >= 0. The engine allows both, and does not force either choice.

Carbon offsets are not negative emissions. EN 15804 and ISO 14067 do not allow offsets inside the inventory. Do not enter them as negative values.

### 7d. Warnings for negative emissions (proposed)

Negative emissions are allowed, but the engine warns when they look like a mistake. A warning does not stop the run.

| Case | Result |
|------|--------|
| Negative emission for inspection, maintenance, repair or demolition | Warning: unusual. Legitimate negatives are biogenic uptake, carbonation and module D credits |
| Construction emission < 0, but no positive emission entered at end of life | Warning: the biogenic uptake (-1) is counted but its release (+1) is not |

### 7e. End of life and module D

The standards (EN 15978, EN 15804+A2, EN 17472) split end of life into stages C1-C4, and report the benefit beyond the bridge's life (module D) on its own line, outside the total. Our routes do not map one to one:

| Our input | Standard modules |
|-----------|------------------|
| `demolition` | C1 |
| `dumping` | C2 + C4 |
| `scrap` | C2/C3 (processing) + D (credit for avoided new material) |
| `reuse` | C3 (preparing for reuse) + D (credit) |

**Decision: one emission value per route.** For reuse and scrap, `emissions_in_kgCO2e` is the **net** value: the emissions of the work (transport, sorting, crushing, cutting; usually positive) plus the credit for the new material that is not made (module D; usually negative). For example, scrap steel with 2,000 kg of processing emissions and a 15,000 kg credit is entered as -13,000.

The same holds for `cost`: the net of the work and the money received.

If a study needs module D on its own line, keep the credit out of this value and report it outside the engine.

**Double counting.** If the material's EPD figure for A1-A3 already gives credit for recycled content, adding a scrap or reuse credit counts the same benefit twice. The same happens if module D figures from the EPD are entered and a scrap credit is also entered.

### 7f. Social cost of carbon can be negative

**What a negative value means.** A negative emission is an amount of carbon: CO₂ actually taken out of the air. It describes the bridge. A negative social cost of carbon is a price: money per tonne, as one country sees it. It describes the valuation, not the bridge.

**Why some countries get a negative value.** Country-level studies (Ricke et al., 2018) split the global damage from CO₂ by country. The damage model behind it (Burke et al., 2015) says the economy does best at an average temperature of about 13 °C. In the short-run version of that model, a little warming helps colder countries: longer farming seasons, less heating. So for those countries alone, an extra tonne of CO₂ is a gain, and the price is negative. The global value adds up the damage in every country, and stays strongly positive.

**Checked in the country data** (central 50% value, `djo_richpoor` left out because the app does not offer it):

- 46 of the 170 countries go negative under some settings.
- Only the short-run damage functions give negatives: BHM RP SR for all 46 countries, BHM SR for 43 of them. BHM LR and BHM RP LR never give a negative value.
- Negative in every short-run row (52.6% of rows): ARM, AUT, BEL, BGR, BIH, BLR, CAN, CHE, CHL, CZE, DEU, DNK, EST, FIN, GBR, HUN, IRL, ISL, KAZ, KGZ, KOR, LTU, LUX, LVA, MDA, MKD, MNE, MNG, NLD, NOR, POL, ROU, RUS, SRB, SVK, SVN, SWE, UKR. Fewer rows: FRA 46.9%, GEO 44.9%, HRV 28.5%, LSO 27.6%, NZL 26.8%, AFG 22.5%, TJK 18.3%, TUR 6.7%.
- Most negative central values (per tCO₂): RUS −203.7, CAN −77.6, DEU −30.3, FIN −25.5, GBR −24.0, MNG −22.6, SWE −20.7.
- Example setting: SSP2, RCP6.0, BHM SR, Estimates, Expected, prtp 2%, η 1.5 gives 40 negative countries, including GBR, DEU, FRA, CAN and RUS.
- In the 16.7% (Optimistic) column, every one of the 170 countries has a negative value somewhere, including India. So picking that column can give a negative price for any project.

**Why wood turns into a cost.** The engine prices carbon as: carbon cost = tCO₂e × social cost of carbon × PWF. Wood that stores 1 tonne of CO₂ has an emission of −1 t:

| Country | Social cost of carbon | Result | Meaning |
|---------|-----------------------|--------|---------|
| India | +86.4 | −1 × +86.4 = −86.4 | Credit |
| Russia (short-run) | −203.7 | −1 × −203.7 = +203.7 | Cost |

For Russia's short-run value, more CO₂ means warming, which the model counts as a gain. So a tonne removed is a loss, and the wood "costs" money. Physically nothing changed: the wood still removes the same carbon. Only the price flipped sign. With a negative price, every carbon result changes sign: emissions show as savings, and removals show as costs.

**Engine rule.** A negative social cost of carbon is a published value that the app lets users pick, so the engine accepts it. Rejecting it would put a policy choice into the engine, which is the app's job. Accepting it silently is also wrong, because it flips the meaning of every carbon result. So:

| Rule | Result |
|------|--------|
| `social_cost_of_carbon_per_tco2e` is not a finite number | Error |
| `social_cost_of_carbon_per_tco2e` < 0 | Warning: "Social cost of carbon is negative: each tonne of CO₂ is treated as a benefit to the chosen country. Carbon results change sign: emissions show as savings, and carbon stored in wood shows as a cost. Standard appraisal uses a global, positive value. Check that this is intended." |

**Advice for the app (not checked by the engine).**

- Standard appraisal (US EPA, UK Green Book, EU guidance for investment projects) uses a global value or a government's official carbon value. CO₂ does the same damage wherever it is emitted.
- Default to the global value, at the central 50% value, with a long-run damage function.
- Offer country values only as a "what if" option, labelled "domestic damage only".
- Mark the short-run damage functions (BHM SR, BHM RP SR) as "advanced". They are the only source of the negatives.
- Never show the 16.7% Optimistic value on its own. Either hide it, or show it next to the 50% and 83.3% values as a range.
- Show the warning above in the app too, not only in the engine results.
- Ask the user to name the source and year of the value. Published values range from about USD 50 to more than USD 400 per tonne. The examples use 86.40 USD per tonne, which looks like India's own value from Ricke et al.

### 7g. Other points for the docs

- **Tailpipe emissions.** `kgCO2e_per_km` and `total_emission_kgCO2e` are absolute values, so they are >= 0. A difference (detour traffic minus normal traffic) could be negative, but the inputs are not differences.
- **Units.** kg and tonnes are easily mixed up, which gives a 1000× error. Every emission input is in kg; the social cost of carbon is per tonne.
- **Discounting carbon.** The engine discounts the money value of carbon (kg / 1000 × social cost of carbon × PWF), not the kg itself. This is a common choice, but some studies leave carbon undiscounted.
- **Zero vs missing.** 0 means "entered as zero". A missing key is an error, so it is never read as zero.

Please correct me if I am wrong.
