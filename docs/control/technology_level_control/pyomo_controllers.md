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

(pyomo-control)=
# Pyomo control framework
[Pyomo](https://www.Pyomo.org/about) is an open-source optimization software package. It is used in H2Integrate to facilitate modeling and solving control problems, specifically to determine optimal dispatch strategies for dispatchable technologies.

Pyomo control allows for the possibility of feedback control at specified intervals, but can also be used for open-loop control if desired. In the Pyomo control framework in H2Integrate, each technology can have control rules associated with them that are in turn passed to the Pyomo control component, which is owned by the storage technology. The Pyomo control component combines the technology rules into a single Pyomo model, which is then passed to the storage technology performance model inside a callable dispatch function. The dispatch function also accepts a simulation method from the performance model and iterates between the Pyomo model for dispatch commands and the performance simulation function to simulate performance with the specified commands. The dispatch function runs in specified time windows for dispatch and performance until the whole simulation time has been run.

An example of an N2 diagram for a system using the Pyomo control framework for hydrogen storage and dispatch is shown below. Note the control rules being passed to the dispatch component and the dispatch function, containing the full Pyomo model, being passed to the performance model for the battery/storage technology. Another important thing to recognize, in contrast to the open-loop control framework, is that the storage technology outputs (commodity out, SOC, unused commodity, etc) are passed out of the performance model when using the Pyomo control framework rather than from the control component.

Open `h2i_n2.html` in a browser to explore model groups, components, and variable connections.

```{code-cell} ipython3
:tags: [remove-input]

import os
import html
from pathlib import Path

import openmdao.api as om
from IPython.display import HTML, display

from h2integrate import H2IntegrateModel, EXAMPLE_DIR
from h2integrate.core.file_utils import temp_chdir

# Temporarily to an example directory to avoid saving in the documentation folder
with temp_chdir(EXAMPLE_DIR / "pyomo_heuristic_dispatch"):

  # Build and set up the model
  h2i_model = H2IntegrateModel("pyomo_heuristic_dispatch.yaml")
  h2i_model.setup()

  # Write interactive N2 HTML diagram
  om.n2(
      h2i_model.prob,
      outfile="h2i_n2.html",
      display_in_notebook=False, # set to True to display in-line in a notebook
      show_browser=False, # set to True to open in a browser at run time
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

The Pyomo control framework currently supports both a simple heuristic method and an optimized dispatch method for load following control.

## Controller and rule APIs

| Controller or rule | Configuration |
|---|---|
| {py:class}`~h2integrate.control.control_strategies.storage.heuristic_pyomo_controller.HeuristicLoadFollowingStorageController` | {py:class}`~h2integrate.control.control_strategies.storage.heuristic_pyomo_controller.HeuristicLoadFollowingStorageControllerConfig` |
| {py:class}`~h2integrate.control.control_strategies.storage.optimized_pyomo_controller.OptimizedDispatchStorageController` | {py:class}`~h2integrate.control.control_strategies.storage.optimized_pyomo_controller.OptimizedDispatchStorageControllerConfig` |
| {py:class}`~h2integrate.control.control_strategies.storage.plm_optimized_storage_controller.PeakLoadManagementOptimizedStorageController` | {py:class}`~h2integrate.control.control_strategies.storage.plm_optimized_storage_controller.PeakLoadManagementOptimizedStorageControllerConfig` |
| {py:class}`~h2integrate.control.control_rules.converters.generic_converter.PyomoDispatchGenericConverter` | {py:class}`~h2integrate.control.control_rules.converters.generic_converter.PyomoDispatchGenericConverterConfig` |
| {py:class}`~h2integrate.control.control_rules.storage.pyomo_storage_rule_baseclass.PyomoRuleStorageBaseclass` | {py:class}`~h2integrate.control.control_rules.storage.pyomo_storage_rule_baseclass.PyomoRuleStorageBaseclassConfig` |
| {py:class}`~h2integrate.control.control_rules.converters.generic_converter_min_operating_cost.PyomoDispatchGenericConverterMinOperatingCosts` | Constructed internally by optimized dispatch |
| {py:class}`~h2integrate.control.control_rules.storage.pyomo_storage_rule_min_operating_cost.PyomoRuleStorageMinOperatingCosts` | Constructed internally by optimized dispatch |

Storage controllers use commodity inflow and set-point profiles, configured storage limits, and
controller-specific forecasts or costs to construct a dispatch callable. The storage performance
model executes the callable and reports storage and commodity results. The heuristic rule
components expose Pyomo block-rule functions; the optimized load-following rules are constructed
internally and do not have separate YAML configuration classes.

The storage controllers inherit common parameters from
{py:class}`~h2integrate.control.control_strategies.pyomo_storage_controller_baseclass.PyomoStorageControllerBaseConfig`:

```{eval-rst}
.. autoclass:: h2integrate.control.control_strategies.pyomo_storage_controller_baseclass.PyomoStorageControllerBaseConfig
   :no-members:
   :no-index:
```

(heuristic-load-following-controller)=
## Heuristic Load Following Controller

The simple heuristic method is specified by setting the storage control to `HeuristicLoadFollowingStorageController`. When using the Pyomo framework, a `dispatch_rule_set` for each technology connected to the storage technology must also be specified. These will typically be `PyomoDispatchGenericConverter` for generating technologies, and `PyomoRuleStorageBaseclass` for storage technologies. More complex rule sets may be developed as needed.

For an example of how to use the heuristic Pyomo control framework with the `HeuristicLoadFollowingStorageController`, see

```{eval-rst}
.. minigallery::

   ../examples/getting_started/run_pyomo_heuristic_dispatch.py
```


(optimized-load-following-controller)=
## Optimized Load Following Controller
The optimized dispatch method is specified by setting the storage control to  `OptimizedDispatchStorageController`. Unlike the heuristic method, the optimized dispatch method does not use `dispatch_rule_set` as an input in the `tech_config`. The `OptimizedDispatchStorageController` method maximizes the load met while minimizing the cost of the system (operating cost) over each specified time window.

The optimized dispatch using Pyomo is implemented differently than the heuristic dispatch in order to be able to properly aggregate the individual Pyomo technology models into a cohesive Pyomo plant model for the optimization solver. The Pyomo plant model is from the perspective of the storage technology and is meant to track inflows of commodities and other parameters that might impact the dispatch of the storage from upstream technologies. Practically, this means that the Pyomo elements of the dispatch (including the individual technology models and the plant model) are not exposed to the main H2I code flow, and do not appear in the N2 diagram. The figure below shows a flow diagram of how the dispatch is implemented. The green blocks below represent what is represented in the N2 diagram of the system. The dispatch routine is currently self-contained within the storage technology of the system, though it includes solving an aggregated plant model in the optimization

```{note}
Optimized dispatch passes a `pyomo_dispatch_solver` callable to a storage performance model.
`StoragePerformanceBase` provides this interface, so optimized dispatch is not inherently limited
to the PySAM battery. To confirm that a storage model works with optimized dispatch:

- Check that the storage `performance_model` is derived from `StoragePerformanceBase`; the models
  listed in the [Storage Models](../../storage/storage_models_index.md) page are valid.
- Check that `tech_to_dispatch_connections` in `plant_config.yaml` lists the storage technology as the
  dispatching technology, for example `[battery, battery]`. Only then does the storage model add the
  `pyomo_dispatch_solver` input and run with feedback control.
- Check that the controller `commodity` matches the storage model `commodity`.

The [Pyomo-optimized dispatch integration test](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/pyomo_optimized_dispatch)
uses `PySAMBatteryPerformanceModel`.
```

![](./figures/Pyomo_dispatch_figure.png)

Within the `pyomo_dispatch_solver` routine, the Pyomo model is constructed and solved. To create the model, first the individual Pyomo technology models are created. Then, the Pyomo plant model is created to aggregate the individual modules. Each individual model defines parameters, variables and constraints for that technology. For storage technologies, storage-specific variables are defined (such as state of charge, etc.), as well as "system level" variables (such as the load demand signal, maximum system size, etc.). This is to enable the dispatch of systems without a grid connection. These are not defined in the plant Pyomo model because the plant Pyomo model only aggregates the existing technology models in order to enable a module definition of plants. The variables are connected between the individual and plant Pyomo models by defining endpoint ports for variable connections, and connecting these ports with Pyomo arcs. Once the Pyomo plant model is created, it is given to the solver and solved over the prediction horizon length (defaulting to 24 hours). The output of the dispatch solver is a list of storage technologies set points for the simulation duration that is passed to the storage performance model.

```{note}
We have exposed the optimization cost (weighting) values to the user in this implementation. This is good for visibility, but changing the cost values can change the behavior of the optimization. Some suggestions for setting weights:
- The `commodity_met_value` should be the largest (possibly by an order of magnitude) because this is what drives meeting the load for load following.
- The `cost_per_charge` value should not equal the `cost_per_discharge` value. If they are the same value, they can cause the optimizer to oscillate the battery. In general, `cost_per_charge` should be slightly lower than `cost_per_discharge`.
- The `cost_per_production` is the cost of the energy that is already produced (e.g. from wind). This can be set to 0 to encourage using incoming energy.
- The cost values are defined in units of "$/kW".
```

For an example of how to use the optimized Pyomo control framework with the `OptimizedDispatchStorageController`, see
- The [Pyomo-optimized dispatch integration test](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/pyomo_optimized_dispatch)

### Minimum operating-cost rules

The optimized controller creates `PyomoDispatchGenericConverterMinOperatingCosts` blocks for
upstream converter technologies and a `PyomoRuleStorageMinOperatingCosts` block for the dispatching
storage technology. These registered Pyomo rule classes define the per-technology variables and
constraints used by the controller; the optimized controller constructs them internally rather than
requiring them to be added as performance models.

```{eval-rst}
.. autoclass:: h2integrate.control.control_rules.converters.generic_converter_min_operating_cost.PyomoDispatchGenericConverterMinOperatingCosts
  :members: initialize_parameters
  :no-index:

.. autoclass:: h2integrate.control.control_rules.storage.pyomo_storage_rule_min_operating_cost.PyomoRuleStorageMinOperatingCosts
  :members: initialize_parameters
  :no-index:
```


This controller only allows one incoming electricity stream and does not apply optimal dispatch of that stream back through the upstream technologies (no feedback). The dispatch can handle more than one generation technology, but the incoming electricity must be combined using an H2I combiner before going to the storage component, and the `cost_per_production`, which is defined in the storage technology section, needs to include the cost of production for all production technologies. This could be done using the following:

```python
technology_interconnections: [
  ["wind", "combiner", "electricity", "cable"],
  ["solar", "combiner", "electricity", "cable"],
  ["combiner", "battery", "electricity", "cable"],
]

tech_to_dispatch_connections: [
  ["combiner", "battery"],
  ["battery", "battery"],
]
```

(optimized-demand-response-controller)=
## Optimized Demand Response Controller

Set `control_strategy` to `PeakLoadManagementOptimizedStorageController` to use this controller. It schedules a battery that serves two parties with different goals:

- The **local** party owns the battery and wants to lower its own electricity bill.
- The **upstream** party can call on the battery a limited number of times per month during high-price periods, paying an incentive each time it does.

(A common real-world example: a distribution cooperative owns the battery to cut its own bill, while the generation and transmission utility it buys power from is the upstream party.)

Given a price signal (`lmp_signal`) and the local party's demand (`demand_signal`), the controller picks a dispatch schedule that earns as much incentive revenue as possible while keeping the local party's cost low, without exceeding the monthly dispatch limit or the battery's state-of-charge limits.

The controller supports simulation timesteps from 5 minutes to 1 hour (`dt` from 300 to 3600 seconds). All time-based parameters (`event_duration`, `min_peak_separation`) are specified in physical time units (hours, minutes, etc.) and are internally converted to timesteps using `dt`.

The controller's configuration is:

```{eval-rst}
.. autoclass:: h2integrate.control.control_strategies.storage.plm_optimized_storage_controller.PeakLoadManagementOptimizedStorageControllerConfig
   :no-members:
   :no-index:
```

### Definitions

**Given:**
- $\lambda_t$ := `lmp_signal`: electricity price time series at timestep $t$ (\$/kWh)
- $\delta_t$ := `demand_signal`: consumer demand time series at timestep $t$ (kWh)
- $\Delta t$ := simulation timestep duration (hours), derived from `dt` in the plant config
- $\mathcal{W}$ := `peak_window`: set of timesteps eligible for dispatch (e.g., 12:00-20:00 each day)
- $\lambda_*$ := signal threshold = `signal_threshold_percentile`-th percentile of $\lambda_t$ over $\mathcal{W}$
- `min_peak_separation` := minimum required time between two eligible peaks, expressed as a ``{units, val}`` dict. When set, only the first eligible peak is chosen.
- $\mathcal{E}$ := eligible peak timesteps: $\{t \in \mathcal{W} : \lambda_t \geq \lambda_*\}$, respecting `min_peak_separation`
- `event_duration` := total duration of one discharge event, expressed as a ``{units, val}`` dict (e.g. ``{units: h, val: 4}`` for a 4-hour event)
- $\mathcal{D}$ := dispatch window: $\pm$`event_duration`/2 neighbourhoods around each peak in $\mathcal{E}$ (equals $\mathcal{E}$ when `event_duration` is not provided)
- $\gamma$ := incentive revenue per kWh discharged (\$/kWh). Specified directly via `performance_incentive`, or derived from `performance_incentive_per_event` (\$/event) as $\gamma = \gamma_{\text{event}} / (\tau \cdot \Delta t \cdot P_{\max})$
- $P_{\max}$ := `max_charge_rate` (kW): maximum charge and discharge rate
- $E_{\max} :=$ `max_capacity` $\times$ (`max_soc_fraction` $-$ `min_soc_fraction`): usable energy capacity (kWh)
- $\eta_c$ := `charge_efficiency`, $\quad \eta_d$ := `discharge_efficiency`
- $\text{SoC}_{\max}$ := `max_soc_fraction`, $\quad \text{SoC}_{\min}$ := `min_soc_fraction`
- $\text{upstream\_to\_local\_limit}$ := upper limit on power transmitted from the upstream party to the local party.
- `n_control_window_hours` := rolling horizon length in hours; converted to $T =$ `n_control_window_hours` / $\Delta t$ timesteps
- $\mathcal{T} := \{0, 1, \ldots, T-1\}$: timesteps in the current rolling window
- $\mathcal{M}_{y,m}$ := set of timesteps in calendar month $m$ of year $y$, for $m = 1, \ldots, 12$
- $N_{\max}$ := `n_max_events`: maximum number of discharge events per calendar month; the budget is tracked separately for each year and month
- $\tau$ := `steps_per_event` : number of timesteps per event (1 when `event_duration` is not provided)
- $B_{y,m}$ := remaining event budget for calendar month $m$ of year $y$ = $N_{\max}$ minus events already dispatched in prior windows in that same year and month
- $s_t := $ `{commodity}_set_point`$_t$ $-$ `{commodity}_in`$_t$: a net demand signal, positive when the system needs discharge and negative when it has surplus to absorb. The raw `{commodity}_set_point` a system-level controller (SLC) writes for a storage tech with its own controller is a combined *gross* demand signal. Outside SLC, `{commodity}_set_point` defaults to the performance model's static `demand_profile`. Only enforced as a constraint (below) when `constrain_dispatch_to_set_point` is `True` (default `False`).

### Dispatch Window Construction

Before the MILP is solved, the dispatch window $\mathcal{D}$ is built in two steps:

**Step 1 : Peak selection:** Within $\mathcal{W}$, timesteps at or above the `signal_threshold_percentile` of $\lambda_t$ are marked eligible: $\mathcal{E} = \{t \in \mathcal{W} : \lambda_t \geq \lambda_*\}$. If `min_peak_separation` is set, only the first peak is chosen.

**Step 2 : Event window expansion:** If `event_duration` is specified, each peak in $\mathcal{E}$ is expanded by $\pm$ `event_duration`/2 timesteps to form $\mathcal{D}$. If `event_duration` is not provided, $\mathcal{D} = \mathcal{E}$.

### Decision Variables

- $u_{up,t} \in \{0, 1\}$ := discharge binary: 1 if a discharge event at the upstream party's command is active at timestep $t$; used for event counting and window feasibility constraints only
- $u_{loc,t} \in \{0, 1\}$ := discharge binary: 1 if a discharge event at the local party's command is active at timestep $t$; used for event counting and window feasibility constraints only
- $v_t \in \{0, 1\}$ := charge binary: 1 if a charge event is active at timestep $t$
- $p^d_{up,t} \in [0,\, P_{\max}]$ := discharge power (kW) dispatched at the upstream party's command at timestep $t$
- $p^d_{loc,t} \in [0,\, P_{\max}]$ := discharge power (kW) dispatched at the local party's command at timestep $t$
- $pc_{t} \in [0,\, P_{\max}]$ := charge power (kW) consumed at timestep $t$
- $p_{up2loc,t}$  := power supplied by the upstream party to the local party at timestep $t$
- $\text{SoC}_t \in [\text{SoC}_{\min},\, \text{SoC}_{\max}]$ := state of charge (fraction) at timestep $t$

### Optimization Problem

This optimization is executed for each rolling window. At each window boundary the terminal SoC is carried forward as the initial condition for the next window.

#### Objective

Minimize the local party's cost and maximize total incentive revenue over the optimization window:

$$
\min_{u_{up,t},u_{loc,t},v_t,p^d_{up,t},p^d_{loc,t},pc_t,\text{SOC}_t,p_{up2loc,t}} \quad
\Delta t \cdot \sum(f(\lambda_t) \cdot p_{up2loc,t})
-\gamma \cdot \Delta t \sum_{t \in \mathcal{T}} p^d_{up,t}
$$

where $f(\lambda_t)$ describes the price the upstream party charges the local party.

The factor $\Delta t$ converts power (kW) to energy (kWh), so the objective is correctly scaled for any supported timestep resolution.

### Constraints

- Dispatch only within the event window $\mathcal{D}$:

$$
u_{up,t} = 0 \qquad \forall\, t \notin \mathcal{D}
$$

- Maximum $N_{\max}$ discharge events per calendar year and month. Because `event_duration` fixes each event to exactly $\tau$ timesteps, the event cap translates directly into a timestep cap:

$$
\sum_{t \in \mathcal{M}_{y,m} \cap \mathcal{T}} u_{up,t} \leq B_{y,m} \cdot \tau \qquad \forall\, y,m
$$

After each window is solved, events are counted via rising-edge detection (a new event begins whenever $u_{up,t} = 1$ and $u_{up,t-1} = 0$). Usage is tracked by calendar year and month, so each year and month has its own budget: for example, January's budget resets at the start of each new year. The same year and month reset applies to the cycled-energy budget used during Exclusive Control Months.

- Power is zero when the binary is 0, and at most $P_{\max}$ when it is 1:

$$
p^d_{up,t} \leq P_{\max} \cdot u_{up,t} \qquad \forall\, t \in \mathcal{T}
$$

$$
p^d_{loc,t} \leq P_{\max} \cdot u_{loc,t} \qquad \forall\, t \in \mathcal{T}
$$

$$
p_{c,t} \leq P_{\max} \cdot v_t \qquad \forall\, t \in \mathcal{T}
$$

- SoC evolution with continuous charge and discharge power:

$$
\text{SoC}_{t} = \text{SoC}_{t-1} + \frac{\eta_c \cdot p_{c,t}\cdot \Delta t }{E_{\max}} - \frac{p^d_{up,t} \cdot \Delta t}{\eta_d \cdot E_{\max}} - \frac{p^d_{loc,t} \cdot \Delta t}{\eta_d \cdot E_{\max}} \qquad \forall\, t \in \mathcal{T},\, t > 0
$$

- SoC bounds:

$$
\text{SoC}_{\min} \leq \text{SoC}_t \leq \text{SoC}_{\max} \qquad \forall\, t \in \mathcal{T}
$$

- No simultaneous charge and discharge:

$$
u_{up,t} + u_{loc,t} + v_t \leq 1 \qquad \forall\, t \in \mathcal{T}
$$

- No charging during the dispatch window (battery reserved for discharge):

$$
v_t = 0 \qquad \forall\, t \in \mathcal{D}
$$

- **Optional** (`constrain_dispatch_to_set_point: True`): cap dispatch at what the system-level controller (SLC) actually needs/can absorb, on top of the $P_{\max}$ bound above:

$$
p_{d,t} \leq \max(s_t,\, 0), \qquad p_{c,t} \leq \max(-s_t,\, 0) \qquad \forall\, t \in \mathcal{T}
$$

- Variable domains:

$$
u_{up,t} \in \{0, 1\}, u_{loc,t} \in \{0, 1\}, \quad v_t \in \{0, 1\} \qquad \forall\, t
$$

$$
p^d_{up,t},\,p^d_{loc,t},\, p_{c,t} \in [0,\, P_{\max}] \qquad \forall\, t
$$

$$
\quad p_{up2loc,t} \in [0,\, \text{upstream\_to\_local\_limit}] \qquad \forall\, t
$$

$$
\quad \text{SoC}_t \in [\text{SoC}_{\min},\, \text{SoC}_{\max}] \qquad \forall\, t
$$

- Energy balance for the local party:

$$
\delta_t = p_{up2loc,t} + p^d_{up,t} + p^d_{loc,t} - p_{c,t}
$$


The PLM-optimized dispatch integration test performs the optimization with a synthetic LMP signal and demand signal. The look-ahead horizon (`n_control_window_hours`) controls how many hours are optimized at once. Larger values improve solution quality but increase solve time. See the [PLM-optimized dispatch integration test configuration](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/plm_optimized_dispatch) and figure below for results.

![](./figures/plm_optimized_dispatch.png)

where peak windows are shown in light orange blocks and peak events are shown in dark orange blocks.

### Seasonal switching: Exclusive Control Months

Setting `exclusive_control_months` turns on a seasonal split: in listed months, the upstream party controls the battery as described above. In every other month, control switches to the local party, who instead runs the battery purely to lower its own bill.

- `exclusive_control_months`: list of calendar months (1-12) the upstream party controls, e.g. `[12, 1, 2, 3]` for winter only.
  - `None` (default): feature off, the upstream party always controls the battery.
  - `[]`: the local party always controls the battery.

Each rolling window is solved one way or the other, but never solved simultaneously - `setup()` raises an error if `n_control_window_hours` spans both the control schemes.

During Exclusive Control Months, the discharge cap switches from a monthly event count (`n_max_events`) to a monthly cycled-energy budget (`max_cycles_per_day`). This energy budget is tracked separately for each calendar month and resets at the start of each new year. The budget uses a 365-day year, so February always has 28 days, including in leap years. `peak_window` switches roles from "eligible to discharge" to "no charging allowed" (e.g. a utility's Class A Peak Period).

#### Local-control bill minimization

In local-control months, the battery instead minimizes the local party's bill: a flat energy charge (`energy_rate`) plus a demand charge (`demand_charge_rate`) on the month's single highest net load within `demand_charge_window`. The objective also includes a tiny penalty on total charge/discharge throughput - with a flat energy rate, a matched charge/discharge pair that cancels out is otherwise free, so without that penalty the solver could add pointless extra cycling at no cost.

### Use as a system-level control (SLC) sub-controller

Like every other storage controller, `PeakLoadManagementOptimizedStorageController` can also be used as a storage tech's sub-controller under a [system-level controller](../system_level_control/system_level_control.md). Declaring `control_strategy` on the tech is what SLC's storage-tech classification looks for, and the SLC's `{tech_name}_{commodity}_set_point` output is wired to the tech group the same way regardless of which mechanism populates the input, so no extra wiring is required. Set `constrain_dispatch_to_set_point: true` to have the SLC's demand signal cap dispatch as described above.
