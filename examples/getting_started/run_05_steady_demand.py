"""
05. Meet a Steady Demand
========================

Simulate a renewable system with natural gas backup to meet a steady demand.

This example demonstrates how to configure a hybrid power plant that
combines renewable generation with natural gas to meet a firm electricity demand.
It demonstrates how to use feedstock models (natural gas), demand model
(steady electricity demand),
and backfill with natural gas to meet the demand.

System Architecture (XDSM)
--------------------------

.. image:: ../../../examples/getting_started/05_steady_demand/05_workflow.png
   :align: center
   :width: 800px
   :alt: Wind, PV, and Natural Gas Hybrid Plant Performance Simulation Workflow

Explain the diagram:

* Wind and PV combine to meet the electricity demand.
* The electrical demand component curtails any excess electricity from the renewables.
* Any unmet demand is backfilled by the natural gas plant.
* Natural gas is supplied through the feedstock technology.
* Natural gas is transported via a NG pipeline transport technology.
* Full combiner is the combined electrical output from the hybrid system,
including wind, PV, and natural gas.
* Simple system, no feedback loops (hence the demand model in the middle of the workflow).

Key Takeaways
-------------

- Use a demand model to represent a load.
- Use a feedstock model (outside of system) to represent natural gas supply.
- Use a generic transport performance model to connect feedstock to the plant.
- Use a cost model for the transport technology to account for pipeline costs.
- length 3 technology interconnections, both for an input-to-input connection
and a standard input-to-output connection
- LCOE stackup to understand the contribution of each technology to the overall cost.

Supporting Documentation
------------------------

* :doc:`/technology_models/feedstocks` for more information on feedstock technologies.

Load Imports
------------
We import H2Integrate to handle configuration loading and simulation execution.

"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tech: wind", "resource: nlr api", "tech: pv", "software: PySAM", "tech: natural_gas", "tech: feedstock", "tech: transport", "finance: ProFastLCO", "software: ProFAST"]  # noqa: E501
# sphinx_gallery_end_ignore

import openmdao.api as om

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
# 1. Technology Configuration (``tech_config.yaml``)
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# Demand model define rule-based logic for meeting commodity demand profiles without
# dynamic system feedback. More information can be found in the documentation
# :doc:`/demand/demand_components`.
#
# .. literalinclude:: ../../../examples/getting_started/05_steady_demand/tech_config.yaml
#    :language: yaml
#    :caption: Demand model in tech_config.yaml
#    :linenos:
#    :lines: 69-76
#
# Natural gas plant model. New model is dispatchable. Can produce as much electricity as
# there is feedstock.
# Or uses a electricity command value to determine how much electricity to produce.
# That command value comes from the unmet electricity demand output of the electrical load
# demand component.
# See the ``technology_interconnections`` section in ``plant_config.yaml`` for how this
# connection is made.
#
# .. literalinclude:: ../../../examples/getting_started/05_steady_demand/tech_config.yaml
#    :language: yaml
#    :caption: Natural gas plant model in tech_config.yaml
#    :linenos:
#    :lines: 106-119
#
# explain how feedstocks work (like how cost is only based on feedstock consumed, not
# feedstock available).
# see :doc:`/technology_models/feedstocks`.
#
# .. note::
#    **Feedstock Technology** is a core concept in H2Integrate, any commodity
#    that is consumed by technologies in your plant that comes from outside your designed
# system boundary
#    Feedstock costs are based on the amount consumed, not the amount available.
#
# .. literalinclude:: ../../../examples/getting_started/05_steady_demand/tech_config.yaml
#    :language: yaml
#    :caption: Feedstock model in tech_config.yaml
#    :linenos:
#    :lines: 77-93
#
# Transport model. See :doc:`/technology_models/transport`. Because it's not a predefined transport
# technology, you need to define
# the technology in the ``tech_config.yaml`` file. We also included a cost model for the transport
# technology.
#
# .. literalinclude:: ../../../examples/getting_started/05_steady_demand/tech_config.yaml
#    :language: yaml
#    :caption: Transport model in tech_config.yaml
#    :linenos:
#    :lines: 93-103
#
# 2. Plant Configuration (``plant_config.yaml``)
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# New site connections for the ``ng_pipeline`` transport technology.
# Connect site data to the technology (connect start latitude and longitude to the transport
# technology and end latitude and longitude as well).
# :doc:`/user_guide/defining_sites_and_resources`.
#
# .. literalinclude:: ../../../examples/getting_started/05_steady_demand/plant_config_no_battery.yaml # noqa: E501
#    :language: yaml
#    :caption: Sites in plant_config_no_battery.yaml
#    :linenos:
#    :lines: 3-28
#
# Technology interconnections. length 3 connections. :docs:`/user_guide/connecting_technologies`
#
# .. literalinclude:: ../../../examples/getting_started/05_steady_demand/plant_config_no_battery.yaml # noqa: E501
#    :language: yaml
#    :caption: Technology interconnections in plant_config_no_battery.yaml
#    :linenos:
#    :lines: 30-44
#
# Explain that there's no feedback in a regular configuration. System level control is needed for
# feedback loops.

ex_folder = EXAMPLE_DIR / "getting_started" / "05_steady_demand"

driver_config = load_driver_yaml(ex_folder / "driver_config.yaml")
tech_config = load_tech_yaml(ex_folder / "tech_config.yaml")
plant_config = load_plant_yaml(ex_folder / "plant_config_no_battery.yaml")

driver_config["general"]["folder_output"] = ex_folder / "outputs_05"

h2i_config = {
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config,
}

h2i = H2IntegrateModel(h2i_config)
h2i.setup()
h2i.run()


# %%

# Specify the filepath to the sql file, the folder and filename are in the driver_config
sql_fpath = driver_config["general"]["folder_output"] / driver_config["recorder"]["file"]

# load the cases
cr = om.CaseReader(sql_fpath)

cases = list(cr.get_cases())

# theres only 1 case since we didnt run an optimization or design of experiments
case = cases[0]

# access all inputs and outptus using ``case.get_val()`` (similar to ``h2i.prob.get_val()``)
case.get_val("finance_subgroup_demand.LCOE", units="USD/(MW*h)")
case.get_val("finance_subgroup_demand.LCOE_breakdown")
case.get_val("electrical_load_demand.capacity_factor", units="unitless")

# %%
# show how a demand component saturates a production signal (some of the input commodity is
# curtailed)
