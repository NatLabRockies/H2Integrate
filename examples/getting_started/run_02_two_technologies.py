"""
02. Two Technologies
====================

Simulate the performance of a combined wind and PV hybrid power plant.

This example demonstrates how to combine two distinct generation technologies (wind and PV)
into a single hybrid plant. It highlights how to handle both co-located and
non-co-located resource configurations, manage technology interconnections, and export
simulation outputs to database files.

System Architecture (XDSM)
--------------------------

.. image:: ../../../examples/getting_started/02_two_technologies/02_workflow.png
   :align: center
   :width: 600px
   :alt: Wind and PV Hybrid Plant Simulation Workflow

The diagram above illustrates the data flow for this hybrid simulation:

* The **wind turbines** and **PV panels** use their respective wind and solar resources.
* The **wind turbines** and **PV panels** generate electricity and feed their outputs into a
  built-in **cable transport model**.
* The transported electricity streams are joined by a **combiner model** to produce a single,
  consolidated electricity output.

Key Takeaways
-------------

* **Connecting & Combining Technologies:**
    - Learn to aggregate power output from multiple performance models into a single stream.
    - Set up technology-to-technology connections using length-4 connections in
      ``plant_config.yaml``.
    - Utilize the built-in cable transport model to represent power transmission.

* **Advanced Configuration & Execution:**
    - Configure simulations programmatically by using ``load_plant_yaml``, ``load_tech_yaml``, and
      ``load_driver_yaml``.
    - Initialize an ``H2IntegrateModel`` directly from a Python dictionary instead of a file.
    - Dynamically modify model input parameters at runtime using ``h2i.prob.set_val()``.

* **Data Recording & Post-Processing:**
    - Enable the simulation recorder in ``driver_config.yaml`` to save workflow iterations
      to an active SQLite (``.sql``) file.
    - Generate run summaries directly from the database output using
      ``h2i.post_process(print_results=False, summarize_sql=True)``.

Load Imports
------------
We import H2Integrate to handle configuration loading and simulation execution.

"""

# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tech: wind", "resource: nlr api", "tech: pv", "software: PySAM"]  # noqa: E501
# sphinx_gallery_thumbnail_path = '../examples/getting_started/02_two_technologies/02_workflow.png' # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import (
    EXAMPLE_DIR,
    H2IntegrateModel,
    load_tech_yaml,
    load_plant_yaml,
    load_driver_yaml,
)


