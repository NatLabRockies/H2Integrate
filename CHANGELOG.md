# Changelog

## Unreleased [TBD]

- Updated H2Integrate's PySAM integration for NREL-PySAM 8.0 and newer. [PR 1031](https://github.com/NatLabRockies/H2Integrate/pull/1031)
- Updated the pull request template and contribution guide with AI-use disclosure, author accountability, reviewer guidance, and branch-specific pre-commit instructions. [PR 996](https://github.com/NatLabRockies/H2Integrate/pull/996)
- Added registered shell-and-tube heat exchanger performance and cost models with multivariable fluid-stream connections. [PR 418](https://github.com/NatLabRockies/H2Integrate/pull/418)
- Add time-marching simulation capability to all rule-based system level controls, wind pysam model, and natural gas model [PR 983](https://github.com/NatLabRockies/H2Integrate/pull/983)
- Corrected thermal nuclear variable O&M energy units and aligned example 36 O&M inputs with the cited INL estimates. [PR TBD](https://github.com/NatLabRockies/H2Integrate/pull/TBD)
- Add time-marching simulation capability (`n_timesteps_window`) to the h2integrate framework, with steppable example component models. [PR 857](https://github.com/NatLabRockies/H2Integrate/pull/857)
- Added a documentation changelog and version indicator, and updated installation, environment variable, and contribution guidance. [PR 917](https://github.com/NatLabRockies/H2Integrate/pull/917)
- Added user references for PEM electrolysis, transport, FLORIS, configuration files, and additional registered models, with API and example links. [PR 918](https://github.com/NatLabRockies/H2Integrate/pull/918)
- Updated `make_price_breakdown()` and `run_profast()` in `profast_tools.py` so that fixed cost items and feedstock cost items are properly labelled. [PR 930](https://github.com/NatLabRockies/H2Integrate/pull/930)
- Updated the reverse osmosis desalination models to remove the base class, take time-varying `electricity_in` and `feedwater_in` inputs that limit `water_out`, and expose capacity and related config values as OpenMDAO inputs. [PR 941](https://github.com/NatLabRockies/H2Integrate/pull/941)
- Added summary and threshold statistics models in `h2integrate/statistical`, and made 3-element `technology_interconnections` connect at the top-level model so input-to-input connections work, with the demand profile as the shared default for demand inputs. [PR 859](https://github.com/NatLabRockies/H2Integrate/pull/859)
- Add data resampling capabilities to resource models via pandas methods. [PR 933](https://github.com/NatLabRockies/H2Integrate/pull/933)
- Aligned ammonia feed consumption with the final ramped output (including positive ramp-down output below turndown), added SLC command limiting for ammonia, and aligned PEM hydrogen-linked outputs with clipped production. [PR 942](https://github.com/NatLabRockies/H2Integrate/pull/942)
- Refactored `H2IntegrateModel.connect_technologies()` into separate tech-to-tech, site-to-tech, tech-to-finance, dispatch-rule, and finalization methods with shared helpers. [PR 946](https://github.com/NatLabRockies/H2Integrate/pull/946)
- Moved tests that run full examples into a new `examples` test suite that runs nightly on `develop` and on pull requests that change `examples/`, instead of with the integration tests on every pull request. [PR 951](https://github.com/NatLabRockies/H2Integrate/pull/951)
  - Added `examples/test/test_example_scripts.py`, which runs every `run_*.py` example script from a temporary copy, and renamed the example 14 script to `run_hydrogen_dispatch.py`.
  - Added the `Examples` GitHub Actions workflow, which opens or updates a `nightly-examples` issue when the nightly run fails and closes it when the run passes again.
  - Fixed plotting code in examples 3 (DOC methanol), 18, 19, 23, and 30 that used outdated variable names or config sections, and updated example scripts that relied on `h2integrate.EXAMPLE_DIR` to resolve files relative to the script.
  - Reused one example run across the SQL summary unit tests.
- Consolidated duplicate examples so that framework changes touch fewer example files. [PR 952](https://github.com/NatLabRockies/H2Integrate/pull/952)
  - Merged `21_iron_examples/iron_dri_nrri` into `21_iron_examples/iron_dri`, whose run script now compares the simple and NRRI iron mine models.
  - Merged `38_time_marching_simulation` into `24_solar_battery_grid` as `run_time_marching.py`, since both used the same plant.
  - Merged the `no_battery`, `yes_battery`, and `battery_with_controller` system-level control examples into `35_system_level_control/demand_following`.
  - Merged `09_co2/ocean_alkalinity_enhancement_financials` into `09_co2/ocean_alkalinity_enhancement`.
  - Removed `11_hybrid_energy_plant`, which is covered by examples 01 and 33, and moved its demand metric checks into the demand component unit tests.
- Added unit tests for code that was previously only exercised by the examples: the paper mill and SAF models, the methanol cost and finance models, the stimulated geologic hydrogen and subsurface well cost models, the ocean alkalinity enhancement cost models, `GenericStorageCostModel`, the time-marching solver, the CSV generator file checker, and the `PoseOptimization` driver setup. [PR 954](https://github.com/NatLabRockies/H2Integrate/pull/954)
- Integrate the reliability model into the `SimpleCycleTurbinePerformanceModel` with independent
  samples for each turbine and correct multi-turbine fuel consumption. [PR 919](https://github.com/NatLabRockies/H2Integrate/pull/919)
- Consolidate redundant tests, strengthen weak assertions, and replace expensive recorder setups with a small grid model. [PR 974](https://github.com/NatLabRockies/H2Integrate/pull/974)
- Run pytest in parallel by default with a memory-aware automatic worker count and isolate shared test outputs. [PR 982](https://github.com/NatLabRockies/H2Integrate/pull/982)
- Improve model documentation guidance, embed configuration APIs, cross-link guides and APIs, and correct model interface descriptions across converters, storage, control, resources, transport, demand, feedstocks, and finance. [PR 971](https://github.com/NatLabRockies/H2Integrate/pull/971)
- Moved system-level control purchase-price configuration helpers into `marginal_cost_tools.py`, kept price expansion inline, and combined VarOpEx and feedstock marginal-cost calculations. [PR 958](https://github.com/NatLabRockies/H2Integrate/pull/958)
- Consolidate constants for SECONDS_PER_YEAR and SECONDS_PER_HOUR into one locations (`h2integrate/tools/constants.py`). [PR 990](https://github.com/NatLabRockies/H2Integrate/pull/990)
- Simplified legacy example storage set-points while retaining one runtime `set_val()` example, initialized shared demand inputs from configuration, and clarified input-to-input connection defaults. [PR 986](https://github.com/NatLabRockies/H2Integrate/pull/986)
- Update statsmodels requirement to statsmodels>=0.15.0 to address deprecation warnings. [PR 992](https://github.com/NatLabRockies/H2Integrate/pull/992)
- Standardize attrs configuration documentation and remove duplicate type-only fields from generated API pages. [PR 999](https://github.com/NatLabRockies/H2Integrate/pull/999)
- Fixed `PeakLoadManagementOptimizedStorageController` issues affecting degraded batteries and multi-year simulations. [PR 988](https://github.com/NatLabRockies/H2Integrate/pull/988)
  - Removed a redundant initial-SOC constraint that prevented dispatch on the first step of each control window and made the MILP infeasible when that step required dispatch.
  - Monthly event and energy budgets are now tracked per year and month.
  - `n_control_window_hours` is now limited to 8016 h (334 days) so a control window never contains the same calendar month in two different years.
  - Monthly cycle budgets now use a 365-day year, so February always has 28 days.
  - Fixed the misspelled `_time_step_bounds` attribute so time steps from 300 to 3600 s are allowed as intended.
- Update iron updates the iron and steel modeling inputs used to align with the values used in the iron project and improve scenario flexibility. [PR 989](https://github.com/NatLabRockies/H2Integrate/pull/989)
- Updated the GOES API solar resource models to have an upper-bound resource year validator of 2025 [PR 1006](https://github.com/NatLabRockies/H2Integrate/pull/1006)
- Added combustion turbine documentation and a tested example that uses statistical models to quantify electricity shortfalls and turbine headroom. [PR 987](https://github.com/NatLabRockies/H2Integrate/pull/987)
- Adds a context manager to temporarily change directories (`h2integrate.core.file_utils.temp_chdir`), such as when running H2I within a folder outside of the current working directory. [PR 1026](https://github.com/NatLabRockies/H2Integrate/pull/1026)
- Configure nonlinear plant solvers for system-level control and cyclic connections under `plant.simulation.nl_solver_options`. [PR 1012](https://github.com/NatLabRockies/H2Integrate/pull/1012)
- Updated ProFastBase so that refurbishment schedules are provided as a dictionary, preventing replacement occurring during non-operational years [PR 1014](https://github.com/NatLabRockies/H2Integrate/pull/1014)
- Expanded automated checks with spelling and large-file hooks, bounded Ruff rules, documentation consistency tests, a required changelog update, and pull-request size and generated-artifact checks. [PR 997](https://github.com/NatLabRockies/H2Integrate/pull/997)
- Updated ProFastBase so that refurbishment schedules are provided as a dictionary, preventing replacement occurring during non-operational years [PR 1014](https://github.com/NatLabRockies/H2Integrate/pull/1014)
- Configure nonlinear plant solvers for system-level control and cyclic connections under `plant.simulation.nl_solver_options`. [PR 1012](https://github.com/NatLabRockies/H2Integrate/pull/1012)
- Adds a context manager to temporarily change directories [PR 1026](https://github.com/NatLabRockies/H2Integrate/pull/1026)
- Constrains NREL-PySAM to 7.x pending PySAM 8 compatibility work. [PR 1026](https://github.com/NatLabRockies/H2Integrate/pull/1026)
- Added `load_profast_from_config` to rebuild and re-run a ProFAST object from a config saved with `save_profast_config` and choose whether or not to run a solve (to get LCO). Outputs the profast object for plotting and also outputs some basic results from the profast run. [PR 1001](https://github.com/NatLabRockies/H2Integrate/pull/1001)
- Sped up `ShellTubeHXPerformanceModel` by more than 99% (a year of hourly timesteps drops from about 16 minutes to about 1-2 seconds) by solving all timesteps at once with SciPy's vectorized `find_root` and a vectorized segment march, and by looking up liquid properties from spline tables of CoolProp data with an exact CoolProp fallback. Results agree with the previous implementation to about 1e-7 relative. [PR TBD](https://github.com/NatLabRockies/H2Integrate/pull/TBD)
- Added a runtime setup guard on the root OpenMDAO group so executing `run_model()`, `run_driver()`, or `final_setup()` requires a successful `H2IntegrateModel.setup()` call. [PR 1025](https://github.com/NatLabRockies/H2Integrate/pull/1025)
- Updated `ProFastBase` so that operating life data is extrapolated to finance calendar years to handle installation period with partial years [PR 1027](https://github.com/NatLabRockies/H2Integrate/pull/1027)
- Documented VS Code exception breakpoint settings for debugging tests with lazy imports. [PR TBD](https://github.com/NatLabRockies/H2Integrate/pull/TBD)

### Documentation Refactor

- Converts the site from a Jupyter Book basis to the Pydata Sphinx Theme with a reorganization of the layout for easier site perusal. Additionally, the site now adopts the Sphinx-Gallery tool to utilize the examples folder with minimal modification and easily link examples to related user guides. [PR 985](https://github.com/NatLabRockies/H2Integrate/pull/985)
- Updates the API documentation to use only the module name, not full module path, and same for function and class objects within the module documentation page. [PR 1034](https://github.com/NatLabRockies/H2Integrate/pull/1034)
- Publications are moved a BibTeX file and get their own page on the site. [PR 1035](https://github.com/NatLabRockies/H2Integrate/pull/1035)
- Renames the documentation builder to `build_docs.sh` to reflect the build engine change.
- Formalizes the following options for building the documentation.
  - `-s`/`--show` to automatically open the documentation site in a new tab
  - `-c`/`--clean` to clean up all cached build artifacts that are regenerated by default
  - `-j`/`--jobs` number of CPUs to use in `sphinx-build` (default: 1)
  - `--builder` which Sphinx builder to use (default: html)

#### Examples Restructuring

The following examples structure has been adopted to use Sphinx-Gallery for integrating the examples
into the documentation site with the use of Mini-Gallery linking throughout. The numbering system
has also been dropped with nested hierarchies being flattened. To accommodate these changes, the new
structure is shown below to map where the previous examples now live with any non-numerical name
changes indicated as necessary. All changes occurred in [PR 1029](https://github.com/NatLabRockies/H2Integrate/pull/1029)

- `getting_started/`:
  - `15_wind_solar_electrolyzer`
  - `16_natural_gas`
  - `17_splitter_wind_doc_h2`
  - `18_pyomo_heuristic_dispatch`
  - `19_simple_dispatch`
  - `31_tidal`
  - `36_nuclear_reactor_htse`
- `design_studies/`:
  - `05_wind_h2_opt`
  - `20_solar_electrolyzer_doe`
  - `22_site_doe` -> `solar_site_doe`
  - `27_site_doe_diff` -> `wind_solar_site_doe`
- `custom_models/`:
  - `06_custom_tech` -> `wind_paper`
  - `08_wind_electrolyzer`
  - `07_run_of_river_plant`
- `system_level_control/`:
  - `35_system_level_control/complex_profit_max`
  - `35_system_level_control/demand_following`
  - `35_system_level_control/profit_maximization`
  - `35_system_level_control/upstream_demand`
  - `35_system_level_control/yes_hydrogen`
- `misc_tools/`:
  - `26_floris`
  - `12_ammonia_synloop`
- `advanced/`:
  - `25_sizing_modes`
  - `24_solar_battery_grid`
  - `32_multivariable_streams`
  - `33_peak_load_management_heuristics/plm_storage` -> `plm_storage_heuristic`
  - `38_natural_gas_statistical`

#### Integration Test-Only Examples

As part of the examples restructuring, many examples were moved to `test/integration/` as they simply exist for the sake of testing certain behaviors work. Similar to the examples, all numbering is removed, and any other file structure changes are indicated below.

- `01_onshore_steel_mn/` -> `mn_hydrogen_and_steel`
- `03_methanol/co2_hydrogenation/` -> `co2_hydrogenation`
- `03_methanol/co2_hydrogenation_doc/` -> `co2_hydrogenation_doc`
- `03_methanol/smr/` -> `smr`
- `09_co2/direct_ocean_capture` -> `direct_ocean_capture`
- `09_co2/ocean_alkalinity_enhancement` -> `ocean_alkalinity_enhancement`
- `10_electrolyzer_om`
- `13_dispatch_for_electrolyzer`
- `14_wind_hydrogen_dispatch/inputs` -> `wind_hydrogen_dispatch`
- `21_iron_examples/iron_cmu/dri` -> `iron_cmu_dri`
- `21_iron_examples/iron_cmu/scrap_only` -> `iron_cmu_scrap_only`
- `21_iron_examples/iron_dri` -> `iron_dri`
- `21_iron_examples/iron_electrowinning` -> `iron_electrowinning`
- `21_iron_examples/iron_mapping` -> `iron_mapping`
- `23_solar_wind_ng_demand`
- `29_wind_ard/ard_inputs` -> `wind_ard`
- `29_wind_ard/h2i_inputs` -> `wind_ard`
- `33_peak_load_management_heuristics/plm_converter/commodity_peak_driven_mode` -> `plm_converter_commodity_heuristic`
- `33_peak_load_management_heuristics/plm_converter/price_peak_driven_mode` -> `plm_converter_price_heuristic`
- `34_plm_optimized_dispatch`
- `37_paper_mill`

## 0.10.1 - [December 14, 2026]

- Pins PySAM to the v7 release cycle until v8 can be properly adopted, and pins ProFAST to 1.0.6. [PR 1036](https://github.com/NatLabRockies/H2Integrate/pull/1036)

### Documentation Refactor

- Converts the site from a Jupyter Book basis to the Pydata Sphinx Theme with a reorganization of the layout for easier site perusal. Additionally, the site now adopts the Sphinx-Gallery tool to utilize the examples folder with minimal modification and easily link examples to related user guides. [PR 985](https://github.com/NatLabRockies/H2Integrate/pull/985)

## 0.10.0 [October 12, 2026]

### New Features
- Add `PySAMWavePerformanceModel` and `WaveResource` to wrap PySAM MhkWave as an H2I performance model, replacing the HOPP wave module in example 09. [PR 825](https://github.com/NatLabRockies/H2Integrate/pull/825)
- Added a new NLR wind resource model: HRRR MET Toolkit [PR 837](https://github.com/NatLabRockies/H2Integrate/pull/837)
- Added a converter controller that implements a peak-load management heuristic. [PR 773](https://github.com/NatLabRockies/H2Integrate/pull/773)
- Add `NRRIIronMinePerformanceModel` and `NRRIIronMineCostModel`. [PR 840](https://github.com/NatLabRockies/H2Integrate/pull/840)
- Add resource models that can extract resource data from NLR resource datasets using the `rex` package [PR 854](https://github.com/NatLabRockies/H2Integrate/pull/854)
  - `WTKHRRRMETDatasetH5` to access data from the WTK HRRR MET dataset
  - `NSRDBDatasetH5` to access data from the NSRDB dataset
  - `ResourceBaseH5Config` and `ResourceBaseH5Model` are base configuration classes for these resource datasets
- Added transport cost model `LinearMassTransportCostModel`, which has CapEx and OpEx costs scale with the amount of commodity being transported [PR #892](https://github.com/NatLabRockies/H2Integrate/pull/892)
- Adds the ability to model reliability in a WOMBAT-lite formulation to randomly sample downtime
  events and durations to account for system and component-level availability. The
  `PerformanceReliability` class is made available for integration with existing performance models
  by applying the `availability` to either the demand or production of energy, dependent on the
  performance model's design. [PR 833](https://github.com/NatLabRockies/H2Integrate/pull/833)

### Updates

#### Modeling

- Enable `PySAMWindPlantPerformanceModel` to accept more than 300 turbines by overriding the default maximum in the PySAM model. [PR 831](https://github.com/NatLabRockies/H2Integrate/pull/831)
- Replace HOPP with native H2I wind, solar, and battery models in example 11. Adds `percent_load_missed` and `curtailment_percent` outputs to `DemandComponentBase`, allows zero capacity in wind/solar/battery performance models. [PR 826](https://github.com/NatLabRockies/H2Integrate/pull/826)
- Added extra capex, opex, and varopex outputs to `GenericConverterCostModel` for increased cost model flexibility for additional costs that don't scale based on capacity, energy throughput, or commodity throughput. [PR 849](https://github.com/NatLabRockies/H2Integrate/pull/849)
- Synced peak load management (PLM) with the system-level control (SLC) paradigm: `PeakLoadManagementOptimizedStorageController` can now be used as a storage tech's SLC sub-controller via a new opt-in `constrain_dispatch_to_set_point` config field, which caps dispatch at the provided demand signal without changing its existing peak-window behavior by default. [Issue 749](https://github.com/NatLabRockies/H2Integrate/issues/749)
- Expanded ability to connect site information (such as latitude and longitude) to technologies and added the transport cost model `LinearDistanceCostModel` [PR 865](https://github.com/NatLabRockies/H2Integrate/pull/865)
- Enable the use of latitude and longitude to specify the mine location [PR 875](https://github.com/NatLabRockies/H2Integrate/pull/875)
- Added headroom outputs (`electricity_headroom` and `electricity_sell_headroom`) to the grid performance model. [PR #755](https://github.com/NatLabRockies/H2Integrate/pull/755)
- Removed pass-through demand from demand components, updated demand to SLC connection to use input-to-input connection, and removed tech naming dependence for combiners and splitters [PR 884](https://github.com/NatLabRockies/H2Integrate/pull/884)
- Added inputs `dc_ac_ratio`, `tilt_angle` and `azimuth_angle` to `PYSAMSolarPlantPerformanceModel`. [PR #881](https://github.com/NatLabRockies/H2Integrate/pull/881)
- Updated `PYSAMSolarPlantPerformanceModel` and `PYSAMWindPlantPerformanceModel` to support lifetime outputs. [PR #889](https://github.com/NatLabRockies/H2Integrate/pull/889)
- Updated `PYSAMWavePlantPerformanceModel` to support lifetime performance output and aligned the PySAM solar, wind, and wave setup paths to validate lifetime options against plant life. [PR 895](https://github.com/NatLabRockies/H2Integrate/pull/895)
- Added warnings into ProFAST finance models to handle zero capacity error cases and removed default 'null' value for lower and upper bounds of design variables in driver schema. [PR 896](https://github.com/NatLabRockies/H2Integrate/pull/896)
- Allow the PySAM battery performance model to configure additional BatteryStateful parameters through `pysam_options`. [PR 903](https://github.com/NatLabRockies/H2Integrate/pull/903)
- Update API resource models to be able to be able to handle non-annual simulations. [PR 897](https://github.com/NatLabRockies/H2Integrate/pull/897)
- Move PySAM model instantiation for wind and solar performance models to the `compute()` method, and validate recalculated wind power curves. [PR 909](https://github.com/NatLabRockies/H2Integrate/pull/909)

#### Infrastructure

- Added `_validate_technology_interconnections` to `H2IntegrateModel` with three topology checks on `technology_interconnections`; see method for details. Also extended `tech_control_classifiers` population to always run (previously only populated when SLC was enabled), added `heat` to `PipePerformanceModel` supported transport items, and updated examples 33 and 36 to use length-4 connections. [PR 832](https://github.com/NatLabRockies/H2Integrate/pull/832)
- Fully remove HOPP and its integration into H2I now that all relevant capabilities have been ported to H2I. [PR 827](https://github.com/NatLabRockies/H2Integrate/pull/827)
- Added commodity being passed to `connection_name` when naming transport models [PR #842](https://github.com/NatLabRockies/H2Integrate/pull/842)
- Updated EIA feedstock API call and getting user-specified directories (for feedstock and resource data) to use `get_environment_variables()` [PR #834](https://github.com/NatLabRockies/H2Integrate/pull/834)
- Replaces all custom attrs validators in `h2integrate.core.validators` with built in attrs validators. [PR 835](https://github.com/NatLabRockies/H2Integrate/pull/835)
- Exempted demand components from the tech interconnections checking, added unit test. [PR 850](https://github.com/NatLabRockies/H2Integrate/pull/850)
- Updated tech, plant, and driver schemas to better reflect the current state of the codebase and to improve validation. [PR 849](https://github.com/NatLabRockies/H2Integrate/pull/849)
- Added `populate_tech_yaml` utility to automatically generate `model_inputs` sections in technology configuration files by introspecting model classes and organizing parameters into appropriate sections. Simplifies building tech configs, especially for storage models with multiple parameter sections. [PR 866](https://github.com/NatLabRockies/H2Integrate/pull/866)
- Renamed the plant-config site connection key from `resource_to_tech_connections` to `site_to_tech_connections` so it reflects both site metadata and technology connections such as latitude, longitude, and resource data. [PR 879](https://github.com/NatLabRockies/H2Integrate/pull/879)
- Added `_check_dispatch_connections` to `H2IntegrateModel` to validate `tech_to_dispatch_connections` in the plant config against `dispatch_rule_set`/`control_strategy` declarations in the technology config, catching extraneous or missing dispatch connections at load time instead of deep inside the storage models. Also fixed a latent bug where dispatch rule connections were never wired due to an incorrect dictionary lookup, and removed unused `dispatch_rule_set` entries from examples 09 and 11. [PR 882](https://github.com/NatLabRockies/H2Integrate/pull/882)
- Enable `BaseConfig.from_dict` to receive an instance of the object it should be creating to enable
  `attrs` converter routines to safely handle instances of existing configuration objects or
  configuration dictionaries for defining objects once. [PR 869](https://github.com/NatLabRockies/H2Integrate/pull/869)
- Move reporting, configuration loading, graph construction, connection parsing, and model checks out of `H2IntegrateModel` into focused utility functions. [PR #886](https://github.com/NatLabRockies/H2Integrate/pull/886)
- Remove the unused single-source commodity summation component and its references. [PR 898](https://github.com/NatLabRockies/H2Integrate/pull/898)
- Reduced test suite runtime by speeding up slow code paths and shrinking the most expensive examples. [PR 899](https://github.com/NatLabRockies/H2Integrate/pull/899)
  - Vectorized the time-to-peak and allowed-charge calculations in `PeakLoadManagementHeuristicOpenLoopStorageController`, removed a deep copy of every YAML node in the config loader, reused a single `TimezoneFinder` for OpenMeteo resource data, and switched reverse geocoding to single-process mode. These changes do not change results.
  - Example 12 now uses `PYSAMWindPlantPerformanceModel` (same 148 x 6 MW turbines), example 13 uses 44 GE 1.5 MW turbines (same 66 MW capacity), and example 26 uses 25 turbines instead of 100 for the FLORIS wind plant.
  - The OAE examples and tests now use at most 5 ED units instead of 10 (same maximum capacity), and the OAE unit and regression tests share a single model run.
- Standardized base class module file names on the `_baseclass.py` suffix, including renaming `h2integrate/core/model_baseclasses.py` to `h2integrate/core/model_baseclass.py`; imports from the old module paths must be updated. [PR 900](https://github.com/NatLabRockies/H2Integrate/pull/900)
- Added a seasonal `exclusive_control_months` feature to `PeakLoadManagementOptimizedStorageController`. During Exclusive Control Months the upstream MILP runs with a monthly cycle-energy cap; outside those months the controller solves an independent bill-minimization MILP against the local load. [PR 885](https://github.com/NatLabRockies/H2Integrate/pull/885)
- Replaced the hand-maintained `supported_models` dictionary with a `@register` class decorator. The registry finds decorated classes by scanning the package source and still imports each model module only when that model is used. `no_cost_models` and `no_replacement_schedule_models` are now set with the decorator's `no_cost` and `no_replacement_schedule` arguments. [PR 902](https://github.com/NatLabRockies/H2Integrate/pull/902)
- Pinned `optiwindnet<0.3.1` in the `ard` extra because `optiwindnet` 0.3.1 is incompatible with `ard-nrel` 0.1.0b5. [PR 902](https://github.com/NatLabRockies/H2Integrate/pull/902)
- Updates to all GH Actions, pre-commit, isort, and ruff versioning. [PR 904](https://github.com/NatLabRockies/H2Integrate/pull/904)
- Updated the docs throughout, removing stale references and ensuring consistency with the latest model and configuration changes. [PR 910](https://github.com/NatLabRockies/H2Integrate/pull/910)


### Fixes

- Fixed error message that is thrown in `check_inputs` and updated testing of `check_inputs` to actually test the error messages [PR #846](https://github.com/NatLabRockies/H2Integrate/pull/846)
- Fixed several tests where the assert statements paired with `pytest.raises` were indented inside the context manager block and never ran, and corrected the now-active expected error strings. [PR #846](https://github.com/NatLabRockies/H2Integrate/pull/846)
- Fixed some units in the resource models (`C` converted to `degC`, etc) and refactored inheritance of baseclasses for existing resource models [PR 858](https://github.com/NatLabRockies/H2Integrate/pull/858)
- Bugfix in LCO breakdown function to include sales tax and typo-fix in commodity units extraction in ProFAST finance models [PR 867](https://github.com/NatLabRockies/H2Integrate/pull/867)
- Fix bug where initial price in ProFAST NPV list was zero in the first year when installation time finished part way through a year. The key indicator of this bug was a non-zero NPV when run with a pre-determined LCOE. [PR 880](https://github.com/NatLabRockies/H2Integrate/pull/880)

## 0.9 [August 10, 2026]

### New Features

- Creates the `EIANaturalGasFeedstockConfig` and `EIANaturalGasFeedstockCostModel` to load EIA natural gas prices from file or to retrieve them from the EIA API. The model is able to retrieve the US or any of the 50 states' annual or monthly values, which will be converted into an hourly timeseries. [PR 719](https://github.com/NatLabRockies/H2Integrate/pull/719)
- Add electric arc furnace performance and cost models based on the Carnegie Mellon University DecarbSTEEL v5 excel model [PR 686](https://github.com/NatLabRockies/H2Integrate/pull/686)
  - Adds scrap-only performance model
  - Adds DRI + scrap performance model
  - Adds EAF cost model applicable to both performance models
- Introduce general system-level controls framework. [PR 751(https://github.com/NatLabRockies/H2Integrate/pull/751)]
- Add `PeakLoadManagementHeuristicOpenLoopStorageController` as a storage control strategy. [PR 641](https://github.com/NatLabRockies/H2Integrate/pull/641)
- Added a thermal-nuclear (light-water reactor) model and a high-temperature steam electrolysis model. [PR 807](https://github.com/NatLabRockies/H2Integrate/pull/807)

### Updates

#### Modeling

- Change commodity in DRI and EAF model from pig iron to sponge iron based on likely carbon content [PR 670](https://github.com/NatLabRockies/H2Integrate/pull/670)
- Added electricity and water consumption profiles as outputs to the `ECOElectrolyzerPerformanceModel` [PR 690](https://github.com/NatLabRockies/H2Integrate/pull/690)
- Add per-year pricing support for Grid and Feedstock cost models, allowing price arrays of length `plant_life` in addition to scalar and per-timestep arrays. [PR 700](https://github.com/NatLabRockies/H2Integrate/pull/700)
- Added ability to have a custom/user-specified resource model [PR 698](https://github.com/NatLabRockies/H2Integrate/pull/698)
- Add `{commodity}_set_point` as an input to hydrogen fuel cell model [PR 709](https://github.com/NatLabRockies/H2Integrate/pull/709)
- Rename `n_control_window` to `n_control_window_hours` for unit clarity [PR 712](https://github.com/NatLabRockies/H2Integrate/pull/712)
- Creates a series of preprocessing tools for basic state name and abbreviation handling, and for reverse geocoding coordinates to state data. [PR 719](https://github.com/NatLabRockies/H2Integrate/pull/719)
- Creates a series of preprocessing tools for downloading EIA natural gas prices to monthly and hourly timeseries that could be extended to other EIA API data in the future. [PR 719](https://github.com/NatLabRockies/H2Integrate/pull/719)
- Added ability to use timeseries for finance calculations [PR 725](https://github.com/NatLabRockies/H2Integrate/pull/725)
- Added multivariable purge gas stream output to `AmmoniaSynLoopPerformanceModel` [PR 760](https://github.com/NatLabRockies/H2Integrate/pull/760)
- Add `constant` pricing mode for Grid cost models, allowing an explicit scalar price configuration alongside `per_timestep` and `per_year` modes. [PR 764](https://github.com/NatLabRockies/H2Integrate/pull/764)
- Added dynamic operating constraints (turndown, ramping, warm/cold start delays) to `AmmoniaSynLoopPerformanceModel` and split `AmmoniaSynLoopCostModel` into its own module. [PR 770](https://github.com/NatLabRockies/H2Integrate/pull/770)
- Added an optional `inflation_rate` input to `NumpyFinancialNPVFinanceConfig` that is combined with `real_discount_rate` via the Fisher equation to form the effective rate passed to `numpy_financial.npv`, allowing users to supply either a nominal discount rate (with `inflation_rate=0`, the default) or a real discount rate together with an explicit inflation rate. Matches how ProFAST combines its real discount rate and `general_inflation` inputs. [PR 788](https://github.com/NatLabRockies/H2Integrate/pull/788)
- Renamed the `discount_rate` input to `real_discount_rate` in `NumpyFinancialNPVFinanceConfig` to clarify that it is combined with `inflation_rate` via the Fisher equation. The ProFAST models keep their existing `discount_rate` name. Updated the numpy NPV model, tests, docs, and the example 19 config accordingly. [PR 788](https://github.com/NatLabRockies/H2Integrate/pull/788)
- Connect each cost-aware system-level controller's `{tech}_buy_price` input directly to the technology's own buy-price input via OpenMDAO 3.44 input-to-input connections, so a single `prob.set_val()` on (for example) `grid.electricity_buy_price` now propagates to the SLC. [PR 791](https://github.com/NatLabRockies/H2Integrate/pull/791)
- Added system-level-controller unit tests that confirm the `cost_per_tech: feedstock` mode correctly sums `VarOpEx` from all upstream feedstocks for a multi-feedstock dispatchable, including a fuel-cell-style hydrogen-plus-oxygen scenario and a case with feedstocks at different graph depths. [PR 793](https://github.com/NatLabRockies/H2Integrate/pull/793)
- Updated ammonia synloop test values and loosened test value tolerances due to unnecessary sensitivities from dynamic behavior [PR 795](https://github.com/NatLabRockies/H2Integrate/pull/795)
- Removed hard-coded logic of price units in finance models to be flexible to any type of commodity. Created helper functions `_compute_price_units` and `_compute_rate_units` in `h2integrate.finances.tools` and integrated usage of these functions into all finance models  (`numpy_financial_npv`, `profast_npv`, `profast_lco`) accordingly. [PR 786](https://github.com/NatLabRockies/H2Integrate/pull/786)
- Added capability to specify demand technology for system-level control, and renamed the framework-derived system-level control classification dict from `slc_config` to `slc_topology` to distinguish it from the user-authored `control_parameters` block. [PR 784](https://github.com/NatLabRockies/H2Integrate/pull/784)
- Updated `commodity_sell_price` input to `ProFastNPV` to be per year of the plant life. Also updated `BasicProFASTParameterConfig.as_dict()` so explicitly input escalation values are not overwritten to the general inflation rate [PR 799](https://github.com/NatLabRockies/H2Integrate/pull/799)
- Added `calc_azimuth_angle()` to `PYSAMSolarPlantPerformanceModel` to provide default azimuth angle based on whether the site is in the northern or southern hemisphere [PR 806](https://github.com/NatLabRockies/H2Integrate/pull/806)
- Renamed `OpenLoopStorageControlBase` to `OpenLoopControlBase` and `OpenLoopStorageControlBaseConfig` to `OpenLoopControlBaseConfig` and moved them out of the control storage sub-directory. [PR 828](https://github.com/NatLabRockies/H2Integrate/pull/828)

#### Infrastructure

- Grouped closely related test assertions into behavior-focused subtests and documented when to use subtests in the developer coding guidelines. [PR 839](https://github.com/NatLabRockies/H2Integrate/pull/839)
- Renamed `{commodity}_demand` inputs to `{commodity}_set_point` on all converter performance components to align with storage baseclass naming and distinguish converter operating targets from demand components. [PR 691](https://github.com/NatLabRockies/H2Integrate/pull/691)
- Minor cleanup to `pose_optimization` [PR 695](https://github.com/NatLabRockies/H2Integrate/pull/695)
- `feedstocks.py` has moved from `h2integrate/core/` to `h2_integrate/feedstocks` [PR 719](https://github.com/NatLabRockies/H2Integrate/pull/719)
- Added basic check of 4-length connections in `technology_interconnections` [PR 720](https://github.com/NatLabRockies/H2Integrate/pull/720)
- Adds `H2IntegrateModel`, `load_yaml`, `write_yaml`, and `write_readable_yaml` as package-level imports [PR 728](https://github.com/NatLabRockies/H2Integrate/pull/728).
- Reduced import time for `h2integrate_model.py` by deferring imports of heavy dependencies until they are needed [PR 762](https://github.com/NatLabRockies/H2Integrate/pull/762)
- Renamed `design_of_experiments` to `parameter_sweep` throughout the codebase to avoid confusion with "Department of Energy" (DOE) in the energy domain. The core code supports both the new `parameter_sweep` and legacy `design_of_experiments` YAML keys for backward compatibility. Updated all driver configs, examples, tests, and documentation. Added generator type descriptions to the parameter sweep docs page and updated the run-cases docs to recommend parameter sweeps over manual for-loops. [PR 768](https://github.com/NatLabRockies/H2Integrate/pull/768)
- Added imports for individual models to the appropriate `__init__.py` files to allow for direct imports of models from the package level and to ensure all models are properly imported and used in `supported_models.py` [PR 769](https://github.com/NatLabRockies/H2Integrate/pull/769)
- Speed up the slowest tests in the suite by swapping the Floris wind model for `PYSAMWindPlantPerformanceModel` in examples 01 (`01_onshore_steel_mn`) and 02 (`02_texas_ammonia`), updating the affected `test_steel_example`/`test_simple_ammonia_example` expected values, fixing a pre-existing `cases.sql` cache-path bug and module-scoping the fixtures in `h2integrate/postprocess/test/test_sql_timeseries_to_csv.py` so the example only runs once for all four tests. [PR 782](https://github.com/NatLabRockies/H2Integrate/pull/782)
- Exposed `n_timesteps`, `dt`, `plant_life`, and `fraction_of_year_simulated` as attributes on `CostModelBaseClass` (matching `PerformanceModelBaseClass`) and updated all cost and performance model subclasses across `h2integrate/` to use these attributes instead of reading them from `plant_config`, removing redundant boilerplate from individual components. [PR 783](https://github.com/NatLabRockies/H2Integrate/pull/783)
- Rewrote the "Adding a new technology" developer guide. Also replaced the hand-maintained model overview page with an auto-generated section (`docs/generate_model_overview.py`) that classifies every registered class in `supported_models` and appends the first sentence of each class's docstring. Migrated `.readthedocs.yaml` to invoke `docs/build_docs.sh` via `build.commands` so hosted and local builds stay in sync. [PR 787](https://github.com/NatLabRockies/H2Integrate/pull/787)
- Moves `h2integrate/resource/utilities/file_tools.py::check_resource_dir` to a general function `h2integrate/core/utilities/file_utils.py::check_data_dir` with a wrapped version for resource data (`check_resource_dir`) and feedstock data (`check_feedstock_data`). [PR 791](https://github.com/NatLabRockies/H2Integrate/pull/791)
- Removed the `is_electricity_producer` helper from `h2integrate.core.commodity_stream_definitions` and the electricity-specific auto-detection branch in `H2IntegrateModel`, making finance-subgroup `commodity_stream` resolution fully commodity-agnostic; updated example `plant_config.yaml` files that previously relied on the auto-detection to set `commodity_stream` explicitly. [PR 786](https://github.com/NatLabRockies/H2Integrate/pull/786)
- Ensure OpenMDAO data is cleaned up during testing [PR 797](https://github.com/NatLabRockies/H2Integrate/pull/797).
- Reduced Sphinx documentation build warnings from roughly 880 to under 20. [PR 800](https://github.com/NatLabRockies/H2Integrate/pull/800)
  - Set `napoleon_use_ivar` and added `napoleon_custom_sections` so custom Google-style sections (Inputs, Outputs, Promoted Inputs, Promoted Outputs, Subsystems, Discrete Inputs, Discrete Outputs, Options, Behavior, Side Effects) render cleanly.
  - Suppressed the `etoc.toctree` category emitted by autosummary `:recursive:` stubs.
  - Cleared stale `_autosummary/` files at the start of every docs build.
  - Removed duplicated `Methods:` docstring sections that collided with autodoc method discovery.
  - Added `:no-index:` to hand-authored autoclass directives that duplicated autosummary entries.
  - Cleaned up docstring formatting bugs across roughly twenty source files (bullet and definition list separations, starred attribute markers, unbalanced backticks, and stray substitution references).
  - Fixed several MyST cross-reference targets (missing labels, ambiguous doc vs ref targets, incorrect autosummary path, duplicate labels, broken image path, and a broken literalinclude path).
  - Added a custom `docs/_templates/autosummary/module.rst` template that filters pytest `conftest.py` submodules from generated stubs, eliminating the "failed to import conftest" warnings that appeared on the Read the Docs build.
  - Renamed the `GeoH2SubsurfaceCostModel` MyST label in `docs/technology_models/geologic_hydrogen.md` to `mathur-modified-geoh2-cost` to remove an ambiguous cross-reference with the autosummary entry for the Python class of the same name.
- Updates `h2integrate/core/file_utils.py::check_data_dir` to allow for the creation of nested directories, not just the final subdirectory for smoother initialization of a feedstock directory [PR 801](https://github.com/NatLabRockies/H2Integrate/pull/801).
- Adds `feedstock_dir` to the EIA natural gas retrieval to align the downloading or loading of the feedstock data with the resource data methodology [PR 801](https://github.com/NatLabRockies/H2Integrate/pull/801).
- Add support for slice notation in technology connections to allow users to connect between variables of different shapes. [PR 774](https://github.com/NatLabRockies/H2Integrate/pull/774)
- Updated edge attribute `commodity` of in `H2Integrate.create_technology_graph` to use lists instead of strings to account for systems with multiple commodities connected between two technologies [PR 823](https://github.com/NatLabRockies/H2Integrate/pull/823)
- Added two new fuel cell models: `PEMH2FuelCellPerformanceModel` to model a PEM hydrogen fuel cell and `SONGFuelCellPerformanceModel` to model a natural gas solid oxide fuel cell [PR 794](https://github.com/NatLabRockies/H2Integrate/pull/794)

### Fixes

- Bug fix so multi-level output path won't throw an error; updated test for EIA API handling. [PR 820](https://github.com/NatLabRockies/H2Integrate/pull/820)
- Bugfix for round-trip efficiency handling when calling `check_inputs` around `StoragePerformanceModel` [PR 684](https://github.com/NatLabRockies/H2Integrate/pull/684)
- Bugfix. Include nuclear in electricity producing tech list and improve error message for zero-length electricity producing techs in model when electricity is specified as the commodity. [PR 685](https://github.com/NatLabRockies/H2Integrate/pull/685)
- Update N2 diagram for demand openloop control from static and outdated to dynamic and interactive [PR 714](https://github.com/NatLabRockies/H2Integrate/pull/714)
- Update N2 diagram for Pyomo heuristic control from static image to dynamic and interactive embedded diagram [PR 726](https://github.com/NatLabRockies/H2Integrate/pull/726)
- Fixes a series of small bugs in the EIA natural gas feedstock modeling, and adds a test for the file-based usage [PR 777](https://github.com/NatLabRockies/H2Integrate/pull/777).
- Corrected water rate units in pipe feedstock from galUS to galUS/h [PR 813](https://github.com/NatLabRockies/H2Integrate/pull/813)
- Corrected timestamps in OpenMeteo resource downloads when resource data is downloaded in local time [PR #814](https://github.com/NatLabRockies/H2Integrate/pull/814)
- Fixed docs build warnings by correcting inline-literal docstring markup etc, also enabled warning-as-error in the shared docs build script to minimize number of future warnings. [PR 821](https://github.com/NatLabRockies/H2Integrate/pull/821)
- Updated edge attribute `commodity` of in `H2Integrate.create_technology_graph` to use lists instead of strings to account for systems with multiple commodities connected between two technologies [PR 823](https://github.com/NatLabRockies/H2Integrate/pull/823)

## 0.8 [April 15, 2026]

- Updated README and docs intro page with expanded H2I description, reorganized sections, and streamlined installation instructions [PR 677](https://github.com/NatLabRockies/H2Integrate/pull/677)
- Update energy conversion ratio in H2 SMR model [PR 606](https://github.com/NatLabRockies/H2Integrate/pull/606)
- Update iron models and examples [PR 601](https://github.com/NatLabRockies/H2Integrate/pull/601)
  - Remove outdated iron files
  - Consolidate iron examples into a single main folder
  - Add documentation for Rosner iron DRI and steel EAF models
- Breaks out pyomo controller simulation code from base class to individual controllers. [PR 587](https://github.com/NatLabRockies/H2Integrate/pull/587)
- Add tests for non-one valued charge, discharge, and round-trip efficiencies for the open-loop demand controller [PR 610](https://github.com/NatLabRockies/H2Integrate/pull/610)
- Updated the `StorageAutoSizingModel` and `PassThroughOpenLoopController` so that `commodity_set_point` is used as the storage dispatch command [PR 608](https://github.com/NatLabRockies/H2Integrate/pull/608)
- Updated the `SimpleGenericStorage` and `DemandOpenLoopStorageController` so that `commodity_set_point` is used as the storage dispatch command [PR 612](https://github.com/NatLabRockies/H2Integrate/pull/612)
- Add PySAM marine models [PR 607](https://github.com/NatLabRockies/H2Integrate/pull/607)
  - Add tidal resource model
  - Add pysam tidal performance model
  - Add pysam marine hydrokinetic cost model
- Updated the `StoragePerformanceModel` and `PySAMBatteryPerformanceModel` to be compatible with the open-loop storage control strategies [PR 613](https://github.com/NatLabRockies/H2Integrate/pull/613)
  - Removed `SimpleGenericStorage` and replaced usage with `StoragePerformanceModel`
  - Renamed `PassThroughOpenLoopController` to `SimpleStorageOpenLoopController`
  - Bugfix in pyomo control rules so that units such as `kg/h` can be used
  - Bugfix in tests of pyomo control strategies with `StoragePerformanceModel` so that the pathname attribute is correct
  - Added `demand_profile` as an input to `StoragePerformanceModel` and `PySAMBatteryPerformanceModel`
  - Renamed `xx_charge_fraction` to `xx_soc_fraction`
- Bugfix in `StoragePerformanceModel` and `PySAMBatteryPerformanceModel` for setting control inputs to account for cases with multiple storage technologies with different control strategy types [PR 615](https://github.com/NatLabRockies/H2Integrate/pull/615)
- Bugfix input energy to OAE financial model [PR 617](https://github.com/NatLabRockies/H2Integrate/pull/617)
  - Remove `MarineCarbonCapture` base classes
- Added the notion of multivariable commodity streams, which allow users to connect multiple variables between technologies with a single connection specification. [PR 480](https://github.com/NatLabRockies/H2Integrate/pull/480)
- Added base class (`StorageOpenLoopControlBase`) and base configuration class (`StorageOpenLoopControlBaseConfig`) for open-loop storage control strategies and updated the existing open-loop storage control strategies to inherit these [PR 619](https://github.com/NatLabRockies/H2Integrate/pull/619)
- Added a generic cost model for converters [PR 622](https://github.com/NatLabRockies/H2Integrate/pull/622)
- Updated the `StorageAutoSizingModel` model to be compatible with Pyomo control strategies [PR 621](https://github.com/NatLabRockies/H2Integrate/pull/621)
- Removed a few usages of `shape_by_conn` due to issues with OpenMDAO v3.43.0 release on some computers [PR 632](https://github.com/NatLabRockies/H2Integrate/pull/632)
- Made generating an XDSM diagram from connections in a model optional and added documentation on model visualization. [PR 629](https://github.com/NatLabRockies/H2Integrate/pull/629)
- Added a storage performance baseclass model `StoragePerformanceBase` and updated the other storage performance models to inherit it [PR 624](https://github.com/NatLabRockies/H2Integrate/pull/624)
- Added an automated script to crawl through the codebase and generate a visualization of the class hierarchy in H2Integrate. [PR 643](https://github.com/NatLabRockies/H2Integrate/pull/643)
- Modified the calc tilt angle function for pysam solar to support latitudes in the southern hemisphere [PR 646](https://github.com/NatLabRockies/H2Integrate/pull/646)
- Added oxygen production metrics and as outputs to `ECOElectrolyzerPerformanceModel` [PR 642](https://github.com/NatLabRockies/H2Integrate/pull/642)
- Bugfix to allow for one resource to be connected to multiple technologies [PR 655](https://github.com/NatLabRockies/H2Integrate/pull/655)
- Removed the last of the logic that was based on technology names rather than model classes [PR 654](https://github.com/NatLabRockies/H2Integrate/pull/654)
- Add input checking for extraneous or mis-categorized input parameters for technologies that have a defined control strategy or dispatch rule set [PR 647](https://github.com/NatLabRockies/H2Integrate/pull/647)
- Bumps the `coin-or-cbc` dependency to at least 2.10.12 to enable easy Windows compatibility. [PR 590](https://github.com/NatLabRockies/H2Integrate/pull/590)
- Uses the optional installation parameter `extras` to combine all analysis extras, and remove them
  from the `develop` options. [PR 590](https://github.com/NatLabRockies/H2Integrate/pull/590)
- Tests reliant on the `gis` optional dependencies are no longer run when the extra dependencies are not installed
  similar to the ard tests. [PR 590](https://github.com/NatLabRockies/H2Integrate/pull/590)
- Updates the testing infrastructure to use function-scoped fixtures unless there is a specific need for sharing
  data between functions in a module. [PR 590](https://github.com/NatLabRockies/H2Integrate/pull/590)
- Adds `H2IntegrateModel.state` as an `IntEnum` to handle setup and run status checks.
  [PR 590](https://github.com/NatLabRockies/H2Integrate/pull/590)
- Added standardized outputs to feedstock model [PR 523](https://github.com/NatLabRockies/H2Integrate/pull/523)
- Reclassified open-loop converter control strategies as demand components and updated output naming convention to align with output naming convention in storage performance models [PR 631](https://github.com/NatLabRockies/H2Integrate/pull/631).
  - The `FlexibleDemandOpenLoopConverterController` has been renamed to `FlexibleDemandComponent`
  - The `DemandOpenLoopConverterController` has been renamed to `GenericDemandComponent`
- Modified CI setup so Windows is temporarily disabled and also so unit, regression, and integration tests are run in separate jobs to speed up testing and provide more information on test failures. [PR 668](https://github.com/NatLabRockies/H2Integrate/pull/668)
- Added infrastructure for running models with non-hourly time steps via a class attribute `_time_step_bounds` and sets new time step bounds of 5-minutes to 1-hour for the grid components. [PR 653](https://github.com/NatLabRockies/H2Integrate/pull/653) and [PR 671](https://github.com/NatLabRockies/H2Integrate/pull/671)
- Remove demand-related outputs from storage performance models and replace usage with demand components [PR 666](https://github.com/NatLabRockies/H2Integrate/pull/666)
- Added a compressed gas hydrogen storage model [PR 680](https://github.com/NatLabRockies/H2Integrate/pull/680)
- Generalized functions for retrieving and setting environment variables in `h2integrate/core/test/test_env_tools.py`. The main function used to get and/or set environment variables is `get_environment_variables`, which is now used by the `get_nlr_developer_api_key` and `get_nlr_developer_api_email` functions [PR 798](https://github.com/NatLabRockies/H2Integrate/pull/798)

## 0.7.2 [April 9, 2026]

- Bumps the minimum WOMBAT version to v.0.13.3, which fixes Pandas compatibility with the Pandas 2.3.x and 3.x release
  cycle and fix downstream failures caused by the incompatibility. [PR 663](https://github.com/NatLabRockies/H2Integrate/pull/663)

## 0.7.1 [March 13, 2026]

### Updates

- PySAM battery now takes in charge rate and storage capacity as inputs [PR 557](https://github.com/NatLabRockies/H2Integrate/pull/557)
- Removed unnecessary `tech_name` designations for some control techs in yamls [PR 559](https://github.com/NatLabRockies/H2Integrate/pull/559)
- Added a generic storage model that is compatible with the Pyomo controllers [PR 571](https://github.com/NatLabRockies/H2Integrate/pull/571)
- Add hydrogen steam methane reforming (SMR) performance and cost converter [PR 594](https://github.com/NatLabRockies/H2Integrate/pull/594)
- Introduced a keyword arg to `post_process` to allow users to choose if results are printed to the console. [PR 597](https://github.com/NatLabRockies/H2Integrate/pull/597)
- Renamed `min_charge_percent`, `max_charge_percent`, and `init_charge_percent` to
  `min_charge_fraction`, `max_charge_fraction`, and `init_charge_fraction` across all
  configuration classes, YAML configs, tests, and examples. These values are fractions
  between 0 and 1, so the previous "percent" naming was misleading. [PR 581](https://github.com/NatLabRockies/H2Integrate/pull/581)
- Reorganized utilities, split them out to appropriate modules [PR 586](https://github.com/NatLabRockies/H2Integrate/pull/586)
- Updates the PR Changelog requirement to include complete descriptions of updates and a link to the
  associated PR. [PR 572](https://github.com/NatLabRockies/H2Integrate/pull/572)
- Added a test and docs for sql to csv. [PR 582](https://github.com/NatLabRockies/H2Integrate/pull/582)
- Switch to using NLR instead of NREL throughout, especially for API key usage for resource acquisition. [PR 583](https://github.com/NatLabRockies/H2Integrate/pull/583)

### Fixes

- Fixed docs/example drift in design of experiments case. [PR 584](https://github.com/NatLabRockies/H2Integrate/pull/584)
- Fixed a bug within the H2 storage cost models that used max rate instead of average for H2 flows [PR 588](https://github.com/NatLabRockies/H2Integrate/pull/588)
- Fixed a bug in the discrete variable instantiation within the iron processing stack that caused a failure with OpenMDAO v3.43 [PR 595](https://github.com/NatLabRockies/H2Integrate/pull/595)
- Fixed a bug in model setup where transporters were added to the system at the end of the system instead after their source [PR 591](https://github.com/NatLabRockies/H2Integrate/pull/591)
- Fixed a bug in example 1 (steel) where a cable was included between the combiner to steel, but steel uses an internal grid connection [PR 591](https://github.com/NatLabRockies/H2Integrate/pull/591)
- Introduced a keyword arg to `post_process` to allow users to choose if results are printed to the console. [PR 597](https://github.com/NatLabRockies/H2Integrate/pull/597)
- Fixed a bug in charge and discharge efficiency handling in `StoragePerformanceModel` [PR 600](https://github.com/NatLabRockies/H2Integrate/pull/600)

## 0.7 [March 3, 2026]

### New Features

- Simple nuclear plant performance and cost model [PR 538](https://github.com/NatLabRockies/H2Integrate/pull/538)
- Refactored iron electrowinning model with performance and cost models based on recent literature from Humbert and Stinn [PR 432](https://github.com/NatLabRockies/H2Integrate/pull/432)
- Load following optimization dispatch [PR 407](https://github.com/NatLabRockies/H2Integrate/pull/407)
- Linearized hydrogen fuel cell model [PR 525](https://github.com/NatLabRockies/H2Integrate/pull/525)
- Arps decline rate now incorporated into the natural geologic hydrogen model [PR 454](https://github.com/NatLabRockies/H2Integrate/pull/454)
- Simple dispatch calculations now included in `StorageAutoSizingModel` [PR 493](https://github.com/NatLabRockies/H2Integrate/pull/493)

### Updates

#### Modeling

- Removed all uses of `prob["<variable>"]` in favor of `prob.get_val("<variable>", units="<units>")` to
  ensure units are properly handled and to prepare for the possibility of multiple variables with the
  same name but different units in the future. [PR 539](https://github.com/NatLabRockies/H2Integrate/pull/539)
- Update finance models to use annual capacity factor and rated production rather than annual production. [PR 552](https://github.com/NatLabRockies/H2Integrate/pull/552)
- Update `NaturalGeoH2PerformanceModel` outputs yearly metrics. [PR 552](https://github.com/NatLabRockies/H2Integrate/pull/552)
- Add figures and more description about how technologies and systems are modeled and connected in H2INtegrate. [PR 554](https://github.com/NatLabRockies/H2Integrate/pull/554)
- Generalize electrolyzer replacement schedule logic within the framework. [PR 555](https://github.com/NatLabRockies/H2Integrate/pull/555)

#### Infrastructure

- Insert model names for technologies with control strategies to simplify Pyomo workflows. [PR 558](https://github.com/NatLabRockies/H2Integrate/pull/558)
- Refactored pyomo code by splitting apart classes into separate files and removing unused properties [PR 549](https://github.com/NatLabRockies/H2Integrate/pull/549)
- Use the PyPI listed mcm package in place of installing from GitHub. [PR 533](https://github.com/NatLabRockies/H2Integrate/pull/533)
- Adds a duplicate key checker to the YAML `Loader` that raises an error when a duplicate key is
  found, and points to the file and line number that caused the error. The YAML `Loader` modification
  maintains compliance with the existing JSON validation protocols. [PR 534](https://github.com/NatLabRockies/H2Integrate/pull/534)
- Test infrastructure updates: [PR 531](https://github.com/NatLabRockies/H2Integrate/pull/531)
  - Introduces enforced test marking for `unit`, `regression`, and `integration` tests so that
    all tests must be marked via `@pytest.mark.<test-type>`.
  - Partial testing suite refactor to parameterize many of the common fixtures and test routines.
  - `unittest` style tests are refactored to be `pytest` style tests for test consistency.
- Adds a pre-commit hook for `yamlfix` to auto-format YAML files and `yamlfix`'d all YAML files for consistent formatting [PR 551](https://github.com/NatLabRockies/H2Integrate/pull/551)

## 0.6 [February 10, 2026]

### New Features and Technology Models

- Added standalone iron DRI and steel EAF performance and cost models [PR 409](https://github.com/NatLabRockies/H2Integrate/pull/409)
- Add geologic hydrogen surface processing converter [PR 405](https://github.com/NatLabRockies/H2Integrate/pull/405)
- Added [Ard](https://github.com/NLRWindSystems/Ard) as an optional combined performance and cost model [PR 481](https://github.com/NatLabRockies/H2Integrate/pull/481)
- Added ability to plot multi-layer geospatial point heat map and simple straight line transport routes with GeoPandas and Contextily [PR 413](https://github.com/NatLabRockies/H2Integrate/pull/413)

### Improvements and Refactoring

- Added `PerformanceModelBaseClass` and standardized outputs of converter performance models [PR 463](https://github.com/NatLabRockies/H2Integrate/pull/463)
- Updates all models in `supported_models` to map between a string version of the class name and
  the class itself. As such, all examples and documentation have been updated to properly instruct
  users to the change in model configuration naming conventions. The naming convention is also
  enforced by a newly added test to ensure adherence. [PR 468](https://github.com/NatLabRockies/H2Integrate/pull/468)
- Adds `additional_cls_name` kwarg to `BaseConfig.from_dict()` to allow for configuration errors buried in parent or child classes to provide which model had the offending misconfiguration for simpler user debugging. [PR 479](https://github.com/NatLabRockies/H2Integrate/pull/479)
- Added capability to have transport models that require user input parameters [PR 408](https://github.com/NatLabRockies/H2Integrate/pull/408)
- Add baseclass for caching functionality [PR 422](https://github.com/NatLabRockies/H2Integrate/pull/422)
- Minor reorg for profast tools [PR 450](https://github.com/NatLabRockies/H2Integrate/pull/450)
- Added postprocessing function to save timeseries [PR 440](https://github.com/NatLabRockies/H2Integrate/pull/440)
- Removed hydrogen tank cost and performance models that were unused [PR 457](https://github.com/NatLabRockies/H2Integrate/pull/457)
- Allow design variables to be specified with None type units [PR 514](https://github.com/NatLabRockies/H2Integrate/pull/514)

### Documentation, Examples, and Miscellaneous

- Updates models for NumPy version 2.4.0 [PR 422](https://github.com/NatLabRockies/H2Integrate/pull/422)
- Update test values for WOMBAT update to 0.13.0 [PR 425](https://github.com/NatLabRockies/H2Integrate/pull/425)
- Converted the documentation Jupyter notebooks to markdown files to simplify output diffs [PR 464](https://github.com/NatLabRockies/H2Integrate/pull/464)
- Updated the contributing documentation to clarify what developers should expect for including
  executable content in the documentation. [PR 464](https://github.com/NatLabRockies/H2Integrate/pull/464)
- Converted the example notebooks to documentation examples, and maintain a basic working example
  in the examples folder [PR 464](https://github.com/NatLabRockies/H2Integrate/pull/464):
  - `examples/14_wind_hydrogen_dispatch/hydrogren_dispatch.ipynb` -> `docs/control/controller_demonstrations.md`
  - `examples/20_solar_electrolyzer_doe/run_csv_doe.ipynb` content added to `docs/user_guide/design_of_experiments_in_h2i.md`
  - `examples/25_sizing_modes/run_size_modes.ipynb` -> `docs/user_guide/run_size_modes.md`
- `.gitignore` is updated to be more inclusive of example output data.
- Documentation builds will now fail if a demonstration errors during execution that is not marked as an allowed error, ensuring previously silent errors get caught. [PR 464](https://github.com/NatLabRockies/H2Integrate/pull/464)
- `pyproject.toml` is tidied up after moving past Python 3.9 and early H2I limitations. [PR 471](https://github.com/NatLabRockies/H2Integrate/pull/471)
  - Cleans up unnecessary ignore rules in the ruff settings.
  - Removes duplicate dependency listings, and alphabetizes for legibility with NLR packages
    listed at the bottom.
  - Remove unused dependencies.
  - Fixes typos for skipped folders.
  - Fixes missing dependencies for `gis` modifier used in new iron mapping tests.
  - Remove `pytest-subtests` as it's incorporated into pytest as of v9, and is an archived project.

## 0.5.1 [December 18, 2025]

- Fixed tagged version number for release

## 0.5.0 [December 18, 2025]

### New Features and Technology Models

- Added PySAM Windpower performance model to simulate wind [PR 306](https://github.com/NatLabRockies/H2Integrate/pull/306)
- Added `simple_grid_layout.py` for wind plant layout modeling, can model square or rectangular layouts [PR 306](https://github.com/NatLabRockies/H2Integrate/pull/306)
- Added ability to visualize the wind plant layout for PySAM Windpower model using `post_process(show_plots=True)` [PR 306](https://github.com/NatLabRockies/H2Integrate/pull/306)
- Added Wind Annual Technology Baseline cost model `atb_wind_cost.py` [PR 306](https://github.com/NatLabRockies/H2Integrate/pull/306)
- Added resource models to make solar resource API calls to the NREL Developer GOES dataset [PR 279](https://github.com/NatLabRockies/H2Integrate/pull/279)
- Added solar resource models for Meteosat Prime Meridian and Himawari datasets available through NSRDB [PR 377](https://github.com/NatLabRockies/H2Integrate/pull/377)
- Added wind resource model for API calls to Open-Meteo archive [PR 332](https://github.com/NatLabRockies/H2Integrate/pull/332)
- Added PySAM battery model as a storage technology performance model [PR 211](https://github.com/NatLabRockies/H2Integrate/pull/211)
- Added framework to run heuristic load following dispatch for storage technologies [PR 211](https://github.com/NatLabRockies/H2Integrate/pull/211)
- Added storage auto-sizing performance model based on storage sizing calculations that existed in the coupled hydrogen storage performance and cost model [PR 324](https://github.com/NatLabRockies/H2Integrate/pull/324)
- Added grid converter performance and cost model which can be used to buy, sell, or buy and sell electricity to/from the grid [PR 340](https://github.com/NatLabRockies/H2Integrate/pull/340)
- Add feature for natural gas plant converter to take electricity demand as an input and added system capacity as an input [PR 334](https://github.com/NatLabRockies/H2Integrate/pull/334)
- Added standalone iron mine performance and cost model [PR 364](https://github.com/NatLabRockies/H2Integrate/pull/364)
- Add open-loop load demand controllers: `DemandOpenLoopConverterController` and `FlexibleDemandOpenLoopConverterController` [PR 328](https://github.com/NatLabRockies/H2Integrate/pull/328)

### Improvements and Refactoring

- Updated inputs for the `ATBBatteryCostModel` and `DemandOpenLoopController` so storage capacity and charge rate can be design variables [PR 290](https://github.com/NatLabRockies/H2Integrate/pull/290)
- Split out cost models from coupled hydrogen storage performance and cost model [PR 324](https://github.com/NatLabRockies/H2Integrate/pull/324)
- Created `ProFastBase`, a base class for the `ProFastLCO` and `ProFastNPV` models [PR 310](https://github.com/NatLabRockies/H2Integrate/pull/310)
- Added `ProFastNPV`, a finance model using ProFAST to calculate NPV of the commodity [PR 310](https://github.com/NatLabRockies/H2Integrate/pull/310)
- Moved `compute()` from `ProFastBase` to `ProFastLCO` [PR 310](https://github.com/NatLabRockies/H2Integrate/pull/310)
- Added `NumpyFinancialNPV`, a finance model that uses NumPy Financial npv to calculate the npv from the cash flows [PR 310](https://github.com/NatLabRockies/H2Integrate/pull/310)
- Added capability for user-defined finance models in the H2Integrate framework [PR 247](https://github.com/NatLabRockies/H2Integrate/pull/247)
- Enabled dynamic plant component sizing modes through the resizeable model class `ResizeablePerformanceModelBaseClass` [PR 198](https://github.com/NatLabRockies/H2Integrate/pull/198)
- Move geologic hydrogen models into specific geoh2 subsurface converters [PR 367](https://github.com/NatLabRockies/H2Integrate/pull/367)
- Updated generic combiner to accept any number of inflow streams instead of just 2 [PR 406](https://github.com/NatLabRockies/H2Integrate/pull/406)
- Allow multiple instances of the same electricity producing technologies using prefix-based matching [PR 397](https://github.com/NatLabRockies/H2Integrate/pull/397)
- Allow multiple instances of custom models in the same hybrid system [PR 397](https://github.com/NatLabRockies/H2Integrate/pull/397)
- Removed a large portion of the old GreenHEART code that was no longer being used [PR 384](https://github.com/NatLabRockies/H2Integrate/pull/384)
- Moved high-level tests to the appropriate directory and removed defunct tests [PR 412](https://github.com/NatLabRockies/H2Integrate/pull/412)

### Configuration and Optimization

- Added `tools/run_cases.py` with tools to run different `tech_config` cases from a spreadsheet, with new docs page to describe: docs/user_guide/how_to_run_several_cases_in_sequence.md [PR 242](https://github.com/NatLabRockies/H2Integrate/pull/242)
- Updated setting up recorder in `PoseOptimization` [PR 291](https://github.com/NatLabRockies/H2Integrate/pull/291)
- Added `create_om_reports` option to driver config to enable/disable OpenMDAO reports (N2 diagrams, etc.) [PR 308](https://github.com/NatLabRockies/H2Integrate/pull/308)
- Added design of experiment functionality [PR 314](https://github.com/NatLabRockies/H2Integrate/pull/314)
- Added "csvgen" as generator type for design of experiments [PR 314](https://github.com/NatLabRockies/H2Integrate/pull/314)
- Added `load_yaml()` function and flexibility to input a config dictionary to H2IntegrateModel rather than a filepath [PR 313](https://github.com/NatLabRockies/H2Integrate/pull/313)
- Removed `boundaries` from the necessary keys in `plant_config` validation [PR 361](https://github.com/NatLabRockies/H2Integrate/pull/361)
- Added ability for latitude and longitude to be design variables in design sweep [PR 336](https://github.com/NatLabRockies/H2Integrate/pull/336)

### Documentation, Examples, and Miscellaneous

- Added an optimized offshore methanol production case to examples/03_methanol/co2_hydrogenation_doc [PR 137](https://github.com/NatLabRockies/H2Integrate/pull/137)
- Improved the readability of the postprocessing printout [PR 361](https://github.com/NatLabRockies/H2Integrate/pull/361)
- Improved readability of the postprocessing printout by simplifying numerical representation, especially for years [PR 378](https://github.com/NatLabRockies/H2Integrate/pull/378)
- Fixed stoichiometry mistake in ammonia synloop [PR 363](https://github.com/NatLabRockies/H2Integrate/pull/363)

## 0.4.0 [October 1, 2025]

This release introduces significant new technology models and framework capabilities for system design and optimization, alongside major refactoring and user experience improvements.

### New Features and Technology Models

- Added capability for user-defined technologies in the H2Integrate framework, allowing for custom models to be integrated into the system [PR 128](https://github.com/NatLabRockies/H2Integrate/pull/128).
- Added a check for if a custom model's name clashes with an existing model name in the H2Integrate framework, raising an error if it does [PR 128](https://github.com/NatLabRockies/H2Integrate/pull/128).
- Added geologic hydrogen (GeoH2) converter and examples [PR 135](https://github.com/NatLabRockies/H2Integrate/pull/135).
- Added methanol production base class [PR 137](https://github.com/NatLabRockies/H2Integrate/pull/137).
- Added steam methane reforming methanol production technology [PR 137](https://github.com/NatLabRockies/H2Integrate/pull/137).
- Added CO2 hydrogenation methanol production technology [PR 137](https://github.com/NatLabRockies/H2Integrate/pull/137).
- Added run of river hydro plant model, an example, and a documentation page [PR 145](https://github.com/NatLabRockies/H2Integrate/pull/145).
- Added marine carbon capture base class [PR 165](https://github.com/NatLabRockies/H2Integrate/pull/165).
- Added direct ocean capture technology [PR 165](https://github.com/NatLabRockies/H2Integrate/pull/165).
- Added ammonia synloop, partially addressing [Issue 169](https://github.com/NatLabRockies/H2Integrate/issues/169) [PR 177](https://github.com/NatLabRockies/H2Integrate/pull/177).
- Added simple air separation unit (ASU) converter to model nitrogen production [PR 179](https://github.com/NatLabRockies/H2Integrate/pull/179).
- Added rule-based storage system control capability (e.g., for battery, H2, CO2) [PR 195](https://github.com/NatLabRockies/H2Integrate/pull/195).
- Added ocean alkalinity enhancement technology model [PR 212](https://github.com/NatLabRockies/H2Integrate/pull/212).
- Added `natural_gas_performance` and `natural_gas_cost` models, allowing for natural gas power plant modeling [PR 221](https://github.com/NatLabRockies/H2Integrate/pull/221).
- Added wind resource model, API baseclasses, updated examples, and documentation [PR 245](https://github.com/NatLabRockies/H2Integrate/pull/245).
- Added generic storage model, useful for battery, hydrogen, CO2, or other resource storage [PR 248](https://github.com/NatLabRockies/H2Integrate/pull/248).


### Improvements and Refactoring

- Removed the `to_organize` directory [PR 138](https://github.com/NatLabRockies/H2Integrate/pull/138).
- Updated the naming scheme throughout the framework so resources produced always have `_out` and resources consumed always have `_in` in their names [PR 148](https://github.com/NatLabRockies/H2Integrate/pull/148).
- Added ability to export ProFAST object to yaml file in `ProFastComp` [PR 207](https://github.com/NatLabRockies/H2Integrate/pull/207).
- Refactored `ProFastComp` and put in a new file (`h2integrate/core/profast_financial.py`). Added flexibility to allow users to specify different financial models [PR 218](https://github.com/NatLabRockies/H2Integrate/pull/218).
- Revamped the feedstocks technology group to allow for more precise modeling of feedstock supply chains, including capacity constraints and feedstock amount consumed [PR 221](https://github.com/NatLabRockies/H2Integrate/pull/221).
- Made `pipe` and `cable` substance-agnostic rather than hard-coded for `hydrogen` and `electricity` [PR 241](https://github.com/NatLabRockies/H2Integrate/pull/241).
- Updated option to pass variables in technology interconnections to allow for different variable names from source to destination in the format `[source_tech, dest_tech, (source_tech_variable, dest_tech_variable)]` [PR 236](https://github.com/NatLabRockies/H2Integrate/pull/236).
- Split out the electrolyzer cost models `basic` and `singlitico` for clarity [PR 147](https://github.com/NatLabRockies/H2Integrate/pull/147).
- Refactored the ammonia production model to use the new H2Integrate framework natively and removed the prior performance and cost functions [PR 163](https://github.com/NatLabRockies/H2Integrate/pull/163).
- Added a new ammonia production model which has nitrogen, hydrogen, and electricity inputs and ammonia output, with performance and cost functions [PR 163](https://github.com/NatLabRockies/H2Integrate/pull/163).
- Added WOMBAT electrolyzer O&M model [PR 168](https://github.com/NatLabRockies/H2Integrate/pull/168).
- Changed electrolyzer capacity to be specified as `n_clusters` rather than `rating` in electrolyzer performance model config [PR 194](https://github.com/NatLabRockies/H2Integrate/pull/194).
- Changed electrolyzer capacity to be an input to the electrolyzer cost models rather than pulled from the cost model config [PR 194](https://github.com/NatLabRockies/H2Integrate/pull/194).
- Added cost model base class and removed `plant_config['finance_parameters']['discount_years']['tech']`. Cost year is now an optional input (`tech_config[tech]['model_inputs']['cost_parameters']['cost_year']`) and a discrete output [PR 199](https://github.com/NatLabRockies/H2Integrate/pull/199).
- Added two ATB-compatible solar-PV cost models [PR 193](https://github.com/NatLabRockies/H2Integrate/pull/193).
- Update PySAM solar performance model to allow for more user-configurability [PR 187](https://github.com/NatLabRockies/H2Integrate/pull/187).
- Added `"custom_electrolyzer_cost"` model, an electrolyzer cost model that allows for user-defined CapEx and OpEx values [PR 227](https://github.com/NatLabRockies/H2Integrate/pull/227).
- Added variable O&M to `CostModelBaseClass` and integrated into finance-related models [PR 235](https://github.com/NatLabRockies/H2Integrate/pull/235).
- Improved `h2integrate/transporters/power_combiner.py` and enabled usage of multiple electricity producing technologies [PR 232](https://github.com/NatLabRockies/H2Integrate/pull/232).


### Configuration and Optimization

- Updated finance parameter organization naming in `plant_config` [PR 218](https://github.com/NatLabRockies/H2Integrate/pull/218).
- Changed finance handling to use `finance_subgroups` and `finance_groups` defined in the `plant_config` rather than previous `financial_groups` in the `tech_config` and `technologies_to_include_in_metrics` in `plant_config` [PR 240](https://github.com/NatLabRockies/H2Integrate/pull/240).
- Allow users to specify the technologies to include in the metrics calculations in the plant configuration file [PR 240](https://github.com/NatLabRockies/H2Integrate/pull/240).
- Added option for user to provide ProFAST parameters in finance parameters [PR 240](https://github.com/NatLabRockies/H2Integrate/pull/240).
- Changed `plant_config` `atb_year` entry to `financial_analysis_start_year` [PR 190](https://github.com/NatLabRockies/H2Integrate/pull/190).
- Added `simulation` section under `plant_config['plant']` that has information such as number of timesteps in the simulation, time step interval in seconds, simulation start time, and time zone [PR 219](https://github.com/NatLabRockies/H2Integrate/pull/219).
- Moved `overwrite_fin_values` to HOPP [PR 164](https://github.com/NatLabRockies/H2Integrate/pull/164).
- Enable optimization with HOPP technology ratings using `recreate_hopp_config_for_optimization` [PR 164](https://github.com/NatLabRockies/H2Integrate/pull/164).
- Made caching in the HOPP wrapper optional [PR 164](https://github.com/NatLabRockies/H2Integrate/pull/164).
- Added more available constraints from the HOPP wrapper useful for design optimizations [PR 164](https://github.com/NatLabRockies/H2Integrate/pull/164).


### Documentation, Examples, and Miscellaneous

- Added an example of a user-defined technology in the `examples` directory, demonstrating an extremely simple paper mill model [PR 128](https://github.com/NatLabRockies/H2Integrate/pull/128).
- Added example for running with HOPP as the only technology in the H2Integrate system [PR 164](https://github.com/NatLabRockies/H2Integrate/pull/164).
- Added an optimization example with a wind plant and electrolyzer to showcase how to define design variables, constraints, and objective functions [PR 126](https://github.com/NatLabRockies/H2Integrate/pull/126).
- Expanded docs to include a new section on modifying config dicts after model instantiation [PR 151](https://github.com/NatLabRockies/H2Integrate/pull/151).
- Added `*_out/` to `.gitignore` to avoid clutter [PR 191](https://github.com/NatLabRockies/H2Integrate/pull/191).
- Bump min Python version and removed unnecessary packages from `pyproject.toml` [PR 150](https://github.com/NatLabRockies/H2Integrate/pull/150).
- Bugfix: only run `pyxdsm` when there are connections in the system [PR 201](https://github.com/NatLabRockies/H2Integrate/pull/201).


## 0.3.0 [May 2, 2025]

- Introduced a fully new underlying framework for H2Integrate which uses [OpenMDAO](https://openmdao.org/), allowing for more flexibility and extensibility in the future
- Expanded introductory documentation
- Added TOL/MCH hydrogen storage cost model

## 0.2.1 Unreleased, TBD

- Fixed iron data save issue [PR 122](https://github.com/NatLabRockies/H2Integrate/pull/122)
- Added optional inputs to electrolyzer model, including curve coefficients and water usage rate.
- Bug-fix in electrolyzer outputs (H2_Results) if some stacks are never turned on.

## 0.2 [7 April, 2025]

- Allow users to save the H2IntegrateOutput class as a yaml file and read that yaml to an instance of the output class
- Include new plotting capabilities: (1) hydrogen storage, production, and dispatch; (2) electricity and hydrogen dispatch
- Remove reference_plants from examples. Reference plants can now be found in the [ReferenceHybridSystemDesigns](https://github.com/NatLabRockies/ReferenceHybridSystemDesigns) repository.
- Use sentence capitalization for plot labels and legends
- Use "metric ton" instead of "tonne" or "metric tonne" in all internal naming and plots
- Fix bug in hydrogen dispatch plotting by storing time series of hydrogen demand by hour
- Update the PEM efficiency to 51.0 kWh/kg from 54.6 kWh/kg
- Bumped PySAM version to 6+ and HOPP to 3.2.0
- Removed defunct conda build and upload scripts
- Return full solution dictionary from ProFAST, allowing access to CRF and WACC
- Renamed code from GreenHEART to H2Integrate
- Added iron processing framework and capabilities [PR 90](https://github.com/NatLabRockies/H2Integrate/pull/90)
- Added Martin and Rosner iron ore models, performance and cost for each [PR 90](https://github.com/NatLabRockies/H2Integrate/pull/90)
- Added Rosner direct reduction iron (DRI) model, performance and cost [PR 90](https://github.com/NatLabRockies/H2Integrate/pull/90)
- Added Martin transport module for performance and cost of iron [PR 90](https://github.com/NatLabRockies/H2Integrate/pull/90)
- Added generalized Stinn cost model for electrolysis of arbitrary materials [PR 90](https://github.com/NatLabRockies/H2Integrate/pull/90)

## v0.1.4 [4 February, 2025]

- Adds `CoolProp` to `pyproject.toml`
- Changes units of `lcoe_real` in `HOPPComponent` from "MW*h" to "kW*h"
- Adds `pre-commit`, `ruff`, and `isort` checks, and CI workflow to ensure these steps aren't
  skipped.
- Updates steel cost year to, 2022
- Updates ammonia cost year to, 2022
- Requires HOPP 3.1.1 or higher
- Updates tests to be compatible with HOPP 3.1.1 with ProFAST integration
- Removes support for python 3.9
- Add steel feedstock transport costs (lime, carbon, and iron ore pellets)
- Allow individual debt rate, equity rate, and debt/equity ratio/split for each subsystem
- Add initial docs focused on new H2Integrate development
- New documentation CI pipeline to publish documentation at nrel.github.io/H2Integrate/ and test
  that the documentation site will build on each pull request.
- Placeholder documentation content has been removed from the site build

## v0.1.3 [1 November, 2024]

- Replaces the git ProFAST installation with a PyPI installation.
- Removed dependence on external electrolyzer repo
- Updated CI to use conda environments with reproducible environment artifacts
- Rename logger from "wisdem/weis" to "h2integrate"
- Remove unsupported optimization algorithms

## v0.1.2 [28 October, 2024]

- Minor updates to examples for NAWEA workshop.
- Adds `environment.yml` for easy environment creation and H2Integrate installation.

## v0.1.1 [22 October, 2024]

- Hotfix for examples

## v0.1 [16 October, 2024]

- Project has been separated from HOPP and moved into H2Integrate, removing all HOPP infrastructure.
