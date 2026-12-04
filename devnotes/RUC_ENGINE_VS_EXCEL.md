# RUC: engine vs Excel (PSC_35m_2L_F_Darbhanga.xlsx)

Comparison of the road user cost (construction stage) computed by `three_ps_lcca_core` and by the
reference workbook `PSC_35m_2L_F_Darbhanga.xlsx`, with identical inputs.

| | RUC per day (Rs) | RUC over 276 days (Rs) |
|---|---|---|
| Engine | 113,033.52 | 31,197,250.69 |
| Excel  | 112,974.51 | 31,180,964.85 |
| Gap    | +59.01 (+0.052%) | +16,285.84 |

Sheet abbreviations used below: **Annex** = `Annex B,C,D`, **RUC** = `Road_User_Cost_Construction`.
Engine paths are relative to `src/three_ps_lcca_core/core/road_user_cost/`.

---

## Step-by-step result

| Step | What | Result |
|---|---|---|
| 1 | VOC components per vehicle (RUC rows 74–81) | Differs for big car fuel, two-wheeler oil/grease/spare parts/labour, LCV labour (problems 1–4) |
| 2 | Base VOC per vehicle (RUC I/J 107–114) | Differs only where step 1 does |
| 3 | PCU factors, daily PCU, V/C (RUC rows 87–102) | Match (see problem 7) |
| 4 | Congestion factors (RUC F/H 107–114) | Exact match |
| 5 | VOC per day (RUC E128) | 40,922.89 vs 40,863.90 → **+58.99** |
| 6 | Value of time per day (RUC J20) | Exact match, 72,093.08 |
| 7 | Accident cost per day (RUC E59 / days) | 17.55 vs 17.53 (problems 5, 6) |
| 8 | Total RUC per day | +59.01 |

Problems 1–4 add up to the whole VOC gap:
+30.89 − 35.69 − 12.10 + 75.89 = **+58.99 Rs/day**.

---

## Problem 1 — Big car fuel split (petrol : diesel)

| | Split | Big car fuel cost (Rs/km) |
|---|---|---|
| Engine | 30 : 70 | 3.68088 |
| Excel  | 70 : 30 | 3.63934 |

Effect: **+30.89 Rs/day**

- **Engine:** `vehicle_operation_cost/utils/constants.py` lines 9–12, `BIG_CARS: PETROL 0.3, DIESEL 0.7`,
  applied in `vehicle_operation_cost/utils/c_wpi_adjustment.py` line 82.
- **Excel:** `Annex!G63` is a shared formula filled down from the small-car row `G62`:
  `((0.7*E63*$D$57*$D$58)+(0.3*F63*$D$59*$D$60))/1000`. It kept the small-car 70:30 split.

> **Answer: problem is in EXCEL.** IRC SP:30-2019 Table B.2 (Big Cars) says
> *"Composition of 30:70 for Petrol and Diesel may be considered"*. The engine follows IRC.
> **Fix (Excel):** `Annex!G63` → `((0.3*E63*$D$57*$D$58)+(0.7*F63*$D$59*$D$60))/1000`.
> Engine: no change.

---

## Problem 2 — Two-wheeler other oil and grease

| | Other oil (Rs/km) | Grease (Rs/km) |
|---|---|---|
| Engine | 0 | 0 |
| Excel  | 0.059147 | 0.081476 |

Effect: **−35.69 Rs/day**

- **Engine:** `vehicle_operation_cost/vehicle_types/two_wheeler.py` line 55 `OL = 0.0`, line 58 `G = 0.0`.
- **Excel:**
  - `Annex!E81` = `E79` (copies the small-car other-oil cost). Note at `Annex!A81`: *"there is no particular
    formula in Annex B, but the values are present in Annex D … the cost OL is similar to car"*.
  - `Annex!E98` linearly interpolates grease from RF using the table at `Annex!L90:M101`
    (RF 0 → 0.05, 5 → 0.07 …). Note at `Annex!A98`: *"Grease formula is not given in Annex B"*.

