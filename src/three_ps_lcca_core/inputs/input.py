import math
from dataclasses import MISSING, dataclass, asdict, fields, is_dataclass
from typing import Dict, List, Optional

# Allowed rounding error when accident percentages must add up to 100
PERCENT_SUM_TOLERANCE = 0.1


def build_block(block_class, value, name):
    """Build one input block from its dict, with a clear error for a wrong type or a missing key."""
    if not isinstance(value, dict):
        raise TypeError(f"'{name}' must be a dict of values, got {value!r}")
    # Pseudo-code: keep the fields that have no default; report the ones the dict does not have
    required_keys = [field.name for field in fields(block_class)
                     if field.default is MISSING and field.default_factory is MISSING]
    missing_keys = [key for key in required_keys if key not in value]
    if missing_keys:
        raise ValueError(f"Input is missing the required key '{missing_keys[0]}' in '{name}'")
    return block_class(**value)


def check_numbers(obj):
    """Every numeric field of a dataclass (and each item of a numeric list) must be a
    real number: not a bool, not a string, not NaN or infinite. Bool/str fields and
    nested dataclasses are skipped; None is left to the field's own checks."""
    for f in fields(obj):
        value = getattr(obj, f.name)
        if f.type in (bool, str) or value is None or is_dataclass(value):
            continue
        for x in value if isinstance(value, list) else [value]:
            if isinstance(x, bool) or not isinstance(x, (int, float)):
                raise TypeError(f"{f.name} must be a number, got {x!r}")
            if not math.isfinite(x):
                raise ValueError(f"{f.name} must be a finite number, got {x}")


@dataclass(frozen=True)
class GeneralParameters:
    service_life_years: int
    analysis_period_years: int
    discount_rate_percent: float
    inflation_rate_percent: float
    interest_rate_percent: float
    investment_ratio: float
    # Project currency per tonne CO2e. Used in stage_cost_v2/costs.py as
    # carbon_cost_per_kg = this / 1000, which prices:
    #   - construction_costs["initial_construction"]["emissions_in_kgCO2e"]
    #   - kgCO2e_per_maintenance, kgCO2e_per_repair, kgCO2e_per_demolition
    #   - vehicular emissions during closures (_road_user_cost_and_carbon_emissions_cost)
    # In detailed traffic mode road user cost is in INR, so send this in INR too.
    social_cost_of_carbon_per_tco2e: float
    construction_period_months: float
    use_global_road_user_calculations: bool

    def __post_init__(self):
        check_numbers(self)
        if self.service_life_years <= 0:
            raise ValueError("service_life_years must be > 0")

        if self.analysis_period_years <= 0:
            raise ValueError("analysis_period_years must be > 0")

        if not (0 <= self.investment_ratio <= 1):
            raise ValueError("investment_ratio must be between 0 and 1")

        for field in [
            self.discount_rate_percent,
            self.inflation_rate_percent,
            self.interest_rate_percent,
        ]:
            if field < 0:
                raise ValueError("Rates cannot be negative")

        if self.social_cost_of_carbon_per_tco2e < 0:
            raise ValueError("social_cost_of_carbon_per_tco2e must be >= 0")

        if self.construction_period_months < 0:
            raise ValueError("construction_period_months must be >= 0")

        if self.construction_period_months > self.analysis_period_years * 12:
            raise ValueError("construction_period_months cannot exceed the total analysis period")

@dataclass(frozen=True)
class VehicleMetaData:
    vehicles_per_day: int
    kgCO2e_per_km: float
    accident_share_percent: float
    power_weight_ratio: Optional[float] = None

    def __post_init__(self):
        check_numbers(self)
        if self.vehicles_per_day < 0:
            raise ValueError("vehicles_per_day must be >= 0")

        if self.kgCO2e_per_km < 0:
            raise ValueError("kgCO2e_per_km must be >= 0")

        if self.accident_share_percent < 0:
            raise ValueError("accident_share_percent must be >= 0")

        if self.power_weight_ratio is not None and self.power_weight_ratio <= 0:
            raise ValueError("power_weight_ratio must be > 0")


