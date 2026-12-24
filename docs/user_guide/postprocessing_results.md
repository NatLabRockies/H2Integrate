---
jupytext:
  text_representation:
    extension: .md
    format_name: myst
    format_version: 0.13
    jupytext_version: 1.18.1
kernelspec:
  display_name: h2integrate
  language: python
  name: python3
---

# Postprocessing results

When running H2Integrate, results from the simulation and individual technologies are generated automatically.
Additionally, the raw numerical results are available in the resulting Python object `prob` after a simulation.
This doc page will walk you through the steps to postprocess the results from a simulation.

```{note}
Streamlining the postprocessing of results is an ongoing effort in H2Integrate -- please expect this page to be updated as new features are added.
```

## Automatically generated results

At the conclusion of a simulation, H2Integrate automatically prints a list of model inputs and outputs to the terminal. The report groups results by technology and model. This illustrative excerpt shows the structure; exact model names, output counts, values, and units depend on the configuration:

```text
varname             val       units      prom_name
------------------  --------  ---------  ---------------------------
plant
  technology_name
    PerformanceModel
      commodity_out  |...|     units      technology_name.commodity_out
    CostModel
      CapEx          [...]     USD        technology_name.CapEx
```

Anywhere that the value is listed as a magnitude (e.g. `|85854400.89803042|`), this indicates that the value reported is the magnitude of the array.
Other values are reported as arrays (e.g. `[4.00631628e+09]`), which indicates that the value is a single element.
The units of the value are also reported, as well as the name of the variable in the model.
The name of the variable in the model is the last column in the table, and is used to access the value in the `prob` object.

```{note}
If the technologies you're modeling have been set up to generate results, the results will be printed or saved at this time as well.
```

## Manually postprocessing results

Once the simulation is complete, the results are available in the `prob` object.
This object is a dictionary-like object that contains all the inputs and outputs for the model.
The keys in the object are the names of the variables in the model, and the values are the values of the variables.

Here is an example of how to access the results from the `prob` object:

```python
from h2integrate import H2IntegrateModel
from h2integrate.postprocess.sql_timeseries_to_csv import save_case_timeseries_as_csv
from h2integrate.postprocess.sql_to_csv import convert_sql_to_csv_summary


# Create a H2Integrate model
model = H2IntegrateModel("top_level_config.yaml")

# Run the model
model.run()

model.post_process()

print(model.prob.get_val("electrolyzer.total_hydrogen_produced", units='kg'))
```

This will print the total hydrogen produced by the electrolyzer in kg.
The `get_val` method is used to access the value of the variable in the `prob` object.
The `units` argument is used to specify the units of the value to be returned.

### Saving outputs

The time series outputs can be saved to a csv output using the `save_case_timeseries_as_csv` function. If no variables are specified, then the function saves all time series variables in the simulation. Otherwise, the specified variables are saved.

The `vars_to_save` argument supports three different input formats:

1. **List of variable names** - saves variables with their default units
2. **Dictionary with units** - keys are variable names, values are the desired units
3. **Dictionary with options** - keys are variable names, values are dictionaries with `"units"` and/or `"alternative_name"` keys

#### Example 1: Save all timeseries data

```python
# Create and run a H2Integrate model
model = H2IntegrateModel("top_level_config.yaml")
model.run()
model.post_process()

# Save all timeseries data to a csv file
timeseries_data = save_case_timeseries_as_csv(model.recorder_path)
```

#### Example 2: Specify variables as a list

When providing a list of variable names, the function uses the default units for each variable.

```python
# Get a subset of timeseries data using a list of variable names
output_vars = [
    "electrolyzer.hydrogen_out",
  "wind.electricity_out",
    "ammonia.ammonia_out",
    "h2_storage.hydrogen_out",
]

# Don't save subset of timeseries to a csv file using save_to_file=False
timeseries_data = save_case_timeseries_as_csv(
    model.recorder_path, vars_to_save=output_vars, save_to_file=False
)
```

#### Example 3: Specify variables with custom units

When providing a dictionary with variable names as keys and unit strings as values, the function converts each variable to the specified units.

```python
# Specify variables with custom units
vars_with_units = {
    "ammonia.hydrogen_in": "kg/h",
    "h2_storage.hydrogen_in": "kg/h",
    "electrolyzer.electricity_in": "kW",
}

timeseries_data = save_case_timeseries_as_csv(
    model.recorder_path, vars_to_save=vars_with_units, save_to_file=False
)
```

#### Example 4: Specify variables with alternative column names

When providing a dictionary with variable names as keys and dictionaries as values, you can specify both custom units and alternative column names for the output DataFrame.

```python
# Specify variables with alternative names and/or units
vars_with_options = {
    "electrolyzer.hydrogen_out": {"alternative_name": "Electrolyzer Hydrogen Output"},
  "wind.electricity_out": {"units": "kW", "alternative_name": "Plant Electricity Output"},
    "ammonia.ammonia_out": {"alternative_name": None},  # Uses default variable name
    "h2_storage.hydrogen_out": {"alternative_name": "H2 Storage Hydrogen Output"},
}

timeseries_data = save_case_timeseries_as_csv(
    model.recorder_path, vars_to_save=vars_with_options, save_to_file=False
)
# Resulting columns: "Electrolyzer Hydrogen Output (kg/h)", "Plant Electricity Output (kW)", etc.
```

