(defining_sites_connect_resource)=
# Defining Sites and Connecting Resources

This guide covers how to define sites, resource models, and connect site and resource data to technologies within H2Integrate, focusing on the `sites` configuration and the `site_to_tech_connections` configuration defined in the plant configuration file.

## Defining Sites and Resources

The `sites` section of the plant configuration file defines the sites included in the analysis, their location parameters (latitude and longitude), and the resource models used for each site.
The yaml file is organized into sections for each site included in the analysis under the `sites` heading.
Here is an example of a site that is defining a wind resource model.

```yaml
sites:
  wind_site: #site name
    latitude: 34.22
    longitude: -102.75
    resources:
      wind_resource: #resource name
        resource_model: "WTKNLRDeveloperAPIWindResource"
        resource_parameters:
          resource_year: 2012
```

Further information on the available resource models can be found [here](https://h2integrate.readthedocs.io/en/latest/resource/resource_index.html)

Some API resource models support simulations spanning multiple years when the requested data and
simulation time range are compatible. See the [Resource Model Index](../resource/resource_index.md)
for details, and set `plant.simulation.n_timesteps` and `dt` to match the desired simulation range.

## Site-to-resource connections overview

The `site_to_tech_connections` section in your plant configuration file defines how technologies are connected to site data and resource outputs for that site. This includes resource data such as wind or solar time series and site parameters such as latitude and longitude.
The H2I framework establishes the necessary OpenMDAO connections between your sites and technologies based on these specifications.

### Connecting Resource Data to Technologies
Resource to technology connections are defined as an array of 3-element arrays in your `plant_config.yaml`:

```yaml
site_to_tech_connections: [
  [site_name.resource_name, tech_name, variable_name],
  ['wind_site.wind_resource', 'wind', 'wind_resource_data'],
]
```

- **site_name**: Name of the site for the resource model. Many examples with one site have a site name of 'site', but this name is defined by the user ('wind_site' is the site name in the above example).
- **resource_name**: Name of the resource model outputting the resource data. This can be any name defined by the user ('wind_resource' is the name of the resource model in the above example).
- **tech_name**: Name of the technology receiving the input resource data. This should be the name of a technology defined in the technology configuration file (the technology is named 'wind' in the above example).
- **variable_name**: The resource variable name to pass from the site to the technology, this entry is not user defined. The variable names for different resource and corresponding technology models are:
  - "wind_resource_data" for wind technology models and wind resource models
  - "solar_resource_data" for solar technology models and solar resource models
  - "discharge" for river resource models and water power technology models

### Connecting Site Data to Technologies

Some technologies may have calculations that depend on the latitude and longitude of the site but not require resource data (for example, the `LinearDistanceCostModel` used in the [solar site DOE example](../auto_examples/design_studies/run_solar_site_doe)). Length-3 connections are still used to connect site location information to a technology and are similar to length-3 connections in `technology_interconnections`, which is documented [here](#connecting_technologies:overview).

#### 3-element connections (direct connections)

##### Same shared location names

```yaml
site_to_tech_connections:
# connect the latitude and longitude from site_name to destination_tech
  - ["site_name", "destination_tech", "latitude"]
  - ["site_name", "destination_tech", "longitude"]
```

- **site_name**: Name of the site providing the latitude and longitude
- **destination_tech**: Name of the technology receiving the input latitude and longitude
- **latitude** and **longitude**: The location parameters to connect from the site to the technology

##### Different shared parameter names

```yaml
site_to_tech_connections:
  - ["site_name", "destination_tech", ["latitude", "dest_latitude_parameter"]]
  - ["site_name", "destination_tech", ["longitude", "dest_longitude_parameter"]]
```

- **site_name**: Name of the site providing the latitude and longitude
- **destination_tech**: Name of the technology receiving the input location parameters
- **latitude** and **longitude**: The name of the location parameter output from the site
- **dest_latitude_parameter** and **dest_latitude_parameter**: The names of the inputs for ``"destination_tech"`` that correspond to latitude and longitude.

An example using the `LinearDistanceCostModel` which is a technology named `transport_cost` is shown below:

```yaml
site_to_tech_connections:
  # connect the source site location to the transport cost model
  - ["source_site", "transport_cost", ["latitude", "source_latitude"]]
  - ["source_site", "transport_cost", ["longitude", "source_longitude"]]
  # connect the destination site location to the transport cost model
  - ["destination_site", "transport_cost", ["latitude", "dest_latitude"]]
  - ["destination_site", "transport_cost", ["longitude", "dest_longitude"]]
```



The following sections will go over various examples and use-cases for defining sites and resource models.

### Single site without resource
If none of the technologies in the technology configuration require resource data, then you do not need to include `site_to_tech_connections` in the plant configuration file and `resources` do not need to be defined for the site defined under `sites`.

An example `sites` configuration may look like:
```yaml
sites:
  site_A: #site name
    latitude: 32.34 #site latitude
    longitude: -98.27 #site longitude
```

An example setup can be found in the integration tests at [`test/integration/smr/`](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/smr)).

### Single site with a single resource
If a single technology (named `"wind"` in this example) requires resource data, then the `sites` configuration and `site_to_tech_connections` may look like:
```yaml
sites:
  wind_site: #site name
    latitude: 34.22
    longitude: -102.75
    resources:
      wind_resource: #resource name
        resource_model: "WTKNLRDeveloperAPIWindResource"
        resource_parameters:
          resource_year: 2012
site_to_tech_connections: [
  # formatted as [site_name.resource_name, tech_name, variable_name],
  ['wind_site.wind_resource', 'wind', 'wind_resource_data'],
]
```

Some examples whose plant configurations define a single site with a single resource:

- [Electrolyzer O&M integration test](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/electrolyzer_om)
- [Wind hydrogen dispatch integration test](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/wind_hydrogen_dispatch)
- `examples/design_studies/solar_site_doe/plant_config.yaml`

```{eval-rst}
.. minigallery::

   ../examples/custom_models/run_wind_electrolyzer.py
   ../examples/custom_models/run_river.py
```

Additionally, configured models are available in our integration tests
[`test/integration/co2h_methanol_doc/`](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/co2h_methanol_doc).

### Single site with multiple resources
If multiple technologies (named `"wind"` and `"solar"` in this example) require resource data from the same location, then the `sites` configuration and `site_to_tech_connections` may look like:
```yaml
sites:
  site_A: #site name
    latitude: 34.22
    longitude: -102.75
    resources:
      wind_resource: #resource name for wind resource
        resource_model: "WTKNLRDeveloperAPIWindResource"
        resource_parameters:
          resource_year: 2012
      solar_resource: #resource name for solar resource
        resource_model: "GOESAggregatedSolarAPI"
        resource_parameters:
          resource_year: 2012
site_to_tech_connections: [
  # formatted as [site_name.resource_name, tech_name, variable_name],
  ['site_A.wind_resource', 'wind', 'wind_resource_data'],
  ['site_A.solar_resource', 'solar', 'solar_resource_data'],
]
```

Some examples that define a single site with multiple resources are:

- [Wind, solar, and natural gas with flexible demand integration test](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/solar_wind_ng_demand)

Configured models are available in our integration tests:

- [`test/integration/co2h_methanol/`](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/co2h_methanol)
- [`test/integration/mn_hydrogen_and_steel/`](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/mn_hydrogen_and_steel)
- [`test/integration/texas_ammonia/`](https://github.com/NatLabRockies/H2Integrate/tree/main/test/integration/texas_ammonia)

### Multiple sites with resources

If multiple technologies, named `"distributed_wind_plant"` and `"utility_wind_plant"` in this example ([`examples/misc_tools/floris`](https://github.com/NatLabRockies/H2Integrate/tree/main/examples/misc_tools/floris)), require resource data from different locations, then the `sites` configuration and `site_to_tech_connections` may look like:

```yaml
sites:
  distributed_wind_site: #name of distributed site
    latitude: 44.04218
    longitude: -95.19757
    resources:
      wind_resource: #resource name for distributed_wind_site
        resource_model: "OpenMeteoHistoricalWindResource"
        resource_parameters:
          resource_year: 2023
  utility_wind_site: # name of utility site
    latitude: 35.2018863
    longitude: -101.945027
    resources:
      wind_resource: #resource name for utility_wind_site
        resource_model: "WTKNLRDeveloperAPIWindResource"
        resource_parameters:
          resource_year: 2012
site_to_tech_connections: [
  # formatted as [site_name.resource_name, tech_name, variable_name],
  ['distributed_wind_site.wind_resource', 'distributed_wind_plant', 'wind_resource_data'],
  ['utility_wind_site.wind_resource', 'utility_wind_plant', 'wind_resource_data'],
]
```

Some examples that define multiple sites with resources are below.

```{eval-rst}
.. minigallery::

   ../examples/misc_tools/run_floris_example.py
   ../examples/getting_started/run_wind_solar_electrolyzer.py
   ../examples/design_studies/run_wind_solar_site_doe.py
```