> **Answer: EXCEL deviates from Annex B; the engine follows IRC.** IRC SP:30-2019 Table B.3 (Two Wheelers)
> lists only FC, SP, LC, TL, EOL, V, UPD, FXC, DC and PT. It has **no other-oil or grease row**, so the
> engine's 0 is what Annex B gives. Excel adds both from Annex D on its own judgement.
> **To decide (team):** keep the engine as is (strict Annex B), or adopt Excel's Annex D rule. Adopting it
> means changing the **engine** (`two_wheeler.py` lines 55 and 58: OL = car OL, G interpolated from RF).
> Otherwise remove `Annex!E81` and `Annex!E98` from the **Excel** VOC sum.
>
> The rest of the engine's two-wheeler model was also checked against Table B.3 and matches it:
> fuel, spare parts, LC = 0.5498 × SP, tyre life, engine oil, all 7 speed equations, UPD = 2.119 × V,
> FXC 24.32 / 24.86, DC 4.26 / 5.85, and PT 49.28 (SL/IL), 70.29 (2L), 70.77 (multi-lane and EW).
> One small point: Table B.3 uses W_D (carriageway width in *one direction*) in the expressway speed.
> The engine passes the full carriageway width `W` (`two_wheeler.py` line 27). This only matters for EW.

---

## Problem 3 — Two-wheeler spare parts and maintenance labour go negative

At RG = 2000 mm/km the Annex B formula `(-55.879 + 0.024*RG) * 1e-5` is negative
(it only becomes positive above RG ≈ 2328).

| | Spare parts (Rs/km) | Maintenance labour (Rs/km) |
|---|---|---|
| Engine | −0.030761 | −0.016912 |
| Excel  | 0 | 0 |

Effect: **−12.10 Rs/day**

- **Engine:** `vehicle_operation_cost/vehicle_types/two_wheeler.py` lines 42–43 (`SP_ET`, `SP_IT`) and
  line 46 (`ML = 0.5498 * SP_ET`). No floor; the negative cost is summed into VOC.
- **Excel:** `Annex!C43` = `IF((-55.879+0.024*D36)*10^-5 < 0, 0, …)` clamps to 0, so `F43` and `G43` are 0.

> **Answer: problem is in PYTHON.** The engine types the IRC Table B.3 formula exactly as printed,
> `SP/NP = (-55.879 + 0.024*RG) * 10^-5`. IRC gives no lower bound, but the formula is a regression that
> goes below zero for RG < 2328 mm/km, and a cost cannot be negative. Excel's clamp is the correct reading.
> **Fix (engine):** `two_wheeler.py` lines 42–43 → `max(0.0, …)` before multiplying by the new price
> (ML then follows automatically).

---

## Two-wheeler: full check against IRC SP:30-2019 Table B.3

Engine: `vehicle_operation_cost/vehicle_types/two_wheeler.py`; cost conversion in
`vehicle_operation_cost/utils/c_wpi_adjustment.py`. Excel: `RUC` row 76 and `Annex` rows 43, 64, 81, 98.
Values are for this case (2L, RG 2000, RF 0, W 7).

| # | IRC Table B.3 | Engine (line) | Engine = IRC? | Engine Rs/km | Excel Rs/km | Where the problem is |
|---|---|---|---|---|---|---|
| 1 | FC = 2.704 + 439.656/V + 0.00349·V² + 0.000157·RG + 0.3642·RS − 0.2709·FL | 37–38, 100% petrol | ✅ | 1.318997 | 1.318997 | — |
| 2 | SP/NP = (−55.879 + 0.024·RG)·10⁻⁵ (ET and IT) | 42–43 | ✅ as printed | **−0.030761** | 0 | **Python**, problem 3 |
| 3 | LC = 0.5498·SP | 46 (uses SP_ET) | ✅ | **−0.016912** | 0 | **Python**, problem 3 (follows SP) |
| 4 | TL = 47340 − 101.8·RF − 18.39·RG/W | 49 | ✅ | 0.073420 | 0.073420 | — (see edge case A) |
| 5 | EOL = 0.405 + 0.007899·RF + 0.000125·RG/W | 52 | ✅ | 0.120088 | 0.120088 | — |
| — | Other oil: **not in Table B.3** | 55, `OL = 0` | ✅ | 0 | **0.059147** | **Excel**, problem 2 |
| — | Grease: **not in Table B.3** | 58, `G = 0` | ✅ | 0 | **0.081476** | **Excel**, problem 2 |
| 6 | Speeds SL, IL, 2L, 4L, 6L, 8L, EW | 19–27 | ✅ (EW: see edge case B) | 59.71 km/h | 59.71 km/h | — |
| 7 | UPD = 2.119·V | 65 | ✅ | — | — | — |
| 8 | FXC_ET = 24.32/UPD, FXC_IT = 24.86/UPD | 68–69 | ✅ | 0.220354 | 0.220354 | — |
| 9 | DC_ET = 4.26/UPD, DC_IT = 5.85/UPD | 72–73 | ✅ | 0.038598 | 0.038598 | — |
| 10 | PT: SL/IL 49.28/V, 2L 70.29/V, multi-lane 70.77/V, EW 70.77/V | 76–83 | ✅ | 1.504802 | 1.504802 | — |
| — | Crew cost, commodity holding: not in Table B.3 | 86, 89 = 0 | ✅ | 0 | 0 | — |

