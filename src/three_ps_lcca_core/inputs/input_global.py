from dataclasses import dataclass, asdict
from typing import Dict

from three_ps_lcca_core.inputs.input import (
    check_numbers,
    GeneralParameters,
    ConstructionCosts,
    MaintenanceAndStageParameters,
    UseStageCost,
    Routine,
    RoutineInspection,
    RoutineMaintenance,
    Major,
    MajorInspection,
    MajorRepair,
    ReplacementCost,
    EndOfLifeStageCosts,
    DemolitionDisposal
)

@dataclass(frozen=True)
class TotalCarbonEmission:
    total_emission_kgCO2e: float

    def __post_init__(self):
        check_numbers(self)
        if self.total_emission_kgCO2e < 0:
            raise ValueError("total_emission_kgCO2e must be >= 0")

@dataclass(frozen=True)
class DailyRoadUserCost:
    total_daily_ruc: float
    total_carbon_emission: TotalCarbonEmission

    def __post_init__(self):
        check_numbers(self)
        if self.total_daily_ruc < 0:
            raise ValueError("total_daily_ruc must be >= 0")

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
        # One place turns a missing key anywhere in the input into a clear error, not a raw KeyError
        try:
            return cls._from_dict(data)
        except KeyError as error:
            raise ValueError(f"Input is missing the required key '{error.args[0]}'") from error

    @classmethod
    def _from_dict(cls, data: Dict):

        general_parameters = GeneralParameters(**data['general_parameters'])

        if 'daily_road_user_cost_with_vehicular_emissions' not in data:
            raise ValueError(
                "Global mode (use_global_road_user_calculations=True) requires the "
                "'daily_road_user_cost_with_vehicular_emissions' block. "
                "Set the flag to False to use traffic_and_road_data."
            )

        daily_ruc = DailyRoadUserCost(
            total_daily_ruc=data['daily_road_user_cost_with_vehicular_emissions']['total_daily_ruc'],
            total_carbon_emission=TotalCarbonEmission(
                **data['daily_road_user_cost_with_vehicular_emissions']['total_carbon_emission']
            )
        )

        maintenance_data = MaintenanceAndStageParameters(
            stage_costs=UseStageCost(
                routine=Routine(
                    inspection=RoutineInspection(
                        **data['maintenance_and_stage_parameters']['stage_costs']['routine']['inspection']
                    ),
                    maintenance=RoutineMaintenance(
                        **data['maintenance_and_stage_parameters']['stage_costs']['routine']['maintenance']
                    )
                ),
                major=Major(
                    inspection=MajorInspection(
                        **data['maintenance_and_stage_parameters']['stage_costs']['major']['inspection']
                    ),
                    repair=MajorRepair(
                        **data['maintenance_and_stage_parameters']['stage_costs']['major']['repair']
                    )
                ),
                replacement_of_bearings=ReplacementCost(
                    **data['maintenance_and_stage_parameters']['stage_costs']['replacement_of_bearings']
                ),
                replacement_of_expansion_joints=ReplacementCost(
                    **data['maintenance_and_stage_parameters']['stage_costs']['replacement_of_expansion_joints']
                ),
            ),
            end_of_life_stage_costs=EndOfLifeStageCosts(
                demolition_and_disposal=DemolitionDisposal(
                    **data['maintenance_and_stage_parameters']['end_of_life_stage_costs']['demolition_and_disposal']
                )
            )
        )

        return cls(
            general_parameters=general_parameters,
            construction_costs=ConstructionCosts.from_dict(data['construction_costs']),
            daily_road_user_cost_with_vehicular_emissions=daily_ruc,
            maintenance_and_stage_parameters=maintenance_data
        )
