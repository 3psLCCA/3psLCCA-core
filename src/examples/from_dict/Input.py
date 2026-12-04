Input = {
    "general_parameters": {
        "service_life_years": 100,
        "analysis_period_years": 150,
        "discount_rate_percent": 6.7,
        "inflation_rate_percent": 5.15,
        "interest_rate_percent": 7.75,
        "investment_ratio": 0.5,
        "social_cost_of_carbon_per_tco2e": 7666.272,
        "construction_period_months": 0,  # was 18
        "working_days_per_month": 26,
        "use_global_road_user_calculations": False,
    },
    "construction_costs": {
        "initial_construction": {
            "cost": 0,  # was 12843979.44
            "emissions_in_kgCO2e": 0,  # was 269418.42
        },
        "total_scrap_value_after_demolition": 0,  # was 2164095.02
    },
    "traffic_and_road_data": {
        "vehicle_data": {
            "small_cars": {
                "vehicles_per_day": 7271,
                "kgCO2e_per_km": 0.103,
                "accident_share_percent": 12.18,
            },
            "big_cars": {
                "vehicles_per_day": 7269,
                "kgCO2e_per_km": 0.269,
                "accident_share_percent": 11.75,
            },
            "two_wheelers": {
                "vehicles_per_day": 3409,
                "kgCO2e_per_km": 0.0351,
                "accident_share_percent": 74.61,
            },
            "ordinary_buses": {
                "vehicles_per_day": 2,
                "kgCO2e_per_km": 0.45483,
                "accident_share_percent": 0.88,
            },
            "deluxe_buses": {
                "vehicles_per_day": 480,
                "kgCO2e_per_km": 0.60644,
                "accident_share_percent": 0,
            },
            "lcv": {
                "vehicles_per_day": 564,
                "kgCO2e_per_km": 0.307,
                "accident_share_percent": 0,
            },
            "mcv": {
                "vehicles_per_day": 0,
                "kgCO2e_per_km": 0.7375,
                "accident_share_percent": 0,
                "power_weight_ratio": 8,
            },
            "hcv": {
                "vehicles_per_day": 40,
                "kgCO2e_per_km": 0.5928,
                "accident_share_percent": 0.59,
                "power_weight_ratio": 7.22,
            },
        },
        "accident_severity_distribution": {
            "minor_percent": 25.7,
            "major_percent": 61.42,
            "fatal_percent": 12.88,
        },
        "road_and_detour": {
            "alternate_road_lane_type": "2L",
            "carriage_width_in_m": 8,
            "road_roughness_mm_per_km": 2000,
            "road_rise_m_per_km": 0,
            "road_fall_m_per_km": 0,
            "additional_reroute_distance_km": 0.175,
            "additional_travel_time_min": 0.525,
            "crash_rate_accidents_per_million_road_km_per_day": 3385.23,
            "work_zone_multiplier": 1.0,
            "peak_hour_traffic_fraction_per_hour": [0.10, 0.10],
            "hourly_capacity": 1900,
            "force_free_flow_off_peak": True,  # v/c = 1
        },
    },
    "maintenance_and_stage_parameters": {
        "stage_costs": {
            "routine": {
                "inspection": {
                    "cost_per_inspection": 12843.98,
                    "interval_in_years": 1,
                },
                "maintenance": {
                    "cost_per_maintenance": 70641.89,
                    "kgCO2e_per_maintenance": 1481.80,
                    "interval_in_years": 5,
                },
            },
            "major": {
                "inspection": {
                    "cost_per_inspection": 64219.90,
                    "interval_in_years": 5,
                },
                "repair": {
                    "cost_per_repair": 1284397.94,
                    "kgCO2e_per_repair": 1481.80,
                    "interval_in_years": 60,
                    "duration_in_months": 3,
                },
            },
            "replacement_of_bearings": {
                "cost_per_replacement": 584752.44,
                "interval_in_years": 25,
                "duration_in_days": 1,
            },
            "replacement_of_expansion_joints": {
                "cost_per_replacement": 584752.43,
                "interval_in_years": 25,
                "duration_in_days": 1,
            },
        },
        "end_of_life_stage_costs": {
            "demolition_and_disposal": {
                "cost_per_demolition": 0,  # was 1284397.94
                "kgCO2e_per_demolition": 0,  # was 26941.84
                "duration_in_months": 0,  # was 1
            }
        },
    },
}