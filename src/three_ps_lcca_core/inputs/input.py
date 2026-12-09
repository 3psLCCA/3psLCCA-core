import math
from dataclasses import MISSING, dataclass, asdict, fields, is_dataclass
from typing import Dict, List, Optional

# Allowed rounding error when accident percentages must add up to 100
PERCENT_SUM_TOLERANCE = 0.1


def get_value(data, path):
    """Get the value at a dotted path, for example 'a.b.c'. The error gives the full path,
    so the user can see where a missing key or a wrong block belongs."""
    value = data
    walked = []
    for key in path.split("."):
        if not isinstance(value, dict):
            raise TypeError(f"'{'.'.join(walked) or 'input'}' must be a dict of values, got {value!r}")
        walked.append(key)
        if key not in value:
            raise ValueError(f"Missing the required key '{'.'.join(walked)}'")
        value = value[key]
    return value


def build_block(block_class, value, name):
    """Build one input block from its dict. name is the full dotted path of the block:
    every error (missing key, unknown key, wrong type, bad value) starts with it."""
    if not isinstance(value, dict):
        raise TypeError(f"'{name}' must be a dict of values, got {value!r}")
    # Pseudo-code: keep the fields that have no default; report the ones the dict does not have
    required_keys = [field.name for field in fields(block_class)
                     if field.default is MISSING and field.default_factory is MISSING]
    missing_keys = [key for key in required_keys if key not in value]
    if missing_keys:
        raise ValueError(f"Missing the required key '{name}.{missing_keys[0]}'")
    allowed_keys = [field.name for field in fields(block_class)]
    unknown_keys = [key for key in value if key not in allowed_keys]
    if unknown_keys:
        raise ValueError(f"Unknown key '{name}.{unknown_keys[0]}'. Allowed keys: {', '.join(allowed_keys)}")
    try:
        return block_class(**value)
    except (TypeError, ValueError) as error:
        raise type(error)(f"{name}: {error}") from None


def build_at(block_class, data, path):
    """Build the block at a dotted path of the input."""
    return build_block(block_class, get_value(data, path), path)


def build_construction(data):
    """Build construction_costs. Detailed and global input share it."""
    initial = build_at(InitialConstruction, data, "construction_costs.initial_construction")
    block = {**get_value(data, "construction_costs"), "initial_construction": initial}
    return build_block(ConstructionCosts, block, "construction_costs")


def build_maintenance(data):
    """Build maintenance_and_stage_parameters. Detailed and global input share it."""
    stage = "maintenance_and_stage_parameters.stage_costs"
    end_of_life = "maintenance_and_stage_parameters.end_of_life_stage_costs.demolition_and_disposal"
    return MaintenanceAndStageParameters(
        stage_costs=UseStageCost(
            routine=Routine(
                inspection=build_at(RoutineInspection, data, f"{stage}.routine.inspection"),
                maintenance=build_at(RoutineMaintenance, data, f"{stage}.routine.maintenance"),
            ),
            major=Major(
                inspection=build_at(MajorInspection, data, f"{stage}.major.inspection"),
                repair=build_at(MajorRepair, data, f"{stage}.major.repair"),
            ),
            replacement_of_bearings=build_at(ReplacementCost, data, f"{stage}.replacement_of_bearings"),
            replacement_of_expansion_joints=build_at(ReplacementCost, data, f"{stage}.replacement_of_expansion_joints"),
        ),
        end_of_life_stage_costs=EndOfLifeStageCosts(
            demolition_and_disposal=build_at(DemolitionDisposal, data, end_of_life)
        ),
    )


def check_numbers(obj):
    """Every numeric field of a dataclass (and each item of a numeric list) must be a
    real number: not a bool, not a string, not NaN or infinite. A bool field must be
    True or False, and a str field a string. Nested dataclasses are skipped; None is
    left to the field's own checks."""
    for f in fields(obj):
        value = getattr(obj, f.name)
        if f.type in (bool, str):
            if not isinstance(value, f.type):
                expected = "True or False" if f.type is bool else "a string"
                raise TypeError(f"{f.name} must be {expected}, got {value!r}")
            continue
        if value is None or is_dataclass(value):
            continue
        for x in value if isinstance(value, list) else [value]:
            if isinstance(x, bool) or not isinstance(x, (int, float)):
                raise TypeError(f"{f.name} must be a number, got {x!r}")
            if not math.isfinite(x):
                raise ValueError(f"{f.name} must be a finite number, got {x}")


def check_not_negative(obj, *names):
    for name in names:
        if getattr(obj, name) < 0:
            raise ValueError(f"{name} must be >= 0")


