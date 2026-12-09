# FAQ — engine inputs

Questions about what each input of `run_full_lcc_analysis` does, each followed by its answer taken from the engine code only.
Copied from the web app's `dev_notes/engine_input_questions.md` and `engine_input_answers.md`.

- **Engine version:** 3psLCCA-core `main` at commit `72ac978`.
- **Paths:** relative to [src/three_ps_lcca_core/](src/three_ps_lcca_core/). Short names used below:
  - `stage` = `core/stage_cost/stage_cost.py`
  - `pwf` = `core/stage_cost/utils/present_worth_factor.py`
  - `main` = `core/main.py`
  - `input` = `inputs/input.py`
  - `ruc` = `core/road_user_cost/`
- **Example years** use the defaults: service life (SL) 75, construction 5.2 months (0.433 yr), demolition 1 month. They come from running the engine's PWF functions, not from hand arithmetic.

> **Read first.** Several answers show the engine doing something other than what its key names or the current GUI text say. They are marked **⚠**, and you should settle these with the engine owner before rewriting labels:
> - X10/G26: `working_days_per_month` is no longer an engine input, and the engine rejects it. It is for the GUI's site-office electricity carbon estimate, which reaches the engine through `initial_carbon_emissions_cost` (see G26).
> - M1/M8: the `_per_year` percentages are charged once per interval, not every year.
> - G6: the discount rate behaves as a nominal rate.
> - C7: scrap value is entered and reported as a positive number; subtract it when you total.
> - T17: the crash rate is not per vehicle-km and ignores traffic volume.
> - T18: `work_zone_multiplier` is a crash rate multiplier (>= 0, warning below 1 and above 3).

---

## 0. Across all inputs

**Q — X1.** Percentages: does the engine divide every `*_percent` / `percentage_of_*` value by 100? So 0.5 means 0.5 %, not 50 %? Is any of them a fraction (0-1) instead?

**X1. Percentages.**
- These are divided by 100:
  - every `percentage_of_*` field: `stage:270, 321, 323-325, 387, 445, 447, 538-540, 606-611`
  - `discount_rate_percent` and `inflation_rate_percent`: `pwf:10-11`
  - `interest_rate_percent`: `stage:158`
  - `accident_severity_distribution.*`: `ruc/accident_cost/core.py:46`
  - `accident_percentage`: `ruc/accident_cost/core.py:83`

  So 0.5 means 0.5 %.
- These are fractions (0-1), not divided by 100:
  - `investment_ratio`: `stage:162-168`, validated 0-1 at `input:26-27`
  - `work_zone_multiplier`: `ruc/accident_cost/core.py:33-35`, validated >= 0 in `input.py`; warning below 1 and above 3 in `input_validator.py`
  - each `peak_hour_traffic_percent_per_hour` entry: `ruc/congestion/core.py:60`, validated in (0, 1] at `input:171-176` (despite "percent" in the key)

