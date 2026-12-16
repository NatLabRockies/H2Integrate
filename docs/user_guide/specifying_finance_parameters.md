---
jupytext:
  text_representation:
    extension: .md
    format_name: myst
    format_version: 0.13
    jupytext_version: 1.18.1
kernelspec:
  display_name: Python 3
  language: python
  name: python3
---

(financeparameters:specifiyingfinanceparameters)=
# Finance Parameters
## Overview
The `finance_parameters` section of the `plant_config` defines the financial subsystems of the plant. These parameters configure how costs, revenues, and investment metrics are calculated across all or parts of the modeled system.
```{note}
The `plant_life` parameter from the `plant` section of the `plant_config` is also used in finance calculations as the operating life of the plant.
```

If a user is computing finances, then at a minimum, `finance_parameters` must include:
- `cost_adjustment_parameters`:
  - `target_dollar_year`: dollar-year to convert costs to.
  - `cost_year_adjustment_inflation`: used to adjust costs for each technology from its native cost year to the `target_dollar_year` (see [details on cost years and cost models here](cost:cost_years))

Other variables in finance_parameters vary depending on the financial analysis structure. There are two major modes of operation:
- **Single-model mode (default)**: All technologies are grouped together into a single financial calculation.
- **Subgroup mode**: Technologies are split into one or more subgroups, each with its own commodity and one or more finance models.

(financeparameters:execution)=
### Finance execution order within an H2I model

For a plant with system-level control or a technology feedback cycle, system finance subgroups run after the plant's coupled operations are solved.
In time-marching simulations, they run after the complete production history has been assembled.
Finance remains part of each full H2Integrate model evaluation, including optimizer steps and parameter sweeps.
Cost models needed by operations remain inside the plant group.

When finance is separated, connections that form a feedback loop between the plant group and a finance subgroup are rejected during setup.
To connect a finance output (such as LCOE) to an input of a standalone technology cost model, set `run_after_plant: true` under the technology's `cost_model` and add the connection in `technology_interconnections`.
This option moves only the standalone cost model out of the plant, keeps its promoted `technology.variable` names, and lets OpenMDAO order it between finance subgroups when needed.
Outputs of a cost model with `run_after_plant: true` cannot feed any component inside the plant group, including technology performance or control models. Cycles between post-plant cost models and finance are also rejected.
Without system-level control, time marching, or technology feedback cycles, finance stays inside the plant group and can connect to downstream technologies.
Call `H2IntegrateModel.setup()` (or `run()`) after adding connections. Calling `prob.setup()` alone does not allow model execution.
Technology-specific finance is not supported when system-level finance runs outside the plant group or inside a technology group that uses a nonlinear solver because its controller reads performance outputs.

When system-level finance follows a coupled plant solve, the plant solver raises on nonconvergence. In `plant.simulation.nl_solver_options`, `maxiter` must be positive and `err_on_non_converge` cannot be disabled. These checks do not change the failure settings of nested solvers.

```{code-cell} ipython3
:tags: [remove-input]

from contextlib import chdir
from html import escape
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

import openmdao.api as om
from IPython.display import HTML, Markdown, display

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import load_yaml

examples = [
    (
        "Finance outside the plant: nuclear reactor and HTSE",
        "36_nuclear_reactor_htse",
        "nuclear_reactor_thermal_htse.yaml",
    ),
    (
        "Finance inside the plant: delivered LCOH feeds steel production",
        "01_onshore_steel_mn",
        "01_onshore_steel_mn.yaml",
    ),
]

with TemporaryDirectory() as directory:
    outfile = Path(directory) / "finance_n2.html"
    for label, folder, filename in examples:
        example = copytree(EXAMPLE_DIR / folder, Path(directory) / folder)
        with chdir(example):
            config = load_yaml(filename)
            driver = load_yaml(config["driver_config"])
            driver.setdefault("general", {})["create_om_reports"] = False
            config["driver_config"] = driver
            model = H2IntegrateModel(config)
            model.setup()
            om.n2(model.prob, outfile=str(outfile), display_in_notebook=False, show_browser=False)
        display(Markdown(f"**{label}**"))
        srcdoc = escape(outfile.read_text(encoding="utf-8"))
        display(HTML(f'<iframe srcdoc="{srcdoc}" width="100%" height="600" loading="lazy"></iframe>'))
```

### Finance Groups vs. Finance Subgroups
Within this framework, there are two distinct layers, **finance groups** and **finance subgroups**:

#### Finance groups
  A finance group contains the attributes needed to run one finance model:
  - `finance_model`:
    The name of the financial model to use (e.g., `ProFastLCO`). Must correspond to one of the available models in `self.supported_models`.
  - `model_inputs`:
    A dictionary of parameters passed into the chosen finance model. These provide customization of assumptions such as discount rate, debt fraction, or cost escalation.
  - `commodity` (conditionally required):
    The product or service whose financial performance is being analyzed (e.g., hydrogen, electricity). Required if `finance_subgroups` are not used, otherwise defined within `finance_subgroups`.

