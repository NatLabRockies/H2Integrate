# Shell-and-Tube Heat Exchanger

This model consists of a steady-state shell-and-tube heat exchanger (HX) model that transfers heat between two liquid streams, a process stream and a working stream. This model includes both performance and cost components:

- performance model: `ShellTubeHXPerformanceModel`
- cost model: `ShellTubeHXCostModel`

The performance model resolves temperature profiles along the exchanger with a segment-by-segment (finite-volume) counter-current solver, using [CoolProp](http://www.coolprop.org/) for temperature- and pressure-dependent fluid properties. Along with outlet stream states, it reports thermal performance metrics (heat duty, effectiveness, NTU, overall heat transfer coefficient), hydraulic metrics (pressure drops, pump power), and second-law metrics (entropy generation, exergy destruction). The cost model estimates capital and operating costs from the heat transfer area using the correlation in Sinnott and Towler (2021).

```{note}
The model assumes steady-state operation at each timestep and does not account for dynamic effects such as thermal inertia between timesteps. It makes sure heat flows from the hotter fluid to the colder fluid, but its other physical checks are limited. Use physically reasonable inputs, and check results with the summary and plotting utilities described in [Diagnostics](#hx-diagnostics).
```

## Streams

The heat exchanger connects two [multivariable streams](../user_guide/connecting_technologies.md), each made up of `mass_flow` (kg/s), `temperature` (degC), and `pressure` (bar) time series:

| Stream | Nominal side | Description |
| --- | --- | --- |
| `process_fluid` | Tube side | The fluid that the HX heats or cools before it continues to a downstream component. |
| `working_fluid` | Shell side | The utility fluid that brings heat to, or removes heat from, the process fluid. |

The model has inputs `process_fluid:<variable>_in` and `working_fluid:<variable>_in` and outputs `process_fluid:<variable>_out` and `working_fluid:<variable>_out`. Mass flow passes through unchanged, temperature changes due to heat transfer, and pressure drops by the respective side's hydraulic pressure loss. The inlet inputs default to the inlet values in the configuration as specified by the user, so the model can also run without upstream connections.

The solver needs the hot stream on the tube side to preserve physical sense. If the working fluid enters hotter than the process fluid at a timestep, the model swaps the two streams for that timestep, so the tube-side geometry applies to the working fluid and the shell-side geometry applies to the process fluid. Results go back to the correct streams, and the `roles_swapped` output marks the timesteps where this happened.

## Performance model

### Solution method

At each timestep the model solves the exchanger as a counter-current exchanger split into `N_seg` axial segments of equal heat transfer area, $A_{seg} = \pi D_o L N_{tubes} / N_{seg}$:

1. Guess the cold-stream outlet temperature at the hot-stream inlet end ($x = 0$).
2. March from $x=0$ to $x=L$. In each segment, evaluate the fluid properties, the local heat transfer coefficients, and the overall coefficient $U_i$, then apply an energy balance:

   $$
   \dot{Q}_i = U_i A_{seg} \left(T_{h,i} - T_{c,i}\right)
   $$

   $$
   T_{h,i+1} = T_{h,i} - \frac{\dot{Q}_i}{\dot{m}_h c_{p,h}}, \qquad
   T_{c,i+1} = T_{c,i} - \frac{\dot{Q}_i - \dot{Q}_{loss,i}}{\dot{m}_c c_{p,c}}
   $$

   where $\dot{Q}_{loss,i} = U_{loss} A_{shell,seg} (T_{c,i} - T_{amb})$ is an optional heat loss from the shell to ambient (zero by default).
3. Use bisection (a shooting method) to adjust the guessed outlet temperature, within $[T_{c,in} + 10^{-3}, T_{h,in} - 10^{-3}]$, until the marched cold temperature at $x=L$ matches the actual cold inlet temperature to within `fzero_tol`.

The model evaluates fluid properties at each stream's inlet pressure using CoolProp's `PropsSI` function for density, viscosity, specific heat, thermal conductivity, and Prandtl number.

Each timestep is solved independently, even when its inlet mass flows, temperatures, and pressures match an earlier timestep. Repeated inlet conditions therefore repeat the segment-by-segment solve and its property evaluations.

### Heat transfer correlations

**Tube side (hot stream).** For $Re < $ `Re_laminar_max`, the model uses a developing-flow laminar correlation based on the Graetz number, $Gz = Re\,Pr\,D_i / L_{seg}$:

$$
Nu_t = 3.66\left(1 - e^{-Gz/20}\right), \quad 1 \le Nu_t \le 3.66
$$

At higher Reynolds numbers, it uses Sieder-Tate by default, or Dittus-Boelter if `use_SiederTate_tube` is `False`:

$$
Nu_t = 0.027\,Re^{0.8} Pr^{1/3} \left(\frac{\mu_b}{\mu_w}\right)^{0.14}
\qquad \text{or} \qquad
Nu_t = 0.023\,Re^{0.8} Pr^{0.4}
$$

The wall viscosity $\mu_w$ is evaluated at the mean of the local hot and cold temperatures. If `use_wall_viscosity_correction` is `False`, $\mu_w = \mu_b$.

**Shell side (cold stream).** The Kern method uses the equivalent diameter $D_e = 4\left(p_t^2 - \pi D_o^2/4\right)/(\pi D_o)$ and the crossflow area $S_m = D_{shell}\,B\,(1 - \text{baffle cut})$, where $p_t$ is the tube pitch and $B$ is the baffle spacing. With $G_s = \dot{m}_c / S_m$ and $Re_s = G_s D_e / \mu$:

$$
Nu_s = 0.36\,Re_s^{0.55} Pr^{1/3} \quad (Re_s \ge 2000)
$$

For $Re_s < 2000$, the model uses the same laminar form as the tube side, with the baffle spacing as the characteristic length. The resulting coefficient $h_o = Nu_s\,k / D_e$ is multiplied by the correction factor `F_shell`.

**Overall coefficient.** The overall coefficient for each segment, referenced to the tube outer area, includes the film, fouling, and wall resistances:

$$
\frac{1}{U} = \frac{1}{h_o} + R_{f,o} + \frac{D_o \ln(D_o/D_i)}{2 k_w} + \frac{D_o}{D_i h_i} + R_{f,i}\frac{D_o}{D_i}
$$

The wall conductivity $k_w$ comes from `tube_material` unless you set `k_wall_W_mK`.

### Hydraulics and pumping

The model calculates pressure drops with fluid properties at the mean stream temperatures.

- **Tube side:** The friction factor is $f = 64/Re$ for laminar flow or $f = 0.3164\,Re^{-0.25}$ (Blasius) otherwise. The flow path length is $L \cdot N_{passes}$. Minor losses use $K = 2 + 1.5\,(N_{passes} - 1)$ for the inlet, the exit, and the return bends.
- **Shell side (Kern):** $\Delta p_s = 4 f_s \frac{G_s^2}{2\rho} N_b$, where $f_s = 64/Re_s$ for $Re_s < 2000$ and $f_s = 0.14\,Re_s^{-0.2}$ otherwise, and $N_b = \max(1, \lfloor L/B \rfloor - 1)$.
- **Pump power:** $P_{pump} = \sum \dot{m}\,\Delta p / (\rho\,\eta_{pump})$ over both sides.

Each outlet pressure equals its inlet pressure minus that side's pressure drop.

### Global and second-law metrics

From the solved profiles, the model calculates:

- total heat transfer rate $\dot{Q} = \sum_i \dot{Q}_i$
- overall heat transfer coefficient $U = \dot{Q} / (A_o\,\mathrm{LMTD})$
- effectiveness $\varepsilon = \dot{Q} / \left[C_{min}(T_{h,in} - T_{c,in})\right]$
- number of transfer units $NTU = U A_o / C_{min}$
- heat capacity rate ratio $C_r = C_{min}/C_{max}$
- entropy generation rate $\dot{S}_{gen} = \sum_i \dot{Q}_i \left(1/T_{c,i} - 1/T_{h,i}\right)$, with temperatures in K
- exergy destruction rate $\dot{X}_{dest} = T_0 \dot{S}_{gen}$, where $T_0$ is `T0_env_K`

### Outputs

All outputs are time series of length `n_timesteps`.

| Output | Units | Description |
| --- | --- | --- |
| `process_fluid:{mass_flow,temperature,pressure}_out` | kg/s, degC, bar | Process-fluid outlet state |
| `working_fluid:{mass_flow,temperature,pressure}_out` | kg/s, degC, bar | Working-fluid outlet state |
| `total_heat_transfer_rate` | kW | Heat transferred between the streams |
| `hx_effectiveness` | - | Heat exchanger effectiveness |
| `number_of_transfer_units` | - | NTU |
| `heat_capacity_rate_ratio` | - | $C_{min}/C_{max}$ |
| `overall_heat_transfer_coefficient` | W/m²/K | LMTD-based global $U$ |
| `pressure_drop_process_fluid` | Pa | Process-side pressure drop |
| `pressure_drop_working_fluid` | Pa | Working-side pressure drop |
| `pump_power` | kW | Combined pump power for both sides |
| `entropy_generation_rate` | W/K | Entropy generation from heat transfer |
| `exergy_destruction_rate` | kW | Exergy destroyed by heat transfer |
| `roles_swapped` | - | 1 if the working fluid entered hotter than the process fluid |
| `no_heat_transfer` | - | 1 if the inlet temperatures were too close for heat transfer |
| `solver_warning` | - | 1 if the solver result at that timestep is unreliable |

(hx-diagnostics)=
### Guardrails and diagnostics

- **Configuration checks:** The configured default inlet temperatures must be in the single-phase liquid range of each fluid at its configured pressure, meaning at or above the CoolProp minimum temperature and below the boiling point. Otherwise, the model raises a `ValueError` during setup.
- **Per-timestep inlet checks:** Inlet mass flows and pressures must be positive and finite, and inlet temperatures must be in the single-phase liquid range at that timestep's pressure. If not, the model raises `om.AnalysisError` with the failing timesteps, so optimization drivers can treat the point as a failed evaluation. The model also raises `om.AnalysisError` if the solver's trial temperatures go outside CoolProp's valid range, or if a pressure drop is larger than its inlet pressure.
- **No heat transfer:** If the inlet temperatures differ by less than `min_inlet_temp_diff_K`, both streams pass through at their inlet temperatures. Thermal outputs are zero, pressure drops and pump power are still calculated, and `no_heat_transfer` is set.
- **Solver warnings:** If bisection can't bracket a solution or the hot and cold profiles cross, `solver_warning` is set.
- **Pinch warnings:** The model issues a `UserWarning` for timesteps whose minimum temperature approach is below `pinch_threshold_K`. It also issues warnings that list the no-heat-transfer and solver-warning timesteps.
- **Detailed output:** Set `print_summary: True` to print a detailed report for each heat-transfer timestep, including energy-balance errors, flow regimes, velocities, a lumped-LMTD cross-check, and metal and fluid inventories. Set `enable_plot: True`, with `plot_dir` and/or `show_plot`, to plot temperature, heat flux, $U$, and Reynolds number profiles along the exchanger. Repeated inlet conditions produce repeated reports and plots; no-heat-transfer timesteps skip these detailed diagnostics.

```{note}
The current implementation has these limitations:
- `layout` is stored but doesn't yet affect the shell-side calculations.
- `Re_turb_min` is used only to classify the flow regime in the summary output. The heat transfer correlations switch from laminar to turbulent at `Re_laminar_max`.
```

### Configuration

The required performance parameters are the default inlet stream states and the core geometry: `process_fluid_temp_C`, `working_fluid_temp_C`, `process_fluid_mass_flow_kg_s`, `working_fluid_mass_flow_kg_s`, `N_tubes`, `N_passes`, `L_tube_m`, `D_o_m`, `t_wall_m`, and `D_shell_m`. All other parameters have defaults. Fluids can be any CoolProp fluid name, such as `"Water"` or `"INCOMP::MEG-30%"`. Supported tube and shell materials are `"carbon_steel"`, `"stainless_304"`, and `"copper"`.

```{eval-rst}
.. autoclass:: h2integrate.converters.heat.shell_tube_hx_performance_model.ShellTubeHXPerformanceModelConfig
   :no-index:
   :no-members:
```

## Cost model

`ShellTubeHXCostModel` estimates the installed cost of a U-tube shell-and-tube heat exchanger from its heat transfer area $S$ (m²), using the Sinnott and Towler (2021) correlation:

$$
\text{CapEx} = \left(a + b\,S^{n}\right) \cdot \frac{\text{CEPCI}_{2022}}{\text{CEPCI}_{2010}} \cdot f_{install} \cdot f_{material}
$$

where $a = 28{,}000$, $b = 54$, $n = 1.2$, and the CEPCI ratio is $816 / 532.9$. Fixed OpEx is `opex_percentage` of CapEx per year, 4% by default. Costs are in 2022 USD.

| Parameter | Default | Description |
| --- | --- | --- |
| `hx_transfer_area` | 10.0 | Heat transfer area in m². The correlation is valid for $10 \le S < 1000$. |
| `install_factor` | 1.61 | Installation factor |
| `material_factor` | 1.0 | Material factor. Use 1.0 for carbon steel and higher values for alloys. |
| `opex_percentage` | 0.04 | Annual OpEx as a fraction of CapEx |
| `cost_year` | 2022 | Cost year. Only 2022 is supported. |

`hx_transfer_area`, `install_factor`, and `material_factor` are also OpenMDAO inputs, so you can connect them or use them as design variables.

```{tip}
The performance model doesn't output the heat transfer area. To keep the cost model consistent with the performance geometry, set `hx_transfer_area` to the outer tube area, $\pi D_o L_{tube} N_{tubes}$.
```

## Example usage

The following example represents a year with one steady-state timestep. In a water-to-water exchanger, 18 kg/s of process water enters at 90 °C and is cooled by 40 kg/s of working water that enters at 30 °C. Increasing `n_timesteps` repeats the solve at every timestep, including when inlet conditions are constant. The performance model solves a steady state at each timestep; changing the timestep length does not introduce transient heat storage.

Name the technology `hx` in the technology configuration, `tech_config.yaml`, and set its performance and cost models:

```yaml
name: technology_config
description: Water-to-water shell-and-tube heat exchanger
technologies:
  hx:
    performance_model:
      model: ShellTubeHXPerformanceModel
    cost_model:
      model: ShellTubeHXCostModel
    model_inputs:
      performance_parameters:
        process_fluid_name: Water
        working_fluid_name: Water
        process_fluid_temp_C: 90.0
        working_fluid_temp_C: 30.0
        process_fluid_mass_flow_kg_s: 18.0
        working_fluid_mass_flow_kg_s: 40.0
        process_fluid_pressure_bar: 1.0
        working_fluid_pressure_bar: 1.0
        N_tubes: 192
        N_passes: 2
        L_tube_m: 4.9
        D_o_m: 0.01905
        t_wall_m: 0.002
        D_shell_m: 0.591
      cost_parameters:
        hx_transfer_area: 56.3  # pi * D_o_m * L_tube_m * N_tubes
        install_factor: 1.61
        material_factor: 1.0
        opex_percentage: 0.04
        cost_year: 2022
```

The plant configuration, `plant_config.yaml`, defines an annual simulation. This stand-alone example uses the inlet stream defaults from `performance_parameters`; connections to the stream inputs can supply varying inlet conditions in a larger OpenMDAO model. Note that the current computation time of the heat exchanger solver is non-trivial and that the below example would take approximately ~70 minutes; as such, there are plans to improve the models computational performance that will be available in the future.

```yaml
name: plant_config
description: Stand-alone heat exchanger with one steady-state timestep
plant:
  plant_life: 30
  simulation:
    n_timesteps: 8760
    dt: 3600
```

Load these two configuration files into `H2IntegrateModel` and read the results:

```python
from h2integrate import H2IntegrateModel, load_yaml

model = H2IntegrateModel(
    {
        "name": "shell_tube_hx",
        "driver_config": {
            "name": "driver_config",
            "general": {"folder_output": "outputs", "create_om_reports": False},
        },
        "technology_config": load_yaml("tech_config.yaml"),
        "plant_config": load_yaml("plant_config.yaml"),
    }
)
model.run()
prob = model.prob

# Performance outputs are time series with one entry per timestep.
print(prob.get_val("hx.process_fluid:temperature_out", units="degC")[0])  # ~57.4 degC
print(prob.get_val("hx.working_fluid:temperature_out", units="degC")[0])  # ~44.7 degC
print(prob.get_val("hx.total_heat_transfer_rate", units="kW")[0])  # ~2462 kW
print(prob.get_val("hx.hx_effectiveness")[0])  # ~0.54
print(prob.get_val("hx.pump_power", units="kW")[0])  # ~0.28 kW
print(prob.get_val("hx.CapEx", units="USD"))  # ~$85,800
print(prob.get_val("hx.OpEx", units="USD/year"))  # ~$3,430/year
prob.cleanup()
```

## API details

For full API details, see the [`ShellTubeHXPerformanceModel`](../_autosummary/h2integrate.converters.heat.shell_tube_hx_performance_model) and [`ShellTubeHXCostModel`](../_autosummary/h2integrate.converters.heat.shell_tube_hx_cost_model) API documentation.

## References

- Sinnott, R. K., and Towler, G. (2021). *Chemical Engineering Design: Principles, Practice and Economics of Plant and Process Design* (3rd ed.). Butterworth-Heinemann.
- Kern, D. Q. (1950). *Process Heat Transfer*. McGraw-Hill.
- Sieder, E. N., and Tate, G. E. (1936). Heat transfer and pressure drop of liquids in tubes. *Industrial & Engineering Chemistry*, 28(12), 1429-1435.