**Q — X2.** Which year is "year 0": the start of construction, the end of construction, or the year of construction (`year_of_construction`, which isn't passed to the engine at all)?

**X2. Year 0 is the start of initial construction.**
- The first cycle starts at `cycle_start = 0` (`pwf:18`), and operation starts at `cycle_start + construction_period` (`pwf:21`).
- Every event time is measured from year 0 and discounted with `r ** year` (`pwf:33`).
- The initial stage is not discounted at all (`stage:705-708` uses `spwf=1`; the initial construction cost is returned as-is at `stage:737`).
- `year_of_construction` is not an engine input.

**Q — X3.** For an event "every N years": is the first occurrence in year N, year 0, or year 1?

**X3. First occurrence.** It falls at `interval` years *after construction ends*: `year = op_start + age` with `age` starting at `interval` (`pwf:21-24`). Example: interval 5 → year 5.43.

**Q — X4.** Are events counted up to the service life, the analysis period, or something else? Is an event that falls exactly on the last year included?

**X4. Range of events.**
- Within each life cycle, ages run `range(interval, service_life, interval)` (`pwf:23`). Python's `range` excludes the end, so an event at exactly `age == service_life` is **not** counted. That point is the demolition/rebuild instead.
- Across the analysis period, `if year >= analysis_period: break` (`pwf:26-27`). An event falling exactly on the last year is **not** included.
- Cycles repeat while `cycle_start < analysis_period`, with cycle length `construction_period + service_life` (`pwf:17-35`).

**Q — X5.** Are costs discounted at the end of the year, the middle, or the start?

**X5. Timing.** No end-of-year or mid-year convention is used. Each event is discounted at its exact fractional time, rounded to 2 decimals: `year = round(year, 2)` then `factors.append(r ** year)` (`pwf:29-33`).

**Q — X6.** Are future costs escalated by inflation before discounting? Which cost types: construction-based, carbon, road user, scrap?

**X6. Escalation.**
- Every discounted item uses one factor, `r = (1 + i) / (1 + d)` (`pwf:10-12`, `66-69`), so it is escalated by inflation and discounted in a single step.
- This applies to maintenance and inspection, material carbon, road user cost and vehicular emission cost, reconstruction, demolition, and scrap (`stage:127-129, 207-208, 272, 327-328, 388, 459-460, 541, 645-648, 862, 974`).
- Initial-stage costs (year 0) are not escalated.

**Q — X7.** The GUI truncates intervals and durations to whole numbers (Python `int()`). Does the engine itself need integers, or would it accept 2.5 years?

**X7. Integers.**
- `service_life_years` and every `interval_*` **must** be integers. They are passed to `range()` (`pwf:23`), and a float such as 2.5 or even 2.0 raises `TypeError: 'float' object cannot be interpreted as an integer`. Validation does not catch this (`input:190-194` etc. only check > 0).
- Durations (`construction_period_months`, `repairs_duration_months`, `duration_for_demolition_and_disposal_in_months`, `duration_of_replacement_in_days`) and `analysis_period_years` accept floats; they are only multiplied or compared.

**Q — X8.** What happens with a 0: interval 0 (division by zero, never, every year?), duration 0, percentage 0?

**X8. Zeros.**
- Interval 0 or duration 0 is rejected by validation (`> 0`: `input:193-194, 210-211, 226-227, 244-247, 263-266, 288-289`). Without validation, interval 0 would raise `ValueError: range() arg 3 must not be zero`.
- A percentage of 0 is allowed (`>= 0`) and gives a zero cost.

**Q — X9.** Does the engine validate inputs (ranges, sums to 100, interval ≤ analysis period)? What does it raise, and with what messages?

**X9. Validation.** Validation runs in two layers.
1. **Dataclasses** (`input`, `inputs/input_global.py`, `inputs/wpi.py`) raise `ValueError`/`TypeError`/`KeyError` with the messages below, and the first failure stops the run.
   - General: `"service_life_years must be > 0"`, `"analysis_period_years must be > 0"`, `"investment_ratio must be between 0 and 1"`, `"Rates cannot be negative"`, `"currency_conversion must be > 0"`, `"construction_period_months must be > 0"`, `"construction_period_months cannot exceed the total analysis period"` (`input:20-56`).
   - Vehicles: `"Vehicle accident percentages must sum to 100"` (±0.1, only if total ADT > 0), `"hcv requires pwr value when vehicles_per_day > 0"` (`input:91-119`).
   - Severity: `"Accident severity must sum to 100. Got …"` (±1e-6; all zeros is allowed) (`input:128-133`).
   - Additional inputs: values ≥ 0, roughness > 0, work zone >= 0, capacity > 0, each peak entry in (0, 1], peak sum ≤ 1 (`input:150-176`).
   - Maintenance: percentages ≥ 0, intervals and durations > 0 (`input:190-289`).
   - WPI: every value numeric and > 0; `year` an integer > 0; all 8 vehicles present (`inputs/wpi.py:30-77`).
2. **Ecosystem check** (`core/utils/input_validator.py:233-371`) collects messages and raises `ValueError("Input validation failed with errors:\n[...]")` (`main:91-94`). Errors: missing traffic block (`:272`), invalid carriageway code (`:297`), missing vehicle type (`:332`), missing WPI (`:349`), missing WPI severity key (`:360`) or vehicle (`:366-369`). Warnings: global mode with a traffic block (`:261`), unknown vehicle (`:339`). Info: capacity differs from the standard (`:310`).

**Not checked:** analysis period ≥ service life; interval ≤ analysis period or < service life (an interval ≥ service life silently gives 0 events); integer type; NaN/inf; the `construction_costs` argument (not validated at all).

**Q — X10.** Which inputs does the engine read but never use in any result?

**X10. Read but never used.** ⚠
- `WPI.year`: validated only (`inputs/wpi.py:55-58`).
- WPI `d_buses.*` except `vot_cost`: VOC and accident look up `o_buses` instead (`ruc/vehicle_operation_cost/utils/c_wpi_adjustment.py:15`, `ruc/accident_cost/core.py:74`); only VOT reads `d_buses` (`ruc/value_of_time/main.py:45`).
- WPI `fatal`/`major`/`minor` of every vehicle except the first in the dict (`ruc/accident_cost/core.py:50`).
- `pwr` on vehicles other than HCV/MCV (`ruc/vehicle_operation_cost/core.py:33`).

---

## 1. general_parameters

### Service life and analysis period

**Q — G1.** What does `service_life_years` change in the results? List every place it is used.

**G1. `service_life_years` (`stage:20`) is used in:**
- the life-cycle length and last event age for all maintenance PWFs (`stage:45-54` → `pwf:17, 23`)
- the demolition year at the end of each service life (`stage:61-73` → `pwf:66, 72-77`)
- the gate deciding whether reconstruction is reported (`stage:838`)

**Q — G2.** What does `analysis_period_years` change? List every place it is used.

**G2. `analysis_period_years` (`stage:21`) is used in:**
- the cut-off for all events (`pwf:20, 26-27`)
- demolitions at the end of each service life, which count only if `< analysis_period` (`pwf:71, 79`)
- the end-of-life demolition year, `final_year = round(analysis_period, 2)` (`pwf:86-89`)
- the reconstruction gate (`stage:838`)
- the validation `construction_period_months <= analysis_period_years × 12` (`input:55-56`)

**Q — G3.** If the analysis period is longer than the service life, what happens after the service life ends: is the bridge rebuilt, are costs stopped, or nothing special?

**G3. Analysis period > service life → the bridge is rebuilt.**
- At `cycle_start + cp + SL + demolition_duration` (`pwf:72-77`), the engine charges:
  - demolition (`stage:851-855`)
  - full reconstruction (`initial_construction_cost` and `initial_carbon_emissions_cost`, `stage:206-208, 848-850`)
  - road user cost and emissions for demolition and rebuild (`stage:856-860`)
  - time cost of loan (`stage:861`)
  - a scrap credit (`stage:862`)

  All are discounted with the demolition-year factor.
- Maintenance restarts in the next cycle: example routine events at 74.43, then 76.87, 77.87.
- Example: SL 75, analysis period 150 → one rebuild with demolition at 75.52.

**Q — G4.** If the analysis period is shorter than the service life, is demolition still counted? At which year?

**G4. Analysis period ≤ service life.**
- Demolition **is** still charged, at year = `analysis_period` (`pwf:86-89`, `stage:962-974`), together with the scrap credit and demolition road user cost.
- `reconstruction` returns only `{"Note": "Analysis period is less than or equal to service life; …"}` (`stage:838-841`).
- No residual value is credited for remaining life.

**Q — G5.** Does the construction period count towards the service life or the analysis period?

**G5. Construction period counts toward the analysis period, not the service life.** Year 0 is the start of construction, and the cycle is `construction_period + service_life` (`pwf:17, 21`).

### Discount rate

**Q — G6.** Is the discount rate treated as real or nominal? The GUI says real; confirm from the formula.

**G6. Real vs nominal** ⚠ — not labelled in the code. Formula: future costs at today's prices are multiplied by `((1+i)/(1+d))^t` (`pwf:10-12, 33`). They are inflated by `i` and then discounted by `d`, so `d` behaves as a **nominal** rate. If a real rate is entered *and* inflation > 0, inflation is applied on top: the net rate becomes `(1+d_real)/(1+i) − 1`, not `d_real`.

**Q — G7.** The exact discount formula: annual compounding `1/(1+r)^t`, continuous, or other? What is `t` for an event in year N?

**G7. Discrete annual compounding:** `PWF = r ** year`, `r = (1 + i/100)/(1 + d/100)` (`pwf:10-12, 33`). For an event at age N in cycle k: `t = k·(cp + SL) + cp + N`, rounded to 2 decimals (`pwf:21-30`).

**Q — G8.** Is the same discount rate applied to every cost type (agency, carbon, road user, scrap)?

**G8. Yes.** The same `r` is used for agency costs, material carbon, road user cost, vehicular emissions, demolition and scrap (see X6). Year-0 costs get factor 1.

### Inflation rate

**Q — G9.** Where is the inflation rate used? If the discount rate is real, why does the engine need inflation?

**G9.** Used only in `r` (`pwf:10, 12, 62, 64`). It is needed because costs are entered at today's prices and escalated before discounting (G6).

**Q — G10.** Is inflation combined with the discount rate (e.g. a net rate `(1+i)/(1+d)`)? Show the formula.

**G10. Yes:** `r = (1 + i) / (1 + d)` with `i = inflation_rate/100`, `d = discount_rate/100` (`pwf:10-12`).

**Q — G11.** Is the inflation rate a consumer price index, WPI, or just "an annual rate"? Does the engine care?

**G11. Not determined by the code.** It is treated as a single annual rate applied to every cost type.

### Interest rate and investment ratio

**Q — G12.** Where is the interest rate used: interest during construction, a loan over the life, or something else?

**G12. Interest during construction only**, as the "time cost of loan" (`stage:157-169`). It is charged for initial construction (`stage:709`) and for each reconstruction (`stage:861`).

**Q — G13.** Is the interest simple or compound, and over what period (construction months, years)?

**G13. Simple interest** on the full cost for the whole construction period:

```python
time_cost_of_loan = initial_construction_cost * interest_rate * time_for_construction_years * investment_ratio * spwi
```

Here `interest_rate = interest_rate_percent/100` and `time_for_construction_years = construction_period_months/12` (`stage:158-169`). There is no averaging over the drawdown.

**Q — G14.** What is the investment ratio a ratio of: borrowed / total, equity / total, or other? "Proportion of total cost financed through investment" is ambiguous.

**G14. Not determined by the code.** It is the share of `initial_construction_cost` on which interest is charged, which in effect means the borrowed share.

**Q — G15.** Which cost does the investment ratio apply to: initial construction only, or also maintenance?

**G15. Initial construction cost only** (and the reconstruction copy of it). Not maintenance (`stage:164`).

**Q — G16.** How do the interest rate and investment ratio combine? Show the formula.

**G16.** See the formula in G13 (`stage:163-169`).

**Q — G17.** Is an investment ratio of 0 or 1 a special case?

**G17. No special case.** 0 → zero loan cost; 1 → interest on the full cost.

### Social cost of carbon

**Q — G18.** Does "mtco2e" mean metric tonne CO₂e or million tonnes? The GUI passes (currency per kgCO₂e) × 1000, i.e. per tonne.

**G18.** The code does `social_cost_of_carbon_per_mtco2e / 1000` (`stage:117-119`) and multiplies by kgCO₂e (`stage:124`). It therefore treats the value as **per metric tonne** (÷1000 → per kg). The GUI's ×1000 is consistent with this. (VALIDATIONS.md's "MtCO₂e" wording is wrong.)

