from typing import Dict, Any, Optional
from .utils.present_worth_factor import sum_of_present_worth_factor, demolition_spwi
from ..utils.dump_to_file import dump_to_file

spwi = sum_of_present_worth_factor


class StageCostCalculator:
    def __init__(
        self,
        input_params: Dict[str, Any],
        program_inputs: Dict[str, Any],
        debug: bool = False,
    ):
        self.input_params = input_params
        self.debug = debug

        general = input_params["general"]

        self.service_life = general["service_life_years"]
        self.analysis_period = general["analysis_period_years"]
        self.discount_rate = general["discount_rate_percent"]
        self.inflation_rate = general["inflation_rate_percent"]

        self.initial_construction_cost = program_inputs["initial_construction_cost"]
        self.initial_carbon_cost = program_inputs["initial_carbon_emissions_cost"]
        self.cost_of_super_structure = program_inputs[
            "superstructure_construction_cost"
        ]
        self.total_scrap_cost = program_inputs["total_scrap_value"]
        # Road user cost inputs
        self.daily_road_user_cost_with_vehicular_emissions = program_inputs.get(
            "daily_road_user_cost_with_vehicular_emissions"
        )
        self.days_per_month = general.get("days_per_month")
        self.construction_period_in_yrs = general["construction_period_months"] / 12

    # ██████╗ ██████╗ ███████╗███████╗███████╗███╗   ██╗████████╗    ██╗    ██╗ ██████╗ ██████╗ ████████╗██╗  ██╗    ███████╗ █████╗  ██████╗████████╗ ██████╗ ██████╗
    # ██╔══██╗██╔══██╗██╔════╝██╔════╝██╔════╝████╗  ██║╚══██╔══╝    ██║    ██║██╔═══██╗██╔══██╗╚══██╔══╝██║  ██║    ██╔════╝██╔══██╗██╔════╝╚══██╔══╝██╔═══██╗██╔══██╗
    # ██████╔╝██████╔╝█████╗  ███████╗█████╗  ██╔██╗ ██║   ██║       ██║ █╗ ██║██║   ██║██████╔╝   ██║   ███████║    █████╗  ███████║██║        ██║   ██║   ██║██████╔╝
    # ██╔═══╝ ██╔══██╗██╔══╝  ╚════██║██╔══╝  ██║╚██╗██║   ██║       ██║███╗██║██║   ██║██╔══██╗   ██║   ██╔══██║    ██╔══╝  ██╔══██║██║        ██║   ██║   ██║██╔══██╗
    # ██║     ██║  ██║███████╗███████║███████╗██║ ╚████║   ██║       ╚███╔███╔╝╚██████╔╝██║  ██║   ██║   ██║  ██║    ██║     ██║  ██║╚██████╗   ██║   ╚██████╔╝██║  ██║
    # ╚═╝     ╚═╝  ╚═╝╚══════╝╚══════╝╚══════╝╚═╝  ╚═══╝   ╚═╝        ╚══╝╚══╝  ╚═════╝ ╚═╝  ╚═╝   ╚═╝   ╚═╝  ╚═╝    ╚═╝     ╚═╝  ╚═╝ ╚═════╝   ╚═╝    ╚═════╝ ╚═╝  ╚═╝

    def _sum_of_present_worth_factor(self, interval_years: int) -> Dict[str, Any]:
        result = spwi(
            inflation_rate=self.inflation_rate,
            discount_rate=self.discount_rate,
            analysis_period=self.analysis_period,
            interval=interval_years,
            service_life=self.service_life,
            construction_period=self.construction_period_in_yrs,
            demolition_duration=self._demolition_duration_in_yrs(),
            debug=self.debug,
        )

        return {
            "value": result["total"],
            "debug": result if self.debug else None,
        }

    def _demolition_spwi(self) -> Dict[str, Any]:
        result = demolition_spwi(
            inflation_rate=self.inflation_rate,
            discount_rate=self.discount_rate,
            analysis_period=self.analysis_period,
            service_life=self.service_life,
            construction_period=self.construction_period_in_yrs,
            demolition_duration_years=self._demolition_duration_in_yrs(),
            debug=self.debug,
        )

        return {
            "values": result,
            "debug": result if self.debug else None,
        }

    def _demolition_duration_in_yrs(self) -> float:
        return (
            self.input_params["end_of_life_stage_costs"]["demolition_and_disposal"][
                "duration_for_demolition_and_disposal_in_months"
            ]
            / 12
        )

    # ██████╗  ██████╗  █████╗ ██████╗     ██╗   ██╗███████╗███████╗██████╗      ██████╗ ██████╗ ███████╗████████╗
    # ██╔══██╗██╔═══██╗██╔══██╗██╔══██╗    ██║   ██║██╔════╝██╔════╝██╔══██╗    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝
    # ██████╔╝██║   ██║███████║██║  ██║    ██║   ██║███████╗█████╗  ██████╔╝    ██║     ██║   ██║███████╗   ██║
    # ██╔══██╗██║   ██║██╔══██║██║  ██║    ██║   ██║╚════██║██╔══╝  ██╔══██╗    ██║     ██║   ██║╚════██║   ██║
    # ██║  ██║╚██████╔╝██║  ██║██████╔╝    ╚██████╔╝███████║███████╗██║  ██║    ╚██████╗╚██████╔╝███████║   ██║
    # ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═════╝      ╚═════╝ ╚══════╝╚══════╝╚═╝  ╚═╝     ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝

    def _road_user_cost_and_carbon_emissions_cost(
        self,
        duration_days: float | int | None  = None,
        spwf: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Computes total Road User Cost (RUC) and Carbon Emission cost.
        Uses `total_daily_ruc` from self.daily_road_user_cost_with_vehicular_emissions to avoid recalculation.
        """

        # Extract daily total RUC
        try:
            # type: ignore
            daily_ruc = self.daily_road_user_cost_with_vehicular_emissions[
                "total_daily_ruc"
            ]
            # type: ignore
            emission_kg_per_km = self.daily_road_user_cost_with_vehicular_emissions[
                "total_carbon_emission"
            ]["total_emission_kgCO2e"]
        except KeyError as exc:
            raise ValueError(
                f"Missing required road user cost data key: {exc}"
            ) from exc

        # Total RUC for project duration
        total_ruc = daily_ruc * duration_days

        # Carbon cost
        try:
            scc = (
                self.input_params["general"]["social_cost_of_carbon_per_mtco2e"] / 1000
            )
            conv_rate = self.input_params["general"]["currency_conversion"]
        except KeyError as exc:
            raise ValueError(f"Missing required input parameter: {exc}") from exc

        total_emission_cost = emission_kg_per_km * duration_days * scc * conv_rate

        # Apply Present Worth Factor (SPWF) if given
        if spwf is not None:
            total_ruc *= spwf
            total_emission_cost *= spwf

        # Construct debug info
        debug_info = (
            {
                "daily_ruc": round(daily_ruc, 2),
                "duration_days": duration_days,
                "spwf_applied": spwf,
            }
            if getattr(self, "debug", False)
            else {}
        )

        # Return results
        return {
            "ruc_cost": round(total_ruc, 2),
            "vehicular_emission_cost": round(total_emission_cost, 2),
            "combined_social_cost": round(total_ruc + total_emission_cost, 2),
            "debug": debug_info,
        }

    # ████████╗██╗███╗   ███╗███████╗     ██████╗ ██████╗ ███████╗████████╗    ██╗      ██████╗  █████╗ ███╗   ██╗
    # ╚══██╔══╝██║████╗ ████║██╔════╝    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝    ██║     ██╔═══██╗██╔══██╗████╗  ██║
    #    ██║   ██║██╔████╔██║█████╗      ██║     ██║   ██║███████╗   ██║       ██║     ██║   ██║███████║██╔██╗ ██║
    #    ██║   ██║██║╚██╔╝██║██╔══╝      ██║     ██║   ██║╚════██║   ██║       ██║     ██║   ██║██╔══██║██║╚██╗██║
    #    ██║   ██║██║ ╚═╝ ██║███████╗    ╚██████╗╚██████╔╝███████║   ██║       ███████╗╚██████╔╝██║  ██║██║ ╚████║
    #    ╚═╝   ╚═╝╚═╝     ╚═╝╚══════╝     ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝       ╚══════╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═══╝

    def time_cost_loan(self, spwi=1):
        interest_rate = self.input_params["general"]["interest_rate_percent"] / 100
        time_for_construction_years = (
            self.input_params["general"]["construction_period_months"] / 12
        )
        investment_ratio = self.input_params["general"]["investment_ratio"]
        time_cost_of_loan = (
            self.initial_construction_cost
            * interest_rate
            * time_for_construction_years
            * investment_ratio
            * spwi
        )

        if self.debug:
            breakdown = {
                "formulae": {
                    "time_cost_of_loan": "initial_cost_of_construction x interest_rate x time_for_construction_years x investment_ratio x sum_of_present_worth_factor",
                },
                "inputs": {
                    "initial_cost_of_construction": self.initial_construction_cost,
                    "interest_rate": interest_rate,
                    "time_for_construction_years": time_for_construction_years,
                    "investment_ratio": investment_ratio,
                    "sum_of_present_worth_factor": spwi,
                },
                "computed_values": {
                    "time_cost_of_loan": time_cost_of_loan,
                },
            }
        return {
            "total_time_cost_of_loan": time_cost_of_loan,
            "breakdown": breakdown if self.debug else None,
        }

    #  ██████╗ ██████╗ ███╗   ██╗███████╗████████╗██████╗ ██╗   ██╗ ██████╗████████╗██╗ ██████╗ ███╗   ██╗     ██████╗ ██████╗ ███████╗████████╗███████╗
    # ██╔════╝██╔═══██╗████╗  ██║██╔════╝╚══██╔══╝██╔══██╗██║   ██║██╔════╝╚══██╔══╝██║██╔═══██╗████╗  ██║    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝██╔════╝
    # ██║     ██║   ██║██╔██╗ ██║███████╗   ██║   ██████╔╝██║   ██║██║        ██║   ██║██║   ██║██╔██╗ ██║    ██║     ██║   ██║███████╗   ██║   ███████╗
    # ██║     ██║   ██║██║╚██╗██║╚════██║   ██║   ██╔══██╗██║   ██║██║        ██║   ██║██║   ██║██║╚██╗██║    ██║     ██║   ██║╚════██║   ██║   ╚════██║
    # ╚██████╗╚██████╔╝██║ ╚████║███████║   ██║   ██║  ██║╚██████╔╝╚██████╗   ██║   ██║╚██████╔╝██║ ╚████║    ╚██████╗╚██████╔╝███████║   ██║   ███████║
    #  ╚═════╝ ╚═════╝ ╚═╝  ╚═══╝╚══════╝   ╚═╝   ╚═╝  ╚═╝ ╚═════╝  ╚═════╝   ╚═╝   ╚═╝ ╚═════╝ ╚═╝  ╚═══╝     ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝   ╚══════╝

    # ██╗    ██╗██╗████████╗██╗  ██╗     ██████╗ █████╗ ██████╗ ██████╗  ██████╗ ███╗   ██╗    ███████╗███╗   ███╗██╗███████╗███████╗██╗ ██████╗ ███╗   ██╗███████╗
    # ██║    ██║██║╚══██╔══╝██║  ██║    ██╔════╝██╔══██╗██╔══██╗██╔══██╗██╔═══██╗████╗  ██║    ██╔════╝████╗ ████║██║██╔════╝██╔════╝██║██╔═══██╗████╗  ██║██╔════╝
    # ██║ █╗ ██║██║   ██║   ███████║    ██║     ███████║██████╔╝██████╔╝██║   ██║██╔██╗ ██║    █████╗  ██╔████╔██║██║███████╗███████╗██║██║   ██║██╔██╗ ██║███████╗
    # ██║███╗██║██║   ██║   ██╔══██║    ██║     ██╔══██║██╔══██╗██╔══██╗██║   ██║██║╚██╗██║    ██╔══╝  ██║╚██╔╝██║██║╚════██║╚════██║██║██║   ██║██║╚██╗██║╚════██║
    # ╚███╔███╔╝██║   ██║   ██║  ██║    ╚██████╗██║  ██║██║  ██║██████╔╝╚██████╔╝██║ ╚████║    ███████╗██║ ╚═╝ ██║██║███████║███████║██║╚██████╔╝██║ ╚████║███████║
    #  ╚══╝╚══╝ ╚═╝   ╚═╝   ╚═╝  ╚═╝     ╚═════╝╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝  ╚═════╝ ╚═╝  ╚═══╝    ╚══════╝╚═╝     ╚═╝╚═╝╚══════╝╚══════╝╚═╝ ╚═════╝ ╚═╝  ╚═══╝╚══════╝

    def construction_costs(self, duration, spwi=1) -> Dict[str, Any]:
        initial_cost = self.initial_construction_cost * spwi
        carbon_cost = self.initial_carbon_cost * spwi
        construction_road_user_cost_data = (
            self._road_user_cost_and_carbon_emissions_cost(
                duration_days=duration, spwf=spwi
            )
        )

        if self.debug:
            breakdown = {
                "formulae": {
                    "present_value_of_construction_costs": "initial_cost_of_construction x sum_of_present_worth_factor",
                    "present_value_of_carbon_costs": "cost_of_initial_carbon_emissions_in x sum_of_present_worth_factor",
                },
                "inputs": {
                    "initial_cost_of_construction": self.initial_construction_cost,
                    "cost_of_initial_carbon_emissions_in": self.initial_carbon_cost,
                    "sum_of_present_worth_factor": spwi,
                    "duration": duration,
                },
                "computed_values": {
                    "present_value_of_construction_costs": initial_cost,
                    "present_value_of_carbon_costs": carbon_cost,
                    "construction_road_user_cost": construction_road_user_cost_data[
                        "ruc_cost"
                    ],
                    "construction_vehicular_emission_cost": construction_road_user_cost_data[
                        "vehicular_emission_cost"
                    ],
                    "construction_road_user_cost_breakdown": construction_road_user_cost_data[
                        "debug"
                    ],
                    "construction_vehicular_emission_cost_breakdown": construction_road_user_cost_data[
                        "debug"
                    ],
                },
            }
        return {
            "total_construction_costs": initial_cost,
            "total_carbon_costs": carbon_cost,
            "construction_road_user_cost": construction_road_user_cost_data["ruc_cost"],
            "construction_vehicular_emission_cost": construction_road_user_cost_data[
                "vehicular_emission_cost"
            ],
            "breakdown": breakdown if self.debug else None,
        }

    # ██████╗  ██████╗ ██╗   ██╗████████╗██╗███╗   ██╗███████╗    ██╗███╗   ██╗███████╗██████╗ ███████╗ ██████╗████████╗██╗ ██████╗ ███╗   ██╗     ██████╗ ██████╗ ███████╗████████╗
    # ██╔══██╗██╔═══██╗██║   ██║╚══██╔══╝██║████╗  ██║██╔════╝    ██║████╗  ██║██╔════╝██╔══██╗██╔════╝██╔════╝╚══██╔══╝██║██╔═══██╗████╗  ██║    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝
    # ██████╔╝██║   ██║██║   ██║   ██║   ██║██╔██╗ ██║█████╗      ██║██╔██╗ ██║███████╗██████╔╝█████╗  ██║        ██║   ██║██║   ██║██╔██╗ ██║    ██║     ██║   ██║███████╗   ██║
    # ██╔══██╗██║   ██║██║   ██║   ██║   ██║██║╚██╗██║██╔══╝      ██║██║╚██╗██║╚════██║██╔═══╝ ██╔══╝  ██║        ██║   ██║██║   ██║██║╚██╗██║    ██║     ██║   ██║╚════██║   ██║
    # ██║  ██║╚██████╔╝╚██████╔╝   ██║   ██║██║ ╚████║███████╗    ██║██║ ╚████║███████║██║     ███████╗╚██████╗   ██║   ██║╚██████╔╝██║ ╚████║    ╚██████╗╚██████╔╝███████║   ██║
    # ╚═╝  ╚═╝ ╚═════╝  ╚═════╝    ╚═╝   ╚═╝╚═╝  ╚═══╝╚══════╝    ╚═╝╚═╝  ╚═══╝╚══════╝╚═╝     ╚══════╝ ╚═════╝   ╚═╝   ╚═╝ ╚═════╝ ╚═╝  ╚═══╝     ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝

    def _routine_inspection_costs(self) -> Dict[str, Any]:
        routine = self.input_params["use_stage_cost"]["routine"]["inspection"]

        percentage = routine["percentage_of_initial_construction_cost_per_year"]
        interval = routine["interval_in_years"]

        pwf = self._sum_of_present_worth_factor(interval)
        present_worth_factor = pwf["value"]

        routine_cost_per_year = self.initial_construction_cost * percentage / 100

        total_cost = routine_cost_per_year * present_worth_factor

        if self.debug:
            breakdown = {
                "formulae": {
                    "routine_inspection_cost_per_year": "initial_cost_of_construction x percentage_of_initial_construction_cost_per_year / 100",
                    "present_value_of_routine_inspection_costs": "routine_inspection_cost_per_year x present_worth_factor",
                },
                "inputs": {
                    "initial_cost_of_construction": self.initial_construction_cost,
                    "percentage_of_initial_construction_cost_per_year": percentage,
                    "interval_in_years": interval,
                },
                "computed_values": {
                    "routine_inspection_cost_per_year": routine_cost_per_year,
                    "sum_of_present_worth_factor": present_worth_factor,
                },
                "sum_of_present_worth_factor_breakdown": pwf["debug"],
                "total_routine_inspection_costs": total_cost,
            }

        return {
            "breakdown": breakdown if self.debug else None,
            "total": total_cost,
        }

    # ██████╗ ███████╗██████╗ ██╗ ██████╗ ██████╗ ██╗ ██████╗    ███╗   ███╗ █████╗ ██╗███╗   ██╗████████╗███████╗███╗   ██╗ █████╗ ███╗   ██╗ ██████╗███████╗
    # ██╔══██╗██╔════╝██╔══██╗██║██╔═══██╗██╔══██╗██║██╔════╝    ████╗ ████║██╔══██╗██║████╗  ██║╚══██╔══╝██╔════╝████╗  ██║██╔══██╗████╗  ██║██╔════╝██╔════╝
    # ██████╔╝█████╗  ██████╔╝██║██║   ██║██║  ██║██║██║         ██╔████╔██║███████║██║██╔██╗ ██║   ██║   █████╗  ██╔██╗ ██║███████║██╔██╗ ██║██║     █████╗
    # ██╔═══╝ ██╔══╝  ██╔══██╗██║██║   ██║██║  ██║██║██║         ██║╚██╔╝██║██╔══██║██║██║╚██╗██║   ██║   ██╔══╝  ██║╚██╗██║██╔══██║██║╚██╗██║██║     ██╔══╝
    # ██║     ███████╗██║  ██║██║╚██████╔╝██████╔╝██║╚██████╗    ██║ ╚═╝ ██║██║  ██║██║██║ ╚████║   ██║   ███████╗██║ ╚████║██║  ██║██║ ╚████║╚██████╗███████╗
    # ╚═╝     ╚══════╝╚═╝  ╚═╝╚═╝ ╚═════╝ ╚═════╝ ╚═╝ ╚═════╝    ╚═╝     ╚═╝╚═╝  ╚═╝╚═╝╚═╝  ╚═══╝   ╚═╝   ╚══════╝╚═╝  ╚═══╝╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝╚══════╝

    #  █████╗ ███╗   ██╗██████╗      ██████╗ █████╗ ██████╗ ██████╗  ██████╗ ███╗   ██╗     ██████╗ ██████╗ ███████╗████████╗███████╗
    # ██╔══██╗████╗  ██║██╔══██╗    ██╔════╝██╔══██╗██╔══██╗██╔══██╗██╔═══██╗████╗  ██║    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝██╔════╝
    # ███████║██╔██╗ ██║██║  ██║    ██║     ███████║██████╔╝██████╔╝██║   ██║██╔██╗ ██║    ██║     ██║   ██║███████╗   ██║   ███████╗
    # ██╔══██║██║╚██╗██║██║  ██║    ██║     ██╔══██║██╔══██╗██╔══██╗██║   ██║██║╚██╗██║    ██║     ██║   ██║╚════██║   ██║   ╚════██║
    # ██║  ██║██║ ╚████║██████╔╝    ╚██████╗██║  ██║██║  ██║██████╔╝╚██████╔╝██║ ╚████║    ╚██████╗╚██████╔╝███████║   ██║   ███████║
    # ╚═╝  ╚═╝╚═╝  ╚═══╝╚═════╝      ╚═════╝╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝  ╚═════╝ ╚═╝  ╚═══╝     ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝   ╚══════╝

    def _periodic_maintenance_and_carbon_costs(self) -> Dict[str, Any]:
        routine = self.input_params["use_stage_cost"]["routine"]["maintenance"]

        percentage = routine["percentage_of_initial_construction_cost_per_year"]
        carbon_percentage = routine["percentage_of_initial_carbon_emission_cost"]
        interval = routine["interval_in_years"]

        spwf = self._sum_of_present_worth_factor(interval)

        routine_cost_per_year = self.initial_construction_cost * percentage / 100

        routine_carbon_cost_per_year = (
            self.initial_carbon_cost * carbon_percentage / 100
        )

        total_cost = routine_cost_per_year * spwf["value"]
        total_carbon_cost = routine_carbon_cost_per_year * spwf["value"]

        if self.debug:
            breakdown = {
                "formulae": {
                    "routine_maintenance_cost_per_year": "initial_cost_of_construction x percentage_of_initial_construction_cost_per_year / 100",
                    "routine_carbon_cost_per_year": "cost_of_initial_carbon_emissions_in x percentage_of_initial_cabron_emission_cost / 100",
                    "present_value_of_routine_maintenance_costs": "routine_maintenance_cost_per_year x present_worth_factor",
                    "present_value_of_routine_carbon_costs": "routine_carbon_cost_per_year x present_worth_factor",
                },
                "inputs": {
                    "initial_cost_of_construction": self.initial_construction_cost,
                    "cost_of_initial_carbon_emissions_in": self.initial_carbon_cost,
                    "percentage_of_initial_construction_cost_per_year": percentage,
                    "percentage_of_initial_cabron_emission_cost": carbon_percentage,
                    "interval_in_years": interval,
                },
                "computed_values": {
                    "routine_maintenance_cost_per_year": routine_cost_per_year,
                    "routine_carbon_cost_per_year": routine_carbon_cost_per_year,
                    "sum_of_present_worth_factor": spwf["value"],
                },
                "sum_of_present_worth_factor_breakdown": spwf["debug"],
                "total_routine_maintenance_costs": total_cost,
                "total_routine_carbon_costs": total_carbon_cost,
            }

        return {
            "breakdown": breakdown if self.debug else None,
            "total_maintenance_costs": total_cost,
            "total_carbon_costs": total_carbon_cost,
        }

    # ███╗   ███╗ █████╗      ██╗ ██████╗ ██████╗     ██╗███╗   ██╗███████╗██████╗ ███████╗ ██████╗████████╗██╗ ██████╗ ███╗   ██╗     ██████╗ ██████╗ ███████╗████████╗███████╗
    # ████╗ ████║██╔══██╗     ██║██╔═══██╗██╔══██╗    ██║████╗  ██║██╔════╝██╔══██╗██╔════╝██╔════╝╚══██╔══╝██║██╔═══██╗████╗  ██║    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝██╔════╝
    # ██╔████╔██║███████║     ██║██║   ██║██████╔╝    ██║██╔██╗ ██║███████╗██████╔╝█████╗  ██║        ██║   ██║██║   ██║██╔██╗ ██║    ██║     ██║   ██║███████╗   ██║   ███████╗
    # ██║╚██╔╝██║██╔══██║██   ██║██║   ██║██╔══██╗    ██║██║╚██╗██║╚════██║██╔═══╝ ██╔══╝  ██║        ██║   ██║██║   ██║██║╚██╗██║    ██║     ██║   ██║╚════██║   ██║   ╚════██║
    # ██║ ╚═╝ ██║██║  ██║╚█████╔╝╚██████╔╝██║  ██║    ██║██║ ╚████║███████║██║     ███████╗╚██████╗   ██║   ██║╚██████╔╝██║ ╚████║    ╚██████╗╚██████╔╝███████║   ██║   ███████║
    # ╚═╝     ╚═╝╚═╝  ╚═╝ ╚════╝  ╚═════╝ ╚═╝  ╚═╝    ╚═╝╚═╝  ╚═══╝╚══════╝╚═╝     ╚══════╝ ╚═════╝   ╚═╝   ╚═╝ ╚═════╝ ╚═╝  ╚═══╝     ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝   ╚══════╝

    def _major_inspection_costs(self):
        """
        This method calculates the major inspection costs during the use stage of a project.
        Returns:
            dict: A dictionary containing the breakdown of major inspection costs and the total major inspection costs.
            items include:
                - breakdown: A detailed breakdown of the calculation steps, inputs, and computed values.
                - total_major_inspection_costs: The total major inspection costs calculated.

        """
        major_inspection = self.input_params["use_stage_cost"]["major"]["inspection"]
        inspection_percentage = major_inspection[
            "percentage_of_initial_construction_cost"
        ]
        inspection_interval = major_inspection[
            "interval_for_repair_and_rehabitation_in_years"
        ]
        inspection_spwf = self._sum_of_present_worth_factor(inspection_interval)

        inspection_cost = self.initial_construction_cost * inspection_percentage / 100
        total_inspection_cost = inspection_cost * inspection_spwf["value"]

        if self.debug:
            breakdown = {
                "formulae": {
                    "major_inspection_cost": "initial_cost_of_construction x percentage_of_initial_construction_cost / 100",
                    "present_value_of_major_inspection_costs": "major_inspection_cost x present_worth_factor",
                },
                "inputs": {
                    "initial_cost_of_construction": self.initial_construction_cost,
                    "percentage_of_initial_construction_cost_for_inspection": inspection_percentage,
                    "interval_for_repair_and_rehabitation_in_years_for_inspection": inspection_interval,
                },
                "computed_values": {
                    "major_inspection_cost": inspection_cost,
                    "sum_of_present_worth_factor_for_inspection": inspection_spwf[
                        "value"
                    ],
                },
                "major_inspection_present_worth_factor_breakdown": inspection_spwf[
                    "debug"
                ],
            }

        return {
            "breakdown": breakdown if self.debug else None,
            "total_major_inspection_costs": total_inspection_cost,
        }

    # ███╗   ███╗ █████╗      ██╗ ██████╗ ██████╗     ██████╗ ███████╗██████╗  █████╗ ██╗██████╗      ██████╗ ██████╗ ███████╗████████╗     ██████╗ ██████╗ ███╗   ███╗██████╗  ██████╗ ███╗   ██╗███████╗███╗   ██╗████████╗███████╗
    # ████╗ ████║██╔══██╗     ██║██╔═══██╗██╔══██╗    ██╔══██╗██╔════╝██╔══██╗██╔══██╗██║██╔══██╗    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝    ██╔════╝██╔═══██╗████╗ ████║██╔══██╗██╔═══██╗████╗  ██║██╔════╝████╗  ██║╚══██╔══╝██╔════╝
    # ██╔████╔██║███████║     ██║██║   ██║██████╔╝    ██████╔╝█████╗  ██████╔╝███████║██║██████╔╝    ██║     ██║   ██║███████╗   ██║       ██║     ██║   ██║██╔████╔██║██████╔╝██║   ██║██╔██╗ ██║█████╗  ██╔██╗ ██║   ██║   ███████╗
    # ██║╚██╔╝██║██╔══██║██   ██║██║   ██║██╔══██╗    ██╔══██╗██╔══╝  ██╔═══╝ ██╔══██║██║██╔══██╗    ██║     ██║   ██║╚════██║   ██║       ██║     ██║   ██║██║╚██╔╝██║██╔═══╝ ██║   ██║██║╚██╗██║██╔══╝  ██║╚██╗██║   ██║   ╚════██║
    # ██║ ╚═╝ ██║██║  ██║╚█████╔╝╚██████╔╝██║  ██║    ██║  ██║███████╗██║     ██║  ██║██║██║  ██║    ╚██████╗╚██████╔╝███████║   ██║       ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║     ╚██████╔╝██║ ╚████║███████╗██║ ╚████║   ██║   ███████║
    # ╚═╝     ╚═╝╚═╝  ╚═╝ ╚════╝  ╚═════╝ ╚═╝  ╚═╝    ╚═╝  ╚═╝╚══════╝╚═╝     ╚═╝  ╚═╝╚═╝╚═╝  ╚═╝     ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝        ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝      ╚═════╝ ╚═╝  ╚═══╝╚══════╝╚═╝  ╚═══╝   ╚═╝   ╚══════╝
    # Major repair cost breakdown including economic and environmental components

    def _major_repair_cost_breakdown(self) -> Dict[str, Any]:
        """
        Returns:
            dict: Breakdown of major repair costs including:
                - repair cost
                - carbon cost
                - road user cost
                - vehicular emission cost
        """

        major_repair = self.input_params["use_stage_cost"]["major"]["repair"]
        repair_percentage = major_repair["percentage_of_initial_construction_cost"]
        repair_carbon_percentage = major_repair[
            "percentage_of_initial_carbon_emission_cost"
        ]
        repair_interval = major_repair["interval_for_repair_and_rehabitation_in_years"]
        repair_duration_months = major_repair["repairs_duration_months"]

        repair_spwf = self._sum_of_present_worth_factor(repair_interval)

        repair_cost = self.initial_construction_cost * repair_percentage / 100

        repair_carbon_cost = self.initial_carbon_cost * repair_carbon_percentage / 100

        disruption_days = (
            repair_duration_months * self.input_params["general"]["days_per_month"]
        )

        road_user_cost_data = self._road_user_cost_and_carbon_emissions_cost(
            duration_days=disruption_days, spwf=repair_spwf["value"]
        )
        road_user_cost = road_user_cost_data["ruc_cost"]
        vehicular_emission_cost = road_user_cost_data["vehicular_emission_cost"]

        total_repair_cost = repair_cost * repair_spwf["value"]
        total_repair_carbon_cost = repair_carbon_cost * repair_spwf["value"]

        if self.debug:
            breakdown = {
                "formulae": {
                    "major_repair_cost": "initial_cost_of_construction x percentage_of_initial_construction_cost / 100",
                    "major_repair_carbon_cost": "cost_of_initial_carbon_emissions_in x percentage_of_initial_carbon_emission_cost / 100",
                    "present_value_of_major_repair_costs": "major_repair_cost x present_worth_factor",
                    "present_value_of_major_repair_carbon_costs": "major_repair_carbon_cost x present_worth_factor",
                    "road_user_cost": "calculated based on disruption duration and daily road user cost",
                    "vehicular_emission_cost": "calculated based on disruption duration and daily vehicular emission cost",
                },
                "inputs": {
                    "initial_cost_of_construction": self.initial_construction_cost,
                    "cost_of_initial_carbon_emissions_in": self.initial_carbon_cost,
                    "percentage_of_initial_construction_cost_for_repair": repair_percentage,
                    "percentage_of_initial_carbon_emission_cost": repair_carbon_percentage,
                    "interval_for_repair_and_rehabitation_in_years_for_repair": repair_interval,
                    "repairs_duration_months": repair_duration_months,
                    "disruption_days": disruption_days,
                },
                "computed_values": {
                    "major_repair_cost": repair_cost,
                    "major_repair_carbon_cost": repair_carbon_cost,
                    "sum_of_present_worth_factor_for_repair": repair_spwf["value"],
                    "road_user_cost": road_user_cost,
                    "vehicular_emission_cost": vehicular_emission_cost,
                },
                "major_repair_present_worth_factor_breakdown": repair_spwf["debug"],
                "road_user_cost_breakdown": road_user_cost_data["debug"],
                "sum_of_present_worth_factor_breakdown": repair_spwf["debug"],
            }

        return {
            "breakdown": breakdown if self.debug else None,
            "total_major_repair_costs": total_repair_cost,
            "total_major_repair_carbon_costs": total_repair_carbon_cost,
            "total_major_repair_road_user_costs": road_user_cost,
            "total_major_repair_vehicular_emission_costs": vehicular_emission_cost,
        }

    # ██████╗ ███████╗██████╗ ██╗      █████╗  ██████╗███████╗███╗   ███╗███████╗███╗   ██╗████████╗     ██████╗ ██████╗ ███████╗████████╗███████╗    ███████╗ ██████╗ ██████╗
    # ██╔══██╗██╔════╝██╔══██╗██║     ██╔══██╗██╔════╝██╔════╝████╗ ████║██╔════╝████╗  ██║╚══██╔══╝    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝██╔════╝    ██╔════╝██╔═══██╗██╔══██╗
    # ██████╔╝█████╗  ██████╔╝██║     ███████║██║     █████╗  ██╔████╔██║█████╗  ██╔██╗ ██║   ██║       ██║     ██║   ██║███████╗   ██║   ███████╗    █████╗  ██║   ██║██████╔╝
    # ██╔══██╗██╔══╝  ██╔═══╝ ██║     ██╔══██║██║     ██╔══╝  ██║╚██╔╝██║██╔══╝  ██║╚██╗██║   ██║       ██║     ██║   ██║╚════██║   ██║   ╚════██║    ██╔══╝  ██║   ██║██╔══██╗
    # ██║  ██║███████╗██║     ███████╗██║  ██║╚██████╗███████╗██║ ╚═╝ ██║███████╗██║ ╚████║   ██║       ╚██████╗╚██████╔╝███████║   ██║   ███████║    ██║     ╚██████╔╝██║  ██║
    # ╚═╝  ╚═╝╚══════╝╚═╝     ╚══════╝╚═╝  ╚═╝ ╚═════╝╚══════╝╚═╝     ╚═╝╚══════╝╚═╝  ╚═══╝   ╚═╝        ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝   ╚══════╝    ╚═╝      ╚═════╝ ╚═╝  ╚═╝

    # ██████╗ ███████╗ █████╗ ██████╗ ██╗███╗   ██╗ ██████╗      █████╗ ███╗   ██╗██████╗     ███████╗██╗  ██╗██████╗  █████╗ ███╗   ██╗███████╗██╗ ██████╗ ███╗   ██╗         ██╗ ██████╗ ██╗███╗   ██╗████████╗
    # ██╔══██╗██╔════╝██╔══██╗██╔══██╗██║████╗  ██║██╔════╝     ██╔══██╗████╗  ██║██╔══██╗    ██╔════╝╚██╗██╔╝██╔══██╗██╔══██╗████╗  ██║██╔════╝██║██╔═══██╗████╗  ██║         ██║██╔═══██╗██║████╗  ██║╚══██╔══╝
    # ██████╔╝█████╗  ███████║██████╔╝██║██╔██╗ ██║██║  ███╗    ███████║██╔██╗ ██║██║  ██║    █████╗   ╚███╔╝ ██████╔╝███████║██╔██╗ ██║███████╗██║██║   ██║██╔██╗ ██║         ██║██║   ██║██║██╔██╗ ██║   ██║
    # ██╔══██╗██╔══╝  ██╔══██║██╔══██╗██║██║╚██╗██║██║   ██║    ██╔══██║██║╚██╗██║██║  ██║    ██╔══╝   ██╔██╗ ██╔═══╝ ██╔══██║██║╚██╗██║╚════██║██║██║   ██║██║╚██╗██║    ██   ██║██║   ██║██║██║╚██╗██║   ██║
    # ██████╔╝███████╗██║  ██║██║  ██║██║██║ ╚████║╚██████╔╝    ██║  ██║██║ ╚████║██████╔╝    ███████╗██╔╝ ██╗██║     ██║  ██║██║ ╚████║███████║██║╚██████╔╝██║ ╚████║    ╚█████╔╝╚██████╔╝██║██║ ╚████║   ██║
    # ╚═════╝ ╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝╚═╝  ╚═══╝ ╚═════╝     ╚═╝  ╚═╝╚═╝  ╚═══╝╚═════╝     ╚══════╝╚═╝  ╚═╝╚═╝     ╚═╝  ╚═╝╚═╝  ╚═══╝╚══════╝╚═╝ ╚═════╝ ╚═╝  ╚═══╝     ╚════╝  ╚═════╝ ╚═╝╚═╝  ╚═══╝   ╚═╝

    def _replacement_costs_for_bearing_and_expansion_joint(self) -> Dict[str, Any]:
        """
        This function calculates the replacement costs for bearings and expansion joints,
        including road user costs and vehicular emission costs associated with the replacement process.
        Returns:
            dict: A dictionary containing the breakdown of costs and total costs.
        Features:
            - Calculates replacement costs based on a percentage of the superstructure cost.
            - Computes the sum of present worth factor for the replacement intervals.
            - Estimates road user costs and vehicular emission costs during the replacement duration.
            - if debug mode is enabled, provides a detailed breakdown of the calculations.
        """
        cost_of_super_structure = self.cost_of_super_structure
        percentage_of_super_structure_cost = self.input_params["use_stage_cost"][
            "replacement_costs_for_bearing_and_expansion_joint"
        ]["percentage_of_super_structure_cost"]
        interval_for_replacement_in_years = self.input_params["use_stage_cost"][
            "replacement_costs_for_bearing_and_expansion_joint"
        ]["interval_of_replacement_in_years"]
        duration_of_replacement_in_days = self.input_params["use_stage_cost"][
            "replacement_costs_for_bearing_and_expansion_joint"
        ]["duration_of_replacement_in_days"]
        spwf = self._sum_of_present_worth_factor(interval_for_replacement_in_years)
        replacement_cost = (
            cost_of_super_structure * percentage_of_super_structure_cost
        ) / 100
        total_replacement_cost = replacement_cost * spwf["value"]
        road_user_cost_data = self._road_user_cost_and_carbon_emissions_cost(
            duration_days=duration_of_replacement_in_days, spwf=spwf["value"]
        )
        road_user_cost = road_user_cost_data["ruc_cost"]
        vehicular_emission_cost = road_user_cost_data["vehicular_emission_cost"]

        if self.debug:
            breakdown = {
                "formulae": {
                    "replacement_cost": "cost_of_super_structure x percentage_of_super_structure_cost / 100",
                    "present_value_of_replacement_costs": "replacement_cost x present_worth_factor",
                    "road_user_cost": "calculated based on duration of replacement and daily road user cost",
                    "vehicular_emission_cost": "calculated based on duration of replacement and daily vehicular emission cost",
                },
                "inputs": {
                    "cost_of_super_structure": cost_of_super_structure,
                    "percentage_of_super_structure_cost": percentage_of_super_structure_cost,
                    "interval_for_replacement_in_years": interval_for_replacement_in_years,
                    "duration_of_replacement_in_days": duration_of_replacement_in_days,
                },
                "computed_values": {
                    "replacement_cost": replacement_cost,
                    "sum_of_present_worth_factor_for_replacement": spwf["value"],
                    "road_user_cost": road_user_cost,
                    "vehicular_emission_cost": vehicular_emission_cost,
                },
                "present_worth_factor_breakdown": spwf["debug"],
                "road_user_cost_breakdown": road_user_cost_data["debug"],
            }
        return {
            "breakdown": breakdown if self.debug else None,
            "total_replacement_costs": total_replacement_cost,
            "total_replacement_road_user_costs": road_user_cost,
            "total_replacement_vehicular_emission_costs": vehicular_emission_cost,
        }

    # ██████╗ ███████╗███╗   ███╗ ██████╗ ██╗     ██╗████████╗██╗ ██████╗ ███╗   ██╗     █████╗ ███╗   ██╗██████╗     ██████╗ ██╗███████╗██████╗  ██████╗ ███████╗ █████╗ ██╗
    # ██╔══██╗██╔════╝████╗ ████║██╔═══██╗██║     ██║╚══██╔══╝██║██╔═══██╗████╗  ██║    ██╔══██╗████╗  ██║██╔══██╗    ██╔══██╗██║██╔════╝██╔══██╗██╔═══██╗██╔════╝██╔══██╗██║
    # ██║  ██║█████╗  ██╔████╔██║██║   ██║██║     ██║   ██║   ██║██║   ██║██╔██╗ ██║    ███████║██╔██╗ ██║██║  ██║    ██║  ██║██║███████╗██████╔╝██║   ██║███████╗███████║██║
    # ██║  ██║██╔══╝  ██║╚██╔╝██║██║   ██║██║     ██║   ██║   ██║██║   ██║██║╚██╗██║    ██╔══██║██║╚██╗██║██║  ██║    ██║  ██║██║╚════██║██╔═══╝ ██║   ██║╚════██║██╔══██║██║
    # ██████╔╝███████╗██║ ╚═╝ ██║╚██████╔╝███████╗██║   ██║   ██║╚██████╔╝██║ ╚████║    ██║  ██║██║ ╚████║██████╔╝    ██████╔╝██║███████║██║     ╚██████╔╝███████║██║  ██║███████╗
    # ╚═════╝ ╚══════╝╚═╝     ╚═╝ ╚═════╝ ╚══════╝╚═╝   ╚═╝   ╚═╝ ╚═════╝ ╚═╝  ╚═══╝    ╚═╝  ╚═╝╚═╝  ╚═══╝╚═════╝     ╚═════╝ ╚═╝╚══════╝╚═╝      ╚═════╝ ╚══════╝╚═╝  ╚═╝╚══════╝

    #  ██████╗ ██████╗ ███████╗████████╗███████╗     ██████╗ ██████╗ ███╗   ███╗██████╗  ██████╗ ███╗   ██╗███████╗███╗   ██╗████████╗███████╗
    # ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝██╔════╝    ██╔════╝██╔═══██╗████╗ ████║██╔══██╗██╔═══██╗████╗  ██║██╔════╝████╗  ██║╚══██╔══╝██╔════╝
    # ██║     ██║   ██║███████╗   ██║   ███████╗    ██║     ██║   ██║██╔████╔██║██████╔╝██║   ██║██╔██╗ ██║█████╗  ██╔██╗ ██║   ██║   ███████╗
    # ██║     ██║   ██║╚════██║   ██║   ╚════██║    ██║     ██║   ██║██║╚██╔╝██║██╔═══╝ ██║   ██║██║╚██╗██║██╔══╝  ██║╚██╗██║   ██║   ╚════██║
    # ╚██████╗╚██████╔╝███████║   ██║   ███████║    ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║     ╚██████╔╝██║ ╚████║███████╗██║ ╚████║   ██║   ███████║
    #  ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝   ╚══════╝     ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝      ╚═════╝ ╚═╝  ╚═══╝╚══════╝╚═╝  ╚═══╝   ╚═╝   ╚══════╝

    def _demolition_and_disposal_costs_with_carbon_emissions_of_material(
        self, demolition_spwi=1
    ):
        """
        This method calculates the demolition and disposal costs along with the carbon emissions costs.
        Returns:
            dict: A dictionary containing the total demolition and disposal costs, total demolition and disposal carbon costs
        """
        percentage_of_initial_construction_cost = self.input_params[
            "end_of_life_stage_costs"
        ]["demolition_and_disposal"]["percentage_of_initial_construction_cost"]
        percentage_of_initial_carbon_emission_cost = self.input_params[
            "end_of_life_stage_costs"
        ]["demolition_and_disposal"]["percentage_of_initial_carbon_emission_cost"]
        demolition_cost = (
            self.initial_construction_cost * percentage_of_initial_construction_cost
        ) / 100
        demolition_carbon_cost = (
            self.initial_carbon_cost * percentage_of_initial_carbon_emission_cost
        ) / 100

        if self.debug:
            return {
                "breakdown": {
                    "formulae": {
                        "demolition_cost": "initial_cost_of_construction x percentage_of_initial_construction_cost / 100",
                        "demolition_carbon_cost": "cost_of_initial_carbon_emissions_in x percentage_of_initial_carbon_emission_cost / 100",
                        "cost_of_reconstruction_after_demolition": "initial_cost_of_construction",
                        "present_value_of_demolition_costs": "demolition_cost x demolition_spwi",
                        "present_value_of_demolition_carbon_costs": "demolition_carbon_cost x demolition_spwi",
                        "present_value_of_reconstruction_costs": "initial_cost_of_construction x demolition_spwi",
                    },
                    "inputs": {
                        "initial_cost_of_construction": self.initial_construction_cost,
                        "cost_of_initial_carbon_emissions_in": self.initial_carbon_cost,
                        "percentage_of_initial_construction_cost": percentage_of_initial_construction_cost,
                        "percentage_of_initial_carbon_emission_cost": percentage_of_initial_carbon_emission_cost,
                    },
                    "computed_values": {
                        "demolition_cost": demolition_cost,
                        "demolition_carbon_cost": demolition_carbon_cost,
                        "demolition_spwi": demolition_spwi,
                    },
                },
                "total_demolition_and_disposal_costs": demolition_cost
                * demolition_spwi,
                "total_demolition_and_disposal_carbon_costs": demolition_carbon_cost
                * demolition_spwi,
                "cost_of_reconstruction_after_demolition": self.initial_construction_cost
                * demolition_spwi,
            }

        return {
            "total_demolition_and_disposal_costs": demolition_cost * demolition_spwi,
            "total_demolition_and_disposal_carbon_costs": demolition_carbon_cost
            * demolition_spwi,
            "cost_of_reconstruction_after_demolition": self.initial_construction_cost
            * demolition_spwi,
        }

    def _road_user_and_vehicular_emission_costs_during_demolition(
        self, demolition_spwi=1
    ) -> Dict[str, Any]:
        """
        This method calculates the road user costs and vehicular emission costs during demolition.
        Returns:
            dict: A dictionary containing the total road user costs and total vehicular emission costs during demolition.
        """
        duration_of_demolition_in_days = (
            self.input_params["end_of_life_stage_costs"]["demolition_and_disposal"][
                "duration_for_demolition_and_disposal_in_months"
            ]
            * self.input_params["general"]["days_per_month"]
        )
        demolition_road_user_cost_data = self._road_user_cost_and_carbon_emissions_cost(
            duration_days=duration_of_demolition_in_days,
            spwf=demolition_spwi,
        )

        if self.debug:
            return {
                "demolition_road_user_cost_breakdown": demolition_road_user_cost_data[
                    "debug"
                ],
                "demolition_road_user_cost": demolition_road_user_cost_data["ruc_cost"],
                "demolition_vehicular_emission_cost_breakdown": demolition_road_user_cost_data[
                    "debug"
                ],
                "demolition_vehicular_emission_cost": demolition_road_user_cost_data[
                    "vehicular_emission_cost"
                ],
            }

        return {
            "demolition_road_user_cost": demolition_road_user_cost_data["ruc_cost"],
            "demolition_vehicular_emission_cost": demolition_road_user_cost_data[
                "vehicular_emission_cost"
            ],
        }

    # ██╗███╗   ██╗██╗████████╗██╗ █████╗ ██╗         ███████╗████████╗ █████╗  ██████╗ ███████╗     ██████╗ ██████╗ ███████╗████████╗███████╗
    # ██║████╗  ██║██║╚══██╔══╝██║██╔══██╗██║         ██╔════╝╚══██╔══╝██╔══██╗██╔════╝ ██╔════╝    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝██╔════╝
    # ██║██╔██╗ ██║██║   ██║   ██║███████║██║         ███████╗   ██║   ███████║██║  ███╗█████╗      ██║     ██║   ██║███████╗   ██║   ███████╗
    # ██║██║╚██╗██║██║   ██║   ██║██╔══██║██║         ╚════██║   ██║   ██╔══██║██║   ██║██╔══╝      ██║     ██║   ██║╚════██║   ██║   ╚════██║
    # ██║██║ ╚████║██║   ██║   ██║██║  ██║███████╗    ███████║   ██║   ██║  ██║╚██████╔╝███████╗    ╚██████╗╚██████╔╝███████║   ██║   ███████║
    # ╚═╝╚═╝  ╚═══╝╚═╝   ╚═╝   ╚═╝╚═╝  ╚═╝╚══════╝    ╚══════╝   ╚═╝   ╚═╝  ╚═╝ ╚═════╝ ╚══════╝     ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝   ╚══════╝

    def initial_cost_calculator(self) -> Dict[str, Any]:
        """
        Get the initial cost results.
        Returns:
            dict: A dictionary containing the initial cost results.
        """
        ruc = self._road_user_cost_and_carbon_emissions_cost(
            duration_days=self.construction_period_in_yrs * 12 * self.days_per_month,
            spwf=1,
        )
        time_cost_loan = self.time_cost_loan()
        if self.debug:
            breakdown = {
                "formulae": {
                    "initial_construction_cost": "initial_construction_cost",
                    "initial_material_carbon_emission_cost": "initial_carbon_cost",
                    "initial_road_user_cost": "calculated based on construction duration and daily road user cost",
                    "initial_vehicular_emission_cost": "calculated based on construction duration and daily vehicular emission cost",
                    "time_cost_of_loan": "calculated based on initial construction cost, loan interest rate, and construction period",
                },
                "inputs": {
                    "initial_construction_cost": self.initial_construction_cost,
                    "initial_carbon_cost": self.initial_carbon_cost,
                    "construction_period_in_years": self.construction_period_in_yrs,
                    "days_per_month": self.days_per_month,
                },
                "computed_values": {
                    "initial_road_user_cost": ruc["ruc_cost"],
                    "initial_vehicular_emission_cost": ruc["vehicular_emission_cost"],
                    "time_cost_of_loan": time_cost_loan["total_time_cost_of_loan"],
                },
                "road_user_cost_breakdown": ruc["debug"],
                "total_time_cost_of_loan": time_cost_loan["breakdown"],
            }
            dump_to_file("stage_costs_1-initial_cost_breakdown.json", breakdown)

        return {
            "economic": {
                "initial_construction_cost": self.initial_construction_cost,
                "time_cost_of_loan": time_cost_loan["total_time_cost_of_loan"],
            },
            "environmental": {
                "initial_material_carbon_emission_cost": self.initial_carbon_cost,
                "initial_vehicular_emission_cost": ruc["vehicular_emission_cost"],
            },
            "social": {
                "initial_road_user_cost": ruc["ruc_cost"],
            },
        }

    # ██╗   ██╗███████╗███████╗    ███████╗████████╗ █████╗  ██████╗ ███████╗     ██████╗ ██████╗ ███████╗████████╗     ██████╗ █████╗ ██╗      ██████╗██╗   ██╗██╗      █████╗ ████████╗ ██████╗ ██████╗
    # ██║   ██║██╔════╝██╔════╝    ██╔════╝╚══██╔══╝██╔══██╗██╔════╝ ██╔════╝    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝    ██╔════╝██╔══██╗██║     ██╔════╝██║   ██║██║     ██╔══██╗╚══██╔══╝██╔═══██╗██╔══██╗
    # ██║   ██║███████╗█████╗      ███████╗   ██║   ███████║██║  ███╗█████╗      ██║     ██║   ██║███████╗   ██║       ██║     ███████║██║     ██║     ██║   ██║██║     ███████║   ██║   ██║   ██║██████╔╝
    # ██║   ██║╚════██║██╔══╝      ╚════██║   ██║   ██╔══██║██║   ██║██╔══╝      ██║     ██║   ██║╚════██║   ██║       ██║     ██╔══██║██║     ██║     ██║   ██║██║     ██╔══██║   ██║   ██║   ██║██╔══██╗
    # ╚██████╔╝███████║███████╗    ███████║   ██║   ██║  ██║╚██████╔╝███████╗    ╚██████╗╚██████╔╝███████║   ██║       ╚██████╗██║  ██║███████╗╚██████╗╚██████╔╝███████╗██║  ██║   ██║   ╚██████╔╝██║  ██║
    #  ╚═════╝ ╚══════╝╚══════╝    ╚══════╝   ╚═╝   ╚═╝  ╚═╝ ╚═════╝ ╚══════╝     ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝        ╚═════╝╚═╝  ╚═╝╚══════╝ ╚═════╝ ╚═════╝ ╚══════╝╚═╝  ╚═╝   ╚═╝    ╚═════╝ ╚═╝  ╚═╝

    def use_stage_cost_calculator(self) -> Dict[str, Any]:
        """
        Get the use stage cost results.
        Returns:
            dict: A dictionary containing the use stage cost results.
        """

        routine = self._routine_inspection_costs()
        periodic_maintenance_and_carbon_costs = (
            self._periodic_maintenance_and_carbon_costs()
        )
        major_inspection_costs = self._major_inspection_costs()
        repair_cost_summary = self._major_repair_cost_breakdown()
        replacement_costs_for_bearing_and_expansion_joint = (
            self._replacement_costs_for_bearing_and_expansion_joint()
        )

        if self.debug:
            dump_to_file(
                "stage_costs_2-use_stage_cost_breakdown.json",
                {
                    "routine_inspection_costs": routine,
                    "routine_maintenance_and_carbon_costs": periodic_maintenance_and_carbon_costs,
                    "major_inspection_costs": major_inspection_costs,
                    "major_repair_carbon_and_road_user_costs": repair_cost_summary,
                    "replacement_costs_for_bearing_and_expansion_joint": replacement_costs_for_bearing_and_expansion_joint,
                },
            )

        return {
            "economic": {
                "routine_inspection_costs": routine["total"],
                "periodic_maintenance": periodic_maintenance_and_carbon_costs[
                    "total_maintenance_costs"
                ],
                "major_inspection_costs": major_inspection_costs[
                    "total_major_inspection_costs"
                ],
                "major_repair_cost": repair_cost_summary["total_major_repair_costs"],
                "replacement_costs_for_bearing_and_expansion_joint": replacement_costs_for_bearing_and_expansion_joint[
                    "total_replacement_costs"
                ],
            },
            "environmental": {
                "periodic_carbon_costs": periodic_maintenance_and_carbon_costs[
                    "total_carbon_costs"
                ],
                "major_repair_material_carbon_emission_costs": repair_cost_summary[
                    "total_major_repair_carbon_costs"
                ],
                "major_repair_vehicular_emission_costs": repair_cost_summary[
                    "total_major_repair_vehicular_emission_costs"
                ],
                "vehicular_emission_costs_for_replacement_of_bearing_and_expansion_joint": replacement_costs_for_bearing_and_expansion_joint[
                    "total_replacement_vehicular_emission_costs"
                ],
            },
            "social": {
                "major_repair_road_user_costs": repair_cost_summary[
                    "total_major_repair_road_user_costs"
                ],
                "road_user_costs_for_replacement_of_bearing_and_expansion_joint": replacement_costs_for_bearing_and_expansion_joint[
                    "total_replacement_road_user_costs"
                ],
            },
        }

    # ██████╗ ███████╗ ██████╗ ██████╗ ███╗   ██╗███████╗████████╗██████╗ ██╗   ██╗ ██████╗████████╗██╗ ██████╗ ███╗   ██╗
    # ██╔══██╗██╔════╝██╔════╝██╔═══██╗████╗  ██║██╔════╝╚══██╔══╝██╔══██╗██║   ██║██╔════╝╚══██╔══╝██║██╔═══██╗████╗  ██║
    # ██████╔╝█████╗  ██║     ██║   ██║██╔██╗ ██║███████╗   ██║   ██████╔╝██║   ██║██║        ██║   ██║██║   ██║██╔██╗ ██║
    # ██╔══██╗██╔══╝  ██║     ██║   ██║██║╚██╗██║╚════██║   ██║   ██╔══██╗██║   ██║██║        ██║   ██║██║   ██║██║╚██╗██║
    # ██║  ██║███████╗╚██████╗╚██████╔╝██║ ╚████║███████║   ██║   ██║  ██║╚██████╔╝╚██████╗   ██║   ██║╚██████╔╝██║ ╚████║
    # ╚═╝  ╚═╝╚══════╝ ╚═════╝ ╚═════╝ ╚═╝  ╚═══╝╚══════╝   ╚═╝   ╚═╝  ╚═╝ ╚═════╝  ╚═════╝   ╚═╝   ╚═╝ ╚═════╝ ╚═╝  ╚═══╝

    def reconstruction(self) -> Dict[str, Any]:
        """
        This method aggregates the demolition and disposal costs along with road user and vehicular emission costs.
        Returns:
            dict: A dictionary containing the total demolition and disposal costs, total demolition and disposal carbon costs,
                  total road user costs during demolition, and total vehicular emission costs during demolition.
        """

        if self.analysis_period <= self.service_life:
            return {
                "Note": "Analysis period is less than or equal to service life; reconstruction costs are not applicable."
            }

        duration_of_reconstruction_in_days = (
            self.input_params["general"]["construction_period_months"]
            * self.input_params["general"]["days_per_month"]
        )
        demolition_spwi = self._demolition_spwi()["values"]["reconstruction_demolition"]
        reconstruction = self.construction_costs(
            duration_of_reconstruction_in_days, demolition_spwi
        )
        demolition_and_disposal = (
            self._demolition_and_disposal_costs_with_carbon_emissions_of_material(
                demolition_spwi
            )
        )
        road_user_and_vehicular_emission = (
            self._road_user_and_vehicular_emission_costs_during_demolition(
                demolition_spwi=demolition_spwi
            )
        )
        time_cost = self.time_cost_loan(demolition_spwi)
        total_scrap_cost = self.total_scrap_cost * demolition_spwi

        if self.debug:
            dump_to_file(
                "stage_costs_3-Reconstruction_breakdown.json",
                {
                    "present_worth_factor_for_demolition": self._demolition_spwi()[
                        "debug"
                    ]["reconstruction_demolition_breakdown"],
                    "demolition_and_disposal_breakdown": demolition_and_disposal[
                        "breakdown"
                    ],
                    "road_user_and_vehicular_emission_costs_breakdown": road_user_and_vehicular_emission,
                    "duration_of_reconstruction_in_days_breakdown": {
                        "construction_period_months": self.input_params["general"][
                            "construction_period_months"
                        ],
                        "days_per_month": self.input_params["general"][
                            "days_per_month"
                        ],
                        "duration_of_reconstruction_in_days": duration_of_reconstruction_in_days,
                    },
                    "reconstruction_costs_breakdown": reconstruction["breakdown"],
                    "total_demolition_and_disposal_costs": demolition_and_disposal[
                        "total_demolition_and_disposal_costs"
                    ],
                    "total_demolition_and_disposal_carbon_costs": demolition_and_disposal[
                        "total_demolition_and_disposal_carbon_costs"
                    ],
                    "cost_of_reconstruction_after_demolition": reconstruction[
                        "total_construction_costs"
                    ],
                    "carbon_cost_of_reconstruction_after_demolition": reconstruction[
                        "total_carbon_costs"
                    ],
                    "ruc_demolition": road_user_and_vehicular_emission[
                        "demolition_road_user_cost"
                    ],
                    "ruc_reconstruction": reconstruction["construction_road_user_cost"],
                    "demolition_vehicular_emission_cost": road_user_and_vehicular_emission[
                        "demolition_vehicular_emission_cost"
                    ],
                    "reconstruction_vehicular_emission_cost": reconstruction[
                        "construction_vehicular_emission_cost"
                    ],
                    "time_cost_of_loan": time_cost["breakdown"],
                    "total_scrap_value": {
                        "formula": "total_scrap_cost x demolition_spwi",
                        "value": total_scrap_cost,
                        "note": "This value is negative as it represents a salvage value.",
                    },
                },
            )

        return {
            "economic": {
                "total_demolition_and_disposal_costs": demolition_and_disposal[
                    "total_demolition_and_disposal_costs"
                ],
                "cost_of_reconstruction_after_demolition": reconstruction[
                    "total_construction_costs"
                ],
                "total_scrap_value": total_scrap_cost,
                "time_cost_of_loan": time_cost["total_time_cost_of_loan"],
            },
            "environmental": {
                "carbon_costs_demolition_and_disposal": demolition_and_disposal[
                    "total_demolition_and_disposal_carbon_costs"
                ],
                "carbon_cost_of_reconstruction_after_demolition": reconstruction[
                    "total_carbon_costs"
                ],
                "demolition_vehicular_emission_cost": road_user_and_vehicular_emission[
                    "demolition_vehicular_emission_cost"
                ],
                "reconstruction_vehicular_emission_cost": reconstruction[
                    "construction_vehicular_emission_cost"
                ],
            },
            "social": {
                "ruc_demolition": road_user_and_vehicular_emission[
                    "demolition_road_user_cost"
                ],
                "ruc_reconstruction": reconstruction["construction_road_user_cost"],
            },
        }

    # ███████╗███╗   ██╗██████╗      ██████╗ ███████╗    ██╗     ██╗███████╗███████╗    ███████╗████████╗ █████╗  ██████╗ ███████╗     ██████╗ ██████╗ ███████╗████████╗███████╗
    # ██╔════╝████╗  ██║██╔══██╗    ██╔═══██╗██╔════╝    ██║     ██║██╔════╝██╔════╝    ██╔════╝╚══██╔══╝██╔══██╗██╔════╝ ██╔════╝    ██╔════╝██╔═══██╗██╔════╝╚══██╔══╝██╔════╝
    # █████╗  ██╔██╗ ██║██║  ██║    ██║   ██║█████╗      ██║     ██║█████╗  █████╗      ███████╗   ██║   ███████║██║  ███╗█████╗      ██║     ██║   ██║███████╗   ██║   ███████╗
    # ██╔══╝  ██║╚██╗██║██║  ██║    ██║   ██║██╔══╝      ██║     ██║██╔══╝  ██╔══╝      ╚════██║   ██║   ██╔══██║██║   ██║██╔══╝      ██║     ██║   ██║╚════██║   ██║   ╚════██║
    # ███████╗██║ ╚████║██████╔╝    ╚██████╔╝██║         ███████╗██║██║     ███████╗    ███████║   ██║   ██║  ██║╚██████╔╝███████╗    ╚██████╗╚██████╔╝███████║   ██║   ███████║
    # ╚══════╝╚═╝  ╚═══╝╚═════╝      ╚═════╝ ╚═╝         ╚══════╝╚═╝╚═╝     ╚══════╝    ╚══════╝   ╚═╝   ╚═╝  ╚═╝ ╚═════╝ ╚══════╝     ╚═════╝ ╚═════╝ ╚══════╝   ╚═╝   ╚══════╝

    def end_of_life_stage_costs(self) -> Dict[str, Any]:
        """
        Get the end of life stage cost results.
        Returns:
            dict: A dictionary containing the end of life stage cost results.
        """
        demolition_spwi_full = self._demolition_spwi()
        demolition_spwi = demolition_spwi_full["values"]["final_demolition"]
        demolition_and_disposal = (
            self._demolition_and_disposal_costs_with_carbon_emissions_of_material(
                demolition_spwi
            )
        )
        road_user_and_vehicular_emission = (
            self._road_user_and_vehicular_emission_costs_during_demolition(
                demolition_spwi=demolition_spwi
            )
        )
        total_scrap_cost = self.total_scrap_cost * demolition_spwi
        if self.debug:
            dump_to_file(
                "stage_costs_4-end_of_life_breakdown.json",
                {
                    "present_worth_factor_for_demolition": demolition_spwi_full[
                        "debug"
                    ]["final_demolition_breakdown"],
                    "demolition_and_disposal_breakdown": demolition_and_disposal[
                        "breakdown"
                    ],
                    "total_demolition_and_disposal_costs": demolition_and_disposal[
                        "total_demolition_and_disposal_costs"
                    ],
                    "total_demolition_and_disposal_carbon_costs": demolition_and_disposal[
                        "total_demolition_and_disposal_carbon_costs"
                    ],
                    "cost_of_reconstruction_after_demolition": demolition_and_disposal[
                        "cost_of_reconstruction_after_demolition"
                    ],
                    "ruc_demolition": road_user_and_vehicular_emission[
                        "demolition_road_user_cost"
                    ],
                    "demolition_vehicular_emission_cost": road_user_and_vehicular_emission[
                        "demolition_vehicular_emission_cost"
                    ],
                    "total_scrap_value": {
                        "formula": "total_scrap_cost x demolition_spwi",
                        "value": total_scrap_cost,
                    },
                },
            )
        return {
            "economic": {
                "total_demolition_and_disposal_costs": demolition_and_disposal[
                    "total_demolition_and_disposal_costs"
                ],
                "total_scrap_value": total_scrap_cost,
            },
            "environmental": {
                "carbon_costs_demolition_and_disposal": demolition_and_disposal[
                    "total_demolition_and_disposal_carbon_costs"
                ],
                "demolition_vehicular_emission_cost": road_user_and_vehicular_emission[
                    "demolition_vehicular_emission_cost"
                ],
            },
            "social": {
                "ruc_demolition": road_user_and_vehicular_emission[
                    "demolition_road_user_cost"
                ],
            },
        }
