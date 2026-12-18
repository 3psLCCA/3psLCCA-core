from typing import Dict, Any, TypedDict
from ..utils import IRCSP302019TableC1
from ..utils.vocOutputBuilder import build_voc_output, check_speed
from ..utils.commonInputs import VehicleInput, extract_vehicle_inputs
import math
import warnings
from .... import standard_keys as c

Vehicle = c.MCV


def compute_voc(vehicle_input: VehicleInput) -> Dict[str, Any]:
    vt, W, RG, FL, RS, i_lane, lane, RF = extract_vehicle_inputs(vehicle_input)
    NP: Dict[str, int] = IRCSP302019TableC1.vehicle_costs[Vehicle]

    pwr = vehicle_input["power_weight_ratio_pwr"]
    if pwr == None:
        raise ValueError(
            "Power to weight ratio (pwr) must be provided for MCV vehicles.")

    if vt == Vehicle:
        # -----------------------------
        # SPEED FORMULA
        # -----------------------------
        speed_map: Dict[str, float] = {
            c.SL: 38.27 - 0.3412 * RF - 0.00068 * (RG - 2000),
            c.IL: 42.01 - 0.3753 * RF - 0.00074 * (RG - 2000),
            c.L2: 44.79 - 0.3994 * RF - 0.00079 * (RG - 2000),
            c.L4: 74.16 - 0.6405 * RF - 0.00128 * RG,
            c.L6: 76.60 - 0.6405 * RF - 0.00128 * RG,
            c.L8: 79.03 - 0.6405 * RF - 0.00128 * RG,
            c.EW: 69.29 - 0.6405 * RF - 0.00128 * RG + 0.696 * W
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
        diesel_equation: float = (90 + (14489.919 / V) + 0.0216 * (V ** 2) +
                                  0.01 * RG + 8.217 * RS - 8.8272 * FL - 13.113 * (pwr))
        if diesel_equation < 0:
            warnings.warn(
                f"traffic_and_road_data.vehicle_data.{Vehicle}.power_weight_ratio: The IRC diesel equation of '{Vehicle}' gives {diesel_equation:.2f} l/1000 km, so it is set to 0 "
                "and the fuel cost of this vehicle is 0. Check power_weight_ratio and road_fall_m_per_km.",
                UserWarning,
                stacklevel=2,
            )
        diesel: float = max(0.0, diesel_equation)

        # Spare parts
        SP_ET: float = math.exp(-9.492638 + 0.0001413 *
                                RG + 3.493 / W) * NP[c.ET]
        SP_IT: float = math.exp(-9.492638 + 0.0001413 *
                                RG + 3.493 / W) * NP[c.IT]

        # Maintenance labour
        ML: float = 0.7912 * SP_ET

        # Tyre life
        TL: float = 23726 + 4046 * W - 398 * RF - 1.0099 * RG

        # Engine oil
        EOL: float = 1.3826 + 0.03348 * RF + 0.002319 * (RG / W)

        # Other oil
        OL: float = 5.1037 + 0.0002646 * RG

        # Grease
        G: float = 0.9153 + 0.0707 * RF + 0.000627 * RG

        # -----------------------------
        # TIME RELATED
        # -----------------------------

        # Utilisation
        UPD: float = 77.7233 + 5.8915 * V

        # Fixed costs
        FXC_ET: float = 1238.26 / UPD
        FXC_IT: float = 1479.30 / UPD

        # Depreciation costs
        DC_ET: float = 238.54 / UPD
        DC_IT: float = 425.84 / UPD

        # Passenger time cost
        PT: float = 0

        # crew_cost
        crew: float = 1800 / UPD

        # Commodity holding cost
        CHC: float
        if lane in [c.SL, c.IL]:
            CHC = 0
            # raise Warning("Multi Axle Heavy Commercial Vehicles (MCVs) vehicles are not typically used in 'SL' or 'IL' lanes. Setting CHC to 0.")
        elif lane == c.L2:
            CHC = 409.28 / UPD
        elif lane in [c.L4, c.L6, c.L8, c.EW]:
            CHC = 1707.37 / UPD
        else:
            raise ValueError(
                f"Invalid lane type '{lane}' for Multi Axle Heavy Commercial Vehicles (MCVs) vehicle.")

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