**Q — G19.** Where is `social_cost_of_carbon_per_mtco2e` used? `construction_costs` already gets `initial_carbon_emissions_cost` as money (kgCO₂e × SCC per kg). Is the SCC used again for the same emissions (double counting), or only for other emissions such as traffic diversion?

**G19. Only for traffic (vehicular) emissions during disruptions** (`stage:104-106, 117-124`). Material carbon arrives as money (`initial_carbon_emissions_cost`) and is never multiplied by the SCC again. No double counting.

**Q — G20.** Is the SCC escalated or changed over time, or the same value every year?

**G20.** It is the same SCC value for every event, escalated by `r` like every other future cost (`stage:127-129`).

**Q — G21.** Are carbon costs discounted the same way as money costs?

**G21. Yes:** the same `spwf` is applied (`stage:127-129`).

### Currency conversion

**Q — G22.** What does `currency_conversion` multiply or divide? Which results does it change?

**G22.** It multiplies **only** the vehicular emission cost: `total_emission_cost = emission × duration_days × scc × conv_rate` (`stage:120, 124`). Road user cost, material carbon and all agency costs are not converted.

**Q — G23.** What conversion would a value other than 1 represent (e.g. USD → INR)? Is it meant to be a user input?

**G23. Not determined by the code.** In effect it converts the SCC's currency into the project currency (VALIDATIONS.md says "INR per USD"). If the GUI already passes SCC in project currency, 1.0 is correct.

### Construction period and days

**Q — G24.** What does `construction_period_months` change: road user cost duration, interest during construction, timing of later events?

**G24. `construction_period_months` changes:**
- the days of initial road user cost: `construction_period_in_yrs * 12 * days_per_month` (`stage:36, 706`)
- the time cost of loan (`stage:159-161`)
- the timing of every later event, by shifting year 0 → operation (`stage:52, 67` → `pwf:21, 74`)
- the days of reconstruction road user cost (`stage:843-846`)

**Q — G25.** Does a fractional value (5.2 months) work as a fraction, or is it rounded?

**G25. Used as a fraction** (5.2 → 0.4333 yr, `stage:36`). Only the event years are rounded to 2 decimals (`pwf:30, 81`).

**Q — G26.** What is `working_days_per_month` used for? Which results change with it?

**G26. Not an engine input.** No engine calculation used it, so it was removed from `general_parameters`. An input that still has it is rejected (`TypeError: GeneralParameters.__init__() got an unexpected keyword argument 'working_days_per_month'`).

**Intended use (outside the engine).** Working days belong to the on-site carbon estimate for construction, i.e. site-office electricity:

```
site-office hours = construction_period_months × working_days_per_month × hours per day
site-office kgCO2e = hours × site-office power (kW) × grid emission factor (kgCO2e/kWh)
```

- That carbon is part of the initial carbon emissions, which reach the engine already priced as `initial_carbon_emissions_cost` in `construction_costs`.
- So the GUI uses working days when it builds that figure, and does not send them to the engine.
- Road user cost is counted in calendar days (`days_per_month`), not working days (G27, G28).

**For the GUI label:** "Working days per month: used to estimate site-office electricity carbon during construction. Not used for road user cost."

**Q — G27.** What is `days_per_month` used for? The GUI says "days the traffic of the road is affected"; confirm or correct.

**G27. Converts month durations into days of road user cost and vehicular emissions:**
- initial construction (`stage:706`)
- major repair (`stage:449-451`)
- demolition (`stage:660-665`)
- reconstruction (`stage:843-846`)

The GUI text "days per month the traffic is affected" matches this. These are calendar days: traffic is diverted every day of the disruption, not only on working days.

**Q — G28.** Which of the two counts the days of road user cost during construction, repair, replacement and demolition? Write the formula for the number of affected days.

**G28.** `days_per_month` is used, never `working_days_per_month` (G26, G27). Each period's road user cost is `daily RUC × affected days` (`stage:113`), and its vehicular emission cost is `daily kgCO₂e × affected days × SCC/1000 × currency_conversion` (`stage:124`). Affected days per period:

