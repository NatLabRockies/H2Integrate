# Plant Configuration Reference

The plant configuration describes site locations, simulation time, technology connections, and
system-level finance. It is referenced from the top-level configuration with `plant_config`. See
[Defining Sites and Connecting Resources](defining_sites_and_resources.md) for resource-specific
examples, and the [Technology Configuration Reference](technology_config_reference.md) and
[Driver Configuration Reference](driver_config_reference.md) for the other input files.

## Top-level fields

| Field | Purpose |
|---|---|
| `name`, `description` | Identify and describe the plant configuration. |
| `sites` | Named sites with latitude, longitude, optional elevation, and named resource models. |
| `plant` | Plant lifetime and simulation time settings. |
| `technology_interconnections` | Connections between technologies and optional transport components. |
| `site_to_tech_connections` | Connections from site data or resource outputs to technology inputs. |
| `tech_to_dispatch_connections` | Connections from technologies to dispatch rules or dispatch controllers. |
| `system_level_control` | Optional system-level controller configuration. |
| `finance_parameters` | Finance groups, subgroups, and cost-year adjustment settings. |

The plant schema currently validates the fields documented in
[`plant_schema.yaml`](../../h2integrate/core/inputs/plant_schema.yaml).
## Sites

Each site is identified by a user-chosen key. Latitude and longitude are required; elevation is
optional. A site's `resources` mapping may contain multiple named resource models. Each resource
entry specifies a registered `resource_model` and its `resource_parameters`; the resource key is a
user-chosen name, not the model class name. Use `site_to_tech_connections` to connect site location
or resource data to technologies.

```yaml
sites:
  site_A:  # user-chosen site name
    latitude: 35.2018863
    longitude: -101.945027
    resources:
      wind_resource:  # user-chosen resource name
        resource_model: WTKNLRDeveloperAPIWindResource
        resource_parameters:
          resource_year: 2012
```

Resource models have model-specific data ranges and time-step requirements. Some API-backed wind
and solar resources support multiple years; see the [resource index](../resource/resource_index.md)
and the wind and solar resource pages.

## Plant lifetime and simulation

`plant.plant_life` is the project lifetime in years. `plant.simulation` controls the simulated
period and uses seconds for `dt`:

```yaml
plant:
  plant_life: 30
  simulation:
    dt: 3600
    n_timesteps: 8760
    start_time: "01/01 00:30:00"
    timezone: 0
```

`dt` and `n_timesteps` are required by the schema. The default `dt` is 3600 seconds and the
default `n_timesteps` is 8760. `start_time` and `timezone` are optional; timezone is the UTC offset
for the start time. Every performance model in the system must support the selected `dt`, and the
requested simulation period must be compatible with the connected resource data.

`n_timesteps_window` is optional and enables a time-marching simulation that advances the plant
a window of timesteps at a time; see [Time-Marching Simulation](time_marching_simulation.md).

## Technology and site connections

`technology_interconnections` lists source, destination, commodity or stream, and optionally a
transporter. For example, `- [wind, battery, electricity, cable]` connects wind electricity to a
battery through a cable. See [Connecting Technologies](connecting_technologies.md) for connection
forms, [Transport Components](../technology_models/transport.md) for cable and pipe behavior, and
[Combiners and Splitters](../technology_models/combiners_and_splitters.md) for combiner and splitter
behavior.

`site_to_tech_connections` connects a named site or resource to a technology. Resource data is
typically connected with a three-element entry such as
`[site.wind_resource, wind, wind_resource_data]`; site coordinates can also be mapped to technology
inputs. See [Defining Sites and Connecting Resources](defining_sites_and_resources.md) for the
supported forms and resource variable names.

`tech_to_dispatch_connections` is used when dispatch rules need information from technologies
upstream of a dispatch controller. Each pair identifies a source technology and the technology
whose dispatch model consumes it. For example, optimized battery dispatch commonly connects both
the upstream generator and battery to the battery controller:

```yaml
tech_to_dispatch_connections:
  - [wind, battery]
  - [battery, battery]
```

Declare the corresponding rule models in `tech_config.yaml`; the
[Pyomo Controllers](../control/technology_level_control/pyomo_controllers.md) guide explains the
heuristic and optimized patterns.

## System-level control

When present, `system_level_control` enables a plant-level controller. The strategy-specific
parameters are documented with each controller in the [System-Level Control](../control/system_level_control/system_level_control.md)
guide. For example, a demand-following configuration identifies the strategy and demand technology:

```yaml
system_level_control:
  control_strategy: DemandFollowingControl
  demand_component: electrical_load_demand
```

## Finance parameters

`finance_parameters` contains `finance_groups`, `finance_subgroups`, and
`cost_adjustment_parameters`. Groups define finance models and their inputs; subgroups select
technologies, a commodity stream, and one or more groups for an analysis. Cost adjustment converts
model costs to `target_dollar_year` using `cost_year_adjustment_inflation`. See
[Specifying Finance Parameters](specifying_finance_parameters.md) for the finance-group structure.

## Solver Options
A nonlinear solver is added to the system if any of the following cases are true:
- there are cyclic connections in `technology_interconnections`
- the plant config contains the `system_level_control` section
- the simulation is being run as time-marching (if `n_timesteps_window` is provided and different than `n_timesteps`)

If any of the above cases are True, you can specify the solver and additional solver options using the {py:class}`~h2integrate.core.solver_options.NLSolverOptionsConfig`. These are specified in the `plant_config` under the `simulation` section, with an example shown below:

```yaml
plant:
  simulation:
    nl_solver_options:
      solver_name: gauss_seidel
      maxiter: 50
      atol: 1.0e-10
      rtol: 1.0e-10
      iprint: 2
      debug_print: false
```

```{note}
If running a time-marching simulation, then the `solver_name` must be `"gauss_seidel"`.
```

If none of the above cases are true, then by default, the `om.NonlinearRunOnce` is used as the nonlinear solver and anything provided in `nl_solver_options` is unused.
