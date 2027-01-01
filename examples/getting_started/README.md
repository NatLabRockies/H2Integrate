# Intro Example Orders

1. Site + Wind (resource API and wind)
    - only performance models for technologies
    - includes resource models
    - highlights:
        - initializing h2i from a top-level configuration file
        - using `temp_chdir` tool
        - defining a resource in the `plant_config`
        - defining a technology in the `tech_config`
        - connecting resource data to a technology (`site_to_tech_connections`)
        - printing results with `h2i.post_process(print_results=True)`
        - making a `n2` diagram

2. Site + Wind + Solar (Combiner)
    - shows how to define `sites` organization for colocated resources and resources at different locations
    - highlights:
        - initializing h2i from a dictionary
        - using `load_plant_yaml`, `load_tech_yaml`, and `load_driver_yaml` tools (plus modifying configurations after loading)
        - enabling the usage of the `recorder` in the `driver_config` to save results
        - `technology_interconnections` with length-4 connections
        - usage of `combiners`
        - usage of 'built-in' `cable` transport model
        - saving summary results with `h2i.post_process(print_results=False, summarize_sql=True)`
        - modifying input values using `h2i.prob.set_val()`

3. Site + wind + solar to electrolyzer
    - introduces usage of technology cost models, system-level finance models and basic usage of `finance_subgroups`
    - highlights:
        - what `shared_parameters` means in the `tech_config` file
        - including technology cost models
        - using of `ProFastLCO` finance model with single and unnamed finance group
        - usage of `finance_subgroups`, varying `commodity_stream`
        - accessing results using `h2i.prob.get_val()`
        - using `use_commodity_stream_timeseries` for a finance subgroup
        - including tech-specific finance parameters (such as replacement costs) in system-level finance models by specifying `financial_parameters` in the tech config
    - TODOs:
        - show LCOH comparison of using lifetime capacity factor vs simulation timeseries (showing difference of electrolyzer degradation on capacity factor)

4. Site + Wind + Solar (Combiner) to electrolyzer + h2 storage
    - highlights:
        - including multiple and named finance groups
        - usage of 'built-in' `pipe` transport model
        - including technology control models
        - usage of `shared_parameters` for shared control/performance/cost values
    - TODO: show visualization comparing `h2_storage.hydrogen_set_point` (the hydrogen demand) to `h2_storage.hydrogen_command_value` (charge/discharge command profile)

5. Site + Wind+ Solar + Demand component + Backfill to meet demand with NG
    - highglights:
        - usage of feedstock models
        - usage of generic transport component
        - usage of demand component
        - length 3 technology interconnections, both for an input-to-input connection and a standard input-to-output connection
    - NOTE: currently, this has cyclic technology interconections, which may not be desirable?
    - TODOS:
        - include `ProFastNPV` as a finance model?
        - explain how feedstocks work (like how cost is only based on feedstock consumed, not feedstock available)
        - (possibly): include transport cost model (that is connected to two sites)
        - show how a demand component saturates a production signal (some of the input commodity is curtailed)

6. (not done yet) grid + splitter + asu + electrolyzer + ammonia
    - alternative idea: wind generation split between selling to grid and charging a battery?
    - splitter
    - explain how grid works

Misc:
- done in Example 3: show how to specify tech-specific finance parameters to use in system-level finance models (only for ProFAST finance models) (such as depreciation period, replacement schedule, etc) in tech config