```{note}
The `electricity_base_unit` argument (default: `"MW"`) controls the units used for electricity-based variables when no specific units are provided. Valid options are `"W"`, `"kW"`, `"MW"`, or `"GW"`.
```

### Summarizing scalar results to CSV

While `save_case_timeseries_as_csv` exports time-series data, the `convert_sql_to_csv_summary` function extracts **scalar** results from one or more SQL recorder files and writes them to a single CSV summary.
This is especially useful when running parameter sweeps, where each row in the output corresponds to a different case.

The function:

- Collects every scalar output (single-element arrays) plus design variables.
- Reports VarOpEx values for the first year only.
- Averages capacity-factor and annual-production arrays over the project lifetime.
- Renames columns to include units, e.g. `plant.LCOH (USD/kg)`.
- When running in parallel, automatically aggregates results from all partitioned SQL files (e.g. `cases.sql_0`, `cases.sql_1`, ...) while skipping the `_meta` companion file.

#### Basic usage

```python
from h2integrate.postprocess.sql_to_csv import convert_sql_to_csv_summary

# Summarize scalar results and write a CSV next to the SQL file
df = convert_sql_to_csv_summary("path/to/cases.sql")  # creates path/to/cases.csv
```

#### Return only the DataFrame (no file written)

```python
df = convert_sql_to_csv_summary("path/to/cases.sql", save_to_file=False)
print(df.head())
```

#### Postprocessing the results of a completed H2Integrate model run

```python
model = H2IntegrateModel("top_level_config.yaml")
model.run()
model.post_process()

# Produce a one-row CSV summary of the scalar results
summary_df = convert_sql_to_csv_summary(model.recorder_path)
```

#### Summarizing parallel parameter sweep results

When a parameter sweep or parallel study is executed, H2Integrate writes one SQL file per process (e.g. `cases.sql_0`, `cases.sql_1`).
Pass the base name and the function handles the rest:

```python
# Aggregates cases.sql_0, cases.sql_1, ... into a single DataFrame
summary_df = convert_sql_to_csv_summary("output_dir/cases.sql")
```

## Printing model results

`print_results` prints a hierarchical summary of an OpenMDAO model's inputs and outputs and returns
a dictionary containing input, explicit-output, and implicit-output metadata. The `includes` and
`excludes` arguments accept OpenMDAO variable patterns; `show_units` controls whether units are
included in the report and returned metadata.

```python
from h2integrate.postprocess.reporting import print_results

model.run()
result_summary = print_results(
  model.prob.model,
  includes="*.hydrogen_out",
  excludes="*resource_data",
  show_units=True,
)
```

The returned mapping has `inputs`, `explicit_outputs`, and `implicit_outputs` entries.

```{eval-rst}
.. autofunction:: h2integrate.postprocess.reporting.print_results
   :no-index:
```

## ProFAST helpers

The ProFAST utilities create and populate a `ProFAST` object from a configuration mapping, run its
price solve, or convert an existing object back to configuration data. They are available from
`h2integrate.tools.profast_tools`.

- `create_and_populate_profast(pf_config)` builds a ProFAST instance from a dictionary of financial
  parameters and cost items.
- `run_profast(pf)` runs ProFAST to calculate the LCO and returns the solved price, summary values,
  and cost-breakdown DataFrame.
- `make_price_breakdown(price_breakdown, pf_config)` outputs an LCO breakdown that includes the LCO
  contribution of each technology cost. Non-component financial costs are distributed across the
  primary cost items, and a check against the solved levelized cost is also returned.
- `format_profast_price_breakdown_per_year(price_breakdown)` formats a ProFAST cost breakdown by
  year for reporting.
- `convert_pf_to_dict(pf)` converts a ProFAST instance into a dictionary of finance parameters and
  cost inputs that is compatible with `create_and_populate_profast()`.

```python
from h2integrate.tools.profast_tools import create_and_populate_profast, run_profast

profast_model = create_and_populate_profast(pf_config)
solution, summary, price_breakdown = run_profast(profast_model)
```

### Re-running ProFAST with different finance parameters

Setting `save_profast_config: true` in the finance `model_inputs` of the plant config saves the
ProFAST configuration of each finance subgroup to the driver's `folder_output` after a run.
[The Texas Ammonia example](../auto_examples/chemicals/run_texas_ammonia.py)
does this, so running it writes `outputs/profast_output_finance_subgroup_ammonia-ammonia_config.yaml` for the ammonia
subgroup. First, run Example 2:

```{code-cell} ipython3
import os
from copy import deepcopy
from pathlib import Path

import pandas as pd

from h2integrate import EXAMPLE_DIR, H2IntegrateModel, load_yaml
from h2integrate.tools.profast_tools import run_profast, create_and_populate_profast
from h2integrate.core.file_utils import temp_chdir


data_path = EXAMPLE_DIR / "chemicals/texas_ammonia"

with temp_chdir(data_path):
  model = H2IntegrateModel("texas_ammonia.yaml")
  model.setup()

  # Set the battery set point to the electrolyzer capacity, as in the Example 2 run script
  model.prob.set_val("battery.electricity_set_point", np.ones(8760) * 640.0, units="MW")
  model.run()

lcoa_h2i = model.prob.get_val("finance_subgroup_ammonia.LCOA", units="USD/kg")[0]
print(f"LCOA from the H2I run: {lcoa_h2i:.3f} USD/kg")
```

The saved configuration can be loaded and its `params` changed, and ProFAST can then be run again
without re-running H2I. Here, the discount rate and debt interest rate are changed. The `baseline`
case reproduces the LCOA from the H2I run:

```{code-cell} ipython3
pf_config = load_yaml(data_path / "outputs/profast_output_finance_subgroup_ammonia-ammonia_config.yaml")

cases = {
    "baseline": {},
    "8% discount rate": {"leverage after tax nominal discount rate": 0.08},
    "10% discount rate": {"leverage after tax nominal discount rate": 0.10},
    "5% debt interest rate": {"debt interest rate": 0.05},
}

results = []
for case_name, updated_params in cases.items():
    case_config = deepcopy(pf_config)
    case_config["params"].update(updated_params)

    pf = create_and_populate_profast(case_config)
    solution, _summary, _price_breakdown = run_profast(pf)
    results.append({"case": case_name, "LCOA (USD/kg)": solution["lco"]})

print(pd.DataFrame(results).round(3).to_string(index=False))
```

A higher discount rate raises the LCOA, and a lower debt interest rate lowers it.

### Re-running ProFAST NPV with different finance parameters

Setting `save_profast_config: true` in the finance `model_inputs` of the plant config saves the
ProFAST configuration of each finance subgroup to the driver's `folder_output` after a run.
The
[wind, solar, and natural gas with flexible demand integration test](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/solar_wind_ng_demand)
does this, so running it writes `outputs/ProFastNPV_finance_subgroup_renewables-electricity_profast_npv_config.yaml` for the `renewables` subgroup. First, run Example 23:

```{code-cell} ipython3
import os
from copy import deepcopy
from pathlib import Path

import numpy as np
import pandas as pd

from h2integrate import INTEGRATION_TEST_DIR, H2IntegrateModel, load_yaml, load_plant_yaml, load_driver_yaml
from h2integrate.tools.profast_tools import create_and_populate_profast
from h2integrate.core.file_utils import temp_chdir

data_folder = INTEGRATION_TEST_DIR / "solar_wind_ng_demand"

plant_config = load_plant_yaml(data_folder / "plant_config.yaml")
plant_config["finance_parameters"]["finance_groups"]["profast_npv"]["model_inputs"].update({"save_profast_config": True})

driver_config = load_driver_yaml(data_folder / "driver_config.yaml")
driver_config["general"]["folder_output"] = data_folder / "outputs"

top_level_config = {
  "plant_config": plant_config,
  "technology_config": data_folder / "tech_config.yaml",
  "driver_config": driver_config,
}

# Run the example from the location the data is stored
with temp_chdir(data_folder):
    model = H2IntegrateModel(top_level_config)
    model.setup()
    model.run()

npv = model.prob.get_val("finance_subgroup_renewables.NPV_electricity_profast_npv", units="USD")[0]
print(f"Renewables NPV is {npv:.2f} USD")


lcoe = model.prob.get_val("finance_subgroup_renewables.LCOE_profast_lco", units="USD/(MW*h)")[0]

print(f"Renewables LCOE is {lcoe:.2f} USD/MWh")
```

The saved configuration can be loaded and its `params` changed, and ProFAST can then be run again without re-running H2I. Here, the discount rate and debt interest rate are changed. The `baseline` case reproduces the NPV from the H2I run:

```{code-cell} ipython3

outputs_dir = data_folder / "outputs"
pf_config_fpath = outputs_dir / "ProFastNPV_finance_subgroup_renewables-electricity_profast_npv_config.yaml"

pf_config = load_yaml(pf_config_fpath)

cases = {
    "baseline": {},
    "8% discount rate": {"leverage after tax nominal discount rate": 0.08},
    "10% discount rate": {"leverage after tax nominal discount rate": 0.10},
    "5% debt interest rate": {"debt interest rate": 0.05},
}

results = []
electricity_sell_price = pf_config["params"]["commodity"]["initial price"]

for case_name, updated_params in cases.items():
    case_config = deepcopy(pf_config)
    case_config["params"].update(updated_params)

    pf = create_and_populate_profast(case_config)
    npv = pf.cash_flow(price=electricity_sell_price)
    results.append({"case": case_name, "NPV (USD)": npv})

print(pd.DataFrame(results).round(3).to_string(index=False))
```

A higher discount rate raises the NPV, and a lower debt interest rate lowers it.
