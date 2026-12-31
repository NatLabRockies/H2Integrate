"""
03. Multiple Commodities
========================

Simulate the performance, cost, and finance of a wind + PV + electrolyzer system.

This example demonstrates the integration of two generation technologies (wind and PV)
powering an electrolyzer in a hybrid energy system. It handles multiple commodities (electricity
and hydrogen). It showcases the performance of interconnected models, the usage of technology
cost models, and system-level financial evaluation.

System Architecture (XDSM)
--------------------------

.. image:: ../../../examples/getting_started/03_multiple_commodities/03_workflow.png
   :align: center
   :width: 600px
   :alt: Wind, PV, and Electrolyzer Hybrid Plant Performance Simulation Workflow

The diagram above illustrates the data flow for this hybrid simulation:

* The **wind turbines** and **PV panels** use their respective wind and solar resources.
* Both technologies generate electricity and feed their outputs into a
  built-in **cable transport model**.
* The transported electricity streams are joined by a **combiner model** to produce a single,
  consolidated electricity output.
* The **combiner model** connects the consolidated electricity to the **electrolyzer**,
  which uses it to produce hydrogen.


Key Takeaways
-------------
* **Multi-Model Technology Configuration:**
    - Configure technology-specific cost models alongside performance models.
    - Leverage ``shared_parameters`` in the ``tech_config.yaml`` file to prevent parameter
      duplication.
    - Pass technology-specific financial parameters (e.g., replacement intervals/costs) directly
      to system-level finance models.

* **Advanced Financial Modeling:**
    - Set up system-level finance models with multiple, customized ``finance_subgroups``.
    - Configure the ProFastLCO finance model using single, unnamed, or distinct subgroups.
    - Track financial differences across varying commodity streams.
    - Toggle ``use_commodity_stream_timeseries`` inside finance subgroups to account for transient
      behavior.

Load Imports
------------
We import H2Integrate to handle configuration loading and simulation execution.

"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tech: wind", "resource: nlr api", "tech: pv", "software: PySAM", "tech: electrolyzer", "finance: subgroups", "finance: ProFastLCO", "software: ProFAST"]  # noqa: E501
# sphinx_gallery_thumbnail_path = '../examples/getting_started/03_multiple_commodities/03_workflow.png' # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import (
    EXAMPLE_DIR,
    H2IntegrateModel,
    load_tech_yaml,
    load_plant_yaml,
    load_driver_yaml,
)


# %%
# Configure the H2Integrate Simulation
# ------------------------------------
#
# The simulation above only highlights the performance models. Below is a more comprehensive view
# that includes cost and financial modeling.
#
# .. image:: ../../../examples/getting_started/03_multiple_commodities/03_full_workflow.png
#   :align: center
#   :width: 800px
#   :alt: Wind, PV, and Electrolyzer Hybrid Plant Performance, Cost and Finance Simulation Workflow
#
#
# 1. Technology Configuration (``tech_config.yaml``)
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# Unlike the previous two examples, this simulation integrates **cost models** in
# addition to standard **performance models**. While each technology requires a performance model,
# cost models are optional and not required for every technology (only the ones you care about
# the costs or finances for).
# For a list of other optional models, see the :doc:`/user_guide/technology_config_reference`.
#
# There are several types of cost models. Some use bottom-up engineering approaches, some use
# literature values, and some are configurable based on user-defined parameters. A great resource
# for energy costs is the ATB.
#
# The National Laboratory of the Rockies develops the `Annual Technology Baseline (ATB) <https://atb.nrel.gov/electricity/2025/data>`_,
# which provides a consistent set of technology cost and performance data for energy analysis.
# Wind and PV technology cost values were sourced from the
# `2025 NLR ATB Excel Workbook <https://data.openei.org/files/8759/2025_v2_Workbook_11-11-2026.xlsx>`_.
#
# 1.1 Wind Technology Configuration
# ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
#
# For the wind technology, we pair the performance model ``PySAMWindPlantPerformanceModel`` with
# the cost model ``ATBWindPlantCostModel``. These specifications are nested cleanly into
# ``performance_parameters`` and ``cost_parameters`` sections.
#
# .. literalinclude:: ../../../examples/getting_started/03_multiple_commodities/tech_config.yaml
#    :language: yaml
#    :caption: Wind technology in tech_config.yaml (Lines 4-33)
#    :linenos:
#    :lines: 4-33
#
# 1.2 PV Technology Configuration
# ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
#
# For the PV system, we pair ``PySAMPVPlantPerformanceModel`` with ``ATBResComPVCostModel``.
# Note that parameters shared by both performance and cost scopes (such as ``pv_capacity_kWdc``) are
# grouped into a dedicated ``shared_parameters`` block to ensure single-source data consistency.
#
# .. literalinclude:: ../../../examples/getting_started/03_multiple_commodities/tech_config.yaml
#    :language: yaml
#    :caption: PV technology in tech_config.yaml (Lines 34-66)
#    :linenos:
#    :lines: 34-66
#
# 1.3 Electrolyzer Technology Configuration
# ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
#
# The electrolyzer utilizes performance and cost models alongside a specific
# ``financial_parameters`` section.
# This block handles degradation and replacement cycles used by system-level financial models.
#
# .. literalinclude:: ../../../examples/getting_started/03_multiple_commodities/tech_config.yaml
#    :language: yaml
#    :caption: Electrolyzer technology in tech_config.yaml (Lines 75-103)
#    :linenos:
#    :lines: 75-103
#
# 2. Plant Configuration (``plant_config.yaml``)
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# Plant interconnections are configured similarly to the
# :doc:`/auto_examples/getting_started/run_02_two_technologies` example.
# However, instead of stopping at the combiner, the consolidated electricity stream is routed to the
# electrolyzer converter to drive hydrogen production.
#
# This particular electrolyzer technology performance model only requires electricity as an input so
# it only needs one connection. If a electrolyzer model requires additional inputs such as water or
# heat, additional connections would need to be specified in the ``technology_interconnection``
# section of the plant configuration.
#
# .. literalinclude:: ../../../examples/getting_started/03_multiple_commodities/plant_config.yaml
#    :language: yaml
#    :caption: plant_config.yaml (Lines 22-29)
#    :linenos:
#    :lines: 22-29
#
# Financial configurations are defined at the plant level hence the plant_config.yaml.
# A unique aspect of H2Integrate is the ability to run a single simulation with multiple different
# financial configurations. It's possible to use different financial assumptions
# (e.g., interest rates, discount rates, debt to equity ratios), include subgrouping of technologies
# in the financial analysis, and run multiple scenarios with different commodity outputs
# (or streams) (e.g., electricity, hydrogen).
# Comprehensive information on how to set up financial parameters in H2Integrate can be found in the
# user guide. See :doc:`/user_guide/specifying_finance_parameters`.
#
# .. literalinclude:: ../../../examples/getting_started/03_multiple_commodities/plant_config.yaml
#    :language: yaml
#    :caption: plant_config.yaml (Lines 39-95)
#    :linenos:
#    :lines: 39-95

# %%
# Create and Run the H2Integrate Model
# ------------------------------------
# We load the required configuration dictionaries and construct the multi-commodity simulation.
# This part is the same as the :doc:`/auto_examples/getting_started/run_02_two_technologies`
# example, where there was only a single commodity. H2Integrate handles the complexity
# of multiple commodities seamlessly.

ex_folder = EXAMPLE_DIR / "getting_started" / "03_multiple_commodities"

driver_config = load_driver_yaml(ex_folder / "driver_config.yaml")
tech_config = load_tech_yaml(ex_folder / "tech_config.yaml")
plant_config = load_plant_yaml(ex_folder / "plant_config.yaml")

h2i_config = {
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config,
}

h2i = H2IntegrateModel(h2i_config)
h2i.run()

# %%
# Query Specific Simulation Values
# --------------------------------
# We extract Levelized Cost of Energy (LCOE) and Levelized Cost of Hydrogen (LCOH) variables from
# our defined finance subgroups.

# LCOE only PV
lcoe_pv = h2i.prob.get_val("finance_subgroup_pv.LCOE", units="USD/(MW*h)")
# LCOE only Wind
lcoe_wind = h2i.prob.get_val("finance_subgroup_wind.LCOE", units="USD/(MW*h)")
# LCOE wind and PV combined
lcoe_elec = h2i.prob.get_val("finance_subgroup_re_electricity.LCOE", units="USD/(MW*h)")
# LCOH base case (no degradation)
lcoh_base = h2i.prob.get_val("finance_subgroup_h2.LCOH", units="USD/kg")
# LCOH simulation-tracked (with degradation)
lcoh_sim = h2i.prob.get_val("finance_subgroup_h2_simulation.LCOH", units="USD/kg")

print(f"PV Levelized Cost of Electricity:       ${lcoe_pv[0]:.2f} / MWh")
print(f"Wind Levelized Cost of Electricity:     ${lcoe_wind[0]:.2f} / MWh")
print(f"Combined Renewable LCOE:                ${lcoe_elec[0]:.2f} / MWh")
print(f"Base Hydrogen LCOH (no degradation):    ${lcoh_base[0]:.2f} / kg")
print(f"Simulation-tracked Hydrogen LCOH (with degradation):  ${lcoh_sim[0]:.2f} / kg")


# %%
# Highlight Differences from Subgroups
# ------------------------------------
# This plot highlights the differences in LCOH when accounting for electrolyzer degradation
# over time.
# Accounting for year-by-year capacity degradation during the simulation timeline shifts the final
# economic results.

import matplotlib.pyplot as plt


# Extract scalar metrics from OpenMDAO return arrays
lcoh_h2_val = lcoh_base[0]
lcoh_h2_sim_val = lcoh_sim[0]

# Generate comparison bar plot
plt.figure(figsize=(6, 4))
plt.bar(
    ["No Degradation", "Degradation"], [lcoh_h2_val, lcoh_h2_sim_val], color=["#3182bd", "#e6550d"]
)
plt.ylabel("Levelized Cost of Hydrogen (USD/kg)")
plt.title("Impact of Performance Degradation on LCOH")
plt.grid(axis="y", linestyle="--", alpha=0.7)

# Display the comparison plot
plt.tight_layout()
plt.show()

# %%
# Download YAMLS and Simulation Scripts
# -------------------------------------
#
# .. literalinclude:: ../../../examples/getting_started/03_multiple_commodities/tech_config.yaml
#    :language: yaml
#    :caption: tech_config.yaml
#    :linenos:
#    :class: scrollable-code-box
#
# .. literalinclude:: ../../../examples/getting_started/03_multiple_commodities/plant_config.yaml
#    :language: yaml
#    :caption: plant_config.yaml
#    :linenos:
#    :class: scrollable-code-box
#
# .. literalinclude:: ../../../examples/getting_started/03_multiple_commodities/driver_config.yaml
#    :language: yaml
#    :caption: driver_config.yaml
#    :linenos:
#    :class: scrollable-code-box