#### Finance subgroups
  Subgroups are flexible collections of technologies that map to one or more finance groups. They allow you to:
  - Calculate financial metrics for only part of the system.
  - Compare different metrics of the same system (e.g., delivered vs. produced cost of hydrogen).
  - Run multiple models (e.g., LCOH, LCOE, LCOS, or NPV) on overlapping or distinct sets of technologies.
  - Model distributed or multi-location systems finances within a single plant configuration.

  Subgroups contain information on how to construct the specific subgroup:
  - `commodity`:
    The product or service whose financial performance is being analyzed (e.g., hydrogen, electricity). Each finance subgroup is tied to a single commodity.
  - `technologies`:
    Technologies to include in the specific subgroup calculation (e.g., you might only want to include technologies that produce electricity in the levelized cost of energy calculation).
  - `finance_groups`:
    List of `finance_groups` that contain the `finance_model` and `model_inputs`. Required if multiple `finance_groups` are being used. Technology-specific `finance_groups` can be called by using the technology name listed in the `tech_config` (e.g., `steel` to use the steel specific finance model).
  - `commodity_desc` (optional):
    A text label to further distinguish outputs for a commodity. This is particularly useful when multiple finance models or subgroups reference the same commodity but need to produce separate outputs.
  - `commodity_stream`:
    A text label of a technology that outputs the specified ``commodity`` to use as the commodity production stream in finance calculations. This is required for every subgroup and lets you choose a specific commodity stream to use in finance calculations (such as the outputs of combiners or splitters).
  - The below two parameters are only needed to [use a specified timeseries profile for finance calculations](fin:commodity_output_streams)
    - `use_commodity_stream_timeseries` (optional): A boolean that defaults to False. If True, then flags to use a timeseries profile for the finance calculation rather than the capacity factor and rated commodity production of the `commodity_stream` technology.
    - `commodity_stream_output`: The name of timeseries profile output variable from `commodity_stream` to use for the finance calculation(s). This parameter is required if `use_commodity_stream_timeseries` is True.

```{important}
If no subgroups are defined, a **default subgroup** is created that contains *all technologies* and references the default finance model and commodity defined in `finance_groups`.
```

## Example finance configurations

We'll now walk through three common configurations, highlighting the differences in the `plant_config` files and showcasing examples that use each approach.

(finparam:nosubgroups)=
### Single-model (no subgroups)
If no `finance_subgroups` are specified, all technologies are automatically grouped into a single default subgroup. In this case:
  - `commodity`, `commodity_stream`, and `finance_model` must be defined directly in `finance_groups`.
  - A default subgroup named `default` is created internally.

General format:
```yaml
finance_parameters:
  finance_groups:
    commodity: "hydrogen"
    commodity_stream: "electrolyzer"
    finance_model: "ProFastLCO"
    model_inputs:
      discount_rate: 0.08
```

Outputs are named:
```
finance_subgroup_default.<finance_model_output>
```

