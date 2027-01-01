"""
04. Storage and Basic Control
=============================

Simulate a hydrogen hybrid system with H2 storage and basic control strategies.

This example expands on the wind-PV-electrolyzer pathway presented in the
:doc:`/auto_examples/getting_started/run_03_multiple_commodities` tutorial by adding
a storage technology to the system. It uses a technology-level controller to manage
the operation of the hydrogen storage.

System Architecture (XDSM)
--------------------------

.. image:: ../../../examples/getting_started/04_storage_basic_control/04_workflow.png
   :align: center
   :width: 600px
   :alt: Hybrid Plant Simulation Workflow

The diagram above illustrates the basic flow for the hybrid simulation:

* The **wind turbines** and **PV panels** ingest their respective wind and solar resources.
* Both technologies generate electricity and feed their outputs into a built-in
  **cable transport model**.
* The transported electricity streams are joined by a **combiner model** to produce a single,
  consolidated electricity output.
* The consolidated electricity output is used to power the **electrolyzer**, which produces
  hydrogen.
* The produced hydrogen is either stored in the **hydrogen storage** or sent to the
  **hydrogen combiner** based on the control strategy.

Key Takeaways
-------------

* **Storage and Technology-Level Control**
  - Demonstrates the integration of hydrogen storage into the hybrid system with
    technology-level control.
  - Open-loop controller for hydrogen storage.
  - Leverage ``shared_parameters`` to consolidate shared control, performance, and cost parameters.
* **System-Level Features**
  - Utilize multiple **finance groups** with different financial assumptions within a single
    simulation.
  - Implement the built-in **pipe transport model** to manage mass-flow commodity transport.

Supporting Documentation
------------------------
* :doc:`/control/technology_level_control/technology_control_overview` - Overview of
  technology-level control strategies in H2Integrate.
* :doc:`/user_guide/model_registry` - Browse available technology types (e.g., storage, transport)
  in H2Integrate.

Load Imports
------------
We import H2Integrate to handle configuration loading and simulation execution.

"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tech: wind", "resource: nlr api", "tech: pv", "software: PySAM", "tech: electrolyzer", "tech: h2_storage", "finance: groups", "finance: ProFastLCO", "software: ProFAST"]  # noqa: E501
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
# 1. Technology Configuration (``tech_config.yaml``)
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# The hydrogen storage technology integrates a performance model, a cost model, and a control
# strategy. To learn more about setting up customized storage controllers, see the
# :doc:`/control/technology_level_control/technology_control_overview` guide.
#
# A new combiner model ``h2_combiner`` aggregates hydrogen streams from the electrolyzer
# and hydrogen storage in ``tech_config.yaml``, with the target commodity set to hydrogen
# and rate units configured in kg/h.
#
# .. note::
#    The **storage technology** is a core concept in H2Integrate, representing any
#    technology that stores commodities.
#    You can browse other available technology types (e.g., storage, transport) in the
#    :doc:`/user_guide/model_registry`.
#
# The diagram below shows how the Open-loop controller interacts with the hydrogen storage
# performance model.
# The openloop controller ingests the demand profile and passes a charge/discharge signal to the H2
# storage model using state information (e.g., state of charge) from the performance model.
# The performance model then updates the state of charge based on the received signal, the
# storage dynamics, and incoming hydrogen.
#
# .. image:: ../../../examples/getting_started/04_storage_basic_control/04_control.png
#    :align: center
#    :width: 550px
#    :alt: Interaction between Control model and Performance model
#
#
# .. literalinclude:: ../../../examples/getting_started/04_storage_basic_control/tech_config.yaml
#    :language: yaml
#    :caption: Hydrogen storage tech_config.yaml (Lines 93-126)
#    :linenos:
#    :lines: 93-126
#
# 2. Plant Configuration (``plant_config.yaml``)
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# Technology interconnections are slightly different in this example. We use two combiners:
# one aggregating electricity from the wind and PV systems, and another combining hydrogen
# streams from the electrolyzer and hydrogen storage. The ``electrolyzer`` is connected to
# both the ``h2_storage`` and the ``h2_combiner``, since hydrogen can flow to both.
# Another built-in **transport model** (the ``pipe``) is used to transport hydrogen between the
# electrolyzer, storage, and combiner blocks.
#
# .. literalinclude:: ../../../examples/getting_started/04_storage_basic_control/plant_config.yaml
#    :language: yaml
#    :caption: Technology interconnections plant_config.yaml (Lines 21-34)
#    :linenos:
#    :lines: 21-34
#
# Add more about how you can configure multiple finance groups by naming them. See on lines 48 and
# 72 in the ``plant_config.yaml`` file the finance groups are named ``optimistic`` and
# ``conservative``.
# It's still the same finance model ``ProFastLCO`` but with different parameter sets for each group.
#
# .. literalinclude:: ../../../examples/getting_started/04_storage_basic_control/plant_config.yaml
#    :language: yaml
#    :caption: Finance groups plant_config.yaml (Lines 47-93)
#    :linenos:
#    :lines: 47-93
#
# Here we are using the finance groups defined earlier in the finance subgroups. Then within the
# same simulation the financial calculations will be run for ``h2_produced`` under `optimistic`
# and `conservative` financial assumptions, and same for the subgroup ``h2_delivered``.
#
# .. literalinclude:: ../../../examples/getting_started/04_storage_basic_control/plant_config.yaml
#    :language: yaml
#    :caption: Finance subgroups plant_config.yaml (Lines 110-120)
#    :linenos:
#    :lines: 110-120

# %%
# Create and Run the H2Integrate Model
# ------------------------------------
ex_folder = EXAMPLE_DIR / "getting_started" / "04_storage_basic_control"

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

# %%
# Visualizing Storage Controller Dynamics
# ---------------------------------------
#
# Comparing the target hydrogen set point (hourly demand) against the active charge and discharge
# command profiles highlights how the storage controller dynamically dispatches mass flow over the
# simulation timeline. Below, we plot the profiles over a 3-day (72-hour) sample window.

# Retrieve timeseries data arrays from the model execution
set_point = h2i.prob.get_val("h2_storage.hydrogen_set_point", units="kg/h")
command_val = h2i.prob.get_val("h2_storage.hydrogen_command_value", units="kg/h")

# Create plot
import matplotlib.pyplot as plt


plt.figure(figsize=(10, 5))
plt.plot(
    set_point[:72],
    label="Hydrogen Set Point (Demand)",
    color="#3182bd",
    linewidth=2,
    linestyle="--",
)
plt.plot(
    command_val[:72],
    label="Storage Command Profile (Actual Dispatch)",
    color="#e6550d",
    linewidth=2,
)

plt.xlabel("Simulation Hour (First 3 Days)", fontsize=11)
plt.ylabel("Hydrogen Flow Rate (kg/h)", fontsize=11)
plt.title(
    "Hydrogen Storage Dispatch: Target Demand vs. Controller Commands",
    fontsize=12,
    fontweight="bold",
)
plt.grid(True, linestyle=":", alpha=0.6)
plt.legend(frameon=True, facecolor="#fdfdfd", edgecolor="#d9d9d9")

plt.tight_layout()
plt.show()

# %%
# Download YAMLs and Simulation Scripts
# -------------------------------------
#
# .. literalinclude:: ../../../examples/getting_started/04_storage_basic_control/tech_config.yaml
#    :language: yaml
#    :caption: tech_config.yaml
#    :linenos:
#    :class: scrollable-code-box
#
# .. literalinclude:: ../../../examples/getting_started/04_storage_basic_control/plant_config.yaml
#    :language: yaml
#    :caption: plant_config.yaml
#    :linenos:
#    :class: scrollable-code-box
#
# .. literalinclude:: ../../../examples/getting_started/04_storage_basic_control/driver_config.yaml
#    :language: yaml
#    :caption: driver_config.yaml
#    :linenos:
#    :class: scrollable-code-box