| Period | Affected days | Where |
|---|---|---|
| Initial construction | `construction_period_months × days_per_month` | `stage:706` |
| Reconstruction | `construction_period_months × days_per_month` | `stage:843-846` |
| Major repair (per event) | `repairs_duration_months × days_per_month` | `stage:449-451` |
| Demolition (per event) | `duration_for_demolition_and_disposal_in_months × days_per_month` | `stage:660-665` |
| Bearing/joint replacement | `duration_of_replacement_in_days` (as-is) | `stage:534-544` |

**Q — G29.** Can `working_days_per_month` be more than `days_per_month`? Does the engine check?

**G29. Not applicable.** The engine no longer has `working_days_per_month` (G26). The GUI must do this check itself.

### Global mode

**Q — G30.** Exactly which calculations change when `use_global_road_user_calculations` is true?

**G30. What changes when `use_global_road_user_calculations` is true:**
- The input is validated as `InputGlobalMetaData` (`main:43-44`).
- The ecosystem validator returns early, so there are no traffic/WPI checks (`core/utils/input_validator.py:257-264`).
- WPI is not required (`main:87-89`).
- Road user cost is taken from `daily_road_user_cost_with_vehicular_emissions` instead of being calculated (`main:97-101` vs `103-106`).

All stage-cost calculations are identical in both modes.

---

## 2. construction_costs

**Q — C1.** When is `initial_construction_cost` incurred: all at year 0, or spread over the construction period? Is it discounted?

**C1. All at year 0, undiscounted.** It is returned as-is (`stage:25, 737`) and not spread over the construction period.

**Q — C2.** Does `initial_construction_cost` get interest / investment ratio applied (see G12-G16)?

**C2. Yes.** The time cost of loan is `initial_construction_cost × interest × years × investment_ratio` (`stage:163-169`). It is also the base for routine inspection, maintenance, major inspection, repair, demolition and reconstruction (`stage:270, 321, 387, 445, 606-608, 207`).

**Q — C3.** Is `superstructure_construction_cost` used for anything other than the bearing & expansion joint replacement?

**C3. No.** It is used only for bearing and expansion joint replacement (`stage:27-29, 527, 538-540`).

**Q — C4.** Does the engine expect `superstructure_construction_cost` to be part of `initial_construction_cost` (a subset), or separate? Does it check?

**C4. Not determined.** The two are used independently, and nothing checks that the superstructure cost ≤ the initial cost.

**Q — C5.** `initial_carbon_emissions_cost` is passed as money. Which maintenance and demolition inputs use it as their base? Are any of them based on the kgCO₂e instead?

**C5. Base for (all as money, never as kgCO₂e):**
- periodic maintenance carbon (`stage:323-325`)
- major repair carbon (`stage:447`)
- demolition carbon (`stage:609-611`)
- reconstruction carbon (`stage:208`)
- the initial stage carbon line (`stage:741`)

**Q — C6.** When is `total_scrap_value` credited: at demolition, at the end of the analysis period, or at the end of the service life? Is it discounted?

**C6. Credited at every demolition:** at each rebuild (`stage:862`, discounted at the demolition year) and at the final demolition at year = analysis period (`stage:974`, `pwf:86-89`). It is not credited at the end of service life unless a rebuild happens there.

**Q — C7.** Is the scrap value subtracted from the demolition cost, or shown separately?

**C7. Shown separately**, as a **positive** `total_scrap_value` inside `economic`. The input must be >= 0 (decided 2026-12-09). The results do not subtract it: the caller (the GUI) subtracts it when it totals the life cycle cost. Only the `stages` report table subtracts it in its totals.

**Q — C8.** Is a scrap value larger than the demolition cost allowed (a net gain)?

**C8. Allowed.** There is no check.

---

## 3. use_stage_cost

### 3.1 Routine inspection

**Q — M1.** The key says `_per_year`. Is the percentage charged **every year**, or **once per inspection** (every `interval_in_years`)? Show the formula.

**M1. Once per inspection, not every year.** ⚠ The key name says `_per_year`, but the code charges the percentage at each interval event:

```python
routine_cost_per_year = initial_construction_cost * percentage / 100      # stage:270
total_cost = routine_cost_per_year * present_worth_factor                 # stage:272
```

`present_worth_factor` is the sum of `r^t` over events every `interval_in_years` (`stage:267`).

**Q — M2.** If it is charged every year, what does `interval_in_years` change?

**M2. N/A.** It is not charged every year. The interval sets the spacing of the charged events.

**Q — M3.** If it is once per inspection, with interval 2 and 0.1 %, what is the total over 10 years: 0.5 % or 1.0 % of the initial construction cost (before discounting)?

**M3. 0.5 %.** With a 10-year horizon after construction ends, events fall at ages 2, 4, 6, 8, 10 (verified), each charged 0.1 %.

**Q — M4.** In which years does the first and the last inspection fall (see X3, X4)?

**M4.**
- First: `cp + interval` → 1.43 for interval 1.
- Last in the first life: the largest multiple of the interval below SL → 74.43.
- Then it repeats in each rebuilt life (76.87 …). The last overall is the last before the analysis period → 149.87 for analysis period 150 (`pwf:21-27`).

**Q — M5.** Is routine inspection carbon counted anywhere? There is no carbon input for it.

**M5. No.** There is no carbon for routine inspection (`stage:261-296`).

**Q — M6.** Does a routine inspection cause any road user cost or traffic disruption?

**M6. No.** There is no road user cost (`stage:261-296`).

### 3.2 Periodic (routine) maintenance

**Q — M7.** The GUI calls this "Periodic Maintenance", the engine `routine.maintenance`. Are they the same thing? Is there a separate "periodic" concept in the engine?

**M7. The same thing.** The engine reads `use_stage_cost.routine.maintenance` (`stage:313`) and reports it as `periodic_maintenance` / `periodic_carbon_costs` (`stage:788-790, 800-802`). There is no separate "periodic" concept.

**Q — M8.** Same as M1 for the cost: every year or once per maintenance (cost key says `_per_year`)?

**M8. Once per maintenance event** ⚠ (`stage:321, 327`), same as M1.

**Q — M9.** The carbon key has **no** `_per_year`. Is the carbon charged on a different schedule from the cost? Show both formulas.

**M9. Same schedule.** Both use the same `spwf` (`stage:319`):

```python
total_cost        = (initial_construction_cost * pct/100) * spwf        # stage:321, 327
total_carbon_cost = (initial_carbon_cost * carbon_pct/100) * spwf       # stage:323-325, 328
```

**Q — M10.** Is the carbon percentage applied to `initial_carbon_emissions_cost` (money)? So entering it as a share of kgCO₂e gives the same result only if the SCC doesn't change over time (G20)?

