import warnings
from dataclasses import dataclass, asdict
from typing import Dict, Optional

from three_ps_lcca_core.inputs.input import check_numbers

VEHICLES = [
    "small_cars", "big_cars", "two_wheelers", "ordinary_buses",
    "deluxe_buses", "lcv", "hcv", "mcv",
]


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
        if "WPI" not in data:
            raise KeyError("WPI data missing 'WPI' block")
        wpi_raw = data["WPI"]
        vehicles = {}
        for v in VEHICLES:
            if v not in wpi_raw:
                raise KeyError(f"WPI block missing vehicle: '{v}'")
            try:
                vehicles[v] = VehicleWPI(**wpi_raw[v])
            except TypeError as e:
                raise TypeError(f"WPI['{v}']: {e}") from None
        # year is optional metadata: None when it is left out
        return cls(year=data.get("year"), WPI=WPIBlock(**vehicles))
