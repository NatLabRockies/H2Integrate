(connecting_technologies:overview)=
# Connecting technologies

This guide covers how to connect different technologies within H2Integrate, focusing on the `technology_interconnections` configuration and the power combiner and splitter components that enable complex system architectures.

## Technology interconnections overview

The `technology_interconnections` section in your plant configuration file defines how different technologies are connected within your system.
This is how the H2I framework establishes the necessary OpenMDAO connections between your components based on these specifications.

When technology connections contain feedback cycles, H2Integrate uses a nonlinear plant solver. See [Solver Options](#plant-solver-options) to configure it.

### Configuration format

Technology interconnections are defined as an array of arrays in your `plant_config.yaml`:

```yaml
technology_interconnections: [
  ["source_tech", "destination_tech", "variable_name", "transport_type"],
  ["tech_a", "tech_b", "shared_parameter"],
  ["tech_a", "tech_b", ["tech_a_param_name", "tech_b_param_name"]],
  # ... more connections
]
```

There are two connection formats:

#### 4-element connections (transport components)
```yaml
["source_tech", "destination_tech", "variable_name", "transport_type"]
```

- **source_tech**: Name of the technology providing the output
- **destination_tech**: Name of the technology receiving the input
- **variable_name**: The type of variable being transported (e.g., "electricity", "hydrogen", "ammonia")
- **transport_type**: The transport component to use (e.g., "cable", "pipe")

For commodity transport connections, a technology normally sends each commodity to at most one
non-demand destination and receives it from at most one source. Use a splitter to supply multiple
destinations or a combiner to receive from multiple sources. Different commodities are counted
separately. A source feeding storage may have up to two output connections for that commodity.
Demand-classified reporting components do not count as destinations, but routing a commodity both
directly to a consumer and through a demand component to another consumer would double-count it.

```{note}
"cable" and "pipe" are transport components that are internal to H2I and do not need to be defined in the technology configuration file. The "cable" can only transport electricity, and the "pipe" can transport a handful of commodities that are commonly used in H2I models (such as hydrogen, co2, methanol, ammonia, water, etc). To transport a commodity that is *not* supported with by "cable" or "pipe" transporters, the `GenericTransporterPerformanceModel` can be used instead. Example usage of the generic transporter is available in Example 21.
```

#### 3-element connections (direct connections)
##### Same shared parameter name
```yaml
["source_tech", "destination_tech", "shared_parameter"]
```

- **source_tech**: Name of the technology providing the output or shared input
- **destination_tech**: Name of the technology receiving the input
- **shared_parameter**: The exact parameter name to connect (e.g., "capacity_factor", "electrolyzer_degradation")

##### Different shared parameter names
```yaml
["source_tech", "destination_tech", ["source_parameter", "destination_parameter"]]
```

- **source_tech**: Name of the technology providing the output or shared input
- **destination_tech**: Name of the technology receiving the input
- **source_parameter**: The name of the parameter within ``"source_tech"``
- **destination_parameter**: The name of the parameter within ``"destination_tech"``

(observer-connections)=
##### Observer connections

Observer models, including the summary and threshold statistics models, read data without
consuming a physical commodity stream. All connections involving an observer must use the
three-element direct format; four-element transport connections are rejected. For example:

```yaml
technology_interconnections:
  - [generator, consumer, electricity, cable]
  - [generator, statistics, [electricity_out, electricity_in]]
```

To migrate an existing configuration, replace a four-element statistics connection such as
`[generator, statistics, electricity, cable]` with the direct connection shown above.

The observer does not count as another physical consumer and does not cause the system-level
controller to dispatch an additional commodity. To observe a splitter branch, specify its
numbered output, such as `electricity_out1`, in the direct connection. A feedstock's
`{commodity}_out` observes its available supply; use a consuming technology's
`{commodity}_consumed` output to observe actual consumption instead.

```{note}
The `source_parameter` and `destination_parameter` should be input into the array as another array. If it's input as a tuple the model will raise an error.
```

##### Slice notation for mismatched shapes

3-element connections with different shared parameter names allow the user to append a NumPy-style slice in square brackets to the source and/or destination parameter name.
This is used to connect variables whose shapes differ, for example feeding a scalar finance output into a per-timestep input.
The slice is parsed into OpenMDAO `src_indices`, and the bracketed text is stripped from the parameter name before the connection is made.

```yaml
technology_interconnections: [
  # select a subset of the source to connect to the destination
  ["tech_a", "tech_b", ["source_param[0:100]", "dest_param"]],
  # tile a single source element across an 8760-length destination
  ["finance_subgroup_electricity", "grid_buy", ["LCOE[0]", "electricity_buy_price[0:8760]"]],
]
```

Behavior depends on which side carries a slice:

- **Source only** (`"source_param[0:100]"`): the slice selects source indices directly (supports start/stop/step, e.g. `[0:100:2]`, and `[:]` for the full range).
- **Destination only** or **both sides equal**: no `src_indices` are applied (the slice is treated as documentation of the target shape).
- **Both sides** (`"LCOE[0]"` → `"electricity_buy_price[0:8760]"`): the source indices are *tiled* to fill the destination length. A single index is repeated (e.g. `[0]` → 8760 copies) and a multi-index source such as `[0,1]` is cycled to fill the destination.

```{note}
When the destination has a slice, it must (1) start at `0` (a non-zero start raises a `ValueError`) and (2) include the destination length, e.g. `[0:8760]`. The length is required because the input shape is not known until `prob.setup()` has run.
```

##### Input-to-input connections

The `source_parameter` of a 3-element connection can be an input instead of an output, creating an input-to-input connection.
H2Integrate automatically sets a shared default only when the source is a `DemandComponentBase` demand input (`{commodity}_demand`), using `demand_profile` and `commodity_rate_units` from the demand technology's config.
The profile can be a scalar or a time series with one value per simulation timestep.
For example, a threshold statistics model (`ThresholdStatisticsPerformanceModel`) can receive its threshold from an electricity demand component:

```yaml
technology_interconnections: [
  ["electrical_load_demand", "threshold_stats", ["electricity_demand", "electricity_threshold"]],
  ["electrical_load_demand", "other_stats", ["electricity_demand", "electricity_threshold"]],
]
```

Unlike commodity transport connections, these input-to-input connections can share one demand
input with multiple destinations without a splitter. No additional `connect` or
`set_input_defaults` call is needed for this connection.
When the demand input is not connected to the output of an upstream component, it can still be updated after setup using `h2i.prob.set_val("electrical_load_demand.electricity_demand", values, units="MW")`; the connected `threshold_stats.electricity_threshold` receives the updated value.
Setting `threshold_stats.electricity_threshold` with `set_val` also updates the shared source, including the demand and other connected inputs; it does not create an independent threshold.
If the output of an upstream technology is connected to the demand input, that output supplies the shared value instead of the configured default.
Connected inputs may use compatible but different units; OpenMDAO converts between them.

For a `FlexibleDemandComponent`, connect `{commodity}_flexible_demand_profile` as an output to the
threshold input when statistics should use the adjusted demand rather than the original
`{commodity}_demand` input:

```yaml
technology_interconnections: [
  ["electrical_load_demand", "threshold_stats", ["electricity_flexible_demand_profile", "electricity_threshold"]],
]
```

##### Shared input defaults

For demand inputs, H2Integrate registers the configured default on the source input at the top-level
model as metadata for the shared Auto-IVC output. When no explicit output drives the demand,
OpenMDAO connects that Auto-IVC output to the demand and every connected destination.
`set_input_defaults` declares the default value and units; it does not directly assign values to each
component input. Those inputs receive the shared source value when the model runs, so listing inputs
before running may still show component defaults.
H2Integrate does not call `set_input_defaults` on each destination input; their configured defaults
do not need to match the demand input's default.
Each source default is registered once, even when it feeds multiple destinations, avoiding
duplicate-default warnings. Unlike `set_input_defaults`, `set_val` changes the source value rather
than declaring default metadata.
See OpenMDAO's [comparison of `set_input_defaults` and `set_val`](https://openmdao.org/newdocs/versions/latest/features/core_features/running_your_models/set_input_defaults.html#how-the-set-input-defaults-function-differs-from-the-set-val-function).

```{note}
OpenMDAO needs one unambiguous default for an input shared by two connected inputs.
H2Integrate automatically sets this default only when the source is a demand component's demand input.
For other input-to-input connections, OpenMDAO must be able to resolve compatible default metadata; if `setup()` raises an error that the value, units, or shapes are ambiguous, set them explicitly with `h2i.model.set_input_defaults(...)` before calling `setup()`.
For an array input, provide a value with the input's full shape, along with its units.
Threshold inputs can also be connected to an output or set directly when they are not connected.
```

Input-to-input connections can therefore have different component default values and units when
the top-level shared default resolves the metadata; equal component defaults alone are not always
sufficient, for example when their units differ.

### Internal connection logic

H2Integrate processes these connections in `h2integrate_model.py`: `connect_technologies()` handles `technology_interconnections`, `connect_sites_to_techs()` handles `site_to_tech_connections`, `connect_techs_to_finance()` wires technology costs into the finance groups, and `connect_dispatch_rules()` handles `tech_to_dispatch_connections`. For `technology_interconnections`, here's what happens internally:

1. **Transport component creation**: For 4-element connections, H2Integrate creates a transport component instance and adds it to the OpenMDAO model with a unique name like `{source}_to_{dest}_{transport_type}`.

2. **Special handling for combiners and splitters**: The system automatically tracks connection counts for combiners and splitters to handle their multiple inputs/outputs:
   - **Splitters**: Outputs are connected as `electricity_out1`, `electricity_out2`, etc.
   - **Combiners**: Inputs are connected as `electricity_input1`, `electricity_input2`, etc.

3. **Automatic OpenMDAO connections**: The system creates the appropriate `model.connect()` calls to link the technologies through the transport components.

### Example connection flow

For a simple splitter configuration:
```yaml
technology_interconnections: [
  ["wind_farm", "electricity_splitter", "electricity", "cable"],
  ["electricity_splitter", "electrolyzer", "electricity", "cable"],
  ["electricity_splitter", "doc", "electricity", "cable"],
]
```

This creates:
1. `wind_farm_to_electricity_splitter_cable` component
2. `electricity_splitter_to_electrolyzer_cable` component
3. `electricity_splitter_to_doc_cable` component

And automatically connects:
- `wind_farm.electricity_out` → `wind_farm_to_electricity_splitter_cable.electricity_in`
- `wind_farm_to_electricity_splitter_cable.electricity_out` → `electricity_splitter.electricity_in`
- `electricity_splitter.electricity_out1` → `electricity_splitter_to_electrolyzer_cable.electricity_in`
- `electricity_splitter.electricity_out2` → `electricity_splitter_to_doc_cable.electricity_in`

## Multivariable streams

Standard connections in H2Integrate transport a single commodity between technologies (e.g., electricity in kW, hydrogen in kg/h).
*Multivariable streams* extend this by bundling several related variables into a single named stream, so that one connection specification in `technology_interconnections` expands into connections for every constituent variable automatically.

A typical use-case is a gas mixture where you need to transport the mass flow rate, composition fractions, temperature, and pressure together between a producer, a combiner, and a consumer.

### Defining a multivariable stream

Multivariable streams are defined in `commodity_stream_definitions.py`. Each stream has a name and a dictionary of constituent variables with their units and descriptions:

```{literalinclude} ../../h2integrate/core/commodity_stream_definitions.py
:language: python
:lines: 11-35
:caption: Built-in stream definition from commodity_stream_definitions.py
```

To add a new multivariable stream type, add another entry to the `multivariable_streams` dictionary with the stream name as the key and the constituent variables as the value.

### Variable naming convention

Multivariable stream variables follow the naming convention `<stream_name>:<var_name>_in` for inputs and `<stream_name>:<var_name>_out` for outputs.
The colon separates the stream name from the constituent variable name, making it clear which stream a variable belongs to.


### Using multivariable streams in components

Two helper functions are provided to register all constituent variables of a multivariable stream on an OpenMDAO component:

```python
from h2integrate.core.commodity_stream_definitions import (
    add_multivariable_output,
    add_multivariable_input,
)

class MyProducer(PerformanceModelBaseClass):
    def setup(self):
        super().setup()
        # Adds all wellhead_gas_mixture variables as outputs
        add_multivariable_output(self, "wellhead_gas_mixture", self.n_timesteps)

class MyConsumer(PerformanceModelBaseClass):
    def setup(self):
        super().setup()
        # Adds all wellhead_gas_mixture variables as inputs
        add_multivariable_input(self, "wellhead_gas_mixture", self.n_timesteps)
```

These helper functions replace the need for manually iterating over the stream definition dictionary, reducing boilerplate code and ensuring consistency when adding new stream types.

### Connecting multivariable streams

Multivariable streams are connected using the same `technology_interconnections` syntax as standard connections.
When H2Integrate encounters a stream name that matches a key in `multivariable_streams`, it automatically expands the connection into individual connections for each constituent variable.

#### 4-element connections

```yaml
technology_interconnections: [
  ["gas_producer", "gas_consumer", "wellhead_gas_mixture", "pipe"],
]
```

This single line expands into five OpenMDAO connections:
- `gas_producer.wellhead_gas_mixture:mass_flow_out` → `gas_consumer.wellhead_gas_mixture:mass_flow_in`
- `gas_producer.wellhead_gas_mixture:hydrogen_mass_fraction_out` → `gas_consumer.wellhead_gas_mixture:hydrogen_mass_fraction_in`
- `gas_producer.wellhead_gas_mixture:oxygen_mass_fraction_out` → `gas_consumer.wellhead_gas_mixture:oxygen_mass_fraction_in`
- `gas_producer.wellhead_gas_mixture:temperature_out` → `gas_consumer.wellhead_gas_mixture:temperature_in`
- `gas_producer.wellhead_gas_mixture:pressure_out` → `gas_consumer.wellhead_gas_mixture:pressure_in`


#### 3-element connections

Three-element connections also support multivariable streams:

```yaml
technology_interconnections: [
  ["gas_producer", "gas_consumer", "wellhead_gas_mixture"],
]
```

This expands into the same set of individual connections as the 4-element version above.

#### Combiner and splitter connections

Multivariable streams work with combiners and splitters using the same naming conventions as standard commodity connections.
The system auto-increments stream indices for combiners and splitters:

```yaml
technology_interconnections: [
  ["gas_producer_1", "gas_combiner", "wellhead_gas_mixture"],
  ["gas_producer_2", "gas_combiner", "wellhead_gas_mixture"],
  ["gas_combiner", "gas_consumer", "wellhead_gas_mixture"],
]
```

For the combiner inputs, variables are indexed as `wellhead_gas_mixture:<var_name>_in1`, `wellhead_gas_mixture:<var_name>_in2`, etc.
For the splitter outputs, variables are indexed as `wellhead_gas_mixture:<var_name>_out1`, `wellhead_gas_mixture:<var_name>_out2`, etc.

### Example

See [Example 32](https://github.com/NatLabRockies/H2Integrate/tree/main/examples/32_multivariable_streams) for a complete working example that demonstrates two gas producers with different properties feeding into a gas stream combiner, which then feeds a consumer.

The example-only {py:class}`~h2integrate.converters.natural_gas.dummy_gas_components.SimpleGasProducerPerformance`
generates randomized stream properties using
{py:class}`~h2integrate.converters.natural_gas.dummy_gas_components.SimpleGasProducerPerformanceConfig`.
{py:class}`~h2integrate.converters.natural_gas.dummy_gas_components.SimpleGasConsumerPerformance`
receives the stream and reports hydrogen flow, total gas consumed, and mean temperature and
pressure; it has no model-specific configuration. The corresponding fixed-cost components are
{py:class}`~h2integrate.converters.natural_gas.dummy_gas_components.SimpleGasProducerCost`
with {py:class}`~h2integrate.converters.natural_gas.dummy_gas_components.SimpleGasProducerCostConfig`
and {py:class}`~h2integrate.converters.natural_gas.dummy_gas_components.SimpleGasConsumerCost`
with {py:class}`~h2integrate.converters.natural_gas.dummy_gas_components.SimpleGasConsumerCostConfig`.
These components illustrate connections and do not model physical equipment.

(transport-connections)=
## Combiners, splitters, and transporters

The `cable`, `pipe`, and generic transporter models are documented in
[Transport Components](../technology_models/transport.md), and the combiner and splitter models are
documented in [Combiners and Splitters](../technology_models/combiners_and_splitters.md). This page
focuses on how to express their connections in `technology_interconnections`.