**M10. Yes, applied to money** (`stage:323-325`). It equals a kgCO₂e share only because the base money is fixed. Future events then escalate by `r` like every cost (G20).

**Q — M11.** In which years does the first and the last maintenance fall?

**M11.** Same pattern as M4. Example: interval 5 → 5.43, 10.43 … 70.43.

**Q — M12.** Does periodic maintenance cause any road user cost?

**M12. No** (`stage:312-359`).

### 3.3 Major inspection

**Q — M13.** Is the percentage charged once per major inspection? Show the formula.

**M13. Once per event:** `inspection_cost = initial_construction_cost * pct / 100` times the sum of `r^t` over events every interval (`stage:385-388`).

**Q — M14.** The interval key for the inspection is named `interval_for_repair_and_rehabitation_in_years`. Is it really the inspection interval, or is it shared with / tied to the major repair?

**M14. It is the inspection's own interval.** The key name is shared, but each block reads its own copy: inspection at `stage:382-384`, repair at `stage:440`. They are not tied.

**Q — M15.** Does a major inspection happen in the same year as a major repair or routine inspection? If both fall on one year, are both charged?

**M15.** The schedules are independent, so both are charged if they coincide. There is no de-duplication.

**Q — M16.** Is there major inspection carbon anywhere? There is no carbon input for it.

**M16. No** (`stage:368-415`).

**Q — M17.** Does a major inspection cause any road user cost?

**M17. No** (`stage:368-415`).

### 3.4 Major repair

**Q — M18.** Is the cost charged once per repair? And the carbon? Show both formulas.

**M18. Both once per repair, on the same schedule:**

```python
total_repair_cost        = (initial_construction_cost * pct/100) * repair_spwf       # stage:445, 459
total_repair_carbon_cost = (initial_carbon_cost * carbon_pct/100) * repair_spwf      # stage:447, 460
```

**Q — M19.** The default interval is 60 years with a 75-year design life and 100-year analysis period. Which years get a repair: 60 only, or 60 and 120 (outside), or also tied to service life?

**M19. Year 60.43 only (verified).**
- Age 120 ≥ SL, so it is outside the first life.
- The rebuilt life starts at 75.87, so its first repair would be at 135.87, which is beyond the analysis period of 100.
- Separately, analysis period > SL means a rebuild at 75.52.

**Q — M20.** What does `repairs_duration_months` change: road user cost (bridge closed), carbon from diversion, nothing else?

**M20.** `repairs_duration_months × days_per_month` days of road user cost and vehicular emission cost (`stage:449-457`). Nothing else.

**Q — M21.** During a repair, is the traffic treated exactly like during construction (same diversion, same capacity, same days per month)? Or differently?

**M21. Exactly like construction.** One daily RUC and one daily emission figure, computed once from the traffic inputs (`main:106, 113`), are used for every disruption. Only the number of days differs.

**Q — M22.** Is the repair cost spread over the repair duration or charged at one point?

**M22. At one point:** the event year's PWF (`stage:454, 459`). Not spread.

**Q — M23.** "Rehabilitation" in the key name: is a major repair the same as rehabilitation in the engine?

**M23. Not determined.** "rehabitation" appears only in key names.

### 3.5 Bearing & expansion joint replacement

**Q — M24.** Is the percentage of `superstructure_construction_cost` charged once per replacement? Show the formula.

**M24. Once per replacement:** `replacement_cost = superstructure_construction_cost * pct / 100` times the sum of `r^t` (`stage:537-541`). Example: interval 25, SL 75, analysis period 150 → 25.43, 50.43, 100.87, 125.87. Age 75 is not included, because that is the rebuild.

**Q — M25.** Is there replacement carbon anywhere? There is no carbon input for it.

**M25.** There is no material carbon. Vehicular emission cost during replacement **is** counted (`stage:542-546`).

**Q — M26.** What does `duration_of_replacement_in_days` change? Road user cost? Is a day here a calendar day or a working day (G28)?

**M26.** Road user cost and vehicular emission cost for `duration_of_replacement_in_days` days, used as-is without `days_per_month` (`stage:534-544`). Calendar vs working day: not determined by the code.

**Q — M27.** The desktop file comment says "months" for `bearing_exp_joint_duration`; the engine key and the GUI say days. Confirm days.

**M27. Days.** The value is used directly as `duration_days` (`stage:534-536, 542-544`).

### 3.6 Across maintenance

**Q — M28.** If two events fall in the same year (e.g. routine and major inspection in year 5), are both charged in full?

**M28. Yes.** Each block is calculated independently and summed separately.

**Q — M29.** Do any maintenance events happen during the construction period?

**M29. No.** The first event is at `op_start + interval` (`pwf:21-24`).

**Q — M30.** Do maintenance events continue after the service life if the analysis period is longer?

**M30.** Only in a rebuilt life. Each life restarts its schedule from age `interval` (`pwf:20-35`); there are no events between age SL and the rebuild.

**Q — M31.** Does any maintenance happen in the demolition year?

**M31. No.** Ages stop below SL (`pwf:23`), and events with year ≥ analysis period are excluded (`pwf:26-27`).

**Q — M32.** Which of these appear as separate lines in the results (the Results page needs to match them)?

**M32. Separate result lines** (`stage:785-821`):

| Block | Lines |
|---|---|
| `use_stage.economic` | `routine_inspection_costs`, `periodic_maintenance`, `major_inspection_costs`, `major_repair_cost`, `replacement_costs_for_bearing_and_expansion_joint` |
| `use_stage.environmental` | `periodic_carbon_costs`, `major_repair_material_carbon_emission_costs`, `major_repair_vehicular_emission_costs`, `vehicular_emission_costs_for_replacement_of_bearing_and_expansion_joint` |
| `use_stage.social` | `major_repair_road_user_costs`, `road_user_costs_for_replacement_of_bearing_and_expansion_joint` |

---

## 4. demolition_and_disposal

**Q — D1.** In which year is demolition charged: end of service life, end of analysis period, or other? Show where.

**D1. Two places:**
- **Each rebuild**, at `cycle_start + cp + SL + demolition_duration`, if before the analysis period (`pwf:71-82`) → `reconstruction` block (`stage:847, 851-855`). Example: 75.52.
- **End of life**, always at year = `analysis_period` (`pwf:86-89`) → `end_of_life` block (`stage:962-968`).

**Q — D2.** Is it charged once? Is it discounted?

**D2.** Once per demolition event, discounted with `r ** year` (`stage:645-648`).

**Q — D3.** Is "disposal" a separate cost inside the engine, or included in the same percentage?

**D3. One percentage.** Disposal is not separate (`stage:600-608`).

