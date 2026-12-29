---
jupytext:
  text_representation:
    extension: .md
    format_name: myst
    format_version: 0.13
    jupytext_version: 1.18.1
kernelspec:
  display_name: Python 3.11.13 ('h2i_env')
  language: python
  name: python3
---

(slc-demand-following)=
# Demand Following System Level Controller

The {py:class}`~h2integrate.control.control_strategies.system_level.demand_following_control.DemandFollowingControl`
aims to fully meet the demand and does not have any inputs related to cost. It inherits its
technology and demand interface from
{py:class}`~h2integrate.control.control_strategies.system_level.system_level_control_baseclass.SystemLevelControlBase`.
Its nonlinear solver settings use
{py:class}`~h2integrate.core.solver_options.NLSolverOptionsConfig`.

The N2 diagram below shows an example system using the demand following controller with wind, natural gas, and battery storage technologies.
The full [demand following example](../../auto_examples/system_level_control/run_demand_following) runs the same plant with no battery, with a battery, and with a battery that has its own open-loop controller.

```{code-cell} ipython3
:tags: [remove-input]

from h2integrate.core.h2integrate_model import H2IntegrateModel
import openmdao.api as om
import os

import html
from pathlib import Path

from IPython.display import HTML, display

from h2integrate import EXAMPLE_DIR
from h2integrate.core.file_utils import temp_chdir

with temp_chdir(EXAMPLE_DIR / "system_level_control/demand_following/"):

    h2i_model = H2IntegrateModel("wind_ng_battery_controller_demand.yaml")
    h2i_model.setup()

    om.n2(
        h2i_model.prob,
        outfile="h2i_n2.html",
        display_in_notebook=False,
        show_browser=False,
    )

    n2_html = "h2i_n2.html"
    n2_srcdoc = html.escape(Path(n2_html).read_text(encoding="utf-8"))

display(
    HTML(
        f'<div style="width:100%; height:600px; overflow:auto; margin:0; padding:0; border:0;">'
        f'<iframe srcdoc="{n2_srcdoc}" '
        'style="display:block; width:200%; height:600px; border:0; margin:0; padding:0; background:transparent;" '
        'loading="lazy"></iframe>'
        '</div>'
    )
)
```

## Dispatch Logic

The demand is satisfied in a fixed priority order, and each step's shortfall or surplus is passed to the next:

1. **Fixed technologies** produce without a set-point; their output is subtracted from demand.

2. **Flexible technologies** run at their available capacity. Their total output is subtracted from the demand, which may drive the residual demand negative (surplus).

3. **Storage technologies** receive the residual demand (which may be positive or negative). When residual demand is positive the storage is commanded to discharge; when negative it is commanded to charge. If multiple storage technologies produce the demanded commodity, the residual demand is
split **evenly** across them (each receives ``demand / n_storage``).

4. **Dispatchable technologies** cover any remaining positive demand after storage. The remaining demand (floored at zero) is split **evenly** across all dispatchable technologies that produce the demanded commodity (each receives ``remaining_demand / n_dispatchable``).

### Example Configuration

```yaml
system_level_control:
  control_strategy: DemandFollowingControl
  demand_component: electrical_load_demand
```

Configure the plant solver separately under `plant.simulation.nl_solver_options`; see
[Solver Options](#plant-solver-options).

## Inputs and Outputs

The inputs for technologies classified as `flexible`, `dispatchable`, and `storage` are:

- `f"{tech_name}_{tech_output_commodity}_out"`
- `f"{tech_name}_rated_{tech_output_commodity}_production"`
- `f"{tech_name}_{tech_output_commodity}_demand"`

The inputs for technologies classified as `feedstock` are:
- `f"{tech_name}_{commodity}_out"`

The controller emits `{tech_name}_{commodity}_set_point` for each controlled technology.
The framework derives technology classification and topology from the plant and technology
configuration; those internal topology options are not authored directly by users.

## Systems with Heterogeneous Commodities

The `DemandFollowingControl` controller can be used in hybrid systems where technologies produce different commodities.
For example, in a system where an electrolyzer produces hydrogen and the demand commodity is hydrogen, the controller can set the electricity-generating *curtailable* technologies' set-points to meet the hydrogen demand.

This framework provides a starting point for hybrid energy system control but is intended to be extended with more sophisticated strategies for complex multi-commodity systems.

## Limitations

- No cost awareness: The controller dispatches technologies purely to meet demand without considering operational costs, commodity prices, or economic optimization.
- Even splitting across storage: When multiple storage technologies produce the demanded commodity, the residual demand is divided evenly among them (`demand / n_storage`), regardless of differences in capacity, state of charge, or efficiency.
- Even splitting across dispatchable technologies: Similarly, any remaining demand after storage dispatch is split evenly across all dispatchable technologies (`remaining_demand / n_dispatchable`), without accounting for marginal costs or capacity constraints.
- The dispatch order is currently fixed in the following order:
  1. fixed
  2. flexible
  3. storage
  4. dispatchable

```{eval-rst}
.. minigallery::

   ../examples/system_level_control/run_demand_following.py
```
