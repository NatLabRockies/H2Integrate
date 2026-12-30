"""
Hybrid Hydrogen Plant
=================

Simulate the performance of an off-grid electrolyzer.

Shows usage of finance subgroups

Cost data for the wind and pv technologies was pulled from the
`2025 NLR ATB Excel Workbook <https://data.openei.org/files/8759/2025_v2_Workbook_11-11-2026.xlsx>`__

More recent data can be pulled from the `NLR ATB <https://atb.nlr.gov/electricity/2025/data>`_
download page
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tech: wind", "resource: nlr api", "tech: pv", "software: PySAM", "tech: electrolyzer", "finance: subgroups", "finance: ProFastLCO", "software: ProFAST"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import (
    EXAMPLE_DIR,
    H2IntegrateModel,
    load_tech_yaml,
    load_plant_yaml,
    load_driver_yaml,
)


ex_folder = EXAMPLE_DIR / "getting_started" / "03_system_level_finance"

driver_config = load_driver_yaml(ex_folder / "driver_config.yaml")
tech_config = load_tech_yaml(ex_folder / "tech_config.yaml")
plant_config = load_plant_yaml(ex_folder / "plant_config.yaml")

h2i_config = {
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config,
}

h2i = H2IntegrateModel(h2i_config)
h2i.setup()
h2i.run()
h2i.prob.get_val("finance_subgroup_pv.LCOE", units="USD/(MW*h)")
h2i.prob.get_val("finance_subgroup_wind.LCOE", units="USD/(MW*h)")
h2i.prob.get_val("finance_subgroup_re_electricity.LCOE", units="USD/(MW*h)")
h2i.prob.get_val("finance_subgroup_h2.LCOH", units="USD/kg")
h2i.prob.get_val("finance_subgroup_h2_simulation.LCOH", units="USD/kg")

# TODO: showcase differences in LCOH due to electrolyzer degradation over lifetime
