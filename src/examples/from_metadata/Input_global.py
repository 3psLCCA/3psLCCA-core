import json
from three_ps_lcca_core.inputs.input_global import (
    InputGlobalMetaData,
    DailyRoadUserCost,
    TotalCarbonEmission,
)

from three_ps_lcca_core.inputs.input import (
    GeneralParameters,
    ConstructionCosts,
    InitialConstruction,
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
    DemolitionDisposal,
)

global_input_object = InputGlobalMetaData(
    general_parameters=GeneralParameters(
        service_life_years=75,
        analysis_period_years=150,
        discount_rate_percent=6.7,
        inflation_rate_percent=5.15,
        interest_rate_percent=7.75,
        investment_ratio=0.5,
        # INR per tonne CO2e (86.40 USD x 88.73 INR/USD); prices all kgCO2e in stage costs
        social_cost_of_carbon_per_tco2e=7666.272,
        construction_period_months=5.2,
        working_days_per_month=26,
        use_global_road_user_calculations=True,
    ),
    construction_costs=ConstructionCosts(
        initial_construction=InitialConstruction(
            cost=12843979.44,  # INR
            # carbon mass, NOT a cost; engine converts: kg / 1000 x social_cost_of_carbon_per_tco2e
            emissions_in_kgCO2e=269418.42,
        ),
        total_scrap_value_after_demolition=2164095.02,  # INR
    ),
    daily_road_user_cost_with_vehicular_emissions=DailyRoadUserCost(
        total_daily_ruc=128618.886,
        total_carbon_emission=TotalCarbonEmission(
            total_emission_kgCO2e=772.24519225
        ),
    ),
    maintenance_and_stage_parameters=MaintenanceAndStageParameters(
        stage_costs=UseStageCost(
            routine=Routine(
                inspection=RoutineInspection(
                    cost_per_inspection=12843.98,
                    interval_in_years=1,
                ),
                maintenance=RoutineMaintenance(
                    cost_per_maintenance=70641.89,
                    kgCO2e_per_maintenance=1481.80,
                    interval_in_years=5,
                ),
            ),
            major=Major(
                inspection=MajorInspection(
                    cost_per_inspection=64219.90,
                    interval_in_years=5,
                ),
                repair=MajorRepair(
                    cost_per_repair=1284397.94,
                    kgCO2e_per_repair=1481.80,
                    interval_in_years=20,
                    duration_in_months=3,
                ),
            ),
            replacement_of_bearings=ReplacementCost(
                cost_per_replacement=584752.44,
                interval_in_years=25,
                duration_in_days=1,
            ),
            replacement_of_expansion_joints=ReplacementCost(
                cost_per_replacement=584752.43,
                interval_in_years=25,
                duration_in_days=1,
            ),
        ),
        end_of_life_stage_costs=EndOfLifeStageCosts(
            demolition_and_disposal=DemolitionDisposal(
                cost_per_demolition=1284397.94,
                kgCO2e_per_demolition=26941.84,
                duration_in_months=1,
            )
        ),
    ),
)


# python -m examples.from_metadata.Input_global
if __name__ == "__main__":
    Input_global = global_input_object.to_dict()
    print(json.dumps(Input_global, indent=4))