@dataclass(frozen=True)
class VehicleData:
    small_cars: VehicleMetaData
    big_cars: VehicleMetaData
    two_wheelers: VehicleMetaData
    ordinary_buses: VehicleMetaData
    deluxe_buses: VehicleMetaData
    lcv: VehicleMetaData
    hcv: VehicleMetaData
    mcv: VehicleMetaData

    def __post_init__(self):
        check_numbers(self)
        for heavy in ["hcv", "mcv"]:
            vehicle = getattr(self, heavy)
            if vehicle.vehicles_per_day > 0 and vehicle.power_weight_ratio is None:
                raise ValueError(f"{heavy} requires power_weight_ratio value when vehicles_per_day > 0")

        total_acc = sum([
            self.small_cars.accident_share_percent,
            self.big_cars.accident_share_percent,
            self.two_wheelers.accident_share_percent,
            self.ordinary_buses.accident_share_percent,
            self.deluxe_buses.accident_share_percent,
            self.lcv.accident_share_percent,
            self.hcv.accident_share_percent,
            self.mcv.accident_share_percent,
        ])

        total_vpd = sum([
            self.small_cars.vehicles_per_day,
            self.big_cars.vehicles_per_day,
            self.two_wheelers.vehicles_per_day,
            self.ordinary_buses.vehicles_per_day,
            self.deluxe_buses.vehicles_per_day,
            self.lcv.vehicles_per_day,
            self.hcv.vehicles_per_day,
            self.mcv.vehicles_per_day,
        ])

        if total_vpd > 0 and abs(total_acc - 100) > PERCENT_SUM_TOLERANCE:
            raise ValueError(f"Vehicle accident percentages must sum to 100 (±{PERCENT_SUM_TOLERANCE}). Got {total_acc}")


@dataclass(frozen=True)
class AccidentSeverityDistribution:
    minor_percent: float
    major_percent: float
    fatal_percent: float

    def __post_init__(self):
        check_numbers(self)
        if min(self.minor_percent, self.major_percent, self.fatal_percent) < 0:
            raise ValueError("Accident severity values must be >= 0")
        # All 0 is not accepted: it would make the human accident cost 0 without a message
        total = self.minor_percent + self.major_percent + self.fatal_percent
        if abs(total - 100) > PERCENT_SUM_TOLERANCE:
            raise ValueError(f"Accident severity must sum to 100 (±{PERCENT_SUM_TOLERANCE}). Got {total}")

@dataclass(frozen=True)
class AdditionalInputs:
    alternate_road_lane_type: str
    carriage_width_in_m: float
    road_roughness_mm_per_km: float
    road_rise_m_per_km: float
    road_fall_m_per_km: float
    additional_reroute_distance_km: float
    additional_travel_time_min: float
    crash_rate_accidents_per_million_road_km_per_day: float
    work_zone_multiplier: float
    peak_hour_traffic_fraction_per_hour: List[float]
    hourly_capacity: int
    force_free_flow_off_peak: bool

    def __post_init__(self):
        # Checked before check_numbers: it skips None and reads a single value as one number
        if not isinstance(self.peak_hour_traffic_fraction_per_hour, list):
            raise TypeError(
                "peak_hour_traffic_fraction_per_hour must be a list of numbers, for example [0.1, 0.1]. "
                f"Use [] for no peak hours. Got {self.peak_hour_traffic_fraction_per_hour!r}"
            )
        check_numbers(self)
        for val in [
            self.road_rise_m_per_km,
            self.road_fall_m_per_km,
            self.additional_reroute_distance_km,
            self.additional_travel_time_min,
            self.crash_rate_accidents_per_million_road_km_per_day,
        ]:
            if val < 0:
                raise ValueError("Numeric road_and_detour values must be >= 0")

        if self.carriage_width_in_m <= 0:
            raise ValueError("carriage_width_in_m must be > 0")

        if self.road_roughness_mm_per_km <= 0:
            raise ValueError("road_roughness_mm_per_km must be > 0")

        # A crash rate multiplier (FHWA crash modification factor): work zones usually raise it above 1.
        # 'not x >= 0' (not 'x < 0') so a NaN value is rejected too. The validator warns below 1 and when the value is very high.
        if not self.work_zone_multiplier >= 0:
            raise ValueError("work_zone_multiplier must be >= 0")

        if self.hourly_capacity <= 0:
            raise ValueError("hourly_capacity must be positive")

        for v in self.peak_hour_traffic_fraction_per_hour:
            if not (0 < v <= 1):
                raise ValueError("Each peak_hour_traffic_fraction_per_hour value must be in (0, 1]")

        if sum(self.peak_hour_traffic_fraction_per_hour) > 1.0 + 1e-9:
            raise ValueError("Sum of peak_hour_traffic_fraction_per_hour must not exceed 1.0")

        if len(self.peak_hour_traffic_fraction_per_hour) > 24:
            raise ValueError("peak_hour_traffic_fraction_per_hour can have at most 24 entries (hours in a day)")

        # 24 peak hours leave no off-peak period to carry the remaining share
        if len(self.peak_hour_traffic_fraction_per_hour) == 24 and abs(
            sum(self.peak_hour_traffic_fraction_per_hour) - 1.0
        ) > 1e-6:
            raise ValueError(
                "When peak_hour_traffic_fraction_per_hour has 24 entries, they must sum to 1.0"
            )


