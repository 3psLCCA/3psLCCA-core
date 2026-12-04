import json
from three_ps_lcca_core.inputs.input import (
    InputMetaData,
    GeneralParameters,
    ConstructionCosts,
    InitialConstruction,
    TrafficAndRoadData,
    VehicleData,
    VehicleMetaData,
    AccidentSeverityDistribution,
    AdditionalInputs,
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

Input_instance = InputMetaData(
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
        use_global_road_user_calculations=False,
    ),
    construction_costs=ConstructionCosts(
        initial_construction=InitialConstruction(
            cost=12843979.44,  # INR
            # carbon mass, NOT a cost; engine converts: kg / 1000 x social_cost_of_carbon_per_tco2e
            emissions_in_kgCO2e=269418.42,
        ),
        total_scrap_value_after_demolition=2164095.02,  # INR
    ),
    traffic_and_road_data=TrafficAndRoadData(
        vehicle_data=VehicleData(
            small_cars=VehicleMetaData(1405, 0.103, 12.18),
            big_cars=VehicleMetaData(5502, 0.269, 11.75),
            two_wheelers=VehicleMetaData(10359, 0.0351, 74.61),
            ordinary_buses=VehicleMetaData(387, 0.45483, 0.88),
            deluxe_buses=VehicleMetaData(394, 0.60644, 0),
            lcv=VehicleMetaData(3068, 0.307, 0),
            hcv=VehicleMetaData(1352, 0.7375, 0.59, power_weight_ratio=8),
            mcv=VehicleMetaData(119, 0.5928, 0, power_weight_ratio=7.22),
        ),
        accident_severity_distribution=AccidentSeverityDistribution(
            minor_percent=25.7,
            major_percent=61.42,
            fatal_percent=12.88,
        ),
        road_and_detour=AdditionalInputs(
            alternate_road_lane_type="2L",
            carriage_width_in_m=8,
            road_roughness_mm_per_km=3000,
            road_rise_m_per_km=2,
            road_fall_m_per_km=2,
            additional_reroute_distance_km=0.2,
            additional_travel_time_min=0.525,
            crash_rate_accidents_per_million_road_km_per_day=3385.23,
            work_zone_multiplier=1.0,
            peak_hour_traffic_fraction_per_hour=[0.10, 0.10, 0.10],
            hourly_capacity=1900,
            force_free_flow_off_peak=True,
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


# python -m examples.from_metadata.Input
if __name__ == "__main__":
    Input = Input_instance.to_dict()
    print(json.dumps(Input, indent=4))
