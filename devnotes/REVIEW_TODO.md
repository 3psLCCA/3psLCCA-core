# 3psLCCA-core — Review TODO Checklist

From a review and stress test of the module, starting from `examples/` (2026-10-23).
Tick each box once it's checked or fixed. Every item says **where** the problem is, **what** is wrong, **how to reproduce it**, and **what to decide or do**.

Legend: 🔴 gives wrong numbers silently · 🟠 crash or validation gap · 🟡 needs a check against IRC SP:30 · ⚪ cleanup / docs · ❓ needs your decision

---

## 0. Decisions to make first (they affect several fixes)

- [x] ❓ **Which days do road user costs accrue on?** *(answered: calendar days, see below)* `working_days_per_month` is validated but **never used** anywhere (changing 26 → 1 gives identical output). Every disruption is currently counted in calendar days (`months × days_per_month`):
  - initial construction — [stage_cost.py:706](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L706)
  - major repair — [stage_cost.py:449-451](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L449-L451)
  - demolition — [stage_cost.py:660-665](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L660-L665)
  - reconstruction — [stage_cost.py:843-846](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L843-L846)
  - bearing replacement — `duration_of_replacement_in_days` is used as-is

  Options: (a) only working days → `× working_days_per_month` (costs fall by 26/30); (b) durations are working time, so convert to calendar days; (c) every calendar day → remove the field from the inputs, the validation, the examples and VALIDATIONS.md.

  **Answered by the reference workbook `Steel_02_09_2026.xlsx`** (details in [FAQ.md](FAQ.md) G26-G28):
  - Road user cost uses **calendar days**: `Input_Steel!D12` (30, annotated "required for the RUC") → `LCC_calculations!D39 = D11*D13`, `Road_User_Cost_*!E24`. The engine already does this, so **no change to the RUC formulas**.
  - Working days (`Input_Steel!D11`) are used only for site-office electricity carbon (`Steel_Env_Cost_2!E37 = months × working days × 12 h`), which flows into initial carbon emissions (`LCC_calculations!J34`). In the engine that is the `initial_carbon_emissions_cost` the GUI passes in, so working days belong to the **GUI**, not the engine.
  - Remaining to do:
    - [x] Decide: drop `working_days_per_month` from the engine inputs (and from the validation, examples and VALIDATIONS.md), or keep it documented as informational/GUI-only. **Dropped** from the engine inputs, the validation, the examples and VALIDATIONS.md; the engine now rejects it, so the GUI must stop sending it.
    - [ ] Check that the GUI uses working days when it computes site-office electricity carbon for `initial_carbon_emissions_cost`.
    - [ ] Reword the "multiply by number of days" output note (item 6.1) to say calendar days (`days_per_month`).
