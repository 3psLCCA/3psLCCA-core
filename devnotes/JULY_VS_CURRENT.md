# July release (v1.0.2) vs current engine

Comparison run on 2026-12-05 to check that the current engine (`main` at eb8ecd6)
gives the same results as the July release on the same inputs, and to explain every
difference.

- **July:** `925ee88` (2026-07-20, "Fix publish steps in DEVELOPER.md", the v1.0.2 release).
  It is on the `web` branch, not on `main`.
- **Current:** `eb8ecd6` on `main`.

## Result in one line

Total life-cycle cost (scrap value counted as negative) is 0.12% lower now:
122,523,538 against 122,666,247. Initial-stage results match to 0.02%. The use stage is 1.75% lower now and
reconstruction and end of life are 0.1–0.5% higher. All of it comes from three
intended changes: clash removal, the new timeline, and the two-wheeler spare parts fix.

## Inputs: made identical

The input format changed since July: costs were percentages of the construction
cost, now they are amounts per event. Both runs used the example in
`src/examples/from_dict/Input.py`, with the July percentages converted to amounts
and these values set on both sides:

| Input | Value |
|---|---|
| Service life | 100 years |
| Analysis period | 150 years |
| Construction period | 18 months |
| Construction cost | 12,843,979.44 |
| Initial carbon | 269,418.42 kg (= 2,065,434.89 at 7,666.272 per t) |
| Scrap value | 2,164,095.02 |
| Demolition | 1,284,397.94 (10%), 26,941.84 kg (10%), 1 month |

Every value was checked field by field (32 checks), after converting July
percentages to amounts:
- general settings
- unit costs and their carbon
- intervals and durations
- all 41 traffic and road values
- the WPI tables (same values; only two keys were renamed)

| Item | July | Current | Note |
|---|---|---|---|
| Social cost of carbon | 86.40 USD x 88.73 = 7,666.272 per t | 7,666.272 per t | same |
| Routine inspection | 0.1% of C = 12,843.98 | 12,843.98 | same |
| Routine maintenance | 0.55% of C = 70,641.89, carbon 0.55% | 70,641.89, 1,481.80 kg | same (1) |
| Major inspection | 0.5% of C = 64,219.90, every 5 years | 64,219.90, every 5 years | same |
| Major repair | 10% of C = 1,284,397.94, carbon 0.55%, 3 months, every 60 years | same amounts, 1,481.80 kg | same |
| Bearings + expansion joints | 12.5% of superstructure (9,356,038.92) = 1,169,504.87, 2 days, every 25 years | 584,752.44 + 584,752.43, 1 day each, every 25 years | same in total (2) |
| Days per month | input, 30 | fixed, 365.2425 / 12 = 30.436875 | **set July to 30.436875** |

C = construction cost.

1. July names it "% of construction cost per year", but its code applies it once
   per maintenance event (every 5 years), so it is the same as the current per-event
   amount.
2. July had one combined item; the current engine splits it into two items with
   the same total cost and closure days.

The carbon amounts differ by at most 0.02 out of about 2 million, because the
current kg values are rounded to 2 decimals.

## Results

Scrap value is excluded from the totals.

| Stage | July | Current | Change |
|---|---|---|---|
| Initial | 90,664,275 | 90,679,946 | +0.02% |
| Use | 10,334,377 | 10,154,021 | −1.75% |
| Reconstruction | 21,768,850 | 21,789,948 | +0.10% |
| End of life | 628,046 | 630,948 | +0.46% |

**Total life-cycle cost**: every item summed, with scrap value counted as negative
(a credit):

| | July | Current | Change |
|---|---|---|---|
| Initial | 90,664,275 | 90,679,946 | +0.02% |
| Use | 10,334,377 | 10,154,021 | −1.75% |
| Reconstruction (less scrap 489,085 / 490,038) | 21,279,765 | 21,299,910 | +0.09% |
| End of life (less scrap 240,215 / 241,287) | 387,832 | 389,661 | +0.47% |
| **Total LCC** | **122,666,247** | **122,523,538** | **−142,709 (−0.12%)** |

The total is 0.12% lower now. The clash removal in the use stage (−180k) outweighs
the small rises from the new timeline and the spare parts fix (+38k).

