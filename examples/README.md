# Examples

`example.py` runs a full life cycle cost analysis of one bridge. The inputs are plain Python dictionaries, and the results go to `output.txt` in this folder.

The folder has three inputs:

- `Input.py`: the bridge input, with the traffic and road data. The road user cost is calculated from this data.
- `Input_global.py`: the same bridge, with a daily road user cost that you supply.
- `wpi.py`: the wholesale price index (WPI) data.

## Run

1. Install the package. See [Installation](../README.md#installation). In a clone of this repository, you can also use:

   ```
   pip install -e .
   ```

2. Run an example. You can run it from any folder:

   ```
   python examples/example.py
   ```

On Windows, if the console shows a `UnicodeEncodeError`, set `PYTHONIOENCODING=utf-8` first:

```
$env:PYTHONIOENCODING = "utf-8"     # PowerShell
set PYTHONIOENCODING=utf-8          # cmd
```

## Change the input

`general_parameters["use_global_road_user_calculations"]` in the input selects the mode:

- `False`: `traffic_and_road_data` must be given (`Input.py`).
- `True`: `daily_road_user_cost_with_vehicular_emissions` must be given (`Input_global.py`).

To use the global input, edit `example.py`. Change `execute_analysis(Input)` to `execute_analysis(Input_global)`.
