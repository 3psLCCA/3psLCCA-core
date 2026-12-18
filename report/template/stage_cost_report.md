# Stage Cost Report

## 1. Inputs

| Param | Key | Value | Unit |
| :--- | :--- | :---: | :--- |
| Social Cost of Carbon | `social_cost_of_carbon_per_tco2e` | `2000` | Rs/tCO2e |
| Carbon Cost per kg | `carbon_cost_per_kg` | `2.0` | Rs/kgCO2e |
| Daily Road User Cost | `total_daily_ruc` | `5` | Rs/day |
| Daily Vehicular Emissions | `total_emission_kgCO2e` | `4` | kgCO2e/day |
| Interest Rate | `interest_rate_percent` | `10` | % |
| Investment Ratio | `investment_ratio` | `0.5` | - |
| Time Cost of Loan per Construction | `time_cost_of_loan` | `50.0` | Rs |

> **Notes:** Prices applied to every event. Carbon cost per kg = social cost of carbon per tCO2e / 1000. Daily road user cost and daily vehicular emissions come from the road user cost calculation (or are entered directly). Time cost of loan per construction = initial construction cost x interest rate x construction period (years) x investment ratio.

---

## 2. Activities

| Activity | Cost per Event | kgCO2e per Event | Closure Days | SPWF | Cost | Carbon Cost | Road User Cost | Vehicular Emission Cost |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `initial_construction` | `1000` | `100` | `365.2425` | `1.0` | `1000.0` | `200.0` | `1826.21` | `2921.94` |
| `demolition` | `200` | `20` | `365.2425` | `2.0` | `400.0` | `80.0` | `3652.43` | `5843.88` |
| `reconstruction` | `1000` | `100` | `365.2425` | `2.0` | `2000.0` | `400.0` | `3652.43` | `5843.88` |
| `final_demolition` | `200` | `20` | `365.2425` | `1.0` | `200.0` | `40.0` | `1826.21` | `2921.94` |
| `routine_inspection` | `10` | `0` | `None` | `5.0` | `50.0` | `0.0` | `0.0` | `0.0` |
| `periodic_maintenance` | `30` | `3` | `None` | `7.0` | `210.0` | `42.0` | `0.0` | `0.0` |
| `major_inspection` | `50` | `0` | `None` | `2.0` | `100.0` | `0.0` | `0.0` | `0.0` |
| `major_repair` | `400` | `40` | `365.2425` | `4.0` | `1600.0` | `320.0` | `7304.85` | `11687.76` |
| `bearing_replacement` | `60` | `0` | `1.0` | `2.0` | `120.0` | `0.0` | `10.0` | `16.0` |
| `expansion_joint_replacement` | `70` | `0` | `1.0` | `0` | `0` | `0.0` | `0.0` | `0.0` |

> **Notes:** Present value of each activity = value of one event x SPWF (from the schedule report, after clashes are removed). Cost = cost per event x SPWF. Carbon Cost = kgCO2e per event x carbon cost per kg x SPWF. Road User Cost = daily road user cost x closure days x SPWF. Vehicular Emission Cost = daily vehicular emissions x closure days x carbon cost per kg x SPWF. Reconstruction uses the initial construction cost and kgCO2e; both demolitions use the demolition cost and kgCO2e.

---

## 3. Time Cost of Loan and End-of-Life Routes

| Stage | Item | Activity | Per Event | SPWF | Present Value |
| :--- | :--- | :--- | :---: | :---: | :---: |
| `initial_stage` | `time_cost_of_loan` | `initial_construction` | `50.0` | `1.0` | **`50.0`** |
| `reconstruction` | `time_cost_of_loan` | `reconstruction` | `50.0` | `2.0` | **`100.0`** |
| `reconstruction` | `reuse_cost` | `demolition` | `15` | `2.0` | **`30.0`** |
| `reconstruction` | `reuse_carbon_cost` | `demolition` | `2.0` | `2.0` | **`4.0`** |
| `reconstruction` | `recycling_cost` | `demolition` | `500` | `2.0` | **`1000.0`** |
| `reconstruction` | `recycling_carbon_cost` | `demolition` | `10.0` | `2.0` | **`20.0`** |
| `reconstruction` | `dumping_cost` | `demolition` | `25` | `2.0` | **`50.0`** |
| `reconstruction` | `dumping_carbon_cost` | `demolition` | `6.0` | `2.0` | **`12.0`** |
| `end_of_life` | `reuse_cost` | `final_demolition` | `15` | `1.0` | **`15.0`** |
| `end_of_life` | `reuse_carbon_cost` | `final_demolition` | `2.0` | `1.0` | **`2.0`** |
| `end_of_life` | `recycling_cost` | `final_demolition` | `500` | `1.0` | **`500.0`** |
| `end_of_life` | `recycling_carbon_cost` | `final_demolition` | `10.0` | `1.0` | **`10.0`** |
| `end_of_life` | `dumping_cost` | `final_demolition` | `25` | `1.0` | **`25.0`** |
| `end_of_life` | `dumping_carbon_cost` | `final_demolition` | `6.0` | `1.0` | **`6.0`** |

> **Notes:** Time cost of loan applies to each construction (initial and reconstruction). Reuse, recycling and dumping (entered as >= 0) apply to each demolition; their carbon cost per event = kgCO2e x carbon cost per kg. Present Value = Per Event x SPWF of that activity.

---

## 4. Stage Totals

| Stage | Economic | Environmental | Social | Total |
| :--- | :---: | :---: | :---: | :---: |
| `initial_stage` | `1050.0` | `3121.94` | `1826.21` | **`5998.15`** |
| `use_stage` | `2080.0` | `12065.76` | `7314.85` | **`21460.61`** |
| `reconstruction` | `2500.0` | `12167.76` | `7304.85` | **`21972.61`** |
| `end_of_life` | `200.0` | `2961.94` | `1826.21` | **`4988.15`** |

> **Notes:** Sum of each pillar per stage, as returned by the calculation, without reuse, recycling and dumping: the caller decides whether to add or subtract those. Economic = cost and time cost of loan; Environmental = material carbon and vehicular emission costs; Social = road user cost. Reconstruction is 0 when there is no reconstruction within the analysis period.
