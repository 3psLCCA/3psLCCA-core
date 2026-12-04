import math
from dataclasses import dataclass, asdict, fields, is_dataclass
from typing import Dict, List, Optional

from ..constants import DAYS_PER_MONTH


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
    social_cost_of_carbon_per_mtco2e: float
    currency_conversion: float
    construction_period_months: float
    working_days_per_month: int
    use_global_road_user_calculations: bool
    # No longer an input: months are DAYS_PER_MONTH long. Accepted only so the
    # validator can warn that a value sent here is ignored.
    days_per_month: Optional[float] = None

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

        if self.social_cost_of_carbon_per_mtco2e < 0:
            raise ValueError("social_cost_of_carbon_per_mtco2e must be >= 0")

        if self.currency_conversion <= 0:
            raise ValueError("currency_conversion must be > 0")

        if self.construction_period_months <= 0:
            raise ValueError("construction_period_months must be > 0")

        if self.working_days_per_month <= 0:
            raise ValueError("working_days_per_month must be > 0")

        if self.working_days_per_month > DAYS_PER_MONTH:
            raise ValueError(f"working_days_per_month cannot exceed {DAYS_PER_MONTH:.4f} days")

        if self.construction_period_months > self.analysis_period_years * 12:
            raise ValueError("construction_period_months cannot exceed the total analysis period")

@dataclass(frozen=True)
class VehicleMetaData:
    vehicles_per_day: int
    carbon_emissions_kgCO2e_per_km: float
    accident_percentage: float
    pwr: Optional[float] = None

    def __post_init__(self):
        check_numbers(self)
        if self.vehicles_per_day < 0:
            raise ValueError("vehicles_per_day must be >= 0")

        if self.carbon_emissions_kgCO2e_per_km < 0:
            raise ValueError("carbon_emissions_kgCO2e_per_km must be >= 0")

        if self.accident_percentage < 0:
            raise ValueError("accident_percentage must be >= 0")

        if self.pwr is not None and self.pwr <= 0:
            raise ValueError("pwr must be > 0")


@dataclass(frozen=True)
class VehicleData:
    small_cars: VehicleMetaData
    big_cars: VehicleMetaData
    two_wheelers: VehicleMetaData
    o_buses: VehicleMetaData
    d_buses: VehicleMetaData
    lcv: VehicleMetaData
    hcv: VehicleMetaData
    mcv: VehicleMetaData

    def __post_init__(self):
        check_numbers(self)
        for heavy in ["hcv", "mcv"]:
            vehicle = getattr(self, heavy)
            if vehicle.vehicles_per_day > 0 and vehicle.pwr is None:
                raise ValueError(f"{heavy} requires pwr value when vehicles_per_day > 0")

        total_acc = sum([
            self.small_cars.accident_percentage,
            self.big_cars.accident_percentage,
            self.two_wheelers.accident_percentage,
            self.o_buses.accident_percentage,
            self.d_buses.accident_percentage,
            self.lcv.accident_percentage,
            self.hcv.accident_percentage,
            self.mcv.accident_percentage,
        ])

        total_vpd = sum([
            self.small_cars.vehicles_per_day,
            self.big_cars.vehicles_per_day,
            self.two_wheelers.vehicles_per_day,
            self.o_buses.vehicles_per_day,
            self.d_buses.vehicles_per_day,
            self.lcv.vehicles_per_day,
            self.hcv.vehicles_per_day,
            self.mcv.vehicles_per_day,
        ])

        if total_vpd > 0 and abs(total_acc - 100) > 0.1:
            raise ValueError("Vehicle accident percentages must sum to 100")


@dataclass(frozen=True)
class AccidentSeverityDistribution:
    minor: float
    major: float
    fatal: float

    def __post_init__(self):
        check_numbers(self)
        if min(self.minor, self.major, self.fatal) < 0:
            raise ValueError("Accident severity values must be >= 0")
        total = self.minor + self.major + self.fatal
        if total == 0:
            return
        if abs(total - 100) > 1e-6:
            raise ValueError(f"Accident severity must sum to 100. Got {total}")