Two-wheeler base VOC: distance-related 1.464832 (engine) vs 1.653128 (Excel, `RUC!I109`), −11.4%.
The whole difference is rows 2, 3 and the two "not in Table B.3" rows. The time-related part matches exactly (1.763754).

**Edge cases that do not show at RG 2000 but will at other inputs:**

- **A. Tyre life goes negative on rough, narrow roads (both Python and Excel).**
  TL < 0 when RG/W > 2574. Example: single lane W = 3.75 m and RG > 9,650 mm/km, which gives
  TL = 47340 − 18.39 × 2667 = −1,700 km. A negative tyre life makes the tyre cost negative (on a
  near-zero TL it blows up instead). IRC gives no limit.
  **Fix:** guard at `two_wheeler.py` line 49 (for example, a minimum TL with a warning). Mirror it in
  Excel `Annex` tyre-life cell.
- **B. Expressway speed uses the full width (Python).** Table B.3 says *"W_D is width of carriageway in
  one direction"*. `two_wheeler.py` line 27 uses `W` = `carriage_width_in_m`, the full carriageway width
  (`vehicle_operation_cost/core.py` line 45). It only affects `EW`. The same pattern is used for cars and
  the other vehicles' EW speeds, so check them together. It is not yet clear whether the widths in
  `carriage_width_info/carriagewayStandards.py` are already one-direction values (4L is listed as 7.0 m);
  see REVIEW_TODO "Carriageway table semantics".
  **Fix:** pass the one-direction width for EW, or state in the input docs that `carriage_width_in_m`
  means one direction on expressways.
- **C. Spare parts are negative on every road smoother than RG ≈ 2,328 mm/km (Python).** This is
  problem 3. Most new or recently resurfaced roads fall in that range, so the engine understates
  two-wheeler VOC on almost every project, not just this one.
- **D. Width 0 crashes (Python).** `RG/W` in TL and EOL divides by zero. Already on REVIEW_TODO item 3.6
  (`carriage_width_in_m = 0`).

**Two-wheeler result:**

| What | Where | Action |
|---|---|---|
| Negative spare parts and labour | **Python** `two_wheeler.py` 42–46 | Clamp SP at 0 (matches Excel) |
| Other oil and grease | **Excel** `Annex!E81`, `E98` | Decide: strict IRC (remove from Excel) or Annex D (add to engine) |
| Negative tyre life on rough narrow roads | **Both** | Add a floor and a warning |
| EW width | **Python** `two_wheeler.py` 27 | Use one-direction width, or document it |
| Everything else in Table B.3 | — | Matches IRC and Excel exactly |

---

## Problem 4 — LCV maintenance labour: SP(IT) vs SP(ET)

| | Maintenance labour (Rs/km) |
|---|---|
| Engine | 0.39428 = 0.85773 × SP_**IT** |
| Excel  | 0.22027 = 0.85773 × SP_**ET** (`Annex!F46`) |

Effect: **+75.89 Rs/day** (largest single cause)

