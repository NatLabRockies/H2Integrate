# Intro Example Orders

1. Site + Wind (resource API and wind)
    - highlights how to set resource in the plant config
    - highlights tech config
    - highlight site to tech connections
    - post_process
    - no finance

2. Site + Wind + Solar (Combiner)
    - highlight how to save stuff using driver config
    - Use built in cable
    - combiners
    - no finance
    - second example in same example showing multiple sites/different resource sites
    - show how to initialize from dictionaries

3. Site + wind + solar to electrolyzer
    - cost model (also intro to shared parameters)
    - show finance subgroups (only use 1 finance group)
    - show timeseries (degradation for electrolyzer)

4. Site + Wind + Solar (Combiner) to electrolyzer + h2 storage
    - would introduce control model in tech config
    - demonstrate set_val
    - storage performance model
    - pipe?
    - include multiple finance groups

5. Site + Wind+ Solar + Demand component + Backfill to meet demand with NG
    - show length 3 connections
    - show how it saturates a production signal
    - use normal demand
    - use generic transport for feedstock instead of pipe
    - transport cost model hook up lat/lon
    - explain how feedstocks work

6. grid + splitter + asu + electrolyzer + ammonia
    - splitter
    - explain how grid works

Misc:
- show how to specify tech-specific finance parameters to use in system-level finance models (only for ProFAST finance models) (such as depreciation period, replacement schedule, etc) in tech config