@dataclass(frozen=True)
class AdditionalInputs:
    alternate_road_carriageway: str
    carriage_width_in_m: float
    road_roughness_mm_per_km: float
    road_rise_m_per_km: float
    road_fall_m_per_km: float
    additional_reroute_distance_km: float
    additional_travel_time_min: float
    crash_rate_accidents_per_million_km: float
    work_zone_multiplier: float
    peak_hour_traffic_percent_per_hour: List[float]
    hourly_capacity: int
    force_free_flow_off_peak: bool

    def __post_init__(self):
        check_numbers(self)
        for val in [
            self.road_rise_m_per_km,
            self.road_fall_m_per_km,
            self.additional_reroute_distance_km,
            self.additional_travel_time_min,
            self.crash_rate_accidents_per_million_km,
        ]:
            if val < 0:
                raise ValueError("Numeric additional_inputs values must be >= 0")

        if self.carriage_width_in_m <= 0:
            raise ValueError("carriage_width_in_m must be > 0")

        if self.road_roughness_mm_per_km <= 0:
            raise ValueError("road_roughness_mm_per_km must be > 0")

        if not (0 <= self.work_zone_multiplier <= 1):
            raise ValueError("work_zone_multiplier must be between 0 and 1")

        if self.hourly_capacity <= 0:
            raise ValueError("hourly_capacity must be positive")

        for v in self.peak_hour_traffic_percent_per_hour:
            if not (0 < v <= 1):
                raise ValueError("Each peak_hour_traffic_percent_per_hour value must be in (0, 1]")

        if sum(self.peak_hour_traffic_percent_per_hour) > 1.0 + 1e-9:
            raise ValueError("Sum of peak_hour_traffic_percent_per_hour must not exceed 1.0")

        if len(self.peak_hour_traffic_percent_per_hour) > 24:
            raise ValueError("peak_hour_traffic_percent_per_hour can have at most 24 entries (hours in a day)")

        # 24 peak hours leave no off-peak period to carry the remaining share
        if len(self.peak_hour_traffic_percent_per_hour) == 24 and abs(
            sum(self.peak_hour_traffic_percent_per_hour) - 1.0
        ) > 1e-6:
            raise ValueError(
                "When peak_hour_traffic_percent_per_hour has 24 entries, they must sum to 1.0"
            )


@dataclass(frozen=True)
class TrafficAndRoadData:
    vehicle_data: VehicleData
    accident_severity_distribution: AccidentSeverityDistribution
    additional_inputs: AdditionalInputs

@dataclass(frozen=True)
class RoutineInspection:
    percentage_of_initial_construction_cost_per_year: float
    interval_in_years: int

    def __post_init__(self):
        check_numbers(self)
        if self.percentage_of_initial_construction_cost_per_year < 0:
            raise ValueError("percentage_of_initial_construction_cost_per_year must be >= 0")
        if self.interval_in_years <= 0:
            raise ValueError("interval_in_years must be > 0")


@dataclass(frozen=True)
class RoutineMaintenance:
    percentage_of_initial_construction_cost_per_year: float
    percentage_of_initial_carbon_emission_cost: float
    interval_in_years: int

    def __post_init__(self):
        check_numbers(self)
        for val in [
            self.percentage_of_initial_construction_cost_per_year,
            self.percentage_of_initial_carbon_emission_cost,
        ]:
            if val < 0:
                raise ValueError("Percentage fields must be >= 0")
        if self.interval_in_years <= 0:
            raise ValueError("interval_in_years must be > 0")

@dataclass(frozen=True)
class Routine:
    inspection: RoutineInspection
    maintenance: RoutineMaintenance

@dataclass(frozen=True)
class MajorInspection:
    percentage_of_initial_construction_cost: float
    interval_for_repair_and_rehabitation_in_years: int

    def __post_init__(self):
        check_numbers(self)
        if self.percentage_of_initial_construction_cost < 0:
            raise ValueError("percentage_of_initial_construction_cost must be >= 0")
        if self.interval_for_repair_and_rehabitation_in_years <= 0:
            raise ValueError("interval_for_repair_and_rehabitation_in_years must be > 0")


@dataclass(frozen=True)
class MajorRepair:
    percentage_of_initial_construction_cost: float
    percentage_of_initial_carbon_emission_cost: float
    interval_for_repair_and_rehabitation_in_years: int
    repairs_duration_months: float

    def __post_init__(self):
        check_numbers(self)
        for val in [
            self.percentage_of_initial_construction_cost,
            self.percentage_of_initial_carbon_emission_cost,
        ]:
            if val < 0:
                raise ValueError("Percentage fields must be >= 0")
        if self.interval_for_repair_and_rehabitation_in_years <= 0:
            raise ValueError("interval_for_repair_and_rehabitation_in_years must be > 0")
        if self.repairs_duration_months <= 0:
            raise ValueError("repairs_duration_months must be > 0")

@dataclass(frozen=True)
class Major:
    inspection: MajorInspection
    repair: MajorRepair

