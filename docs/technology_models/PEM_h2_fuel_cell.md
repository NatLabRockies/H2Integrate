# PEM Hydrogen Fuel Cell Model

The {py:class}`~h2integrate.converters.hydrogen.PEM_h2_fuel_cell.PEMH2FuelCellPerformanceModel`,
configured by {py:class}`~h2integrate.converters.hydrogen.PEM_h2_fuel_cell.PEMH2FuelCellPerformanceConfig`,
is an electrochemical model that simulates the conversion of hydrogen and oxygen into electricity
and water. It uses a polynomial fit of an I-V curve to determine the operating point based on
`electricity_command_value`, then reports `hydrogen_consumed`, `oxygen_consumed`, `water_out`,
`heat_out`, and `electricity_out` for each timestep. Its [configuration reference](#pem-fuel-cell-config-reference)
is embedded below.

The IV curve was extracted from the data in this GitHub repository [1](https://github.com/ECSIM/pem-dataset1). The model uses chemical reaction equations to calculate the consumed and produced commodities from the fuel cell reaction ([3](https://www.sciencedirect.com/science/article/pii/S0360319906005726), [4](https://www.sciencedirect.com/science/article/pii/S0360319924051577)).

The model is sized by `system_capacity_kw` and `n_stacks`. The number of cells per stack is calculated from the stack size, a fixed cell active area (400 cm²)([2](https://www.energy.gov/sites/prod/files/2018/02/f49/fcto_battelle_mfg_cost_analysis_1%20_to_25kw_pp_chp_fc_systems_jan2017_0.pdf)), and a maximum cell power density. Hydrogen and oxygen availability is checked against the demand at each timestep. If the available oxygen or hydrogen is insufficient for the requested power, the operating current is reduced to match the lowest available feedstock. Electricity output is clipped to the rating calculated from the rounded cell count. The model recalculates voltage from the adjusted current.

The model includes a simple degradation model, defined by the parameters `eol_eff_percent_loss`, which is the the end of life efficiency drop (e.g. 10% efficiency loss from beginning of life), and `uptime_hours_until_eol`, which is the number of hours until the fuel cell reached the end of its life (e.g. 40000 hours). From these two parameters, a constant degradation ratio is calculated, which is applied to the current voltage when the fuel cell is operating to determine accumulated degradation at each time step. Degradation can be applied by setting the `include_degradation_penalty` input to `True`. The default behavior of the fuel cell is to not include degradation. The degradation is taken into account by affecting the time until the stacks are replaced, for which the following financial parameters must also be added:
```yaml
technologies:
   PEM_fuel_cell:
      # performance_parameters, cost_parameters, etc.
      financial_parameters:
        capital_items:
          replacement_cost_percent: 0.15  # percent of capex
```
The degradation behavior assumes that the fuel cell will use more hydrogen to output the same electricity demand as it degrades, rather than reducing the electrical output.

The model does not represent warm-up delays or thermal dynamics; the declared `stack_temperature` input is not yet used in the
calculation. It supports one-hour time steps and also reports rated outputs, capacity factor,
and total and annual electricity production.


```{note}
The I-V curve is currently internally defined in the model and not adjustable.
```

(pem-fuel-cell-config-reference)=
## Performance Model

```{eval-rst}
.. autoclass:: h2integrate.converters.hydrogen.PEM_h2_fuel_cell.PEMH2FuelCellPerformanceConfig
   :no-members:
   :no-index:
```
