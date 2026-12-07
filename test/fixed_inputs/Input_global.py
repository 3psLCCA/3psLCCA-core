Input_global = {
    "general_parameters": {
        "service_life_years": 75,
        "analysis_period_years": 150,
        "discount_rate_percent": 6.7,
        "inflation_rate_percent": 5.15,
        "interest_rate_percent": 7.75,
        "investment_ratio": 0.5,
        # INR per tonne CO2e (86.40 USD x 88.73 INR/USD); prices all kgCO2e in stage costs
        "social_cost_of_carbon_per_tco2e": 7666.272,
        "construction_period_months": 0,  # was 5.2
        "working_days_per_month": 26,
        "use_global_road_user_calculations": True
    },
    "construction_costs": {
        "initial_construction": {
            "cost": 0,  # INR (was 12843979.44)
            # carbon mass, NOT a cost; engine converts: kg / 1000 x social_cost_of_carbon_per_tco2e
            "emissions_in_kgCO2e": 0,  # was 269418.42
        },
        "total_scrap_value_after_demolition": 0,  # was 2164095.02
    },
    "daily_road_user_cost_with_vehicular_emissions": {
        "total_daily_ruc": 128618.886,
        "total_carbon_emission": {
            "total_emission_kgCO2e": 772.24519225,
        },
    },
    "maintenance_and_stage_parameters": {
        "stage_costs": {
            "routine": {
                "inspection": {
                    "cost_per_inspection": 12843.98,
                    "interval_in_years": 1
                },
                "maintenance": {
                    "cost_per_maintenance": 70641.89,
                    "kgCO2e_per_maintenance": 1481.80,
                    "interval_in_years": 5
                }
            },
            "major": {
                "inspection": {
                    "cost_per_inspection": 64219.90,
                    "interval_in_years": 5
                },
                "repair": {
                    "cost_per_repair": 1284397.94,
                    "kgCO2e_per_repair": 1481.80,
                    "interval_in_years": 20,
                    "duration_in_months": 3
                }
            },
            "replacement_of_bearings": {
                "cost_per_replacement": 584752.44,
                "interval_in_years": 25,
                "duration_in_days": 1
            },
            "replacement_of_expansion_joints": {
                "cost_per_replacement": 584752.43,
                "interval_in_years": 25,
                "duration_in_days": 1
            }
        },
        "end_of_life_stage_costs": {
            "demolition_and_disposal": {
                "cost_per_demolition": 0,  # was 1284397.94
                "kgCO2e_per_demolition": 0,  # was 26941.84
                "duration_in_months": 0  # was 1
            }
        }
    },

}