| Item | July | Current | Change |
|---|---|---|---|
| **Initial stage** | | | |
| initial_construction_cost | 12,843,979.44 | 12,843,979.44 | 0.00% |
| time_cost_of_loan | 746,556.30 | 746,556.30 | 0.00% |
| initial_material_carbon_emission_cost | 2,065,434.91 | 2,065,434.89 | 0.00% |
| initial_vehicular_emission_cost | 2,434,943.25 | 2,434,943.25 | 0.00% |
| initial_road_user_cost | 72,573,360.60 | 72,589,032.24 | +0.02% |
| **Use stage** | | | |
| routine_inspection_costs | 746,748.96 | 604,270.79 | −19.08% |
| periodic_maintenance | 783,135.96 | 754,278.56 | −3.68% |
| periodic_carbon_costs | 125,935.76 | 121,295.10 | −3.68% |
| major_inspection_costs | 711,941.78 | 711,819.07 | −0.02% |
| major_repair_cost | 522,749.96 | 522,225.82 | −0.10% |
| major_repair_material_carbon_emission_costs | 4,623.48 | 4,618.84 | −0.10% |
| major_repair_vehicular_emission_costs | 165,170.32 | 165,004.71 | −0.10% |
| major_repair_road_user_costs | 4,922,892.96 | 4,919,018.98 | −0.08% |
| bearings + expansion joints, cost | 1,905,123.43 | 1,905,300.12 | +0.01% |
| bearings + expansion joints, vehicular emissions | 14,479.96 | 14,481.30 | +0.01% |
| bearings + expansion joints, road user cost | 431,574.47 | 431,707.70 | +0.03% |
| **Reconstruction** | | | |
| total_demolition_and_disposal_costs | 290,273.94 | 290,839.00 | +0.19% |
| total_scrap_value | 489,085.47 | 490,037.56 | +0.19% |
| carbon_costs_demolition_and_disposal | 46,678.83 | 46,769.69 | +0.19% |
| demolition_vehicular_emission_cost | 30,572.07 | 30,631.58 | +0.19% |
| ruc_demolition | 911,198.86 | 913,169.82 | +0.22% |
| cost_of_reconstruction_after_demolition | 2,902,739.35 | 2,904,845.59 | +0.07% |
| time_cost_of_loan | 168,721.72 | 168,844.15 | +0.07% |
| carbon_cost_of_reconstruction_after_demolition | 466,788.29 | 467,126.99 | +0.07% |
| reconstruction_vehicular_emission_cost | 550,297.18 | 550,696.47 | +0.07% |
| ruc_reconstruction | 16,401,579.49 | 16,417,024.92 | +0.09% |
| **End of life** | | | |
| total_demolition_and_disposal_costs | 142,568.17 | 143,204.89 | +0.45% |
| total_scrap_value | 240,214.55 | 241,287.35 | +0.45% |
| carbon_costs_demolition_and_disposal | 22,926.33 | 23,028.72 | +0.45% |
| demolition_vehicular_emission_cost | 15,015.48 | 15,082.54 | +0.45% |
| ruc_demolition | 447,535.72 | 449,631.51 | +0.47% |

## Why they differ

1. **Clash removal (use stage −1.75%).** July counted every event. The current
   engine drops events that clash (`core/utils/clash_detector.py`):
   - Routine inspection −19%: the 28 inspections that fall on a major inspection
     year are dropped, because major inspection blocks routine inspection.
   - Routine maintenance and its carbon −3.68%: the one at year 61.5 is dropped,
     because the major repair runs then. That event's present value is about 28.7k,
     which is the whole gap.
2. **New timeline (+0.07% to +0.47% on reconstruction and end of life, −0.02% to
   −0.10% on major inspection and repair).**
   - Demolition starts at the end of service life, and the rebuild starts when
     demolition ends.
   - The final demolition ends on the last day of the analysis period, instead of
     starting on it.
   - Every activity is discounted at its start year.

   Events land slightly earlier, so they are discounted a little less.
3. **Two-wheeler spare parts (+0.02% initial road user cost).** At road roughness
   2000 the IRC regression `(-55.879 + 0.024 x RG) x 1e-5` is negative. July used the
   negative value (and printed a warning); commit `766d099` clamps it at 0. This
   raises the vehicle operating cost per km by 0.12% (distance part 199,896.63 →
   200,143.41 Rs/km). Accident cost and value of time are identical.

No other differences were found.

## How to repeat

1. Check out the July code beside the current one:
   ```
   git worktree add --detach <dir> 925ee88
   ```
2. Run the July engine with `<dir>/src` first on `sys.path`:
   - input: its `examples/from_dict/Input.py`
   - construction costs: `life_cycle_construction_cost_breakdown` from its `example.py`
   - set `service_life_years=100`, `analysis_period_years=150`,
     `construction_period_months=18` and `days_per_month=365.2425/12`
3. Run the current engine with the current example and the same general values. Put
   back the original construction and demolition values; the committed example has
   them at 0, with the originals in comments.
4. Compare `initial_stage`, `use_stage`, `reconstruction` and `end_of_life` item by
   item. Add the current bearing and joint items together to compare with July's
   combined item.
5. Remove the worktree: `git worktree remove --force <dir>`.
