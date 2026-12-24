# Geologic Hydrogen Models

Within H2Integrate the geologic hydrogen models are divided into subsurface and surface models.
The hydrogen well subsurface models account for the drilling and completion of any wells, and the working fluids injected to extract or produce hydrogen using this technology.
The hydrogen surface processing models account for the above-surface processing or refinement of the raw hydrogen to commercial grade.

## Hydrogen Well Subsurface Models

There are two performance models available to model the hydrogen well subsurface: one for natural geologic hydrogen and one for stimulated geologic hydrogen.

- [`"NaturalGeoH2PerformanceModel"`](#simple-natural-geoh2-performance): A basic natural geologic hydrogen model for calculating the wellhead gas flow over the well lifetime (`plant_life`) and the specific hydrogen flow from the accumulated gas.

- [`"StimulatedGeoH2PerformanceModel"`](#templeton-serpentinization-geoh2-performance): A stimulated geologic hydrogen model that estimates the hydrogen production from artificially stimulating geologic formations through a process called serpentinization.

There is one cost model available to model the hydrogen well subsurface, which applies to both natural and stimulated geologic hydrogen.

- [`"GeoH2SubsurfaceCostModel"`](#mathur-modified-geoh2-cost): A subsurface cost model that calculates the capital and operating for subsurface well systems in geologic hydrogen production.

All five models use one-hour time steps. Their API and configuration references are:

| Model | Configuration |
|---|---|
| {py:class}`~h2integrate.converters.hydrogen.geologic.simple_natural_geoh2.NaturalGeoH2PerformanceModel` | {py:class}`~h2integrate.converters.hydrogen.geologic.simple_natural_geoh2.NaturalGeoH2PerformanceConfig` |
| {py:class}`~h2integrate.converters.hydrogen.geologic.templeton_serpentinization.StimulatedGeoH2PerformanceModel` | {py:class}`~h2integrate.converters.hydrogen.geologic.templeton_serpentinization.StimulatedGeoH2PerformanceConfig` |
| {py:class}`~h2integrate.converters.hydrogen.geologic.mathur_modified.GeoH2SubsurfaceCostModel` | {py:class}`~h2integrate.converters.hydrogen.geologic.mathur_modified.GeoH2SubsurfaceCostConfig` |
| {py:class}`~h2integrate.converters.hydrogen.geologic.aspen_surface_processing.AspenGeoH2SurfacePerformanceModel` | {py:class}`~h2integrate.converters.hydrogen.geologic.aspen_surface_processing.AspenGeoH2SurfacePerformanceConfig` |
| {py:class}`~h2integrate.converters.hydrogen.geologic.aspen_surface_processing.AspenGeoH2SurfaceCostModel` | {py:class}`~h2integrate.converters.hydrogen.geologic.aspen_surface_processing.AspenGeoH2SurfaceCostConfig` |

(simple-natural-geoh2-performance)=
### Simple Natural GeoH2 Performance

The modeling approach in this performance model is informed by:
- Mathur et al. (Stanford): <https://doi.org/10.31223/X5599G>
- Gelman et al. (USGS): <https://doi.org/10.3133/pp1900>
- Tang et al. (Southwest Petroleum University): <https://doi.org/10.1016/j.petsci.2024.07.029>

The natural geologic hydrogen model is able to model well decline over time and there are two methods of decline.
1. If not specified or `use_arps_decline_curve` is `False`: the decline rate will be linear over the lifetime of the well as defined in the attribute `plant_config["plant"]["plant_life"]`
2. If `use_arps_decline_curve` is `True`: The well production will decline according to the Arps model as defined in Tang et al. (Southwest Petroleum University): <https://doi.org/10.1016/j.petsci.2024.07.029>. There are several options for using the decline curve to model well production.
    1. `decline_fit_params` is a dictionary where a user can specify the decline rate and loss rate. It should be noted that typically the modeling of these decline rates are monthly. This model uses hourly timesteps so the decline and loss rate should be modified accordingly.
    2. `decline_fit_params["fit_name"]` is an optional string that can be specified within the `decline_fit_params` dictionary that will model a decline rate similar to those noted at either the "Bakken", "Eagle Ford" or "Permian" shale wells documented in Tang et al. (Southwest Petroleum University) Figure 7: <https://doi.org/10.1016/j.petsci.2024.07.029>.

It takes initial flow, gas density, concentration or prospectivity, reservoir size, and ramp-up
parameters. Outputs include `wellhead_gas_out`, hydrogen production, wellhead concentrations,
and production summaries. The built-in decline fit names use underscores, for example
`Eagle_Ford`.

(templeton-serpentinization-geoh2-performance)=
### Templeton Serpentinization GeoH2 Performance

The modeling approach in this performance model is informed by:
- Mathur et al. (Stanford): <https://doi.org/10.31223/X5599G>
- Templeton et al. (UC Boulder): <https://doi.org/10.3389/fgeoc.2024.1366268>

Formation geometry, composition, grain size, and water temperature determine an average
production rate. The same rate is reported across the simulated profile as `hydrogen_out_stim`,
`hydrogen_out`, and `wellhead_gas_out`; a stimulated surface processing model is not implemented.

(mathur-modified-geoh2-cost)=
### Mathur Modified GeoH2 Cost

The modeling approach in this cost model is based on:
- Mathur et al. (Stanford): <https://doi.org/10.31223/X5599G>
- NETL Quality Guidelines: <https://doi.org/10.2172/1567736>
- Drill cost curves are based on an adapted [GETEM model](https://sam.nlr.gov/geothermal.html)

The subsurface cost model uses well geometry and drilling, land, permitting, and operating cost
parameters to report `CapEx` and `OpEx`. Choose either the drilling cost curve or a constant
drilling cost. Costs are adjusted to the plant's target dollar year, clipped to 2010-2024.

## Hydrogen Surface Processing Models

There is one performance model and one cost model available to model the hydrogen surface processing, and only for natural geologic hydrogen. There are currently no surface processing models implemented for stimulated geologic hydrogen.

- [`"AspenGeoH2SurfacePerformanceModel"`](#aspen-geoh2-surface-performance): A series of empirical relations between wellhead flow/concentration and processing plant performance, based on the [ASPEN](https://www.aspentech.com/en/products/engineering/aspen-plus) process models.

- [`"AspenGeoH2SurfaceCostModel"`](#aspen-geoh2-surface-cost): A series of empirical relations between wellhead flow/concentration and processing plant cost, based on the [ASPEN](https://www.aspentech.com/en/products/engineering/aspen-plus) process models.

(aspen-geoh2-surface-performance)=
### Aspen GeoH2 Performance

The modeling approach in this performance model is based on:
- Mathur et al. (Stanford): <https://doi.org/10.31223/X5599G>

The surface performance model receives wellhead gas flow, hydrogen concentration, and processing
capacity and reports hydrogen, electricity and water consumption, and steam. The capacity can
instead be sized from the maximum wellhead flow. Its concentration input is declared in mol/mol,
but the calculation divides its value by 100; verify concentration units when connecting models.
Water and steam outputs are declared in kt/h.

(aspen-geoh2-surface-cost)=
### Aspen GeoH2 Cost

The modeling approach in this cost model is based on:
- Mathur et al. (Stanford): <https://doi.org/10.31223/X5599G>

The surface cost model uses curve fits or configured custom costs. With curve fits it also uses
electricity and water consumption and prices, labor rate, and overhead to compute `CapEx`,
`OpEx`, and `VarOpEx`.

## Example

The [geologic hydrogen integration test](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/geo_h2)
contains separate configurations for natural and stimulated subsurface hydrogen models.
