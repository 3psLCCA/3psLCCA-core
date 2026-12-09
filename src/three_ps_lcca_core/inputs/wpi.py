import warnings
from dataclasses import dataclass, asdict
from typing import Dict, Optional

from three_ps_lcca_core.inputs.input import build_block, check_numbers, get_value


@dataclass(frozen=True)
class VehicleWPI:
    petrol: float
    diesel: float
    engine_oil: float
    other_oil: float
    grease: float
    property_damage: float
    tyre_cost: float
    spare_parts: float
    fixed_depreciation: float
    commodity_holding_cost: float
    passenger_cost: float
    crew_cost: float
    fatal: float
    major: float
    minor: float
    vot_cost: float

    def __post_init__(self):
        check_numbers(self)
        for field_name, value in self.__dict__.items():
            if value <= 0:
                raise ValueError(f"{field_name} must be > 0")


@dataclass(frozen=True)
class WPIBlock:
    small_cars: VehicleWPI
    big_cars: VehicleWPI
    two_wheelers: VehicleWPI
    ordinary_buses: VehicleWPI
    deluxe_buses: VehicleWPI
    lcv: VehicleWPI
    hcv: VehicleWPI
    mcv: VehicleWPI


def year_warning(year) -> Optional[str]:
    """Give the warning text for a WPI year that is not a positive whole number, else None."""
    year_is_valid = isinstance(year, int) and not isinstance(year, bool) and year > 0
    if year_is_valid:
        return None
    return f"WPI year is metadata and is not used in the calculation. Expected a positive whole number, got {year!r}."


@dataclass(frozen=True)
class WPIMetaData:
    WPI: WPIBlock
    # Metadata only: the calculation does not read it, so a bad or missing year gives a warning, not an error
    year: Optional[int] = None

    def __post_init__(self):
        message = year_warning(self.year)
        if message is not None:
            warnings.warn(message, UserWarning, stacklevel=3)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict):
        vehicles_raw = get_value(data, "WPI")
        if not isinstance(vehicles_raw, dict):
            raise TypeError(f"'WPI' must be a dict of values, got {vehicles_raw!r}")
        # Pseudo-code: build the indices of each vehicle, then the block of all 8 vehicles
        vehicles = {code: build_block(VehicleWPI, value, f"WPI.{code}") for code, value in vehicles_raw.items()}
        # year is optional metadata: None when it is left out
        return cls(year=data.get("year"), WPI=build_block(WPIBlock, vehicles, "WPI"))