- **Engine:** `vehicle_operation_cost/vehicle_types/lcv.py` line 47 `ML = 0.85773 * SP_IT`.
  Every other vehicle uses `SP_ET` (e.g. `hcv.py` line 53, `mcv.py` line 52, `bigCars.py` ML line).
  The IT-based value is then reported as an ET (economic) cost.
- **Excel:** `Annex!G46` = `0.85773*F46`, where `F46` is the spare-parts cost from the single new price
  in `Annex!D46`. Note at `Annex!A46`: *"for this SP(IT) is used"*.

> **Answer: problem is in EXCEL.** IRC SP:30-2019 Table B.5 (LCVs), row 3, says
> **`LC = 0.85773 * SP(IT)`**, which is exactly what the engine does.
> Excel's own note at `Annex!A46` says *"for this SP(IT) is used"*, but the formula does not follow it.
> `Annex!F46` uses the **ET** new price `Annex!D46` = 449,721. The IT new price is 805,000
> (IRC Table C.1, engine `vehicle_operation_cost/utils/IRCSP302019TableC1.py` line 9).
> **Fix (Excel):** `Annex!G46` → `0.85773 * C46 * 805000 * E46 / 100` (spare parts with the IT new price).
> Do not change `F46`, which is the LCV spare-parts ET cost and is correct.
> Engine: no change.
>
> Also checked against Table B.5 and matching the engine: fuel (22.504 + 1708.244/V + 0.02591·V² +
> 0.001612·RG + 5.6863·RS − 0.8744·FL), spare parts ET/IT
> (e^(−10.5615 + 0.000141·RG + 3.493/W)), and tyre life (22382 + 3817·W − 375.3·RF − 1.037·RG).

---

## Problem 5 — Two-wheeler vehicle damage cost (Table 9): engine uses the three-wheeler value

| | Two-wheeler damage cost, 2019 (Rs/accident) | After WPI 1.148587 (Rs) |
|---|---|---|
| Engine | 11,651 | 13,382.1 |
| Excel  | 10,194 (`RUC!E51`) | 11,708.7 (`RUC!G51`) |

- **Engine:** `accident_cost/IRCSP302019Table8_Table9.py` line 24 `TWO_WHEELERS: 11651`.
- **Excel:** `RUC!E51` typed value 10194.

> **Answer: problem is in PYTHON.** IRC SP:30-2019 Table 9 gives **Two Wheeler = 10,194**.
> 11,651 is the **Three Wheeler** row directly below it, so the engine picked the wrong row.
> **Fix (engine):** `accident_cost/IRCSP302019Table8_Table9.py` line 24 → `c.TWO_WHEELERS: 10194`.
> Excel: no change.

### Table 9 checked against IRC, engine and Excel

| IRC Table 9 | IRC (Rs) | Engine (line) | Excel (`RUC` col E) | OK? |
|---|---|---|---|---|
| Car | 40,088 | small & big cars 40,088 (22–23) | E49, E50 = 40,088 | ✅ |
| Two Wheeler | 10,194 | **11,651** (24) | E51 = 10,194 | ❌ engine |
| Three Wheeler | 11,651 | not used | not used | — |
| Bus | 1,16,585 | 116,585 (25), d_buses mapped to o_buses | E52, E53 = 116,585 | ✅ |
| HCV | 1,20,494 | 120,494 (27) | E55 = 120,494 | ✅ |
| MCV | 2,05,483 | 205,483 (28) | E56 = 205,483 | ✅ |
| LCV | *no row in Table 9* | 120,494 = HCV (26) | E54 = `E55` (HCV) | assumption, same on both sides |

Table 9 has no LCV row, and both sides use the HCV value. That is a reasonable assumption, but it
should be stated in the docs.

### Size of the effect, traced step by step

