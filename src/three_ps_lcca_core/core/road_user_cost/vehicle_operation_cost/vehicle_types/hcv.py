from typing import Dict, Any, TypedDict
from ..utils import IRCSP302019TableC1
from ..utils.vocOutputBuilder import build_voc_output, check_speed
from ..utils.commonInputs import VehicleInput, extract_vehicle_inputs
import math
import warnings
from .... import standard_keys as c

Vehicle = c.HCV


def compute_voc(vehicle_input: VehicleInput) -> Dict[str, Any]:
    vt, W, RG, FL, RS, i_lane, lane, RF = extract_vehicle_inputs(vehicle_input)
    NP: Dict[str, int] = IRCSP302019TableC1.vehicle_costs[Vehicle]

    pwr = vehicle_input["power_weight_ratio_pwr"]
    if pwr == None:
        raise ValueError(
            "Power to weight ratio (pwr) must be provided for HCV vehicles.")

    if vt == Vehicle:
        # -----------------------------
        # SPEED FORMULA
        # -----------------------------
        speed_map: Dict[str, float] = {
            c.SL: 48.29 - 0.4306 * RF - 0.00086 * (RG - 2000),
            c.IL: 53.12 - 0.4736 * RF - 0.00094 * (RG - 2000),
            c.L2: 56.52 - 0.5040 * RF - 0.00100 * (RG - 2000),
            c.L4: 75.15 - 0.6487 * RF - 0.001285 * RG,
            c.L6: 77.17 - 0.6487 * RF - 0.001285 * RG,
            c.L8: 79.19 - 0.6487 * RF - 0.001285 * RG,
            c.EW: 71.11 - 0.6487 * RF - 0.001285 * RG + 0.577 * W
        }

        V: float = speed_map.get(lane, 0.0)
        # Check before V is used in any division
        check_speed(vt, V)

        # -----------------------------
        # DISTANCE RELATED
        # -----------------------------

        # Fuel consumption

        petrol: float = 0
        # A steep fall or a high pwr can make the IRC regression negative; a consumption cannot be negative.
        # No source gives a pwr limit, so warn only when the result is really below 0.
        diesel_equation: float = (50 + (8049.955 / V) + 0.012 * (V ** 2) +
                     0.005 * RG + 4.565 * RS - 4.904 * FL - 7.285 * (pwr))
        if diesel_equation < 0:
            warnings.warn(
                f"traffic_and_road_data.vehicle_data.{Vehicle}.power_weight_ratio: The IRC diesel equation of '{Vehicle}' gives {diesel_equation:.2f} l/1000 km, so it is set to 0 "
                "and the fuel cost of this vehicle is 0. Check power_weight_ratio and road_fall_m_per_km.",
                UserWarning,
                stacklevel=2,
            )
        diesel: float = max(0.0, diesel_equation)

        # Spare parts
        SP_ET: float = (math.exp(-9.492638 + 0.0001413 *
                        RG + 3.493 / W)) * NP[c.ET]
        SP_IT: float = (math.exp(-9.492638 + 0.0001413 *
                        RG + 3.493 / W)) * NP[c.IT]

        # Maintenance labour
        ML: float = 0.7912 * SP_ET

        # Tyre life
        TL: float = 24662 + 4205 * W - 413.6 * RF - 1.142 * RG

        # Engine oil
        EOL: float = 1.0277 + 0.02495 * RF + 0.0001782 * (RG / W)

        # Other oil
        OL: float = 5.1037 + 0.0002646 * RG

        # Grease
        G: float = 0.9153 + 0.0707 * RF + 0.000627 * RG

        # -----------------------------
        # TIME RELATED
        # -----------------------------

        # Utilisation
        UPD: float = 55.6719 + 4.22 * V

        # Fixed costs
        FXC_ET: float = 924.28 / UPD
        FXC_IT: float = 1056.82 / UPD

        # Depreciation costs
        DC_ET: float = 154.84 / UPD
        DC_IT: float = 256.80 / UPD

        # Passenger time cost
        PT = 0

        # crew_cost
        crew: float = 1500 / UPD

        # Commodity holding cost
        CHC: float = 0.0
        if lane in [c.SL, c.IL]:
            CHC = 182.79 / UPD
        elif lane == c.L2:
            CHC = 218.75 / UPD
        elif lane in [c.L4, c.L6, c.L8]:
            CHC = 1084.14 / UPD
        elif lane == c.EW:
            CHC = 1084.14 / UPD
        else:
            raise ValueError(f"Invalid lane type '{lane}' for HCV vehicle.")

        # -----------------------------
        # BUILD FINAL OUTPUT
        # -----------------------------
        return build_voc_output(
            vt=vt, i_lane=i_lane, lane=lane,
            velocity=V,
            petrol=petrol, diesel=diesel,
            SP_ET=SP_ET, SP_IT=SP_IT,
            ML=ML, TL=TL,
            EOL=EOL, OL=OL, G=G,
            FXC_ET=FXC_ET, FXC_IT=FXC_IT,
            DC_ET=DC_ET, DC_IT=DC_IT,
            PT=PT, crew=crew, CHC=CHC,
            UPD=UPD
        )

    else:
        raise NotImplementedError(
            f"VOC computation for vehicle type '{vt}' is not implemented yet."
        )
