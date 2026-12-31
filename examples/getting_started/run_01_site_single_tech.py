"""
01. Single Technology and Resource
==================================

Simulate a wind power plant using an API call to a wind resource model.

This example demonstrates how to set up and run one of the most basic configurations
in H2Integrate: a single technology with only a performance model paired with a resource.
This serves as a clean starting point for building up more complex systems.

For more complex configuration concepts, see our :doc:`/user_guide/index`.

System Architecture (XDSM)
--------------------------

.. image:: ../../../examples/getting_started/01_site_single_technology/01_workflow.png
   :align: center
   :width: 400px
   :alt: Simulation Workflow

The diagram above is a XDSM diagram illustrating the workflow of this simulation:

* The **wind turbines** take in `wind resource` and converts it into `electricity`.
* **Note:** Green boxes are the technology. Boxes above are inputs and those to
  the right are outputs.

Key Takeaways
-------------
* **Technology Definition:**
    - Learn how to configure a technology and its performance model in ``tech_config.yaml``.
* **Plant Definition:**
    - Set site information (latitude, longitude, etc.) in the ``plant_config.yaml``.
    - Set up site resources and configure site-to-technology connections in ``plant_config.yaml``.
* **Model Execution:**
    - Initialize the simulation via the ``top_level_config.yaml`` using the H2Integrate API.
* **Results Analysis:**
    - Use the ``post_process()`` method to print simulation results to the terminal.
    - Extract and print specific values using the ``get_val(<variable_name>)`` method.

Load Imports
------------
We import H2Integrate to handle configuration loading and simulation execution.

"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tech: wind", "resource: nlr api", "software: PySAM"]
# sphinx_gallery_thumbnail_path = '../examples/getting_started/01_site_single_technology/01_workflow.png' # noqa: E501
# sphinx_gallery_end_ignore

from pathlib import Path

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# %%
# Configure the H2Integrate Simulation
# ------------------------------------
# A standard H2Integrate simulation is defined using three modular YAML configuration files,
# which are aggregated in a top-level configuration file.
# This separation ensures that plant-level settings, technologies, and execution drivers
# remain clean and reusable.
#
# +--------------------------+--------------------------------------------------------------+
# | Configuration File       | Role in Simulation                                           |
# +==========================+==============================================================+
# | **tech_config.yaml**     | Defines technology models and required inputs.               |
# +--------------------------+--------------------------------------------------------------+
# | **plant_config.yaml**    | Configures sites, resource types, and mapping connections.   |
# +--------------------------+--------------------------------------------------------------+
# | **driver_config.yaml**   | Configures solvers, execution parameters, and output logs.   |
# +--------------------------+--------------------------------------------------------------+
# | **top_level_config.yaml**| Aggregates the tech, plant, and driver config files together.|
# +--------------------------+--------------------------------------------------------------+
#
# 1. Technology Configuration (``tech_config.yaml``)
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# This file handles configuration for technologies included in the plant.
# Each technology must specify a ``performance_model`` and can optionally set
# other model types, which can be found in the :doc:`/user_guide/technology_config_reference`.
#
# Our setup defines a **wind technology** utilizing the
# `PySAM WindPower model <https://nrel-pysam.readthedocs.io/en/main/modules/Windpower.html>`_.
# Within H2Integrate, this is known as a **converter** technology because it transforms or
# "converts" wind resources into electricity.
#
# .. note::
#    The **converter technology** is a core concept in H2Integrate, representing any
#    technology that converts inputs (resources or feedstocks) into outputs (energy or products).
#    You can browse other available technology types (e.g., storage, transport) in the
#    :doc:`/user_guide/model_registry`.
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/tech_config.yaml
#    :language: yaml
#    :caption: tech_config.yaml
#    :linenos:
#
# 2. Plant Configuration (``plant_config.yaml``)
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# This file sets up the physical site, environmental resource files, and system lifetimes.
# It handles connecting models together (in this case connecting the wind resource to the
# wind technology model). And it specifies other plant-level parameters such as financial
# models and assumptions (to be discussed later). Learn more in the
# :doc:`/user_guide/plant_config_reference` and specifically for this example the guide on
# :doc:`/user_guide/defining_sites_and_resources`.
#
# To be able to use the ``WTKNLRDeveloperAPIWindResource`` model, you need to have a
# NLR Developer Network API credentials and access configured in your environment.
# See :doc:`/getting_started/environment_variables` for guidance on setting up the API credentials.
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/plant_config.yaml
#    :language: yaml
#    :caption: plant_config.yaml
#    :linenos:
#
# 3. Driver Configuration (``driver_config.yaml``)
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# The driver file controls simulation reporting as well as defining design studies.
# Here the driver configuration is pretty simple, the ``create_om_reports`` is enabled
# to export OpenMDAO reports (an ``n2.html`` and an ``inputs.html``).
# These reports are output to an autogenerated folder named ``<python_script_name>_out``
# within your current working directory.
# Learn more in the :doc:`/user_guide/driver_config_reference`.
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/driver_config.yaml
#    :language: yaml
#    :caption: driver_config.yaml
#    :linenos:
#
# 4. Top-Level Integration Configuration (``top_level_config.yaml``)
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# The orchestrating configuration file that points directly to the three component files above.
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/top_level_config.yaml # noqa: E501
#    :language: yaml
#    :caption: top_level_config.yaml
#    :linenos:

# %%
# Create and Run the H2Integrate Model
# ------------------------------------
# We instantiate the model using the top-level configuration path.
# We run this within ``temp_chdir`` to temporarily change the working directory.
# We run the simulation using the ``run()`` method of the H2Integrate model.

print(f"CWD prior to using `temp_chdir()`: {Path.cwd()!s}")

with temp_chdir(EXAMPLE_DIR / "getting_started/01_site_single_technology"):
    h2i = H2IntegrateModel("top_level_config.yaml")
    h2i.run()
    print(f"CWD while in `temp_chdir()`: {Path.cwd()!s}")

print(f"CWD after to using `temp_chdir()`: {Path.cwd()!s}")

# %%
# Generate N2 Structure Diagrams
# ------------------------------
# We output an interactive N2 diagram. This HTML file maps model components,
# systems, inputs, and outputs visually to aid debugging. This is automatically
# generated during a simulation.
#
# Describe the N2 diagram. (model, site/plant, wind, etc)
# For more information about N2 diagrams and their interpretation, refer to the
# `OpenMDAO documentation <https://openmdao.github.io/PracticalMDO/Notebooks/ModelConstruction/using_n2.html>`_.

# Add an autogenerated N2 diagram here.
# import openmdao.api as om
# om.n2(
#     h2i.prob, outfile=str(EXAMPLE_DIR / "getting_started" / "01_site_single_technology" / "n2.html") # noqa: E501
# )

# %%
# Post-process the Results
# ------------------------
# The ``post_process()`` method automatically parses and logs OpenMDAO inputs and outputs
# in the terminal.
# The method first prints the inputs to all systems in the model,
# then prints the outputs to all systems in the model,
# excluding any variables with "resource_data" in the name since those
# are large dictionary variables that are not correctly formatted when printing.

h2i.post_process()

# %%
# Query Specific Simulation Values
# --------------------------------
# To print a specific simulation result, use the ``get_val()`` method on the problem object
# (``h2i.prob``).
# The string "wind.total_electricity_produced" corresponds to the Promoted name seen in the output
# of post-processed results above.
# Specifying the units argument allow you to get results in different units as long as they're
# compatible with the original model units. In this case we want the result in GWh, but above
# the results are in kWh. The `get_val` method handles the unit conversion.

print(
    "Total electricity produced by wind:",
    h2i.prob.get_val("wind.total_electricity_produced", units="GW*h"),
    " GWh",
)

# %%
# Download YAMLs and Simulation Scripts
# -------------------------------------
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/tech_config.yaml
#    :language: yaml
#    :caption: tech_config.yaml
#    :linenos:
#    :class: scrollable-code-box
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/plant_config.yaml
#    :language: yaml
#    :caption: plant_config.yaml
#    :linenos:
#    :class: scrollable-code-box
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/driver_config.yaml
#    :language: yaml
#    :caption: driver_config.yaml
#    :linenos:
#    :class: scrollable-code-box