@dataclass(frozen=True)
class ReplacementCost:
    percentage_of_super_structure_cost: float
    interval_of_replacement_in_years: int
    duration_of_replacement_in_days: int

    def __post_init__(self):
        check_numbers(self)
        if self.percentage_of_super_structure_cost < 0:
            raise ValueError("percentage_of_super_structure_cost must be >= 0")
        if self.interval_of_replacement_in_years <= 0:
            raise ValueError("interval_of_replacement_in_years must be > 0")
        if self.duration_of_replacement_in_days <= 0:
            raise ValueError("duration_of_replacement_in_days must be > 0")


@dataclass(frozen=True)
class UseStageCost:
    routine: Routine
    major: Major
    replacement_costs_for_bearing_and_expansion_joint: ReplacementCost

@dataclass(frozen=True)
class DemolitionDisposal:
    percentage_of_initial_construction_cost: float
    percentage_of_initial_carbon_emission_cost: float
    duration_for_demolition_and_disposal_in_months: float

    def __post_init__(self):
        check_numbers(self)
        for val in [
            self.percentage_of_initial_construction_cost,
            self.percentage_of_initial_carbon_emission_cost,
        ]:
            if val < 0:
                raise ValueError("Percentage fields must be >= 0")
        if self.duration_for_demolition_and_disposal_in_months <= 0:
            raise ValueError("duration_for_demolition_and_disposal_in_months must be > 0")


@dataclass(frozen=True)
class EndOfLifeStageCosts:
    demolition_and_disposal: DemolitionDisposal


@dataclass(frozen=True)
class MaintenanceAndStageParameters:
    use_stage_cost: UseStageCost
    end_of_life_stage_costs: EndOfLifeStageCosts


@dataclass(frozen=True)
class InputMetaData:
    general_parameters: GeneralParameters
    maintenance_and_stage_parameters: MaintenanceAndStageParameters
    traffic_and_road_data: Optional[TrafficAndRoadData] = None

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict):

        general_parameters = GeneralParameters(**data['general_parameters'])

        # ADT gate: only validate traffic sub-blocks when total traffic is non-zero
        vehicle_data_raw = data.get('traffic_and_road_data', {}).get('vehicle_data', {})
        if not isinstance(vehicle_data_raw, dict) or not all(isinstance(v, dict) for v in vehicle_data_raw.values()):
            raise TypeError("traffic_and_road_data -> vehicle_data must map each vehicle code to a dict")
        total_adt = sum(v.get('vehicles_per_day', 0) for v in vehicle_data_raw.values())

        # != 0 (not > 0) so a NaN or negative total is still validated, and rejected
        if total_adt != 0:
            vehicle_data = VehicleData(
                **{k: VehicleMetaData(**v) for k, v in data['traffic_and_road_data']['vehicle_data'].items()}
            )
            traffic_data = TrafficAndRoadData(
                vehicle_data=vehicle_data,
                accident_severity_distribution=AccidentSeverityDistribution(
                    **data['traffic_and_road_data']['accident_severity_distribution']
                ),
                additional_inputs=AdditionalInputs(
                    **data['traffic_and_road_data']['additional_inputs']
                )
            )
        else:
            traffic_data = None

        maintenance_data = MaintenanceAndStageParameters(
            use_stage_cost=UseStageCost(
                routine=Routine(
                    inspection=RoutineInspection(
                        **data['maintenance_and_stage_parameters']['use_stage_cost']['routine']['inspection']
                    ),
                    maintenance=RoutineMaintenance(
                        **data['maintenance_and_stage_parameters']['use_stage_cost']['routine']['maintenance']
                    )
                ),
                major=Major(
                    inspection=MajorInspection(
                        **data['maintenance_and_stage_parameters']['use_stage_cost']['major']['inspection']
                    ),
                    repair=MajorRepair(
                        **data['maintenance_and_stage_parameters']['use_stage_cost']['major']['repair']
                    )
                ),
                replacement_costs_for_bearing_and_expansion_joint=ReplacementCost(
                    **data['maintenance_and_stage_parameters']['use_stage_cost']['replacement_costs_for_bearing_and_expansion_joint']
                )
            ),
            end_of_life_stage_costs=EndOfLifeStageCosts(
                demolition_and_disposal=DemolitionDisposal(
                    **data['maintenance_and_stage_parameters']['end_of_life_stage_costs']['demolition_and_disposal']
                )
            )
        )

        return cls(
            general_parameters=general_parameters,
            maintenance_and_stage_parameters=maintenance_data,
            traffic_and_road_data=traffic_data
        )