- [x] ❓ **Units of `crash_rate_accidents_per_million_km`.** ✅ **Answered (2026-10-28): accidents per million *road*-km per day** (user confirmed). The rate is already per day for the whole road, so it must not be multiplied by ADT or divided by 365. The current formula (engine and workbook) is correct. Item 1.1 closes as no change.

  **Partly answered by the reference workbook `PSC_35m_2L_F_Darbhanga.xlsx`** (details in [RUC_ENGINE_VS_EXCEL.md](RUC_ENGINE_VS_EXCEL.md) problem 5):
  - Where the example value comes from: `Input_PSC!D30` = `IF(D4="Darbhanga", 79.01, 3385.23)`, unit label "acc/million km". So 3385.23 is the workbook's non-Darbhanga default.
  - The workbook uses the same formula as the engine: `Road_User_Cost_Construction!E35` = `E31*E33*E32*10^-6` (crash rate × detour km × work-zone multiplier). ADT sits in `E34` (11,362) but nothing uses it, and there is no ÷365.
  - So the engine matches the workbook, and this is a **method question shared by both**, not an engine-vs-Excel difference.
  - **Annual vs daily: ✅ answered (2026-10-28): the rate is DAILY.** The user confirmed this. So no ÷365 is needed, and the engine and workbook are right to treat `E35` as accidents/day. The workbook note `Input_PSC!F30` = "per year?" is wrong and should be removed.
  - Follow-up (⚪ cleanup): the engine still calls the variable `crash_rate_annual` ([core.py:29](src/three_ps_lcca_core/core/road_user_cost/accident_cost/core.py#L29)), with the comment "Annual crash rate per million vehicle-km → daily accidents" (line 32). Rename it to `crash_rate_daily`, fix the comment, and update the field docs to say "accidents per million road-km per day". Also delete the unused `total_adt` (line 27), or keep it only as a debug value labelled "not used in formula". Optionally rename the field itself to `crash_rate_accidents_per_million_road_km_per_day`, but that breaks the input API.
  - **Vehicle-km vs road-km: ✅ answered (2026-10-28): per million road-km.** So ADT does not belong in the formula.
- [x] ❓ **What do the "per_year" percentages mean?** ✅ **Answered by `PSC_35m_2L_F_Darbhanga.xlsx` (2026-10-28): per event; the field name is wrong.**
  - Routine inspection (`LCC_calculations!B53:D57`): "% of initial construction cost (per year)" = 0.1, interval 1. `D55 = D53*D33/100`, labelled "Routine inspection cost per year". With a 1-year interval, per year and per event are the same thing.
  - Periodic maintenance (`H53:J57`): "% of initial construction cost" = 0.55, with **no "per year"**. `J55 = J53*D33/100`, labelled "Periodic maintainence cost **per 5 yeras**". `J57 = J55 × PWF(events every 5 years)`. So 0.55% is charged once per 5-year event, not 0.55% × 5.
  - The carbon block (`N53:P57`) works the same way: "% of initial carbon emission cost", "per 5 years".
  - The engine's arithmetic matches the workbook. Only the name is wrong: `_per_year` was copied from the inspection row onto the maintenance row. Item 1.5 becomes a rename, with no formula change.
- [x] ❓ **Sign of scrap value.** ✅ **Changed (2026-12-09): `total_scrap_value` is entered as a positive amount (>= 0)**, and the caller subtracts it when it totals. The text below is the old answer (2026-10-28): it was negative, and summing `economic` subtracts it from the economic cost. The engine passes the sign through (`input × PWF`, [stage_cost.py:862](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L862), [:974](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L974)), so the formula is right **if the caller supplies a negative value**. Both examples pass **+2,164,095.02**, and no check enforces the sign. See item 1.6.
- [x] ❓ **Should analysis period < service life be allowed?** ✅ **Answered (2026-10-28): no.** A shorter analysis period would not cover the bridge's complete life. Keep the VALIDATIONS.md rule (`analysis_period_years >= service_life_years`) and enforce it (item 3.1). No residual-value credit is needed.

---

## 1. 🔴 Wrong numbers, silently

### 1.1 Accident cost ignores traffic volume. ✅ Not a bug (rate is per million road-km per day)
- [x] **Where:** [accident_cost/core.py:33-35](src/three_ps_lcca_core/core/road_user_cost/accident_cost/core.py#L33-L35)
- **What:** `daily_accidents = crash_rate × wz_multiplier × km / 1e6`. ADT is computed at line 27 but only logged. (No ÷365 is correct: the rate is confirmed daily, see section 0.) The output is labelled `INR_per_day` and multiplied by days downstream.
- **Repro:** multiply every `vehicles_per_day` by 10 → `total_accident_cost_INR_per_day` stays at 351.19.
- **Expected (per its own docstring):** `rate × wz × ADT × km / 1e6` (the rate is daily, so no ÷365). With the `from_dict` example inputs (rate 3385.23, detour 0.175 km, wz 1.0, ADT 19,035) that gives ≈ 11.28 accidents/day, against 0.000592 now. A rate of 3385 per million vehicle-km per day is not plausible, which is why the vehicle-km vs road-km question in section 0 has to be answered first.
- **Resolution (2026-10-28):** the rate is per million **road**-km per **day** (section 0). Traffic volume is already built into the rate, so `rate × wz × km / 1e6` is correct and no formula change is needed. The "Expected" line above came from the docstring's wrong assumption. What remains is cleanup: fix that docstring and the debug "assumptions" text, which still describe a per-vehicle-km annual rate. Tracked under the section 0 follow-up.
- **Reference workbook:** `PSC_35m_2L_F_Darbhanga.xlsx` has the same formula (`Road_User_Cost_Construction!E35`; ADT in `E34` is unused). No change needed in the workbook either, except deleting the "per year?" note in `Input_PSC!F30`.

### 1.2 Peak-hour list with ≥24 entries drops traffic. ✅ Fixed (cap at 24; 24 entries must sum to 1)
- [x] **Where:** [congestion/core.py:52-92](src/three_ps_lcca_core/core/road_user_cost/congestion/core.py#L52-L92), validation in [input.py:171-176](src/three_ps_lcca_core/inputs/input.py#L171-L176)
- **What:** `off_peak_duration = 24 - len(list)`. At exactly 24 the off-peak period is skipped, so `1 - sum(list)` of the traffic disappears. Above 24 the value goes negative and the list is still accepted.
- **Repro:** 24 entries of 0.5/24 → VOC 153,769 vs 364,932 with 23 entries. 30 × 0.01 → VOC falls to 27% of base.
- **✅ Fixed (2026-10-28)** in `AdditionalInputs.__post_init__` ([input.py:178-188](src/three_ps_lcca_core/inputs/input.py#L178-L188)):
  - more than 24 entries now raises an error
  - exactly 24 entries must sum to 1.0 (tolerance 1e-6), since there is no off-peak period left to carry the rest. The GUI already checks this; the engine now checks it too.
  - VALIDATIONS.md row updated
  - Tested: empty / 2 / 23 entries / 24 summing to 1 pass; 24 summing to 0.5 and 25 entries raise. The from_dict example still runs.
- [ ] Optional guard in [congestion/core.py:52-53](src/three_ps_lcca_core/core/road_user_cost/congestion/core.py#L52-L53) is not needed: dict inputs also go through the dataclass validation ([main.py:44-46](src/three_ps_lcca_core/core/main.py#L44-L46)).

### 1.3 Congestion factors on 4L/6L/8L are U-shaped
- [ ] **Where:** [formulas.py:135-166](src/three_ps_lcca_core/core/road_user_cost/congestion/formulas.py#L135-L166) (distance factors), used in [congestion/core.py:94+](src/three_ps_lcca_core/core/road_user_cost/congestion/core.py#L94)
- **What:** at V/C ≈ 0 the factors are 1.4–2.0 (often at the 2.0 cap); at V/C ≈ 0.6 they are ~1.0. Light traffic is treated as heavily congested.
- **Repro (6L, no free-flow, no peak hours):** VOC per vehicle-km is 19.29 at ADT 2,258 → 18.45 at 22,586 → **15.90 at 67,758**, so per-vehicle cost falls as traffic triples.
- **Do:** check the applicable V/C range in IRC SP:30 Table 11. Likely clamp V/C to the calibrated lower bound, or use factor = 1.0 below it.

### 1.4 Human accident cost depends on WPI dict order
- [ ] **Where:** [accident_cost/core.py:50](src/three_ps_lcca_core/core/road_user_cost/accident_cost/core.py#L50) — `next(iter(wpi["WPI"].values()))[severity]`
- **What:** the medical-cost index comes from whichever vehicle is first in the dict.
- **Repro:** set `small_cars.fatal = 3.0`, then reverse the WPI dict order → human cost 335.62 vs 554.52.
- **Do:** decide on one medical index (top-level, or the same for every vehicle and validated to be identical), or weight by vehicle accident share.
- **Reference workbook:** in `PSC_35m_2L_F_Darbhanga.xlsx` every vehicle has the same fatal/major/minor WPI (1.105509), so the engine matches Excel there (human cost 17.157 Rs/day on both sides). The bug only shows when the per-vehicle values differ.

### 1.5 "per_year" maintenance charged once per interval. ✅ Not a formula bug (per event, as in the workbook); field name only
- [ ] **Where:** [stage_cost.py:261-296](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L261-L296) (routine inspection), [stage_cost.py:312-359](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L312-L359) (periodic maintenance)
- **What:** cost = `ICC × pct/100 × ΣPWF(events every N years)`, so a 0.55%/yr rate at a 5-year interval is charged as 0.55% every 5 years.
- **Repro:** routine maintenance interval 1 → 4,193,868; interval 5 → 789,282 (ratio 5.3).
- **Resolution (section 0):** the workbook charges per event too (`LCC_calculations!J55` "cost per 5 years"), so **the formula is correct; do not multiply by `interval`**. The repro ratio is expected behaviour.
- **Do (rename only):** in the maintenance block, rename `percentage_of_initial_construction_cost_per_year` → `percentage_of_initial_construction_cost` (or `..._per_event`). That matches the workbook label and the sibling `percentage_of_initial_carbon_emission_cost`. Update [input.py:199](src/three_ps_lcca_core/inputs/input.py#L199), [stage_cost.py:315](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L315), the examples and VALIDATIONS.md (this breaks the API, so consider accepting the old key with a deprecation warning). Rename the local `routine_cost_per_year` / `routine_carbon_cost_per_year` and the debug keys `routine_maintenance_cost_per_year` / `routine_carbon_cost_per_year` to `..._per_event`. Fix the typo `percentage_of_initial_cabron_emission_cost` in the debug output ([stage_cost.py:334](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L334), [:342](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L342)). Inspection (interval 1 in practice) can keep `_per_year`, or be renamed too for consistency. Also note that the engine groups this under `routine.maintenance` while the method and workbook call it *periodic* maintenance.

### 1.6 Scrap value added as a cost. ✅ Fixed (2026-12-09): positive input, the caller subtracts it
- [x] **Done:** the input check rejects a value below 0, the `stages` report table subtracts the scrap value, and VALIDATIONS.md and FAQ C7 say so. The text below is the old plan for a negative input.
- **Where (old):** [stage_cost.py:924](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L924), [stage_cost.py:1011](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L1011); the note at [stage_cost.py:911](src/three_ps_lcca_core/core/stage_cost/stage_cost.py#L911) says "negative"
- **What:** a positive `total_scrap_value` sits inside `economic` next to costs, so summing the block adds the salvage value.
- **Resolution (section 0):** the convention is that `total_scrap_value` is **negative**, so summing `economic` subtracts it. The engine keeps the input's sign, so the formula is fine. What's wrong is the input side:
  - [x] *(Dropped: the input is positive now.)* Validate `total_scrap_value <= 0` in the program-input checks ([main.py](src/three_ps_lcca_core/core/main.py)), or accept a positive magnitude and negate it once in the engine. Pick one and document it in VALIDATIONS.md. Validation is safer: the engine stays sign-transparent, and a positive value fails loudly instead of being added as a cost.
  - [x] *(Dropped: the input is positive now.)* Change both examples to `"total_scrap_value": -2164095.02` ([from_dict/example.py:35](examples/from_dict/example.py#L35), [from_metadata/example.py:35](examples/from_metadata/example.py#L35)).
  - [x] *(Dropped: the input is positive now.)* The debug note at line 911 ("This value is negative…") is then correct. Add the same note at the end-of-life breakdown (~line 1000).
  - [x] *(Dropped: the input is positive now.)* Update FAQ C7/D6, which describe it as positive.

### 1.7 VOT = 0 for cars, two-wheelers and buses on 4L/6L/8L/EW
- [ ] **Where:** [IRCSP302019Table6_Table7.py:50-60](src/three_ps_lcca_core/core/road_user_cost/value_of_time/IRCSP302019Table6_Table7.py#L50-L60)
- **Repro:** switch the example from `2L` to `4L` → VOT 1,513/day vs 73,049/day.
- **Do:** fill in the Table 6 values for multi-lane roads (or document why they are zero).

### 1.8 Possible double counting of time costs
- [ ] **What:** passenger time is counted in VOC (`PT` per km) and again in the VOT module; commodity holding is counted in VOC (`CHC/UPD` for LCV/HCV/MCV) and again via truck VOT (Table 7, Rs/day ÷ 24).
- **Where:** VOC time costs in each `vehicle_types/*.py`; VOT in [value_of_time/main.py](src/three_ps_lcca_core/core/road_user_cost/value_of_time/main.py)
- **Do:** confirm the method. If `additional_travel_time_min` is the time caused by the extra distance, one of the two should be removed.
- **Reference workbook (`PSC_35m_2L_F_Darbhanga.xlsx`) does the same, so this is a shared method question:**
  - VOC includes passenger time (`Road_User_Cost_Construction!P74` = 5.17 Rs/km for small cars) and commodity holding (`O80` for HCV).
  - VOT is added on top: `J12` = `E12*I12*G12*$E$8`, summed in `J20` (72,093 Rs/day, matches the engine exactly).
  - The extra time **is** caused by the extra distance: `Input_PSC!D20` = `D21/D19` = detour 0.175 km ÷ 20 km/h. So the same detour is costed as time twice.
  - Still to decide: drop `PT`/`CHC` from VOC for the detour, or drop the VOT module, in both the engine and the workbook.

---

## 2. 🟡 Formula and data checks (against IRC SP:30-2019)

- [ ] **big_cars passenger time on 4L/6L/8L** uses `721.73/V` (the EW value); small cars use `498.65/V` — [bigCars.py:75-80](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/bigCars.py#L75-L80) vs [smallCars.py:56-65](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/smallCars.py#L56-L65)
- [ ] **big_cars 4L speed** is identical to small cars (`100.625 - 0.394·RF - 0.0033·RG`), while 6L and 8L differ — [bigCars.py:22](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/bigCars.py#L22)
- [x] **LCV maintenance labour** = `0.85773 × SP_IT`; every other vehicle uses `SP_ET` — [lcv.py:47](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/lcv.py#L47) — *verified: IRC SP:30-2019 Table B.5 row 3 says `LC = 0.85773 * SP(IT)`. Engine is correct, no change.*
- [x] **Two-wheeler vehicle damage cost is the three-wheeler value** — IRC SP:30-2019 Table 9: Two Wheeler = 10,194, Three Wheeler = 11,651. Engine has `TWO_WHEELERS: 11651` — [IRCSP302019Table8_Table9.py:24](src/three_ps_lcca_core/core/road_user_cost/accident_cost/IRCSP302019Table8_Table9.py#L24). Change to 10194. (Rest of Table 9 verified. Table 9 has no LCV row; the engine uses the HCV value, so document that.) *(Fixed: the engine has 10194.)*
- [x] **Big car fuel split verified** — IRC Table B.2: petrol 30 : diesel 70, matching [constants.py:9-12](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/utils/constants.py#L9-L12). Engine correct; no action. (Reference workbook had 70:30.)
- [x] **MCV fixed cost typo** — IRC SP:30-2019 MCV table row 10: `FXC_ET = 1238.26/UPD`. Engine has `1238.28` — [mcv.py:74](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/mcv.py#L74). `FXC_IT = 1479.30` is correct. *(Fixed: the engine has 1238.26.)*
- [x] **6L LCV time-congestion factor** is identical to 4L (`0.8441vc² + 0.4337vc + 0.99`; other 6L rows end in `+1`) — [formulas.py:72](src/three_ps_lcca_core/core/road_user_cost/congestion/formulas.py#L72) vs [formulas.py:61](src/three_ps_lcca_core/core/road_user_cost/congestion/formulas.py#L61). ✅ Not an engine error: IRC SP:30-2019 Table 10 prints the same formula for 4L and 6L LCV (FAQ T25).
- [ ] **Negative spare-parts and labour cost at low roughness:** two-wheelers for RG < 2328 ([two_wheeler.py:42-43](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/two_wheeler.py#L42-L43)), small and big cars for RG < 2000 ([smallCars.py:38-39](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/smallCars.py#L38-L39), [bigCars.py:41-42](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/bigCars.py#L41-L42)). The from_dict example (RG = 2000) triggers it for two-wheelers; only a warning is raised and the negative value is summed in. Decide: clamp to 0, or enforce a minimum RG.
  - **Answer for two-wheelers: clamp to 0.** The engine types IRC Table B.3 exactly, but the regression goes below zero for RG < 2328. The reference workbook clamps: `Annex B,C,D!C43` = `IF((-55.879+0.024*D36)*10^-5 < 0, 0, …)`. Fix: `max(0.0, …)` at [two_wheeler.py:42-43](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/two_wheeler.py#L42-L43). Effect on Darbhanga: −12.10 Rs/day (RUC_ENGINE_VS_EXCEL problem 3).
  - Cars: not settled by the workbook, since Darbhanga has RG = 2000 exactly (the car threshold). Applying the same clamp is the consistent choice.
- [ ] ❓ **Two-wheeler other oil and grease are 0** — [two_wheeler.py:55](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/two_wheeler.py#L55), [two_wheeler.py:58](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/two_wheeler.py#L58). IRC Table B.3 has no OL or grease row, so the engine follows Annex B. The reference workbook adds both from Annex D (OL = car OL; grease interpolated from RF) — −35.69 Rs/day on Darbhanga. Decide: strict Annex B (remove them from the workbook), or Annex D (add them to the engine).
- [ ] **Two-wheeler tyre life goes negative when RG/W > 2574** — [two_wheeler.py:49](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/two_wheeler.py#L49), `TL = 47340 − 18.39·RG/W` (Table B.3, same in the workbook). E.g. RG 8000 on a 3 m road → TL = −1,700 km → negative tyre cost; near TL = 0 it blows up. Add a floor and a warning.
- [ ] **Expressway speeds use the full carriageway width** — IRC Table B.3 says `W_D` = width in *one direction*; [two_wheeler.py:27](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/two_wheeler.py#L27) uses `carriage_width_in_m`. Same pattern in the other vehicles' EW speeds. Settle together with "Carriageway table semantics" below.
- [ ] **Accident cost is rounded to 2 dp before being multiplied by days** — [accident_cost/core.py:111-113](src/three_ps_lcca_core/core/road_user_cost/accident_cost/core.py#L111-L113). Darbhanga: 17.55 vs 17.532 Rs/day. Return unrounded values; round only for display.
- [ ] ⚪ **PCU factors and daily PCU are rounded** — [get_total_volume.py:76](src/three_ps_lcca_core/core/road_user_cost/congestion/get_total_volume.py#L76), [get_total_volume.py:98](src/three_ps_lcca_core/core/road_user_cost/congestion/get_total_volume.py#L98) (deluxe bus 3.62 vs 3.6176). No effect while V/C is capped at 1; changes V/C otherwise.
- [ ] **MCV commodity holding = 0 on SL/IL**, and VOT for `d_buses`/MCV = 0 on SL/IL — confirm this is intentional.
- [ ] **Maintenance labour scaled by the spare-parts WPI** — [c_wpi_adjustment.py:113](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/utils/c_wpi_adjustment.py#L113). Should it have its own labour index?
- [ ] **`d_buses` WPI is required but mostly ignored:** VOC and accident use the `o_buses` index; only `vot_cost` is read from `d_buses`. Either use it consistently or drop it from `WPIBlock` ([wpi.py](src/three_ps_lcca_core/inputs/wpi.py)).
- [ ] **Carriageway table semantics** — [carriagewayStandards.py](src/three_ps_lcca_core/core/road_user_cost/carriage_width_info/carriagewayStandards.py): `4L` width is 7.0 m (one direction) but capacity is 5400 (both directions?), while `2L_1W` is 7.0 m / 2700. Confirm whether width and capacity are per direction or total.
- [ ] **Social cost of carbon unit:** the code divides by 1000 (treats the value as per *tonne*); VALIDATIONS.md says USD/**Mt**CO₂e. Fix whichever is wrong.

---

## 3. 🟠 Validation gaps and crashes

### General parameters — [input.py:19-56](src/three_ps_lcca_core/inputs/input.py#L19-L56)
- [ ] 3.1 **Analysis period < service life is accepted.** VALIDATIONS.md says it is an error, and `examples/from_dict/Input.py` itself uses service life 150 with analysis period 100. **Decided (section 0): add the check** in `GeneralParameters.__post_init__` ([input.py:19-56](src/three_ps_lcca_core/inputs/input.py#L19-L56)): `if analysis_period_years < service_life_years: raise ValueError(...)`. Fix the example first (4.3), or it will stop running.
- [ ] 3.2 **Float integers crash.** `interval_in_years = 1.0` or `service_life_years = 75.5` pass validation, then `range()` raises `TypeError` in [present_worth_factor.py:23](src/three_ps_lcca_core/core/stage_cost/utils/present_worth_factor.py#L23). Coerce whole floats to `int` or reject non-integers clearly (GUIs and JSON often send floats).
- [ ] 3.3 **NaN / inf pass every check** (`nan < 0` is False) → NaN costs. Add an `isfinite` check to every numeric field (general, vehicle, additional inputs, WPI).
- [ ] 3.4 **`bool` accepted as a number** (`days_per_month=True` → 1). Reject `bool` explicitly.
- [ ] 3.5 **Strings give a raw `TypeError`** (`'<=' not supported...`). Add type checks with clear messages.

### Traffic / additional inputs — [input.py:136-176](src/three_ps_lcca_core/inputs/input.py#L136-L176)
- [ ] 3.6 **`carriage_width_in_m = 0`** passes (≥ 0) → `ZeroDivisionError` in the VOC (`RG/W`). Change the rule to `> 0`.
- [ ] 3.7 **Roughness has no upper bound.** RG = 70,000 on SL makes speed negative → RUC 37.7M/day. Add an upper bound or a check that speed > 0.
- [ ] 3.8 **`pwr` has no upper bound.** pwr ≥ ~35 makes HCV diesel consumption negative (pwr 40 → −50.6 l/1000 km). Add a realistic range.
- [ ] 3.9 **Severity all-zero is accepted with ADT > 0** ([input.py:128-133](src/three_ps_lcca_core/inputs/input.py#L128-L133)) → human accident cost silently 0.
- [ ] 3.10 **Severity tolerance 1e-6 vs vehicle-share tolerance 0.1** — 99.999 is rejected. Make them consistent (e.g. 0.01).
- [ ] 3.11 **`peak_hour_traffic_percent_per_hour = None`** → raw `TypeError`.

### ADT = 0 opt-out and mode handling
- [ ] 3.12 **ADT = 0 with `additional_inputs` omitted** → `KeyError` in [input_validator.py:276](src/three_ps_lcca_core/core/utils/input_validator.py#L276), although VALIDATIONS.md says those blocks are skipped. Move the ADT check (line 283) before reading the sub-blocks.
- [ ] 3.13 **An `InputMetaData.from_dict(ADT=0)` object can't be passed back in:** `traffic_and_road_data=None` → `TypeError` in the validator.
- [ ] 3.14 **`InputMetaData` with `use_global=True`:** [main.py:53](src/three_ps_lcca_core/core/main.py#L53) decides the mode by class, while the validator ([input_validator.py:257](src/three_ps_lcca_core/core/utils/input_validator.py#L257)) decides by flag. The validator skips everything, then the engine runs detailed RUC; with `wpi=None` it crashes in the accident module. Add a `__post_init__` check in `InputMetaData` (as `InputGlobalMetaData` already has).
- [ ] 3.15 **Global mode missing `total_carbon_emission`** → raw `KeyError`. Wrap it in a clear `ValueError`.

### WPI — [wpi.py](src/three_ps_lcca_core/inputs/wpi.py)
- [ ] 3.16 **WPI NaN accepted; `year=True` accepted** (`bool` is an `int`).

### Construction costs — [main.py:11-132](src/three_ps_lcca_core/core/main.py#L11-L132)
- [ ] 3.17 **`construction_costs` never validated:** negative values pass silently, strings → `TypeError`, a missing key → `KeyError`. Add a dataclass or checks.
- [ ] 3.18 **Caller's dict is modified:** [main.py:113](src/three_ps_lcca_core/core/main.py#L113) writes the RUC result into the user's `construction_costs`. Copy it first.

---

## 4. 🟠 Examples (`examples/`)

- [ ] 4.1 **Crash on a Windows console:** `print("✔ ...")` / `print("✖ ...")` raise `UnicodeEncodeError` under cp1252 — [example.py:54](examples/from_dict/example.py#L54), [example.py:58](examples/from_dict/example.py#L58) (same in from_metadata). Use plain ASCII or reconfigure stdout.
- [ ] 4.2 **A successful run is reported as an error:** the print failure at line 54 is caught by `except Exception` and reported as "Error during LCC analysis". Keep the `try` around the analysis call only.
- [x] 4.3 **The from_dict input violates the analysis-period ≥ service-life rule** (service life 150, analysis period 100) — [Input.py:3-4](examples/from_dict/Input.py#L3-L4). Must be fixed together with 3.1, e.g. swap them to service life 100 / analysis period 150, or match from_metadata. *(Fixed: service life 100, analysis period 150.)*
- [ ] 4.4 **HCV/MCV `pwr` and emission factors are swapped** between `from_dict/Input.py` and `from_metadata/Input.py`. Pick the correct one.
- [ ] 4.5 **from_dict `construction_period_months = 1/30`** (one day) — intentional?
- [x] 4.6 **Stale run hints:** comments say `python -m three_ps_lcca_core.examples.example` / `three_ps_lcca_core.Example.wpi`. The correct form is `python -m examples.from_dict.example`, run from `src/`. *(Fixed: the examples moved out of `src`; run them as `python examples/from_dict/example.py`, see examples/README.md.)*
- [ ] 4.7 **`debug=True` writes ~16 JSON files into `./debug/`** of whatever directory it is run from. Consider an output-dir parameter.

---

## 5. ⚪ Modelling notes (decide whether to address)

- [ ] 5.1 **Demolition duration is not in the cycle length** ([present_worth_factor.py:17](src/three_ps_lcca_core/core/stage_cost/utils/present_worth_factor.py#L17), [66](src/three_ps_lcca_core/core/stage_cost/utils/present_worth_factor.py#L66)), so next-cycle maintenance overlaps the previous demolition.
- [ ] 5.2 **A reconstruction finished just before the analysis ends is charged in full,** with no residual value.
- [ ] 5.3 **An interval ≥ service life gives 0 events silently** (e.g. repair interval 80 with service life 75 → `major_repair_cost = 0`). Add a warning.
- [x] 5.4 **The detour RUC uses only `additional_reroute_distance_km × VOC(alternate road)`;** the original route's VOC is not subtracted. Confirm this simplification is intended. *Answered: the reference workbook does the same (`Road_User_Cost_Construction!E128` = `SUM(E118:E125) × E66`, where E66 is the detour km). No change.*
- [ ] 5.5 **The results have no grand totals;** consider adding per-pillar totals (economic / environmental / social).
- [ ] 5.6 **Reference workbook stray cell (not engine code, no effect):** `Steel_02_09_2026.xlsx` `Input_Steel!L28` = `J24+Steel_Env_Cost!J41` = 606,889. It adds daily traffic emissions (776 kgCO₂e) to total construction carbon (606,113 kgCO₂e). Nothing references it, and the real rise input on that row is `D28` = 0 m/km. Optional: delete it from the workbook to avoid confusion. *(An earlier version of this item wrongly called L28 the rise value.)*

---

## 6. ⚪ Cleanup and docs

- [ ] 6.1 **Out-of-date notes:** the carbon output note says "multiply by number of days" ([total_carbon_emission/core.py:64-65](src/three_ps_lcca_core/core/road_user_cost/total_carbon_emission/core.py#L64-L65)), but stage cost already does this. Reword it to say which days are used (section 0).
- [ ] 6.2 **VALIDATIONS.md WPI section is out of date:** it describes a nested schema (`fuel_cost`, `vehicle_cost`, …) with no `d_buses`; the code uses a flat per-vehicle schema that requires `d_buses`.
- [ ] 6.3 **WPI `year` is required but never used.**
- [x] 6.4 **Dead validators** (never called): `vehicle_operation_cost/utils/a_input_validation.py`, `value_of_time/input_validation.py`, `accident_cost/input_validation.py`, `total_carbon_emission/input_validation.py`, `congestion/input_validation.py` (the last has a broken import at [line 1](src/three_ps_lcca_core/core/road_user_cost/congestion/input_validation.py#L1)). Delete them or wire them in.
- [x] 6.5 **`total_of_raw_voc` result is computed and thrown away** (`voc_raw, _ = VOC.main(...)` in [road_user_cost/main.py](src/three_ps_lcca_core/core/road_user_cost/main.py)).
- [x] 6.6 **Commented-out legacy validator** (~230 lines) at the top of [input_validator.py](src/three_ps_lcca_core/core/utils/input_validator.py), and the commented sample in [stage_cost/main.py](src/three_ps_lcca_core/core/stage_cost/main.py).
- [ ] 6.7 **Unit labels:** congestion and VOC fleet totals say `"Rs/km"` but are Rs/km summed over daily vehicles (Rs per km per day). `emission_kg_per_km` in stage_cost is actually kg/day.
- [ ] 6.8 **MCV error message says "HCV"** — [mcv.py](src/three_ps_lcca_core/core/road_user_cost/vehicle_operation_cost/vehicle_types/mcv.py) (pwr check).
- [x] 6.9 **`pyproject.toml` description** mentions "hot-rolled, cold-formed, and built-up steel sections", which doesn't match a bridge LCCA package.
- [x] 6.10 **Add a `tests/` suite** — there is none. Start with the recompute checks below and one regression test per fixed item. *(Fixed: `test/` has the suite.)*
- [x] 6.11 🟠 **10 tests fail on a fresh clone.** ✅ Fixed: `report/template/` is tracked again; other files in `report/` stay ignored. `test_accident.py`, `test_carbon.py`, `test_schedule.py`, `test_stage_costs.py` and `test_vot.py` read `report/template/*.json` (e.g. [test_accident.py:23](test/test_accident.py#L23)). Commit `10f30cf` stopped tracking the `report/` folder, so a clone has no templates and these tests raise `FileNotFoundError`. They pass only on a machine that still has the folder. The release workflow's test job runs on a fresh checkout, so the first tagged release will fail here. Decide: track `report/template/` again (keep `report/` output ignored), or move the templates next to the tests or into the package.
- [ ] 6.12 **`LICENSE` is empty** (0 bytes). The wheel, the conda package and the browser archive ship it. The license is not decided yet; the conda recipe no longer names one. When it is decided, add the text to `LICENSE` and set `license` in `pyproject.toml` and the conda recipe.
- [ ] 6.13 **README `<anaconda-user>` placeholder:** replace it with the anaconda.org channel name.
- [x] 6.14 **The wheel ships the `examples` package** next to `three_ps_lcca_core`. Limit the package find to `three_ps_lcca_core*` in [pyproject.toml](pyproject.toml). *(Fixed: `examples` moved out of `src`, so the package find does not see it.)*
- [ ] 6.15 **Duplicated code:** the `MaintenanceAndStageParameters` construction (~35 lines) is copied in [inputs/input.py](src/three_ps_lcca_core/inputs/input.py) and [inputs/input_global.py](src/three_ps_lcca_core/inputs/input_global.py): add one `from_dict`. `clash_detector.ACTIVITY_OF` repeats `cash_flow.ACTIVITY` + `schedule.CLASS_OF` and only the tests use it (`mark_clashes`): derive it or remove it.

---

## ✅ Already verified correct (no action)

Independently recomputed and matched exactly:
- present-worth factor sum (interval 1, service life 75, analysis period 150, construction 5.2 mo) = 59.368
- value of time = 73,049.35 Rs/day
- carbon = 882.57 kgCO₂e/day
- `total_daily_ruc = VOC_ET × km + VOT + accident`
- global-mode initial RUC = daily × months × days_per_month
- the speed formula receives the right inputs (RF = rise + fall)

Compared step by step with `PSC_35m_2L_F_Darbhanga.xlsx` (2L, RG 2000, detour 0.175 km; full trace in [RUC_ENGINE_VS_EXCEL.md](RUC_ENGINE_VS_EXCEL.md)):
- value of time = 72,093.08 Rs/day, exact match
- PCU factors, daily PCU, V/C and the 2L congestion factors match (rounding aside)
- the peak / off-peak split (20% of traffic at peak V/C, 80% free flow) matches the workbook
- every VOC component matches except the items listed in section 2; human accident cost 17.157 Rs/day matches
- two-wheeler model checked row by row against IRC Table B.3; LCV fuel, spare parts and tyre life against Table B.5; big-car fuel split against Table B.2; vehicle damage costs against Table 9
- total RUC: engine 113,033.52 vs workbook 112,974.51 Rs/day (+0.05%). Every rupee of the gap is explained by problems 1–8 in that file; two of them (big-car fuel split, LCV labour) are workbook errors, not engine errors
