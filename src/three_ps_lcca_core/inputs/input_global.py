from dataclasses import dataclass, asdict
from typing import Dict

from three_ps_lcca_core.inputs.input import (
    build_at,
    build_block,
    build_construction,
    build_maintenance,
    check_not_negative,
    check_numbers,
    get_value,
    GeneralParameters,
    ConstructionCosts,
    MaintenanceAndStageParameters,
)

@dataclass(frozen=True)
class TotalCarbonEmission:
    total_emission_kgCO2e: float

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "total_emission_kgCO2e")

@dataclass(frozen=True)
class DailyRoadUserCost:
    total_daily_ruc: float
    total_carbon_emission: TotalCarbonEmission

    def __post_init__(self):
        check_numbers(self)
        check_not_negative(self, "total_daily_ruc")

@dataclass(frozen=True)
class InputGlobalMetaData:
    general_parameters: GeneralParameters
    construction_costs: ConstructionCosts
    daily_road_user_cost_with_vehicular_emissions: DailyRoadUserCost
    maintenance_and_stage_parameters: MaintenanceAndStageParameters

    def __post_init__(self):
        if not self.general_parameters.use_global_road_user_calculations:
            raise ValueError(
                "Global input requires use_global_road_user_calculations=True"
            )

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict):
        general_parameters = build_at(GeneralParameters, data, "general_parameters")

        ruc = "daily_road_user_cost_with_vehicular_emissions"
        if ruc not in data:
            raise ValueError(
                "Global mode (use_global_road_user_calculations=True) requires the "
                f"'{ruc}' block. Set the flag to False to use traffic_and_road_data."
            )
        total_carbon_emission = build_at(TotalCarbonEmission, data, f"{ruc}.total_carbon_emission")
        daily_ruc = build_block(
            DailyRoadUserCost, {**get_value(data, ruc), "total_carbon_emission": total_carbon_emission}, ruc
        )

        return cls(
            general_parameters=general_parameters,
            construction_costs=build_construction(data),
            daily_road_user_cost_with_vehicular_emissions=daily_ruc,
            maintenance_and_stage_parameters=build_maintenance(data)
        )