**Q — D4.** What does the duration change: road user cost during demolition?

**D4.**
- Road user cost and emissions for `duration_months × days_per_month` days (`stage:660-669`).
- It also delays the rebuild's demolition year by the duration (`pwf:76`). The next life still starts without that delay (`pwf:66, 84`).

**Q — D5.** Is the carbon percentage applied to `initial_carbon_emissions_cost` (money)?

**D5. Yes** (`stage:609-611`).

**Q — D6.** How does the scrap value relate to demolition (C6-C8)?

**D6.** The scrap credit uses the same PWF as the demolition it belongs to (`stage:862, 974`) and is reported separately and positive (C6-C8).

---

## 5. traffic_and_road_data

### 5.1 vehicle_data

**Q — T1.** `vehicles_per_day`: both directions together or one direction? On the bridge, or on the diversion route?

**T1. Direction: not determined by the code.** The value is used as daily vehicles taking the diversion (`ruc/calculate_total_ruc_per_day.py:21-25`, `ruc/total_carbon_emission/core.py:38`) and compared directly with `hourly_capacity` (T22).

**Q — T2.** Does the traffic grow over the years? Is there a growth rate anywhere?

**T2. No growth.** One daily RUC is used for every period and every year (`main:106, 113`, `stage:100-113`).

**Q — T3.** In which periods is traffic used: construction only, or also major repair, bearing replacement, demolition?

**T3. All of them.** The same daily RUC and emissions apply to:
- initial construction
- major repair
- replacement
- demolition
- reconstruction

(`stage:705, 453, 542, 666, 848`).

**Q — T4.** `carbon_emissions_kgCO2e_per_km`: multiplied by what — reroute distance × vehicles × days? Show the formula. Is it "per vehicle per km"?

**T4. Per vehicle per km:**

```python
vehicle_total = vehicles_per_day * carbon_emissions_kgCO2e_per_km * additional_reroute_distance_km   # ruc/total_carbon_emission/core.py:38
cost          = Σ vehicle_total * duration_days * scc/1000 * currency_conversion * spwf             # stage:124-129
```

**Q — T5.** `accident_percentage`: percentage of what? Share of all accidents involving this vehicle type, or the share of this vehicle type's trips that have an accident? Must the 8 add up to 100?

**T5. Share of all accidents allocated to this vehicle type.** It is used only for vehicle damage cost: `veh_accident_count = total_daily_accidents * accident_pct / 100` (`ruc/accident_cost/core.py:83`). The eight values must sum to 100 ±0.1 when total ADT > 0 (`input:118-119`).

**Q — T6.** `pwr`: what is it (power-to-weight ratio?), in what unit, and what does it change? Why only MCV and HCV?

**T6. Power-to-weight ratio** (per the error message at `ruc/vehicle_operation_cost/vehicle_types/hcv.py:18`). The unit is not determined by the code. It reduces diesel consumption:
- HCV: `- 7.285 * (pwr)` (`hcv.py:44`)
- MCV: `- 13.113 * (pwr)` (`mcv.py:43`)

Only these two models have a pwr term, and it is required when their count > 0 (`input:91-94`).

**Q — T7.** What is "o_buses" vs "d_buses" (ordinary / deluxe?) and does the engine treat them differently?

**T7. Ordinary vs deluxe:** per the docstring at `ruc/value_of_time/IRCSP302019Table6_Table7.py:19`. They are treated differently in places:

| Area | Treatment | Where |
|---|---|---|
| VOC | combined into one `buses` model | `ruc/vehicle_operation_cost/core.py:37-39` |
| VOT | separate value of time and occupancy (30 vs 40) | `IRCSP302019Table6_Table7.py:31-32, 43-44, 84-85` |
| PCU | separate | `ruc/congestion/get_total_volume.py` |
| Accident damage | both use the `o_buses` cost and WPI | `ruc/accident_cost/core.py:74-86` |

### 5.2 accident_severity_distribution

**Q — T8.** Percent (0-100) or fraction (0-1)?

**T8. Percent (0-100):** `severity_count = total_daily_accidents * weight / 100` (`ruc/accident_cost/core.py:46`).

**Q — T9.** Must they add up to 100? Does the engine check or normalise?

**T9. Must sum to 100 within ±1e-6**, or all three must be 0 (`input:128-133`). Not normalised. All zeros gives a human cost of 0.

**Q — T10.** What cost per accident is applied to each severity, and where does it come from (built in, WPI-adjusted)?

**T10. Built-in costs** (`ruc/accident_cost/IRCSP302019Table8_Table9.py:10-12`), multiplied by the WPI `fatal`/`major`/`minor` of the **first vehicle** in the WPI dict (`ruc/accident_cost/core.py:49-51`):

| Severity | Base cost |
|---|---|
| fatal | 1,325,049 |
| major | 432,651 |
| minor | 46,680 |

### 5.3 additional_inputs

**Q — T11.** `alternate_road_carriageway`: which codes does the engine accept? What does each change inside the engine? Does the engine use it, or only the width and capacity the GUI fills from it?

**T11. Codes:** `SL, IL, 2L, 2L_1W, 3L_1W, 4L, 6L, 8L, EW4, EW6, EW8` (`ruc/carriage_width_info/carriagewayStandards.py`).
- Validated (`core/utils/input_validator.py:291-299`).
- Mapped to a velocity class (2L_1W→4L, 3L_1W→6L, EW*→EW) that selects:
  - speed and VOC formulas (`vehicle_types/*.py`)
  - congestion factors (`ruc/congestion/core.py:40`)
  - VOT table (`ruc/value_of_time/main.py:25`)
- The engine uses the **width and capacity you pass**. It does not auto-fill them; the standard capacity is only used for the info note (`input_validator.py:306-314`).

**Q — T12.** `carriage_width_in_m`: of the diversion road, one direction or both? What does it change (speed, capacity)?

**T12. Direction: not determined.**
- Used in VOC formulas: tyre life, engine oil (`RG/W`), spare parts for buses, LCV, HCV and MCV (`exp(... + k/W)`), and bus/truck tyre life, oil and grease.
- Speed is affected only for EW (`+ 0.701 * W` for small cars, `smallCars.py:25`).
- Not used for capacity.

**Q — T13.** `road_roughness_mm_per_km`: is this IRI-type roughness? What does it change (vehicle operating cost, speed)? Why the 2000-100000 range?

**T13.**
- Unit: mm/km. The roughness type is not determined.
- Changes speed, fuel, spare parts, tyre life, oils and grease in every vehicle model.
- The engine only requires > 0 (`input:162-163`); the 2000-100000 range is a GUI choice.
- Below 2000 (cars) or 2328 (two-wheelers), the spare-parts formulas go negative (`smallCars.py:38`, `two_wheeler.py:42`).

