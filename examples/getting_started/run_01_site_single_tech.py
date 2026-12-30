"""
Single Technology and Resource
==============================

Simulate a wind power plant using an api call to a wind resource model.

This example demonstrates how to set up and run one of the most basic configurations
in a H2Integrate, a single technology with only a performance model and a resource.
This example can be used as a starting point to build up more complex systems.
In addition to the example see the :doc:`/user_guide/index` for additional documentation
on how to properly configure and run simulations with H2Integrate.

Key Focuses
-----------
- It highlights how to add a technology and its performance model in the `tech_config.yaml` file.
- It highlights how to set resource in the `plant_config.yaml` file.
- It highlights how to set site to tech connections in the `plant_config.yaml` file.
- It highlights how to load the `top_level_config.yaml` file via the H2Integrate API.
- It highlights how to use post_process() method in simulations.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tech: wind", "resource: nlr api", "software: PySAM"]
# sphinx_gallery_end_ignore

import openmdao.api as om

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


# %%
#
# There are multiple ways to configure a H2Integrate simulation, but one common approach is to use
# YAML configuration files. There are four separate YAML configuration files used in this example:
# `tech_config.yaml`, `plant_config.yaml`, `driver_config.yaml`, and `top_level_config.yaml`.
#
# The following sections provide an overview of each configuration file and its role in the
# simulation setup.
#
# YAML Configuration Files
# ------------------------
#
# Below are the configuration files used to set up this wind power plant simulation.
#
# **tech_config.yaml**
#
# The `tech_config.yaml` file contains the configuration for the technologies included in the plant.
# Each technology include requires a performance model to be specified and can optionally set
# `cost_model`, `control_strategy`, `finance_model`, and `dispatch_rule_set`.
# Link to `tech_schema.yaml` for the full schema of the technology configuration.
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/tech_config.yaml
#    :language: yaml
#    :caption: tech_config.yaml
#    :linenos:
#
# **plant_config.yaml**
#
# The `plant_config.yaml` file contains the configuration for the site of the plant, including
# the resource settings. It connects the resources to the technologies in `site_to_tech_connections`
# and sets other plant-level parameters such as `plant_life` and `simulation`.
# Link to `plant_schema.yaml` for the full schema of the plant configuration.
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/plant_config.yaml
#    :language: yaml
#    :caption: plant_config.yaml
#    :linenos:
#
# **driver_config.yaml**
#
# The `driver_config.yaml` file contains the simulation driver settings. In this example, it is
# pretty simple. `create_om_reports` is set to true (which defaults to True in h2i) to generate
# OpenMDAO reports, which output in the folder `problem_out` in the driver configuration.
# It creates an `n2.html` and an `inputs.html`.
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/driver_config.yaml
#    :language: yaml
#    :caption: driver_config.yaml
#    :linenos:
#
# **top_level_config.yaml**
#
# The top-level configuration file aggregates the individual configuration files listed above.
#
# .. literalinclude:: ../../../examples/getting_started/01_site_single_technology/top_level_config.yaml # noqa: E501
#    :language: yaml
#    :caption: top_level_config.yaml
#    :linenos:


# %%
# Explain what's in the YAML configuration files.
# include the contents of the yamls here.
# The `tech_config.yaml` file contains the configuration for the technologies included in the plant.
# Each technology include requires a performance model to be specified and can optionally set
# cost_model, control_strategy, finance_model, dispatch_rule_set.
# Link to tech_schema.yaml for the full schema of the technology configuration.
# The `plant_config.yaml` file contains the configuration for the site of the plant, including
# the resource settings,
# connects the resources to the technologies in `site_to_tech_connections` and sets other
# plant-level parameters such as `plant_life`, `simulation`.
# Link to plant_schema.yaml for the full schema of the plant configuration.
# The `driver_config.yaml` file contains the simulation driver settings, in this example it's
# pretty simple. `create_om_reports` is set to true (and defaults to True in h2i) to generate
# OpenMDAO reports, which outputs in the folder `problem_out` in the driver configuration.
# It creates an `n2.html` and a `inputs.html`. John to explain more.


# %%
# Create and run an H2Integrate model
# -----------------------------------
# Instantiate the H2Integrate model with the top-level configuration file.
# The top-level configuration file aggregates the `tech_config.yaml`, `plant_config.yaml`
# and `driver_config.yaml` files.

with temp_chdir(EXAMPLE_DIR / "getting_started/01_site_single_technology"):
    h2i = H2IntegrateModel("top_level_config.yaml")

    # %%
    # Run the simulation.

    h2i.run()

# %%
# Add N2 here.
# The N2 diagram provides a visual representation of the model structure, showing the connections
# between different components and subsystems.
# It helps to understand the flow of information and dependencies within the model.

om.n2(
    h2i.prob, outfile=str(EXAMPLE_DIR / "getting_started" / "01_site_single_technology" / "n2.html")
)

# %%
# Post-process the Results
# ------------------------
# The `post_process()` method prints a summary of the simulation.
# The method first prints the inputs to all systems in the model,
# then prints the outputs to all systems in the model,
# excluding any variables with "resource_data" in the name since those
# are large dictionary variables that are not correctly formatted when printing.

h2i.post_process()