def check_positive(obj, *names):
    for name in names:
        if getattr(obj, name) <= 0:
            raise ValueError(f"{name} must be > 0")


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
        check_positive(self, "service_life_years", "analysis_period_years")
        check_not_negative(self, "discount_rate_percent", "inflation_rate_percent", "interest_rate_percent",
                           "social_cost_of_carbon_per_tco2e", "construction_period_months")

        if not (0 <= self.investment_ratio <= 1):
            raise ValueError("investment_ratio must be between 0 and 1")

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
        check_not_negative(self, "vehicles_per_day", "kgCO2e_per_km", "accident_share_percent")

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

    def vehicles(self):
        return [getattr(self, field.name) for field in fields(self)]

    def total_vehicles_per_day(self):
        """ADT: the sum of vehicles_per_day of all vehicle types."""
        return sum(vehicle.vehicles_per_day for vehicle in self.vehicles())

    def __post_init__(self):
        for heavy in ["hcv", "mcv"]:
            vehicle = getattr(self, heavy)
            if vehicle.vehicles_per_day > 0 and vehicle.power_weight_ratio is None:
                raise ValueError(f"{heavy} requires power_weight_ratio value when vehicles_per_day > 0")

        total_acc = sum(vehicle.accident_share_percent for vehicle in self.vehicles())
        if self.total_vehicles_per_day() > 0 and abs(total_acc - 100) > PERCENT_SUM_TOLERANCE:
            raise ValueError(f"Vehicle accident percentages must sum to 100 (±{PERCENT_SUM_TOLERANCE}). Got {total_acc}")


@dataclass(frozen=True)
class AccidentSeverityDistribution:
    minor_percent: float
    major_percent: float
    fatal_percent: float

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "minor_percent", "major_percent", "fatal_percent")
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
        # work_zone_multiplier is a crash rate multiplier (FHWA crash modification factor);
        # the validator warns below 1 and when the value is very high
        check_not_negative(self, "road_rise_m_per_km", "road_fall_m_per_km", "additional_reroute_distance_km",
                           "additional_travel_time_min", "crash_rate_accidents_per_million_road_km_per_day",
                           "work_zone_multiplier")
        check_positive(self, "carriage_width_in_m", "road_roughness_mm_per_km", "hourly_capacity")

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


@dataclass(frozen=True)
class RoutineInspection:
    cost_per_inspection: float
    interval_in_years: int

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "cost_per_inspection")
        check_positive(self, "interval_in_years")


@dataclass(frozen=True)
class RoutineMaintenance:
    cost_per_maintenance: float
    kgCO2e_per_maintenance: float
    interval_in_years: int

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "cost_per_maintenance", "kgCO2e_per_maintenance")
        check_positive(self, "interval_in_years")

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
        check_positive(self, "interval_in_years")


@dataclass(frozen=True)
class MajorRepair:
    cost_per_repair: float
    kgCO2e_per_repair: float
    interval_in_years: int
    duration_in_months: float

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "cost_per_repair", "kgCO2e_per_repair")
        check_positive(self, "interval_in_years", "duration_in_months")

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
        check_positive(self, "interval_in_years", "duration_in_days")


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
        general_parameters = build_at(GeneralParameters, data, "general_parameters")
        if "traffic_and_road_data" not in data:
            raise ValueError(
                "Detailed mode (use_global_road_user_calculations=False) requires the "
                "'traffic_and_road_data' block. Set the flag to True to use "
                "daily_road_user_cost_with_vehicular_emissions."
            )
        vehicles = "traffic_and_road_data.vehicle_data"
        vehicle_data_raw = get_value(data, vehicles)
        if not isinstance(vehicle_data_raw, dict):
            raise TypeError(f"'{vehicles}' must be a dict of values, got {vehicle_data_raw!r}")
        # Pseudo-code: build each vehicle block, then the block of all 8 vehicles
        vehicle_data = build_block(VehicleData, {
            code: build_block(VehicleMetaData, vehicle, f"{vehicles}.{code}")
            for code, vehicle in vehicle_data_raw.items()
        }, vehicles)

        # ADT gate: with no traffic the road and accident blocks are not needed or checked
        traffic_data = None
        if vehicle_data.total_vehicles_per_day() > 0:
            traffic_data = TrafficAndRoadData(
                vehicle_data=vehicle_data,
                accident_severity_distribution=build_at(
                    AccidentSeverityDistribution, data, "traffic_and_road_data.accident_severity_distribution"
                ),
                road_and_detour=build_at(AdditionalInputs, data, "traffic_and_road_data.road_and_detour"),
            )

        return cls(
            general_parameters=general_parameters,
            construction_costs=build_construction(data),
            maintenance_and_stage_parameters=build_maintenance(data),
            traffic_and_road_data=traffic_data
        )