**Q — T14.** `road_rise_m_per_km` / `road_fall_m_per_km`: of the diversion road? Total rise per km, or average gradient? What do they change?

**T14.**
- These describe the road whose VOC is calculated (the alternate road; its type comes from T11).
- `RF = road_fall + road_rise` (`ruc/vehicle_operation_cost/core.py:87`) feeds speed, tyre life, oils and grease.
- `RS` and `FL` also appear separately in the fuel formulas (e.g. `+ 0.3414*RS - 0.2225*FL`, `smallCars.py:34`).
- Total vs average gradient: not determined.

**Q — T15.** `additional_reroute_distance_km`: extra distance per trip, one way? Per vehicle?

**T15. Extra km per vehicle per day.** It multiplies:
- total VOC: `voc_per_km * additional_rerouting_distance_km` (`ruc/calculate_total_ruc_per_day.py:21-25`)
- carbon (T4)
- accidents (T17)

One-way vs round trip: not determined.

**Q — T16.** `additional_travel_time_min`: per trip, per vehicle? Is it used **as well as** a time worked out from speed and capacity, or **instead** of it?

**T16. Per vehicle per day:** `cost = base_vot * wpi_vot * (minutes/60) * occupancy * vehicles_per_day` (`ruc/value_of_time/main.py:22, 42, 50-51`).
- The engine computes no delay from speed or capacity.
- It is used **in addition to** the VOC time-related costs per km (passenger time, crew, commodity holding, fixed cost) applied to the extra distance.

**Q — T17.** `crash_rate_accidents_per_million_km`: per million vehicle-km? The GUI says "per million kilometres of road length per day"; which is right?

**T17. Neither label matches the formula.** ⚠

```python
total_daily_accidents = crash_rate * work_zone_multiplier * additional_reroute_distance_km / 1_000_000   # ruc/accident_cost/core.py:33-35
```

- ADT is not used, so this is not per vehicle-km.
- There is no ÷365, even though the comments call it "annual".
- The result is treated as accidents per day.
- In effect it is "accidents per day per million km of added route", which is closer to the GUI text. Confirm the intended unit with the engine owner.

**Q — T18.** `work_zone_multiplier`: what does it multiply — accident rate, capacity, speed? Is the 0-1 range right, or can it be above 1?

**T18. It multiplies the crash rate only** (`ruc/accident_cost/core.py`). It does not affect delays or capacity. It is a crash modification factor (FHWA-HOP-12-005, Section 2.4.1: typical work zone values 1.2 to 1.9); IRC SP 30:2019 gives no value. The input must be >= 0, and the validator warns when it is below 1 or above 3. No official document gives an upper limit, so the warning does not state 3.

**Q — T19.** `peak_hour_traffic_percent_per_hour`: percent (8) or fraction (0.08)? The key says percent; the web code comment says fractions. Which does the engine expect?

**T19. Fractions** (0.08), despite "percent" in the key. Each entry must be in (0, 1] and the sum ≤ 1 (`input:171-176`); used as `total_daily_pcu * hourly_percent` (`ruc/congestion/core.py:60`).

**Q — T20.** Is each value the share of daily traffic in that peak hour? What happens to the remaining traffic (off-peak hours spread evenly?)

**T20. Yes, the share of daily PCU in that hour.**
- The remainder `1 - sum` is spread evenly over `24 - len(list)` hours (`ruc/congestion/core.py:52-55, 76-82`).
- If the list has 24 entries, the remainder is dropped.

**Q — T21.** Must the list length equal a number of peak hours? Is there a maximum? Does the order matter?

**T21.**
- Length = number of peak hours.
- There is no maximum check; ≥ 24 entries drops traffic.
- Order changes only the debug labels.

**Q — T22.** `hourly_capacity`: of the diversion road, per direction or both? In PCU, so are vehicles converted to PCU inside the engine with built-in factors?

**T22.** Direction: not determined.
- Vehicles are converted to PCU with built-in IRC 106:1990 factors, interpolated on traffic composition (`ruc/congestion/get_total_volume.py:27-76`).
- Then `V/C = hourly PCU / hourly_capacity`, capped at 1.0 (`ruc/congestion/core.py:62-63, 81-82`).

**Q — T23.** `force_free_flow_off_peak`: what does it do when true vs false?

**T23.**
- `true`: off-peak hours get congestion factor 1.0, i.e. no congestion (`ruc/congestion/core.py:102-105`).
- `false`: off-peak hours use the V/C-based factors.
- Peak hours always use the factors.

**Q — T24.** Which of these are used in which costs: vehicle operating cost, value of time, accident cost, carbon?

**T24. Which inputs feed which cost:**

| Input | VOC | VOT | Accident | Carbon |
|---|---|---|---|---|
| vehicles_per_day | ✓ | ✓ | (damage split only, not count) | ✓ |
| carbon_emissions_kgCO2e_per_km | | | | ✓ |
| accident_percentage | | | ✓ | |
| pwr | ✓ (HCV/MCV fuel) | | | |
| alternate_road_carriageway | ✓ | ✓ | | |
| carriage_width_in_m | ✓ | | | |
| road_roughness / rise / fall | ✓ | | | |
| additional_reroute_distance_km | ✓ | | ✓ | ✓ |
| additional_travel_time_min | | ✓ | | |
| crash_rate, work_zone_multiplier | | | ✓ | |
| peak_hour…, hourly_capacity, force_free_flow_off_peak | ✓ (congestion) | | | |
| accident_severity_distribution | | | ✓ | |

---

**Q — T25.** The 6-lane time congestion factor for LCV is the same formula as the 4-lane one. Is that a copy error in the engine?

**T25. No, the engine follows the standard.** IRC:SP:30-2019 Table 10 prints the same LCV formula for four-lane and six-lane divided carriageways: `CF_T = 0.8441*(V/C)² + 0.4337*(V/C) + 0.99`. All other six-lane formulas in that row end in `+ 1`. This can be a printing error in the standard, but the engine keeps the printed value (`ruc/congestion/formulas.py`, `time_congestion_factors`, `L6`). All other coefficients of Table 10 and Table 11 in `formulas.py` agree with the standard.

## 6. WPI metadata

**Q — W1.** What does the engine multiply with each WPI ratio? Which cost components?

**W1. Each WPI column multiplies a base cost** (`ruc/vehicle_operation_cost/utils/c_wpi_adjustment.py`):