Examples:
- [Example 7](https://github.com/NatLabRockies/H2Integrate/blob/develop/examples/07_run_of_river_plant/plant_config.yaml)


(finparams:singlemodelsubgroups)=
### Single finance model with subgroups
If `finance_groups` contains a single model definition, you may split technologies into multiple subgroups. Each subgroup defines its own `commodity` and list of `technologies` but uses the shared finance model.

In this case you see that the commodity is not defined within the `finance_groups` and is instead defined within the `finance_subgroups`. In this example there are two separate financial calculations one for `subgroup_a`, which is for the hydrogen commodity and one for `subgroup_b`, which is for the ammonia commodity and includes the "electrolyzer" and "asu". If you had additional technologies in your `tech_config` besides those, they would have to be included in the `finance_subgroups` to be included in the financial calculations.

General format:
```yaml
finance_parameters:
  finance_groups:
    finance_model: "ProFastLCO"
    model_inputs: #dictionary of inputs for ProFastLCO
  finance_subgroups:
    subgroup_a:
      commodity: "hydrogen" #required
      commodity_stream: "electrolyzer" #required
      technologies: ["electrolyzer"]
    subgroup_b:
      commodity: "ammonia" #required
      commodity_stream: "asu" #required
      technologies: ["electrolyzer", "asu"]
```

Outputs are named:
```
finance_subgroup_<subgroup_name>.<finance_model_output>
```

Examples:
- [Example 02](https://github.com/NatLabRockies/H2Integrate/tree/develop/examples/02_texas_ammonia/plant_config.yaml)
- [Example 03 - CO2H](https://github.com/NatLabRockies/H2Integrate/tree/develop/examples/03_methanol/co2_hydrogenation/plant_config_co2h.yaml)
- [Example 09 - DOC](https://github.com/NatLabRockies/H2Integrate/tree/develop/examples/09_co2/direct_ocean_capture/plant_config.yaml)
  <!-- - [Example 05](/examples/)
  - 11, 12, 13, 14, 15, 17 -->

```{note}
Within `finance_groups`, the `commodity`, `finance_model`, and `model_inputs` may be placed under a named key for the finance group and indented one level deeper. This structure is optional when only a single finance model is used, but it is supported for consistency with the format required when specifying multiple finance models (see [Specifying Multiple Finance Groups](finparams:multimodelsubgroups)).
```

(finparams:multimodelsubgroups)=
### Multiple financial models with subgroups
When multiple finance models are needed (e.g., to calculate both NPV and LCOH, or to compare multiple finance cases), multiple finance groups can be defined and assigned to subgroups.

General format:
```yaml
finance_parameters:
  finance_groups:
    group_a:
      finance_model: "ProFastLCO"
      model_inputs: {discount_rate: 0.08}
    group_b:
      finance_model: "NumpyFinancialNPV"
      model_inputs:
        real_discount_rate: 0.05
        commodity_sell_price_units: "USD/kg"
  finance_subgroups:
    subgroup_a:
      commodity: "hydrogen"
      finance_groups: ["group_a"]
      technologies: ["electrolyzer"]
    subgroup_b:
      commodity: "hydrogen"
      commodity_desc: "delivered"
      finance_groups: ["group_a", "group_b"]
      technologies: ["pipeline", "storage"]
```
Output naming:
- If multiple finance groups are in the same subgroup, output names include the subgroup, commodity, description (if provided), and finance group name to avoid collisions in the OpenMDAO framework:
```
finance_subgroup_<subgroup_name>.<financial_model_output>_<commodity_desc>_<financial_group>
finance_subgroup_subgroup_a.LCOH_group_a
finance_subgroup_subgroup_b.LCOH_delivered_group_a
finance_subgroup_subgroup_b.NPV_hydrogen_delivered_group_b
```

Examples:
- [Example 10](https://github.com/NatLabRockies/H2Integrate/blob/develop/examples/10_electrolyzer_om/plant_config.yaml)

#### Key Behaviors
- If `finance_parameters` is missing --> no finance model is created.
- If no `finance_subgroups` are defined → a default subgroup containing all technologies is created automatically.
- Finance groups must not include a key named "default", as this is reserved for internal use.
- Each subgroup must reference valid technology keys from technology_config['technologies']. Invalid keys raise errors.
- Finance models must be listed in `self.supported_models`. Unknown models raise errors.

(fin:commodity_output_streams)=
## Using custom output streams for finance calculations
Typically, the finance models use the capacity factor and rated commodity production rate of the technology specified as the `commodity_stream` for the finance calculations.

In some cases, the capacity factor or rated commodity production rate are not available or may not contain the information desired for the finance calculation. Some technologies, such as splitters, don't output the capacity factor or rated commodity production, they just output two timeseries profiles. Other technologies, such as the grid, output the capacity factor based on the electricity bought, but not the electricity sold. Below illustrates how to use a specified timeseries profile for the finance calculations rather than the capacity factor and rated commodity production rate output from the `commodity_stream` technology.

Below shows three different finance subgroups that use the timeseries outputs.
- `subgroup_a` is using the `wind.electricity_out` profile for the finance calculation.
- `subgroup_b` is using the `splitter.electricity_out1` profile for the finance calculation.
- `subgroup_c` is using the `grid.electricity_sold` profile for the finance calculation.

To use this functionality, `use_commodity_stream_timeseries` must be True and `commodity_stream_output` must be specified.

General format:
```yaml
finance_parameters:
  finance_groups:
    finance_model: ProFastLCO
    model_inputs: #dictionary of inputs for ProFastLCO
  finance_subgroups:
    subgroup_a:
      commodity: electricity #required
      commodity_stream: wind # technology that electricity is output from
      use_commodity_stream_timeseries: true
      commodity_stream_output: electricity_out
      technologies: [wind]
    subgroup_b:
      commodity: electricity #required
      commodity_stream: splitter
      use_commodity_stream_timeseries: true
      commodity_stream_output: electricity_out1
      technologies: [wind, electrolyzer]
    subgroup_c:
      commodity: electricity #required
      commodity_stream: grid
      use_commodity_stream_timeseries: true
      commodity_stream_output: electricity_sold
      technologies: [grid]
```

- [Example 17](https://github.com/NatLabRockies/H2Integrate/tree/develop/examples/17_splitter_wind_doc_h2/plant_config.yaml)