# %%
# Co-Located Wind and Solar Resource
# ----------------------------------
#
# 1. Configure the H2Integrate Simulation
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# 1. Technology Configuration (``tech_config.yaml``)
# """""""""""""""""""""""""""""""""""""""""""""""""""
#
# The **converter** technology model handling is the same as the setup shown in the
# :doc:`/auto_examples/getting_started/run_01_site_single_tech` tutorial
# (specifically the `technology configuration (tech_config.yaml)` section).
# The converters in this simulation are **wind** and **PV**.
#
# New to this example is the ``combiner`` technology.
# The combiner has a performance model ``GenericCombinerPerformanceModel``
# and required performance parameters, including the ``commodity`` that is being combined from
# multiple sources and the rate units (e.g., kW, kg/h).
# In this example, there are only two input streams, but a combiner can handle more if needed.
#
# .. note::
#    A **commodity** represents any type of energy or mass in the system.
#
# .. literalinclude:: ../../../examples/getting_started/02_two_technologies/tech_config.yaml
#    :language: yaml
#    :caption: tech_config.yaml
#    :linenos:
#    :lines: 46-
#
# 2. Plant Configuration (``plant_config.yaml``)
# """"""""""""""""""""""""""""""""""""""""""""""
#
# The plant configuration sets up the wind and solar resource API models for the resource data.
# ``GOESAggregatedSolarAPI`` is used for the solar resource data.
# ``WTKNLRDeveloperAPIWindResource`` is used for the wind resource data.
# The ``site_to_tech_connections`` section maps each resource to its corresponding technology,
# the same as the :doc:`/auto_examples/getting_started/run_01_site_single_tech` tutorial,
# but now we include a solar resource model, which also requires an NLR Developer API key.
# See :doc:`/getting_started/environment_variables` for guidance on setting up the API credentials.
#
# .. literalinclude:: ../../../examples/getting_started/02_two_technologies/plant_config_one_site.yaml # noqa: E501
#    :language: yaml
#    :caption: plant_config_one_site.yaml (Lines 3-23)
#    :linenos:
#    :lines: 3-23
#
# Now because we have multiple technologies we have to connect them via the plant configuration.
# We do this using the ``technology_interconnections`` section,
# which uses arrays to define how the technologies are connected to each other.
# In this case, we use two interconnections, each of which is a length-4 array
# specifying the source technology, destination technology, variable name,
# and transport type for each interconnection.
#
# For example, the ``electricity`` commodity from the ``wind`` converter model is connected to the
# ``combiner`` model via a ``cable`` transport model.
# More information can be found in the :doc:`/user_guide/connecting_technologies` guide.
#
# .. note::
#    There are several pass-through **transport models** (e.g., ``cable``, ``pipe``)
#    that can be used depending on the type of commodity being transported and do not have to
#    be defined in the technology configuration. Learn more about the transport models in the
#    :doc:`/technology_models/transport_models` guide.
#
# .. literalinclude:: ../../../examples/getting_started/02_two_technologies/plant_config_one_site.yaml # noqa: E501
#    :language: yaml
#    :caption: plant_config_one_site.yaml (Lines 26-32)
#    :linenos:
#    :lines: 26-32
#
# 3. Driver Configuration (``driver_config.yaml``)
# """"""""""""""""""""""""""""""""""""""""""""""""
#
# In this example, the ``recorder`` is defined in the ``driver_config.yaml`` file.
# How to set up and configure the ``recorder`` in the driver configuration is shown in
# the :ref:`driver_config:recorder` documentation.
#
# .. literalinclude:: ../../../examples/getting_started/02_two_technologies/driver_config.yaml
#    :language: yaml
#    :caption: driver_config.yaml
#    :linenos:
#
# 2. Create and Run an H2Integrate Model
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# Load the required 3 YAML configuration files: technology, plant, and driver configurations using
# the ``load_tech_yaml``, ``load_plant_yaml``, and ``load_driver_yaml`` functions.
#
# Modify the driver configuration dictionary directly before packing it into the consolidated
# ``h2i_config`` dictionary.

# Set the path to the directory containing configuration files for this example
ex_folder = EXAMPLE_DIR / "getting_started" / "02_two_technologies"

# Load the separate YAML configuration files into Python dictionaries
tech_config = load_tech_yaml(ex_folder / "tech_config.yaml")
plant_config_1site = load_plant_yaml(ex_folder / "plant_config_one_site.yaml")
driver_config = load_driver_yaml(ex_folder / "driver_config.yaml")

# Programmatically adjust parameters inside the driver configuration dictionary
# Set the target folder for simulation outputs
driver_config["general"]["folder_output"] = ex_folder / "outputs"
# Specify the SQLite database filename for recording case iterations
driver_config["recorder"]["file"] = "cases_colocated.sql"

# Pack the configuration dictionaries together as a single nested configuration dictionary
h2i_config = {
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config_1site,
}

# Instantiate the H2IntegrateModel using our custom configuration dictionary
h2i = H2IntegrateModel(h2i_config)

# Run the simulation workflow
h2i.run()

# %%
# 3. Show Results
# ^^^^^^^^^^^^^^^
#
# When ``print_results=False``, the detailed logs are suppressed from printing to the terminal.
# When ``summarize_sql=True``, the results are processed, summarized, and written to the SQLite
# database file defined in the driver configuration.
#
# The generated CSV columns map to the "promoted name (units)" of the explicit model outputs.
# For example, ``wind.total_electricity_produced (kW*h)`` represents the total generated wind
# energy.
#
# Each row in the table represents the consolidated scalar results of an individual simulation run.
# Since this execution contains only a single run, the resulting DataFrame contains a single row.
#
# .. note::
#    The generated SQLite database (``.sql``) file is saved in the same output directory
#    as the summary CSV. While the CSV contains only high-level summary results, the SQLite
#    database contains **complete timeseries data** (such as hourly power profiles
#    and resource steps) alongside those summary variables.

# Run post-processing to generate the summary files and SQLite outputs
h2i.post_process(print_results=False, summarize_sql=True)

# Import pandas to load and display the tabular simulation results
import pandas as pd


# Load the generated summary CSV file from the output directory
df = pd.read_csv(ex_folder / "outputs" / "cases_colocated.csv", index_col="Unnamed: 0")

# Print the DataFrame to inspect our results table
print(df)