| WPI column | Multiplies | Where |
|---|---|---|
| `petrol`, `diesel` | fuel cost | `:84-97` |
| `engine_oil`, `other_oil`, `grease` | oil and grease costs | `:99-105` |
| `tyre_cost` | tyre cost per km | `:71-78` |
| `spare_parts` | spare parts **and** maintenance labour | `:108-116` |
| `fixed_depreciation` | fixed cost **and** depreciation | `:118-121, 134-137` |
| `crew_cost` | crew cost | `:123-125` |
| `passenger_cost` | passenger time cost | `:127-129` |
| `commodity_holding_cost` | commodity holding cost | `:131-133` |
| `vot_cost` | value of time | `ruc/value_of_time/main.py:45-50` |
| `property_damage` | vehicle damage cost | `ruc/accident_cost/core.py:86` |
| `fatal` / `major` / `minor` | human accident cost (first vehicle only) | `ruc/accident_cost/core.py:50` |

**Q — W2.** Is the `year` used in any calculation, or only stored?

**W2. Only stored and validated** (`inputs/wpi.py:55-58`). It is not used in any calculation.

**Q — W3.** Does the engine expect the ratio to the 2019 base (as the GUI passes), or raw index values?

**W3. A ratio.** Each value is used as a direct multiplier on built-in base costs (e.g. `adjusted_vot = base_vot * wpi_factor`, `ruc/value_of_time/main.py:50`). The base tables are named IRC SP:30-2019. The base year is not otherwise stated in the code, so passing a ratio to 2019 matches.

**Q — W4.** Which WPI columns does the engine read? What happens if one is missing?

**W4. All 16 columns, for all 8 vehicles** (`inputs/wpi.py:11-27, 4-7`).
- A missing vehicle raises `KeyError("WPI block missing vehicle: '<v>'")` (`:73`).
- A missing column raises `TypeError("WPI['<v>']: ... missing ... required ... argument")` (`:74-77`).
- Values must be numeric and > 0 (`:30-34`).

---

## 7. Global mode

**Q — R1.** `total_daily_ruc`: multiplied by which number of days? Which periods (construction, repair, replacement, demolition)?

**R1. `total_daily_ruc × affected days`** for every period in the G28 table: initial construction, each major repair, each replacement, each demolition, each reconstruction (`stage:100-113`).

**Q — R2.** `total_emission_kgCO2e`: per day, or a total? If per day, over which days?

**R2. Per day.** Multiplied by the same affected days, then `× SCC/1000 × currency_conversion` (`stage:104-106, 124`).

**Q — R3.** Is the daily road user cost escalated by inflation over the years?

**R3.** Future periods are escalated and discounted by `r` (`stage:127-129`). The initial construction period is not (`spwf=1`, `stage:707`).

**Q — R4.** In global mode, which of the India-mode traffic inputs are ignored?

**R4. All of `traffic_and_road_data`** (only a warning if present, `core/utils/input_validator.py:257-264`), and WPI.

---

## 8. Results

**Q — O1.** For each cost in the results, which inputs feed it? A table of result line → inputs is enough.

**O1. Result line → inputs** (G = general_parameters; CC = construction_costs; ICC = `initial_construction_cost`; RUC = daily RUC and emissions from traffic or global entry; PWF inputs = SL, AP, discount, inflation, construction period):

| Result line | Inputs |
|---|---|
| `initial_stage.economic.initial_construction_cost` | CC `initial_construction_cost` |
| `initial_stage.economic.time_cost_of_loan` | CC `initial_construction_cost`; G `interest_rate_percent`, `construction_period_months`, `investment_ratio` |
| `initial_stage.environmental.initial_material_carbon_emission_cost` | CC `initial_carbon_emissions_cost` |
| `initial_stage.environmental.initial_vehicular_emission_cost` | RUC emissions; G `construction_period_months`, `days_per_month`, SCC, `currency_conversion` |
| `initial_stage.social.initial_road_user_cost` | RUC daily; G `construction_period_months`, `days_per_month` |
| `use_stage.economic.routine_inspection_costs` | CC ICC; routine.inspection %, interval; G SL, AP, discount, inflation, construction period |
| `use_stage.economic.periodic_maintenance` / `environmental.periodic_carbon_costs` | CC ICC / CC carbon; routine.maintenance %, carbon %, interval; PWF inputs |
| `use_stage.economic.major_inspection_costs` | CC ICC; major.inspection %, interval; PWF inputs |
| `use_stage.economic.major_repair_cost` / `environmental.major_repair_material_carbon_emission_costs` | CC ICC / CC carbon; major.repair %, carbon %, interval; PWF inputs |
| `use_stage.environmental.major_repair_vehicular_emission_costs` / `social.major_repair_road_user_costs` | RUC; `repairs_duration_months`, `days_per_month`, repair interval, SCC, `currency_conversion`; PWF inputs |
| `use_stage.economic.replacement_costs_for_bearing_and_expansion_joint` | CC superstructure; replacement %, interval; PWF inputs |
| `use_stage.environmental.vehicular_emission_costs_for_replacement_…` / `social.road_user_costs_for_replacement_…` | RUC; `duration_of_replacement_in_days`, replacement interval, SCC, `currency_conversion`; PWF inputs |
| `reconstruction.economic.*` (demolition, reconstruction, scrap, loan) | CC ICC, `total_scrap_value`; demolition %; loan inputs; demolition PWF (SL, AP, construction period, demolition duration, rates) |
| `reconstruction.environmental.*` | CC carbon; demolition carbon %; RUC emissions × demolition and construction days |
| `reconstruction.social.ruc_demolition` / `ruc_reconstruction` | RUC × demolition days / construction days; demolition PWF |
| `end_of_life.economic.*` | CC ICC, `total_scrap_value`; demolition %; final-year PWF (AP, rates) |
| `end_of_life.environmental.*` / `social.ruc_demolition` | CC carbon; demolition carbon %; RUC × demolition days; final-year PWF |
| `warnings`, `notes` | validator messages (X9) |

**Q — O2.** Are results present values, nominal sums, or both?

**O2. Mixed.**
- Initial stage: undiscounted year-0 values.
- Use stage, reconstruction and end of life: present values (`cost × Σ r^t`).
- No nominal sums are returned.
- Road user and emission values are rounded to 2 decimals (`stage:144-146`); the others are not rounded.

**Q — O3.** Which results are split by stage (initial, use, end of life) and which by type (economic, environmental, social)?

**O3.**
- **By stage** — top-level keys: `initial_stage`, `use_stage`, `reconstruction`, `end_of_life` (`main:125-129`).
- **By type** — each stage splits into `economic` / `environmental` / `social`. Exception: `reconstruction` is a single `Note` when analysis period ≤ SL (`stage:838-841`).
- **No totals** are returned.
