# Examples

Each example runs a full life cycle cost analysis of one bridge.

| Folder | How the input is written |
|---|---|
| `from_dict/` | Plain Python dictionaries. The results go to `from_dict/output.txt`. |
| `from_metadata/` | The typed classes of the package (`InputMetaData`, `WPIMetaData` and others). The results are printed. |

Each folder has the same three inputs:

- `Input.py`: the bridge input, with the traffic and road data. The road user cost is calculated from this data.
- `Input_global.py`: the same bridge, with a daily road user cost that you supply.
- `wpi.py`: the wholesale price index (WPI) data.

## Run

1. Install the package. See [Installation](../README.md#installation-with-pip). In a clone of this repository, you can also use:

   ```
   pip install -e .
   ```

2. Run an example. You can run it from any folder:

   ```
   python examples/from_dict/example.py
   python examples/from_metadata/example.py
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

To use the global input, edit `example.py`. Change `execute_analysis(Input)` to `execute_analysis(Input_global)` (in `from_metadata`, `execute_analysis(global_input_object)`).