| Step | Engine | Excel | Match? |
|---|---|---|---|
| Accidents per day = crash rate × km × work-zone × 10⁻⁶ | 79.01 × 0.175 × 1 × 10⁻⁶ = 1.38268·10⁻⁵ | `RUC!E35` = 1.38268·10⁻⁵ | ✅ |
| Two-wheeler accidents per day (× 69.98%) | 9.676·10⁻⁶ | `RUC!D51` / 276 = 9.676·10⁻⁶ | ✅ |
| Damage WPI (property damage) | 1.148587 | `RUC!F51` = 1.148587 | ✅ |
| Two-wheeler damage per day | 0.12949 | `RUC!H51` / 276 = 0.11329 | ❌ +0.0162 |
| All vehicle damage per day | 0.3914 (output rounded to 0.39) | `RUC!H57` / 276 = 0.37517 | ❌ +0.0162 |
| Human cost per day (fatal / major / minor) | 17.157 (output rounded to 17.16) | `RUC!I44` / 276 = 17.157 | ✅ |

**Effect: +0.0162 Rs/day, +4.5 Rs over 276 days.** That is the whole vehicle-damage gap
(0.3914 − 0.3752). The rest of the accident gap, 17.55 vs 17.53, is rounding (problem 6).

### Why the effect is so small here — and why it will not stay small

The accident count in **both** the engine and Excel has **no traffic term**:

- **Excel:** `RUC!E35` = `E31*E33*E32*10^-6` (crash rate × km × work-zone multiplier).
  `RUC!E34` holds ADT = 11,362, but nothing uses it.
- **Engine:** `accident_cost/core.py` lines 33–35, the same formula. This is REVIEW_TODO 1.1.

So this case gives 0.0000138 accidents per day, about one accident every 200 years. If the crash
rate is per million **vehicle**-km, as crash rates normally are, the count should also be multiplied by
ADT, which gives 0.157 accidents per day. Then:

- the accident cost becomes about 17.53 × 11,362 ≈ **199,000 Rs/day** instead of 17.5. That is larger
  than VOC and VOT together.
- problem 5 becomes 0.0162 × 11,362 ≈ **184 Rs/day**.

The engine and Excel agree with each other here, so this is not a difference between them. But it is
the largest open question in the accident model. Settle the unit of the crash rate (IRC SP:30 / the
source of 79.01 and 3385.23 in `Input_PSC!D30`) before trusting any accident number. The order of
magnitude of the problem 5 fix depends on it.

### Related engine issue seen while tracing

- **Human-cost WPI comes from the first vehicle in the WPI dict** (`accident_cost/core.py` line 50,
  `next(iter(wpi["WPI"].values()))`), not from a fixed medical index. It matches Excel here only because
  every vehicle has the same fatal/major/minor WPI (1.105509). REVIEW_TODO 1.4.

---

## Problem 6 — Accident cost rounded per day

| | Accident cost per day (Rs) |
|---|---|
| Engine | 17.55 (rounded to 2 decimals) |
| Excel  | 17.532 (unrounded; Excel works on the 276-day total, `RUC!E59` = 4,838.92) |

Effect: ≈ +0.02 Rs/day, multiplied by every RUC day.

- **Engine:** `accident_cost/core.py` lines 111–113, `round(total_cost, 2)` etc. The rounded value is what
  `stage_cost` multiplies by the number of days.
- **Excel:** no rounding.

> **Answer: problem is in PYTHON (minor).** Round only for display.
> **Fix (engine):** return the unrounded values from `accident_cost/core.py` (lines 111–113) and round
> only in reports.

---

## Problem 7 — PCU factor rounding (deluxe bus)

| | Deluxe bus PCU | Daily PCU |
|---|---|---|
| Engine | 3.62 | 19,778.4 |
| Excel  | 3.6176 (`RUC!E91`) | 19,775.77 (`RUC!E98`) |

Effect: **0** here, because V/C is capped at 1 on both sides.

- **Engine:** `congestion/get_total_volume.py` line 76 `pcu = round(pcu, 2)`; line 98 rounds the daily PCU.

> **Answer: PYTHON (cosmetic).** It only matters when V/C is below 1. Remove the rounding at lines 76
> and 98, or keep it if the IRC 106 table is meant to be read to 2 decimals.

---

## Problem 8 — MCV fixed cost constant: engine typo

| | FXC_ET constant | FXC_IT constant | MCV fixed cost (Rs/km) |
|---|---|---|---|
| IRC SP:30-2019 MCV table (Annex B), row 10 | **1238.26** | **1479.30** | — |
| Engine | **1238.28** | 1479.30 | 4.155579 |
| Excel  | 1238.26 | — | 4.155512 (`RUC!L81` ← `Annex!C137`) |