@dataclass(frozen=True)
class TrafficAndRoadData:
    vehicle_data: VehicleData
    accident_severity_distribution: AccidentSeverityDistribution
    road_and_detour: AdditionalInputs

# The stage costs below are amounts, not percentages: costs in the project currency,
# carbon in kgCO2e (converted with social_cost_of_carbon_per_tco2e).


def check_not_negative(obj, *names):
    for name in names:
        if getattr(obj, name) < 0:
            raise ValueError(f"{name} must be >= 0")


@dataclass(frozen=True)
class RoutineInspection:
    cost_per_inspection: float
    interval_in_years: int

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "cost_per_inspection")
        if self.interval_in_years <= 0:
            raise ValueError("interval_in_years must be > 0")


@dataclass(frozen=True)
class RoutineMaintenance:
    cost_per_maintenance: float
    kgCO2e_per_maintenance: float
    interval_in_years: int

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "cost_per_maintenance", "kgCO2e_per_maintenance")
        if self.interval_in_years <= 0:
            raise ValueError("interval_in_years must be > 0")

@dataclass(frozen=True)
class Routine:
    inspection: RoutineInspection
    maintenance: RoutineMaintenance

@dataclass(frozen=True)
class MajorInspection:
    cost_per_inspection: float
    interval_in_years: int

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "cost_per_inspection")
        if self.interval_in_years <= 0:
            raise ValueError("interval_in_years must be > 0")


@dataclass(frozen=True)
class MajorRepair:
    cost_per_repair: float
    kgCO2e_per_repair: float
    interval_in_years: int
    duration_in_months: float

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "cost_per_repair", "kgCO2e_per_repair")
        if self.interval_in_years <= 0:
            raise ValueError("interval_in_years must be > 0")
        if self.duration_in_months <= 0:
            raise ValueError("duration_in_months must be > 0")

@dataclass(frozen=True)
class Major:
    inspection: MajorInspection
    repair: MajorRepair

@dataclass(frozen=True)
class ReplacementCost:
    cost_per_replacement: float
    interval_in_years: int
    duration_in_days: int

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "cost_per_replacement")
        if self.interval_in_years <= 0:
            raise ValueError("interval_in_years must be > 0")
        if self.duration_in_days <= 0:
            raise ValueError("duration_in_days must be > 0")


@dataclass(frozen=True)
class UseStageCost:
    routine: Routine
    major: Major
    replacement_of_bearings: ReplacementCost
    replacement_of_expansion_joints: ReplacementCost

@dataclass(frozen=True)
class DemolitionDisposal:
    cost_per_demolition: float
    kgCO2e_per_demolition: float
    duration_in_months: float

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "cost_per_demolition", "kgCO2e_per_demolition", "duration_in_months")


@dataclass(frozen=True)
class EndOfLifeStageCosts:
    demolition_and_disposal: DemolitionDisposal


@dataclass(frozen=True)
class MaintenanceAndStageParameters:
    stage_costs: UseStageCost
    end_of_life_stage_costs: EndOfLifeStageCosts


@dataclass(frozen=True)
class InitialConstruction:
    cost: float  # project currency; also used for reconstruction
    # Carbon mass, NOT a cost. Priced in stage_cost_v2/costs.py as
    # kg / 1000 x social_cost_of_carbon_per_tco2e; also used for reconstruction carbon
    emissions_in_kgCO2e: float

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "cost", "emissions_in_kgCO2e")


