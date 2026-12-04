# 3psLCCA Core

Python package for performing **Life Cycle Cost Analysis (LCCA)** on bridge structures, with support for road user cost, carbon emission cost, maintenance, and end-of-life stage costs.

## Installation

```bash
pip install git+https://github.com/swas02/3psLCCA-core.git@main
```

Or a specific release:

```bash
pip install git+https://github.com/swas02/3psLCCA-core.git@v1.0.0
```

## Requirements

- Python >= 3.12

## Usage

```python
from three_ps_lcca_core.core.main import run_full_lcc_analysis

# input_data holds every input, including construction_costs;
# wpi is required in detailed traffic mode
results = run_full_lcc_analysis(input_data, wpi=wpi)
```

See `src/examples/` for complete input examples.