- **Engine:** `vehicle_operation_cost/vehicle_types/mcv.py` line 74 `FXC_ET = 1238.28 / UPD`.
  Line 75 `FXC_IT = 1479.30 / UPD` is correct.
- **Excel:** correct.

> **Answer: problem is in PYTHON (typo).** IRC gives FXC_ET = 1238.26 / UPD.
> **Fix (engine):** `mcv.py` line 74 → `FXC_ET: float = 1238.26 / UPD`. Excel: no change.

Effect: +0.0000671 Rs/km per MCV (+0.002%). With 29 MCV/day on a 0.175 km detour, that is
≈ **+0.0003 Rs/day**, so it is invisible here, but it is a wrong constant and should be fixed.

The other trucks' fixed-cost constants in the engine are HCV 924.28 / 1056.82 (`hcv.py` lines 75–76) and
LCV 723.80 / 829.56 (`lcv.py` lines 69–70). Both match Excel, so they are consistent, but check them
against the IRC LCV (Table B.5) and HCV tables, row "Fixed Cost", while the pages are open.

---

## Summary

| # | Problem | Where it is | Rs/day | Action |
|---|---|---|---|---|
| 1 | Big car fuel split 70:30 instead of 30:70 | **Excel** `Annex!G63` | +30.89 | Fix Excel |
| 2 | Two-wheeler other oil and grease (Excel adds them) | **Excel** `Annex!E81`, `E98` (not in IRC Table B.3) | −35.69 | Decide: strict IRC (fix Excel) or Annex D (change engine) |
| 3 | Two-wheeler spare parts/labour negative | **Python** `two_wheeler.py` 42–46 | −12.10 | Clamp at 0 |
| 4 | LCV labour must use SP(IT); Excel uses SP(ET) | **Excel** `Annex!G46` (IRC Table B.5: LC = 0.85773·SP(IT)) | +75.89 | Fix Excel |
| 5 | Two-wheeler damage 11651 (three-wheeler row) vs 10194 | **Python** `Table8_Table9.py` 24 | +0.016 (≈ +184 if ADT is added) | Set to 10194 |
| 6 | Accident cost rounded to 2 dp | **Python** `accident_cost/core.py` 111–113 | ≈ +0.02 | Round only for display |
| 7 | PCU rounded to 2 dp | **Python** `get_total_volume.py` 76, 98 | 0 | Optional |
| 8 | MCV fixed cost 1238.28 vs 1238.26 | **Python** `mcv.py` 74 (IRC: 1238.26) | ≈ +0.0003 | Set to 1238.26 |

**After the fixes:**
- **Excel fixes for problems 1 and 4:** Excel rises by 106.78 Rs/day. The engine is then about 47.8 Rs/day
  *below* Excel: problem 2 (−35.69) plus problem 3 (−12.10), with problems 5–6 adding ≈ +0.04.
- **Engine fix for problem 3:** the engine rises by 12.10, leaving only problem 2.
- **Problem 2 decided:** both sides agree to within rounding.

## Inputs that must match for this comparison

If the software's RUC differs from Excel by much more than 0.05%, the cause is the inputs, not the maths.
This comparison used:

- Carriageway `2L`, width **7 m** (Excel looks up 7 m for "Two lane roads"; not the bridge width 10.5 m)
- RG 2000 mm/km, rise 0, fall 0
- Reroute distance 0.175 km, additional travel time **0.525 min** (0.00875 h)
- Peak hours `[0.10, 0.10]` with `force_free_flow_off_peak = True`
  (Excel: 20% of traffic at peak V/C, 80% at factor 1)
- Hourly capacity 1900, crash rate 79.01 per million km, work-zone multiplier 1
- Accident severity 78.01 / 20.34 / 1.64; vehicle accident shares
  10.09 / 14.48 / 69.98 / 1.21 / 0 / 0 / 4.34 / 0
- HCV pwr 7.22, MCV pwr 8
- RUC days = 9.2 months × 30 = 276