@dataclass(frozen=True)
class ConstructionCosts:
    initial_construction: InitialConstruction
    # Project currency. The scrap value is a credit and is always entered as >= 0;
    # the engine reports it as entered, and the caller subtracts it in a total.
    total_scrap_value_after_demolition: float

    def __post_init__(self):
        check_numbers(self)
        if self.total_scrap_value_after_demolition is None:
            raise TypeError("total_scrap_value_after_demolition must be a number, got None")
        check_not_negative(self, "total_scrap_value_after_demolition")

    @classmethod
    def from_dict(cls, data: Dict):
        if not isinstance(data, dict):
            raise TypeError(f"'construction_costs' must be a dict of values, got {data!r}")
        data = dict(data)
        data["initial_construction"] = build_block(InitialConstruction, data["initial_construction"], 'initial_construction')
        return build_block(cls, data, "construction_costs")


@dataclass(frozen=True)
class InputMetaData:
    general_parameters: GeneralParameters
    construction_costs: ConstructionCosts
    maintenance_and_stage_parameters: MaintenanceAndStageParameters
    traffic_and_road_data: Optional[TrafficAndRoadData] = None

    def __post_init__(self):
        # The engine picks the mode from the class, so the flag must agree with it
        if self.general_parameters.use_global_road_user_calculations:
            raise ValueError(
                "Detailed input requires use_global_road_user_calculations=False. "
                "Use InputGlobalMetaData for global mode."
            )

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict):
        # One place turns a missing key anywhere in the input into a clear error, not a raw KeyError
        try:
            return cls._from_dict(data)
        except KeyError as error:
            raise ValueError(f"Input is missing the required key '{error.args[0]}'") from error

    @classmethod
    def _from_dict(cls, data: Dict):

        general_parameters = build_block(GeneralParameters, data['general_parameters'], 'general_parameters')

        # ADT gate: only validate traffic sub-blocks when total traffic is non-zero
        vehicle_data_raw = data.get('traffic_and_road_data', {}).get('vehicle_data', {})
        if not isinstance(vehicle_data_raw, dict) or not all(isinstance(v, dict) for v in vehicle_data_raw.values()):
            raise TypeError("traffic_and_road_data -> vehicle_data must map each vehicle code to a dict")
        # Any non-zero count (not the total): +5 and -5 add up to 0 but must still be validated, and rejected.
        # != 0 (not > 0) so a NaN or negative count is validated too
        any_traffic = any(v.get('vehicles_per_day', 0) != 0 for v in vehicle_data_raw.values())

        if any_traffic:
            vehicle_data = VehicleData(
                **{k: build_block(VehicleMetaData, v, k) for k, v in data['traffic_and_road_data']['vehicle_data'].items()}
            )
            traffic_data = TrafficAndRoadData(
                vehicle_data=vehicle_data,
                accident_severity_distribution=build_block(AccidentSeverityDistribution, data['traffic_and_road_data']['accident_severity_distribution'], 'accident_severity_distribution'),
                road_and_detour=build_block(AdditionalInputs, data['traffic_and_road_data']['road_and_detour'], 'road_and_detour')
            )
        else:
            traffic_data = None

        maintenance_data = MaintenanceAndStageParameters(
            stage_costs=UseStageCost(
                routine=Routine(
                    inspection=build_block(RoutineInspection, data['maintenance_and_stage_parameters']['stage_costs']['routine']['inspection'], 'routine inspection'),
                    maintenance=build_block(RoutineMaintenance, data['maintenance_and_stage_parameters']['stage_costs']['routine']['maintenance'], 'maintenance')
                ),
                major=Major(
                    inspection=build_block(MajorInspection, data['maintenance_and_stage_parameters']['stage_costs']['major']['inspection'], 'major inspection'),
                    repair=build_block(MajorRepair, data['maintenance_and_stage_parameters']['stage_costs']['major']['repair'], 'repair')
                ),
                replacement_of_bearings=build_block(ReplacementCost, data['maintenance_and_stage_parameters']['stage_costs']['replacement_of_bearings'], 'replacement_of_bearings'),
                replacement_of_expansion_joints=build_block(ReplacementCost, data['maintenance_and_stage_parameters']['stage_costs']['replacement_of_expansion_joints'], 'replacement_of_expansion_joints'),
            ),
            end_of_life_stage_costs=EndOfLifeStageCosts(
                demolition_and_disposal=build_block(DemolitionDisposal, data['maintenance_and_stage_parameters']['end_of_life_stage_costs']['demolition_and_disposal'], 'demolition_and_disposal')
            )
        )

        return cls(
            general_parameters=general_parameters,
            construction_costs=ConstructionCosts.from_dict(data['construction_costs']),
            maintenance_and_stage_parameters=maintenance_data,
            traffic_and_road_data=traffic_data
        )