# %%
# Separate-Site Resources
# -----------------------
#
# In this second run, we load a plant configuration where the wind and solar resources are
# located at separate geographical sites.
#
# Below are both the single-site and separate-site plant configurations.
# The single-site has a single site name ``site``, whereas the separate-sites configuration defines
# distinct site names for wind and solar, ``wind_site`` and ``solar_site``.
# Each site has its own latitude, longitude, and resource definitions, allowing for geographically
# distinct resource modeling.
#
# **Co-located Site Configuration (plant_config_one_site.yaml)**
#
# .. literalinclude:: ../../../examples/getting_started/02_two_technologies/plant_config_one_site.yaml # noqa: E501
#    :language: yaml
#    :caption: plant_config_one_site.yaml (Lines 3-23)
#    :linenos:
#    :lines: 3-23
#
# **Separate-Sites Configuration (plant_config_two_sites.yaml)**
#
# .. literalinclude:: ../../../examples/getting_started/02_two_technologies/plant_config_two_sites.yaml # noqa: E501
#    :language: yaml
#    :caption: plant_config_two_sites.yaml (Lines 3-27)
#    :linenos:
#    :lines: 3-27
#
# 1. Create an H2Integrate Model
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
# We can use the ``setup()`` method to initialize the OpenMDAO problem structure for the model.
# This adds all of the OpenMDAO inputs to the problem structure, which then can be modified
# dynamically.

# Load the plant configuration representing separate resource sites
plant_config_2sites = load_plant_yaml(ex_folder / "plant_config_two_sites.yaml")

# Change the database output filename for this second scenario run
driver_config["recorder"]["file"] = "cases_2sites.sql"

# Pack the configuration dictionaries together
h2i_config_2sites = {
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config_2sites,
}

# Instantiate the separate-sites model
h2i_2sites = H2IntegrateModel(h2i_config_2sites)

# Setup the underlying OpenMDAO problem structure
h2i_2sites.setup()

# %%
# 2. Modify Solar Site Coordinates and Run Simulation
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# We can dynamically modify the coordinates of the solar site programmatically using the
# OpenMDAO ``set_val`` API after running ``setup()`` but before calling ``run()``.
# ``set_val`` can be used on any of the explicit input variables defined in the OpenMDAO problem.

# Programmatically change the solar site coordinates to a different location
h2i_2sites.prob.set_val("solar_site.latitude", 34.22, units="deg")
h2i_2sites.prob.set_val("solar_site.longitude", -102.75, units="deg")

# Execute the simulation
h2i_2sites.run()

# Process and summarize the results into the SQL database
h2i_2sites.post_process(print_results=False, summarize_sql=True)

# %%
# 3.Compare Scenario Performance
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#
# By programmatically extracting output values from both models using the ``get_val`` API,
# we can highlight the performance differences between the co-located and separate-site scenarios.

# Retrieve the combined capacity factor from the co-located simulation run
capacity_colocated = h2i.prob.get_val("combiner.capacity_factor", units="unitless")

# Retrieve the combined capacity factor from the separate-sites simulation run
capacity_2sites = h2i_2sites.prob.get_val("combiner.capacity_factor", units="unitless")

# Print the comparison results
print(f"Colocated scenario combined plant capacity factor: {capacity_colocated[0]:.4f}")
print(f"2-sites scenario combined plant capacity factor:   {capacity_2sites[0]:.4f}")

# %%
# Download YAMLs and Simulation Scripts
# -------------------------------------
#
# .. literalinclude:: ../../../examples/getting_started/02_two_technologies/tech_config.yaml
#    :language: yaml
#    :caption: tech_config.yaml
#    :linenos:
#    :class: scrollable-code-box
#
# .. literalinclude:: ../../../examples/getting_started/02_two_technologies/plant_config_one_site.yaml # noqa: E501
#    :language: yaml
#    :caption: plant_config_one_site.yaml
#    :linenos:
#    :class: scrollable-code-box
#
# .. literalinclude:: ../../../examples/getting_started/02_two_technologies/plant_config_two_sites.yaml # noqa: E501
#    :language: yaml
#    :caption: plant_config_two_sites.yaml
#    :linenos:
#    :class: scrollable-code-box
#
# .. literalinclude:: ../../../examples/getting_started/02_two_technologies/driver_config.yaml
#    :language: yaml
#    :caption: driver_config.yaml
#    :linenos:
#    :class: scrollable-code-box
