from typing import Any, Dict
from .c_wpi_adjustment import VOCPostProcessor, calculate_total_cost
from ..report import table, component_rows, speed_rows

def post_process(outputFromVocOutputBuilder: Dict[str, Any], wpi: Dict[str, Any], tables: Dict[str, Any] = None) -> Dict[str, Any]:
    """Orchestrates the WPI adjustment and adds the component breakdown table to 'tables'."""
    
    # 1. Initialize the engine from the new file
    processor = VOCPostProcessor(wpi)
    
    # 2. Run the adjustment
    wpiAdjustedValues = processor.process(outputFromVocOutputBuilder)
    
    # 3. Aggregate for the final summary
    summaryOfVOC = calculate_total_cost(wpiAdjustedValues)

    if tables is not None:
        tables["vehicle_speed"] = table(
            "vehicle_speed", speed_rows(outputFromVocOutputBuilder, wpiAdjustedValues))
        tables["component_breakdown"] = table(
            "component_breakdown", component_rows(outputFromVocOutputBuilder, wpiAdjustedValues))

    return summaryOfVOC