# Stage Cost Timeline and SPWF Report

## 1. Inputs

| Param | Key | Value | Unit |
| :--- | :--- | :---: | :--- |
| Analysis Period | `analysis_period_years` | `30` | years |
| Service Life | `service_life_years` | `10` | years |
| Construction Period | `construction_period_months` | `12` | months |
| Demolition Duration | `demolition_duration_in_months` | `12` | months |
| Inflation Rate | `inflation_rate_percent` | `4.0` | % |
| Discount Rate | `discount_rate_percent` | `8.0` | % |
| Present Worth Ratio (r) | `r` | `0.962963` | - |

> **Notes:** Inputs that set when each activity happens and how it is discounted. Present worth factor of a year = r ^ year, with r = (1 + inflation rate) / (1 + discount rate). A cycle is construction, then use for the service life, then demolition; the next cycle starts when demolition ends, and the final demolition ends at the end of the analysis period.

---

## 2. Step 1: Activities, Years Kept and SPWF

| Activity | Interval (years) | Duration (years) | Years | Dropped Years | SPWF |
| :--- | :---: | :---: | :--- | :--- | :---: |
| `initial_construction` | - | `1.0` | 0 | - | **`1.0`** |
| `reconstruction_demolition` | - | `1.0` | 12, 24 | - | **`1.040023`** |
| `reconstruction` | - | `1.0` | 12, 24 | - | **`1.040023`** |
| `final_demolition` | - | `1.0` | 30 | - | **`0.32232`** |
| `routine_inspection` | `3` | `0` | 4, 10, 16, 22, 28 | 7, 19 | **`2.875741`** |
| `periodic_maintenance` | `3` | `0` | 4, 7, 16, 19, 28 | 10, 22 | **`3.010193`** |
| `major_inspection` | `6` | `0` | 7, 19 | - | **`1.256016`** |
| `major_repair` | `4` | `1.0` | 5, 9, 17, 21 | - | **`2.519191`** |
| `bearing_replacement` | `5` | `0.0027` | 6, 18 | - | **`1.304324`** |
| `expansion_joint_replacement` | `20` | `0.0027` | - | - | **`0`** |

> **Notes:** Years each activity happens, from year 0. Use-stage activities repeat every interval within each service life and stop where the final demolition starts. Reconstruction (demolition, then rebuild) happens at the end of each service life if the rebuild is finished before the final demolition starts. Dropped years are blocked by another activity at the same time: demolition and construction block everything, major repair blocks periodic maintenance, major inspection blocks routine inspection. SPWF = sum of r ^ year over the years kept.

---

## 3. Step 2: Timeline

| Year | PWF | Activities | Dropped |
| :---: | :---: | :--- | :--- |
| `0` | `1.0` | initial_construction | - |
| `4.0` | `0.859881` | routine_inspection, periodic_maintenance | - |
| `5.0` | `0.828034` | major_repair | - |
| `6.0` | `0.797366` | bearing_replacement | - |
| `7.0` | `0.767834` | periodic_maintenance, major_inspection | routine_inspection |
| `9.0` | `0.71201` | major_repair | - |
| `10.0` | `0.68564` | routine_inspection | periodic_maintenance |
| `12.0` | `0.635792` | reconstruction_demolition, reconstruction | - |
| `16.0` | `0.546705` | routine_inspection, periodic_maintenance | - |
| `17.0` | `0.526457` | major_repair | - |
| `18.0` | `0.506959` | bearing_replacement | - |
| `19.0` | `0.488182` | periodic_maintenance, major_inspection | routine_inspection |
| `21.0` | `0.45269` | major_repair | - |
| `22.0` | `0.435924` | routine_inspection | periodic_maintenance |
| `24.0` | `0.404231` | reconstruction_demolition, reconstruction | - |
| `28.0` | `0.347591` | routine_inspection, periodic_maintenance | - |
| `30` | `0.32232` | final_demolition | - |

> **Notes:** Every year with an activity, the present worth factor of that year (r ^ year), the activities that go ahead and the activities dropped because of a clash.
