from typing import Dict, Any, TypedDict
from ..utils import IRCSP302019TableC1
from ..utils.vocOutputBuilder import build_voc_output, check_speed
from ..utils.commonInputs import VehicleInput, extract_vehicle_inputs
import math
import warnings
from .... import standard_keys as c


Vehicle = c.BUSES


def compute_voc(vehicle_input: VehicleInput) -> Dict[str, Any]:
    vt, W, RG, FL, RS, i_lane, lane, RF = extract_vehicle_inputs(vehicle_input)
    NP: Dict[str, int] = IRCSP302019TableC1.vehicle_costs[Vehicle]

    if vt == Vehicle:
        # -----------------------------
        # SPEED FORMULA
        # -----------------------------
        speed_map: Dict[str, float] = {
            c.SL: 47.25 - 0.3698 * RF - 0.00165 * (RG - 2000),
            c.IL: 52.65 - 0.4031 * RF - 0.00123 * (RG - 2000),
            c.L2: 54.23 - 0.4111 * RF - 0.00098 * (RG - 2000),
            c.L4: 75.43 - 0.214 * RF - 0.00198 * RG,
            c.L6: 77.58 - 0.214 * RF - 0.00198 * RG,
            c.L8: 79.73 - 0.214 * RF - 0.00198 * RG,
            c.EW: 71.13 - 0.214 * RF - 0.00198 * RG + 0.614 * W
        }

        V: float = speed_map.get(lane, 0.0)
        # Check before V is used in any division
        check_speed(vt, V)

        # -----------------------------
        # DISTANCE RELATED
        # -----------------------------

        # Fuel consumption
        petrol: float = 0
        # A steep fall can make the IRC regression negative; a consumption cannot be negative
        diesel_equation: float = (34.23 + (4054.42 / V) + 0.02149 * (V ** 2) +
                                  0.001246 * RG + 3.4557 * RS - 1.8454 * FL)
        if diesel_equation < 0:
            warnings.warn(
                f"traffic_and_road_data.road_and_detour.road_fall_m_per_km: The IRC diesel equation of '{Vehicle}' gives {diesel_equation:.2f} l/1000 km, so it is set to 0 "
                "and the fuel cost of this vehicle is 0. Check road_fall_m_per_km.",
                UserWarning,
                stacklevel=2,
            )
        diesel: float = max(0.0, diesel_equation)

        # Spare parts
        SP_ET: float = (math.exp(-9.7871 + 0.007373 * RF +
                        0.0000723 * RG + 1.925 / W)) * NP[c.ET]
        SP_IT: float = (math.exp(-10.1126 + 0.007373 * RF +
                        0.0000723 * RG + 1.925 / W)) * NP[c.IT]

        # Maintenance labour
        ML: float = 1.1781 * SP_ET

        # Tyre life
        TL: float = 38519 - 389.52 * RF - 1.32 * RG + 983.829 * W

        # Engine oil
        EOL: float = 0.4303 + 0.001494 * RF + 0.0007885 * (RG / W)

        # Other oil
        # A wide road with low roughness makes the IRC regression negative (W > ~15 m at RG 2000)
        OL_equation: float = 3.3201 + 0.002889 * RF + 0.0008217 * RG - 0.3295 * W
        if OL_equation < 0:
            warnings.warn(
                f"traffic_and_road_data.road_and_detour.carriage_width_in_m: The IRC other oil equation of '{Vehicle}' gives {OL_equation:.4f} l/1000 km, so it is set to 0 "
                "and the other oil cost of this vehicle is 0. Check carriage_width_in_m.",
                UserWarning,
                stacklevel=2,
            )
        OL: float = max(0.0, OL_equation)

        # Grease
        G: float = 4.992 + 0.03376 * RF + 0.3634 * W

        # -----------------------------
        # TIME RELATED
        # -----------------------------

        # Utilisation
        UPD: float = 22.7134 + 12.2569 * V

        # Fixed costs
        FXC_ET: float = 772.89 / UPD
        FXC_IT: float = 1415.09 / UPD

        # Depreciation costs
        DC_ET: float = 221.00 / UPD
        DC_IT: float = 355.71 / UPD

        # Passenger time cost
        if lane in [c.SL, c.IL]:
            PT = 7297.63 / UPD
        elif lane == c.L2:
            PT = 15509.80 / UPD
        elif lane in [c.L4, c.L6, c.L8]:
            PT = 23721.98 / UPD
        elif lane == c.EW:
            PT = 28385.28 / UPD
        else:
            PT = 0

        # crew_cost
        crew: float = 3775.3 / UPD

        # Commodity holding cost
        CHC: float = 0.0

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
