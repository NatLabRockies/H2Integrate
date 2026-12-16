import importlib.util

import numpy as np
import networkx as nx
import openmdao.api as om

from h2integrate.core.utilities import (
    State,
    _PostPlantCostGroup,
    merge_shared_inputs,
    _H2IntegrateRootGroup,
)
from h2integrate.core.dict_utils import check_inputs
from h2integrate.core.file_utils import get_path, find_file, load_yaml, load_component_config
from h2integrate.core.model_checks import (
    check_model_time_step,
    check_model_is_steppable,
    check_time_marching_config,
    check_model_control_classifier,
)
from h2integrate.core.solver_options import NLSolverOptionsConfig
from h2integrate.core.connection_utils import (
    create_technology_graph,
    check_dispatch_connections,
    post_plant_cost_group_name,
    check_technology_connections,
    check_resource_models_are_connected,
    validate_technology_interconnections,
    split_indices_from_connected_parameter_definition,
)
from h2integrate.core.supported_models import (
    no_cost_models,
    supported_models,
    no_replacement_schedule_models,
)
from h2integrate.postprocess.reporting import (
    create_xdsm as create_xdsm_utility,
    print_results as print_model_results,
)
from h2integrate.demand.demand_baseclass import DemandComponentBase
from h2integrate.core.time_marching_solver import TimeMarchingPlantSolver
from h2integrate.core.commodity_stream_definitions import multivariable_streams
from h2integrate.control.control_strategies.passthrough_controller import PassthroughController
from h2integrate.control.control_strategies.system_level.marginal_cost_tools import (
    _get_tech_buy_price_input_name,
)


class H2IntegrateModel:
    def __init__(self, config_input):
        # read in config file; it's a yaml dict that looks like this:
        self.load_config(config_input)

        # add bool for whether using system-level control
        self.slc = False
        if "system_level_control" in self.plant_config:
            self.slc = True

        # create technology connection graph based on technology interconnections
        # defined in plant config
        self.technology_graph = create_technology_graph(
            self.plant_config.get("technology_interconnections", {})
        )

        # add bool for whether or not the technology connections have feedback cycles
        self._has_cycles = not nx.is_directed_acyclic_graph(self.technology_graph)

        # add bool for whether running time-marching simulation
        simulation_config = self.plant_config["plant"]["simulation"]
        n_timesteps_window = simulation_config.get("n_timesteps_window")
        self._is_time_marching = False
        if n_timesteps_window is not None:
            self._is_time_marching = check_time_marching_config(
                simulation_config["n_timesteps"], n_timesteps_window, self.slc, self._has_cycles
            )

        # load in supported models
        self.supported_models = supported_models.copy()

        # load custom models
        self.collect_custom_models()

        # Check if create_om_reports is specified in driver config
        create_om_reports = self.driver_config.get("general", {}).get("create_om_reports", True)
        self.prob = om.Problem(model=_H2IntegrateRootGroup(), reports=create_om_reports)
        self.model = self.prob.model

        # initialize recorder_path attribute
        self.recorder_path = None

        # create site-level model
        # this is an OpenMDAO group that contains all the site information
        self.create_site_model()

        # create plant-level model
        # this is an OpenMDAO group that contains all the technologies
        # it will need plant_config but not driver or tech config
        self.create_plant_model()

        # create technology models
        # these are OpenMDAO groups that contain all the components for each technology
        # they will need tech_config but not driver or plant config
        self.create_technology_models()

        # validate `tech_to_dispatch_connections` against `dispatch_rule_set`/
        # `control_strategy` declarations before building any further OpenMDAO connections
        check_dispatch_connections(
            self.technology_config,
            self.plant_config.get("tech_to_dispatch_connections"),
            self.supported_models,
            self.technology_graph,
        )

        self.create_finance_model()

        # add system-level controller if configured
        if self.slc:
            slc_topology = self._classify_slc_technologies()
            self.add_system_level_controller(slc_topology)

        # connect technologies
        # technologies are connected within the `technology_interconnections` section of the
        # plant config
        self.connect_technologies()
        # sites and resources are connected to technologies within the
        # `site_to_tech_connections` section of the plant config
        self.connect_sites_to_techs()
        # connect technology costs and performance specifications to the system-level
        # finance models based on info in the `finance_parameters['finance_subgroups']`
        # section of the plant config
        self.connect_techs_to_finance()
        # connect dispatch rules for Pyomo-based storage dispatch models based on
        # `tech_to_dispatch_connections` section of the plant config
        self.connect_dispatch_rules()
        # auto-order the connections and check for any feedback loops in the connections
        self.finalize_connections()

        # Ensure the plant group has the correct openmdao nonlinear solver
        # considering system level control config options, system graph cycles,
        # and steppable simulation framework options.
        self.set_plant_solver()

        # create driver model
        # might be an analysis or optimization
        self.create_driver_model()

        self.state = State.INITIALIZED

    def load_config(self, config_input):
        """Load and validate configuration files for the H2I model.

        This method loads the main configuration and the component configuration files
        (driver, technology, and plant). Each configuration can be provided either as
        a dictionary or as a file path. When file paths are provided, the method
        resolves them using multiple search strategies.

        Args:
            config_input (dict | str | Path): Main configuration containing references to
                driver, technology, and plant configurations. This can be:

                - A dictionary containing the configuration data directly.
                - A string or Path pointing to a YAML file containing the configuration.

        Behavior:

            - If ``config_input`` is a dict, uses it directly as the main configuration.
            - If ``config_input`` is a path, uses ``get_path()`` to resolve and load the YAML
              file from multiple search locations (absolute path, relative to CWD, relative to
              the H2Integrate package).
            - For component configs provided as dicts, validates them directly using
              ``load_driver_yaml``, ``load_tech_yaml``, and ``load_plant_yaml``.
            - For component configs provided as paths and a file-based main config, uses
              ``find_file()`` to search relative to the main config directory first, then
              falls back to other search locations (CWD, H2Integrate package, glob patterns).
            - For component configs provided as paths and a dict-based main config, uses
              ``get_path()`` with standard search locations (absolute, CWD, H2Integrate package).

        Sets:
            self.name (str): Name of the system from main config.
            self.system_summary (str): Summary description from main config.
            self.driver_config (dict): Validated driver configuration.
            self.technology_config (dict): Validated technology configuration.
            self.plant_config (dict): Validated plant configuration.
            self.driver_config_path (Path | None): Path to driver config file (None if dict).
            self.tech_config_path (Path | None): Path to technology config file (None if dict).
            self.plant_config_path (Path | None): Path to plant config file (None if dict).
            self.tech_parent_path (Path | None): Parent directory of technology config file.
            self.plant_parent_path (Path | None): Parent directory of plant config file.

        Note:
            The parent path attributes (``tech_parent_path``, ``plant_parent_path``) are used
            later to resolve relative paths to custom models and other referenced files within
            the technology and plant configurations.

        Example:
            >>> # Using filepaths
            >>> model = H2IntegrateModel("main_config.yaml")

            >>> # Using mixed dict and filepaths
            >>> config = {
            ...     "name": "my_system",
            ...     "driver_config": "driver.yaml",
            ...     "technology_config": {"technologies": {...}},
            ...     "plant_config": "plant.yaml",
            ... }
            >>> model = H2IntegrateModel(config)
        """
        # Load main configuration
        if isinstance(config_input, dict):
            config = config_input
            config_path = None
        else:
            config_path = get_path(config_input)
            config = load_yaml(config_path)

        self.name = config.get("name")
        self.system_summary = config.get("system_summary")

        # Load and validate each component configuration using the helper method
        from h2integrate.core.inputs.validation import (
            load_tech_yaml,
            load_plant_yaml,
            load_driver_yaml,
        )

        self.driver_config, self.driver_config_path, _ = load_component_config(
            config.get("driver_config"), config_path, load_driver_yaml
        )

        self.technology_config, self.tech_config_path, self.tech_parent_path = (
            load_component_config(config.get("technology_config"), config_path, load_tech_yaml)
        )

        self.plant_config, self.plant_config_path, self.plant_parent_path = load_component_config(
            config.get("plant_config"), config_path, load_plant_yaml
        )

        for name, vals in self.technology_config["technologies"].items():
            if "control_strategy" in vals:
                controller_model_name = vals["control_strategy"]["model"]
                controller_cls = supported_models.get(controller_model_name)
                if controller_cls is not None:
                    from h2integrate.control.control_strategies.pyomo_storage_controller_baseclass import (  # noqa: E501
                        PyomoStorageControllerBaseClass,
                    )

                    if issubclass(controller_cls, PyomoStorageControllerBaseClass):
                        model_inputs = self.technology_config["technologies"][name]["model_inputs"]
                        if (
                            "control_parameters" not in model_inputs
                            or model_inputs["control_parameters"] is None
                        ):
                            model_inputs["control_parameters"] = {"tech_name": name}
                        else:
                            model_inputs["control_parameters"]["tech_name"] = name

    def create_custom_models(self, model_config, config_parent_path, model_types, prefix=""):
        """This method loads custom models from the specified directory and adds them to the
        supported models dictionary.

        Args:
            model_config (dict): dictionary containing models, such as
                ``technology_config["technologies"]``.
            config_parent_path (Path): parent path of the input file that ``model_config`` comes
                from. Should either be ``plant_config_path.parent`` or
                ``tech_config_path.parent``.
            model_types (list[str]): list of key names to search for in
                ``model_config.values()``. Should be
                ``["performance_model", "cost_model", "financial_model"]`` if ``model_config``
                is ``technology_config["technologies"]``.
            prefix (str, optional): Prefix of ``model_class_name``, ``model_location`` and
                ``model``. Defaults to "". Should be ``"finance_"`` if looking for custom
                system finance models.
        """

        included_custom_models = {}

        for name, config in model_config.items():
            for model_type in model_types:
                if model_type in config:
                    model_name = config[model_type].get(f"{prefix}model")

                    # Don't create new custom model or raise an error if the current custom model
                    # has already been processed. This can happen if there are 2 or more instances
                    # of the same custom model. Also check that all instances of the same custom
                    # model tech name use the same class definition.
                    if model_name in included_custom_models:
                        model_class_name = config[model_type].get(f"{prefix}model")
                        if (
                            model_class_name
                            != included_custom_models[model_name]["model_class_name"]
                        ):
                            raise (
                                ValueError(
                                    "User has specified two custom models using the same model"
                                    f"name ({model_name}), but with different model classes. "
                                    "Technologies defined with different classes must have "
                                    "different technology names."
                                )
                            )
                        else:
                            continue

                    if (model_name not in self.supported_models) and (model_name is not None):
                        model_class_name = config[model_type].get(f"{prefix}model")
                        model_location = config[model_type].get(f"{prefix}model_location")

                        if not model_class_name or not model_location:
                            raise ValueError(
                                f"Custom {model_type} for {name} must specify "
                                f"'{prefix}model_class_name' and '{prefix}model_location'."
                            )

                        # Resolve the full path of the model location
                        if config_parent_path is not None:
                            model_path = find_file(model_location, config_parent_path)
                        else:
                            model_path = find_file(model_location)

                        if not model_path.exists():
                            raise FileNotFoundError(
                                f"Custom model location {model_path} does not exist."
                            )

                        # Dynamically import the custom model class
                        spec = importlib.util.spec_from_file_location(model_class_name, model_path)
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        custom_model_class = getattr(module, model_class_name)

                        # Add the custom model to the supported models dictionary
                        self.supported_models[model_name] = custom_model_class

                        # Add the custom model to custom models dictionary
                        included_custom_models[model_name] = {
                            "model_class_name": model_class_name,
                        }

                    else:
                        if (
                            config[model_type].get(f"{prefix}model_class_name") is not None
                            or config[model_type].get(f"{prefix}model_location") is not None
                        ):
                            msg = (
                                f"Custom {prefix}model or {prefix}model_location "
                                f"specified for '{model_name}', "
                                f"but '{model_name}' is a built-in H2Integrate "
                                "model. Using built-in model instead is not allowed. "
                                f"If you want to use a custom model, please rename it "
                                "in your configuration."
                            )
                            raise ValueError(msg)

    def collect_custom_models(self):
        """Collect custom models from the technology configuration and
        system finance models found in the plant configuration.
        """
        # check for custom technology models
        self.create_custom_models(
            self.technology_config["technologies"],
            self.tech_parent_path,
            ["performance_model", "cost_model", "finance_model"],
        )

        # check for custom finance models
        if "finance_parameters" in self.plant_config:
            finance_groups = self.plant_config["finance_parameters"]["finance_groups"]

            # check for single custom finance models
            if "model_inputs" in finance_groups:
                self.create_custom_models(
                    self.plant_config,
                    self.plant_parent_path,
                    ["finance_groups"],
                    prefix="finance_",
                )

            # check for named finance models
            if any("model_inputs" in v for k, v in finance_groups.items()):
                finance_model_names = [k for k, v in finance_groups.items() if "model_inputs" in v]
                finance_groups_config = {"finance_groups": finance_groups}
                self.create_custom_models(
                    finance_groups_config,
                    self.plant_parent_path,
                    finance_model_names,
                    prefix="finance_",
                )

        # check for custom resource models
        if "sites" in self.plant_config:
            for site_name, site_params in self.plant_config["sites"].items():
                if "resources" in site_params:
                    resource_models_config = {
                        k: v
                        for k, v in site_params["resources"].items()
                        if "resource_parameters" in v
                    }

                    resource_model_names = [
                        k for k, v in site_params["resources"].items() if "resource_parameters" in v
                    ]
                    self.create_custom_models(
                        {site_name: resource_models_config},
                        self.plant_parent_path,
                        resource_model_names,
                        prefix="resource_",
                    )

    def create_site_model(self):
        """
        Create and configure site component(s) for the system.

        This method initializes a site group for each site provided in
        ``self.plant_config["sites"]``.

        This method creates an OpenMDAO Group for each site that contains the location definition
        and resources models (if provided in the configuration) for that site.
        """
        # Loop through each site defined in the plant config
        # If no sites defined in plant_config, nothing to do
        if "sites" not in self.plant_config or not self.plant_config["sites"]:
            return
        for site_name, site_info in self.plant_config["sites"].items():
            # Reorganize the plant config to be formatted as expected by the
            # resource models
            plant_config_reorg = {
                "site": site_info,
                "plant": self.plant_config["plant"],
            }

            # Create the site group and resource models
            site_group = self.create_site_group(plant_config_reorg, site_info)

            # Add the site group to the system model
            self.model.add_subsystem(site_name, site_group)

    def create_site_group(self, plant_config_dict: dict, site_config: dict):
        """
        Create and configure a site Group for the input site configuration.

        Args:
            plant_config_dict (dict): The plant config dictionary formatted for the resource models
            site_config (dict): Information that defines each site, such as latitude,
                longitude, and resource models.

        Returns:
            om.Group: OpenMDAO group for a site
        """

        from h2integrate.core.sites import SiteLocationComponent

        # Initialize the site group
        site_group = om.Group()

        # Create a site location component (defines latitude, longitude, etc)
        site_inputs = {k: v for k, v in site_config.items() if k != "resources"}
        site_component = SiteLocationComponent(site_inputs)

        site_group.add_subsystem("site_component", site_component, promotes=["*"])

        # Add the site resource components
        if "resources" in site_config:
            for resource_name, resource_config in site_config["resources"].items():
                resource_model = resource_config.get("resource_model")
                resource_inputs = resource_config.get("resource_parameters")
                resource_class = self.supported_models.get(resource_model)
                if resource_class:
                    resource_component = resource_class(
                        plant_config=plant_config_dict,
                        resource_config=resource_inputs,
                        driver_config=self.driver_config,
                    )
                    site_group.add_subsystem(
                        resource_name, resource_component, promotes_inputs=["latitude", "longitude"]
                    )
        return site_group

    def create_plant_model(self):
        """
        Create the plant-level model.

        This method creates an OpenMDAO group that contains all the technologies.
        It uses the plant configuration but not the driver or technology configuration.

        Information at this level might be used by any technology and info stored here is
        the same for each technology. This includes site information, project parameters,
        control strategy, and finance parameters.
        """

        plant_group = om.Group()

        # Create the plant model group and add components
        self.plant = self.model.add_subsystem("plant", plant_group, promotes=["*"])
        # Separate finance for SLC, cyclic technology graphs, or partial time windows;
        # otherwise, keep finance inside the plant as in the original execution path
        self._separate_finance = self.slc or self._has_cycles or self._is_time_marching
        # Only populated with system-level finance subgroups when finance is separated.
        self._downstream_finance_names = set()
        self._unsupported_finance = []

    def _classify_slc_technologies(self):
        """Classify technologies for system-level control.

        Uses ``self.tech_control_classifiers`` (populated by ``create_technology_models()``)
        to partition technologies into fixed, flexible, dispatchable, and storage lists.
        Also identifies the single demand technology and its commodity.

        SLC demand is supplied by a demand component (for example,
        ``GenericDemandComponent``). When SLC is enabled, only one demand
        component is currently supported.

        Returns:
            dict: Classification dictionary (``slc_topology``) with keys:

                - ``"demand_tech"`` (str): Name of the demand technology (the tech whose
                  performance model is a ``DemandComponent``).
                - ``"demand_commodity"`` (str): Commodity the demand technology consumes
                  (e.g. ``"electricity"``, ``"hydrogen"``).
                - ``"demand_commodity_rate_units"`` (str | None): Units string for the
                  demand commodity rate (e.g. ``"kW"``, ``"kg/h"``), or ``None`` if not
                  specified in the demand tech config.
                - ``"demand_profile"`` (int | float | list): Default demand profile from
                    the demand technology configuration.
                - ``"tech_to_commodity"`` (set[tuple[str, str]]): Set of
                  ``(tech_name, commodity)`` pairs for every technology that the SLC
                  controls or reads from. Built from outgoing edges of the technology
                  graph and filtered to fixed, flexible, dispatchable, storage, and
                  feedstock classifiers.
                - ``"technology_graph"`` (nx.DiGraph): Directed graph of technology
                  interconnections, with edge attribute ``commodity`` indicating the
                  commodity carried on each edge. Used by cost-aware controllers to
                  trace upstream feedstocks.
                - ``"tech_control_classifiers"`` (dict[str, str]): Mapping of tech name
                  to its ``_control_classifier`` (one of ``"fixed"``, ``"flexible"``,
                  ``"dispatchable"``, ``"storage"``, ``"feedstock"``). Determines how
                  the SLC interacts with each tech.
        """
        slc_topology = {}
        technologies = self.technology_config.get("technologies", {})

        if not (
            demand_tech := self.plant_config["system_level_control"].get("demand_component", False)
        ):
            msg = (
                "Please specify the technology name for the demand component in "
                "the plant configuration file under ``system_level_control['demand_component']``"
            )
            raise ValueError(msg)
        if demand_tech not in technologies:
            msg = (
                f"Demand technology specified for system level controller, ``{demand_tech}``,"
                "not defined in the tech configuration file."
            )
            raise ValueError(msg)
        model_name = technologies[demand_tech].get("performance_model", {}).get("model", "")
        if "DemandComponent" not in model_name:
            msg = (
                f"Demand component ``{model_name}`` is not a supported model for the system level "
                "control demand technology. Supported demand component performance models include "
                "``DemandComponent`` in the class name."
            )
            raise ValueError(msg)

        model_inputs = technologies[demand_tech].get("model_inputs", {})
        perf_params = model_inputs.get("performance_parameters", {})
        shared_params = model_inputs.get("shared_parameters", {})
        all_params = {**shared_params, **perf_params}

        # Check that the demand tech is in the technology_interconnections
        tech_interconnections = self.plant_config["technology_interconnections"]
        demand_is_source_connection = [
            tech_connection
            for tech_connection in tech_interconnections
            if tech_connection[0] == demand_tech
        ]
        demand_is_destination_connection = [
            tech_connection
            for tech_connection in tech_interconnections
            if tech_connection[1] == demand_tech
        ]
        if len(demand_is_source_connection) == 0 and len(demand_is_destination_connection) == 0:
            # Raise error if demand technology is not connected
            msg = (
                "No demand commodity was found in the technology interconnections. "
                f"Please ensure that the demand technology ``{demand_tech}`` "
                "is connected in the technology_interconnections"
            )
            raise ValueError(msg)

        # Classify technologies based on their output commodity (or commodities)
        # Use a set to remove duplicates (in case one tech produces multiple commodities)
        # get list of technologies upstream of the demand technology
        upstream_techs = nx.ancestors(self.technology_graph, demand_tech)
        # only connect the technologies that are connected to the demand tech
        upstream_controllable_techs = {
            tech for tech in upstream_techs if nx.has_path(self.technology_graph, tech, demand_tech)
        }

        sources_to_commodities = set()
        for source, _, commodities in self.technology_graph.edges(data="commodity"):
            if source not in upstream_controllable_techs or commodities is None:
                continue

            sources_to_commodities.update((source, commodity) for commodity in commodities)

        # re-make technology interconnections using only technologies
        # upstream of the demand component
        upstream_interconnections = [
            connection
            for connection in tech_interconnections
            if connection[0] in upstream_controllable_techs
        ]

        upstream_tech_graph = create_technology_graph(upstream_interconnections)
        slc_topology["technology_graph"] = upstream_tech_graph

        # downselect the technology control classifiers to only include those upstream
        # of the demand
        upstream_tech_control_classifiers = {
            k: v
            for k, v in self.tech_control_classifiers.items()
            if k in upstream_controllable_techs
        }

        # Check if storage models have a controller
        storage_tech_to_control = {}
        for tech, classifier in upstream_tech_control_classifiers.items():
            if classifier == "storage":
                control_model = (
                    self.technology_config["technologies"][tech]
                    .get("control_strategy", {})
                    .get("model", None)
                )
                if control_model is None:
                    storage_tech_to_control[tech] = False
                else:
                    # storage model does use a controller
                    storage_tech_to_control[tech] = True
        slc_topology["storage_techs_to_control"] = storage_tech_to_control

        # Remove feedstocks, combiners, and splitters
        control_classifiers_to_connect = [
            "fixed",
            "flexible",
            "dispatchable",
            "storage",
            "feedstock",
        ]
        tech_to_commodity = {
            (e[0], e[-1])
            for e in sources_to_commodities
            if upstream_tech_control_classifiers.get(e[0]) in control_classifiers_to_connect
        }
        slc_topology["tech_to_commodity"] = tech_to_commodity

        # Store classification results in plant_config for SLC component
        slc_topology["demand_tech"] = demand_tech
        slc_topology["demand_commodity"] = all_params["commodity"]
        slc_topology["demand_commodity_rate_units"] = all_params.get("commodity_rate_units", None)
        slc_topology["demand_profile"] = all_params.get("demand_profile", 10.0)

        slc_topology["tech_control_classifiers"] = upstream_tech_control_classifiers

        return slc_topology

    def add_system_level_controller(self, slc_topology):
        """Add a system-level controller component and connect it within the plant.

        Instantiates the controller specified by ``control_strategy`` in the plant configuration,
        adds it as an OpenMDAO subsystem named ``"system_level_controller"``, and creates all
        necessary OpenMDAO connections between the controller and the technology models it
        dispatches.

        The method executes in five sequential steps:

        1. **Select and instantiate the controller** - Looks up the class from
           ``supported_models`` using the ``control_strategy`` string (e.g.
           ``"DemandFollowingControl"``, ``"ProfitMaximizationControl"``). Raises ``ValueError``
           if the strategy name is not found. The instantiated component is added to
           ``self.plant`` as ``"system_level_controller"``.

        2. **Connect technology outputs to controller inputs** - For each ``(tech_name,
           commodity)`` pair in ``slc_topology["tech_to_commodity"]``:

           - **Feedstock techs**: Only the commodity output
             (``{tech_name}_source.{commodity}_out``) is connected to the controller. Feedstocks
             have no demand-input connection.
           - **Fixed techs**: Only the commodity output
             (``{tech_name}.{commodity}_out``) is connected to the controller. Fixed techs
             always produce and receive no demand-input connection.
           - **Flexible / dispatchable / storage techs**: Both the commodity output
             (``{tech_name}.{commodity}_out``) and rated production
             (``{tech_name}.rated_{commodity}_production``) are connected as controller inputs.
             The controller's per-tech ``{tech_name}_{commodity}_set_point`` output is then
             connected to the tech group's ``{commodity}_set_point`` input. Every controlled
             tech group is expected to expose this input — either via a user-defined
             ``control_strategy`` or via the auto-injected ``PassthroughController`` — which
             converts the set-point signal into the appropriate performance-model command value.

        3. **Connect marginal-cost inputs for cost-aware strategies** - Only executed when
           ``control_strategy`` is ``"CostMinimizationControl"`` or
           ``"ProfitMaximizationControl"``. Additional cost-aware control strategies
           would need to be added here. For each dispatchable tech, the ``cost_per_tech``
           specification determines which cost signal is connected:

           - ``"VarOpEx"``: connects the tech's own ``VarOpEx`` output.
           - ``"feedstock"``: uses graph traversal (``nx.ancestors``) on the
             ``technology_graph`` to find all upstream feedstock technologies
             at any depth and connects each feedstock's ``VarOpEx`` output.
             This is consistent with the ``_find_feedstock_techs`` method
             used by the controller component internally.
           - ``"buy_price"``: the controller's ``{tech_name}_buy_price`` input is
             connected input-to-input to the technology's own buy-price input
             (``electricity_buy_price`` for Grid, ``price`` for Feedstock) so a
             single ``prob.set_val()`` on the tech propagates to the SLC. The
             default value still comes from the tech config.
           - Numeric scalar: no connection needed; the value is used directly as a constant
             marginal cost.

        4. **Connect the demand profile** - Connects the demand technology's output
           (``{demand_tech}.{demand_commodity}_demand_out``) to the controller's demand input
           (``system_level_controller.{demand_commodity}_demand``). This relies on the
           current SLC constraint that exactly one demand component is defined.

        Args:
            slc_topology (dict): Pre-computed dictionary produced by
                ``_classify_slc_technologies()``. Expected keys:

                - ``"demand_tech"`` (str): Name of the demand technology.
                - ``"demand_commodity"`` (str): Commodity the demand consumes.
                - ``"tech_to_commodity"`` (set[tuple[str, str]]): Set of ``(tech_name,
                  commodity)`` pairs for all controlled techs.
                - ``"tech_control_classifiers"`` (dict[str, str]): Mapping of tech name to
                  classifier (``"fixed"``, ``"flexible"``, ``"dispatchable"``, ``"storage"``,
                  ``"feedstock"``).
                - ``"storage_techs_to_control"`` (dict[str, bool]): Whether each storage tech
                  has its own sub-controller.
                - ``"technology_graph"`` (nx.DiGraph): Directed graph of technology
                  interconnections.

        Raises:
            ValueError: If ``control_strategy`` is not found in ``self.supported_models``.

        Side Effects:
            - Adds ``"system_level_controller"`` subsystem to ``self.plant``.
            - Creates OpenMDAO connections within ``self.plant``.
        """
        plant_slc_config = self.plant_config["system_level_control"]

        # --- Step 1: Select and instantiate the controller class ----------
        strategy_name = plant_slc_config.get("control_strategy")
        slc_cls = self.supported_models.get(strategy_name)
        if slc_cls is None:
            raise ValueError(
                f"Unknown control_strategy '{strategy_name}' in system_level_control. "
                f"Must be a valid model name in supported_models."
            )

        slc_comp = slc_cls(
            driver_config=self.driver_config,
            plant_config=self.plant_config,
            tech_config=self.technology_config,
            slc_topology=slc_topology,
        )
        self.plant.add_subsystem("system_level_controller", slc_comp)

        # --- Step 2: Connect technology outputs/inputs to the controller --
        for tech_to_commodity in slc_topology["tech_to_commodity"]:
            tech_name, commodity = tech_to_commodity

            if slc_topology["tech_control_classifiers"][tech_name] == "feedstock":
                # Feedstocks only provide their commodity output to the
                # controller; they receive no set-point back.
                self.plant.connect(
                    f"{tech_name}_source.{commodity}_out",
                    f"system_level_controller.{tech_name}_{commodity}_out",
                )
                continue

            if slc_topology["tech_control_classifiers"][tech_name] == "fixed":
                # Fixed techs only provide their commodity output to the
                # controller; they always produce and receive no set-point.
                self.plant.connect(
                    f"{tech_name}.{commodity}_out",
                    f"system_level_controller.{tech_name}_{commodity}_out",
                )
                continue

            # Flexible, dispatchable, and storage techs: connect their
            # commodity output and rated production as controller inputs.
            self.plant.connect(
                f"{tech_name}.{commodity}_out",
                f"system_level_controller.{tech_name}_{commodity}_out",
            )

            self.plant.connect(
                f"{tech_name}.rated_{commodity}_production",
                f"system_level_controller.{tech_name}_rated_{commodity}_production",
            )

            # Storage tech: connect the storage duration as a controller input
            if slc_topology["tech_control_classifiers"][tech_name] == "storage":
                self.plant.connect(
                    f"{tech_name}.storage_duration",
                    f"system_level_controller.{tech_name}_{commodity}_storage_duration",
                )

            # Every controlled tech group exposes a ``{commodity}_set_point``
            # input (provided by either a user-defined control_strategy or an
            # auto-injected PassthroughController). Route the SLC's per-tech
            # set-point output to that input.
            self.plant.connect(
                f"system_level_controller.{tech_name}_{commodity}_set_point",
                f"{tech_name}.{commodity}_set_point",
            )

        # --- Step 3: Connect marginal-cost inputs (cost-aware strategies) -
        if strategy_name in ("CostMinimizationControl", "ProfitMaximizationControl"):
            cost_per_tech = plant_slc_config.get("control_parameters", {}).get("cost_per_tech", {})
            technology_graph = slc_topology["technology_graph"]
            for tech_name, _ in slc_topology["tech_to_commodity"]:
                if self.tech_control_classifiers[tech_name] == "dispatchable":
                    cost_spec = cost_per_tech.get(tech_name, 0.0)
                    if cost_spec == "VarOpEx":
                        # Tech's own variable operating expenditure
                        self.plant.connect(
                            f"{tech_name}.VarOpEx",
                            f"system_level_controller.{tech_name}_VarOpEx",
                        )
                    elif cost_spec == "feedstock":
                        # Find all upstream feedstock technologies using
                        # graph traversal (matches _find_feedstock_techs
                        # in the SLC component).
                        ancestors = nx.ancestors(technology_graph, tech_name)
                        feedstock_names = [
                            t
                            for t in ancestors
                            if self.tech_control_classifiers.get(t) == "feedstock"
                        ]
                        for feedstock_name in feedstock_names:
                            self.plant.connect(
                                f"{feedstock_name}.VarOpEx",
                                f"system_level_controller.{feedstock_name}_VarOpEx",
                            )
                    elif cost_spec == "buy_price":
                        # Input-to-input connection (OpenMDAO 3.44+): tie the
                        # tech's own buy-price input to the SLC's buy-price
                        # input so a single ``prob.set_val()`` on the tech
                        # updates both the cost model and the controller.
                        #
                        # OpenMDAO 3.44 requires input-to-input connections to
                        # be made on the top-level model (not a subgroup); we
                        # use promoted names from ``self.plant`` since the
                        # plant is added to ``self.model`` with ``promotes=*``.
                        tech_buy_price_input = _get_tech_buy_price_input_name(
                            self.technology_config, tech_name
                        )
                        if tech_buy_price_input is not None:
                            self.model.connect(
                                f"{tech_name}.{tech_buy_price_input}",
                                f"system_level_controller.{tech_name}_buy_price",
                            )
                    # numeric scalar: used directly, no connection needed

        # --- Step 4: Connect the demand profile to the controller ---------
        # Input-to-input connection (OpenMDAO 3.44+): as with the buy_price
        # connection above, this must be made on the top-level model rather
        # than a subgroup. Connecting via ``self.plant`` (a subgroup) leaves
        # the demand tech's promoted "*" alias at the model level dangling,
        # so auto_ivc creates a second, conflicting source for the same
        # controller input.
        demand_tech = slc_topology["demand_tech"]
        demand_commodity = slc_topology["demand_commodity"]
        self.model.connect(
            f"{demand_tech}.{demand_commodity}_demand",
            f"system_level_controller.{demand_commodity}_demand",
        )

    def create_technology_models(self):
        # Loop through each technology and instantiate an OpenMDAO object (assume it exists)
        # for each technology

        self.tech_names = []
        self.performance_models = []
        self.control_strategies = []
        self.dispatch_rule_sets = []
        self.cost_models = []
        self._post_plant_costs: dict[str, _PostPlantCostGroup] = {}
        self.finance_models = []
        self.tech_control_classifiers = {}  # for system-level control

        combined_performance_and_cost_models = [
            "WOMBATElectrolyzerModel",
            "IronComponent",
            "ArdWindPlantModel",
        ]

        # Create a technology group for each technology
        for tech_name, individual_tech_config in self.technology_config["technologies"].items():
            perf_model = individual_tech_config.get("performance_model", {}).get("model")
            cost_config = individual_tech_config.get("cost_model", {})
            if cost_config.get("run_after_plant"):
                if not self._separate_finance:
                    raise ValueError(
                        f"'{tech_name}' can use run_after_plant only when the simulation "
                        "requires system-level finance to run outside the plant group."
                    )
                if cost_config["model"] == perf_model:
                    raise ValueError(
                        f"'{tech_name}' cannot use run_after_plant with a combined performance "
                        f"and cost model ('{perf_model}')."
                    )
                self._post_plant_costs[tech_name] = self.model.add_subsystem(
                    post_plant_cost_group_name(tech_name),
                    _PostPlantCostGroup(tech_name, cost_config["model"]),
                    promotes=["*"],
                )
            # Defer this error so topology validation can report invalid connections first
            if (
                self._separate_finance
                and (tech_fin_model := individual_tech_config.get("finance_model", {}).get("model"))
                is not None
            ):
                self._unsupported_finance.append(
                    f"Technology-specific finance model '{tech_fin_model}' for "
                    f"technology '{tech_name}' is not supported when the simulation requires "
                    "system-level finance to run outside the plant group. "
                    "Use a system-level finance model instead."
                )

            if "control_parameters" in individual_tech_config["model_inputs"]:
                if "tech_name" in individual_tech_config["model_inputs"]["control_parameters"]:
                    provided_tech_name = individual_tech_config["model_inputs"][
                        "control_parameters"
                    ]["tech_name"]
                    if tech_name != provided_tech_name:
                        raise ValueError(
                            f"tech_name in control_parameters ({provided_tech_name}) must match "
                            f"the top-level name of the tech group ({tech_name})"
                        )

            if perf_model == "FeedstockPerformanceModel":
                comp = self.supported_models[perf_model](
                    driver_config=self.driver_config,
                    plant_config=self.plant_config,
                    tech_config=individual_tech_config,
                )
                check_model_time_step(
                    perf_model,
                    comp,
                    self.plant_config["plant"]["simulation"]["dt"],
                )
                self.tech_control_classifiers.update({tech_name: "feedstock"})
                self.plant.add_subsystem(f"{tech_name}_source", comp)
            else:
                tech_group = self.plant.add_subsystem(tech_name, om.Group())
                self.tech_names.append(tech_name)

                # Check if performance, cost, and finance models are the same
                # and in combined_performance_and_cost_models
                perf_model = individual_tech_config.get("performance_model", {}).get("model")
                cost_model = individual_tech_config.get("cost_model", {}).get("model")

                individual_tech_config.get("finance_model", {}).get("model")
                if (
                    perf_model
                    and (perf_model == cost_model)
                    and (perf_model in combined_performance_and_cost_models)
                ):
                    # Catch dispatch rules for systems that have the same performance & cost models
                    if "dispatch_rule_set" in individual_tech_config:
                        control_object = self._process_model(
                            "dispatch_rule_set", individual_tech_config, tech_group
                        )
                        self.control_strategies.append(control_object)

                    # Catch control models for systems that have the same performance & cost models
                    if "control_strategy" in individual_tech_config:
                        control_object = self._process_model(
                            "control_strategy", individual_tech_config, tech_group
                        )
                        self.control_strategies.append(control_object)

                    comp = self.supported_models[perf_model](
                        driver_config=self.driver_config,
                        plant_config=self.plant_config,
                        tech_config=individual_tech_config,
                    )
                    check_model_control_classifier(perf_model, comp, self.slc)
                    self.tech_control_classifiers.update({tech_name: comp._control_classifier})
                    check_model_time_step(
                        perf_model,
                        comp,
                        self.plant_config["plant"]["simulation"]["dt"],
                    )
                    om_model_object = tech_group.add_subsystem(perf_model, comp, promotes=["*"])
                    self.performance_models.append(om_model_object)
                    self.cost_models.append(om_model_object)
                    self.finance_models.append(om_model_object)

                    self._add_passthrough_controller(tech_group, comp, individual_tech_config)

                    continue

                # Process the models
                # TODO: integrate financial_model into the loop below
                model_types = [
                    "dispatch_rule_set",
                    "control_strategy",
                    "performance_model",
                    "cost_model",
                ]

                perf_om_object = None
                for model_type in model_types:
                    if model_type in individual_tech_config:
                        model_group = (
                            self._post_plant_costs.get(tech_name, tech_group)
                            if model_type == "cost_model"
                            else tech_group
                        )
                        om_model_object = self._process_model(
                            model_type, individual_tech_config, model_group
                        )
                        if "control_strategy" in model_type:
                            plural_model_type_name = "control_strategies"
                        else:
                            plural_model_type_name = model_type + "s"
                        getattr(self, plural_model_type_name).append(om_model_object)

                        if model_type == "performance_model":
                            perf_om_object = om_model_object

                        # Collect control classifier for topology validation and SLC
                        if model_type == "performance_model":
                            perf_cls = self.supported_models.get(perf_model)
                            if perf_cls is not None:
                                classifier = getattr(perf_cls, "_control_classifier", None)
                                if classifier is not None:
                                    self.tech_control_classifiers[tech_name] = classifier

                if perf_om_object is not None:
                    self._add_passthrough_controller(
                        tech_group, perf_om_object, individual_tech_config
                    )

                # Process the finance models
                if "finance_model" in individual_tech_config:
                    if "model" in individual_tech_config["finance_model"]:
                        finance_name = individual_tech_config["finance_model"]["model"]

                        if finance_name != individual_tech_config.get("cost_model", {}).get(
                            "model", ""
                        ):
                            finance_object = self.supported_models[finance_name]
                            tech_group.add_subsystem(
                                f"{tech_name}_finance",
                                finance_object(
                                    driver_config=self.driver_config,
                                    plant_config=self.plant_config,
                                    tech_config=individual_tech_config,
                                ),
                                promotes=["*"],
                            )
                            self.finance_models.append(finance_object)

        for tech_name, individual_tech_config in self.technology_config["technologies"].items():
            cost_model = individual_tech_config.get("cost_model", {}).get("model", "")

            if "FeedstockCostModel" in cost_model:
                comp = self.supported_models[cost_model](
                    driver_config=self.driver_config,
                    plant_config=self.plant_config,
                    tech_config=individual_tech_config,
                )
                check_model_time_step(
                    tech_name,
                    comp,
                    self.plant_config["plant"]["simulation"]["dt"],
                )
                if tech_name in self._post_plant_costs:
                    self._post_plant_costs[tech_name].add_subsystem(cost_model, comp)
                else:
                    self.plant.add_subsystem(tech_name, comp)
        n_non_transport_techs = sum(
            1 for v in self.tech_control_classifiers.values() if v != "transport"
        )
        if (
            len(self.technology_config["technologies"]) > 1
            and len(self.plant_config.get("technology_interconnections", [])) == 0
            and n_non_transport_techs > 1
        ):
            msg = (
                f"{len(self.technology_config['technologies'])} technologies have been defined "
                "in the technology config but are not connected. Please add or populate "
                "`technology_interconnections` in the plant configuration."
            )
            raise ValueError(msg)

    def _process_model(self, model_type, individual_tech_config, tech_group):
        # Generalized function to process model definitions
        model_name = individual_tech_config[model_type]["model"]
        model_object = self.supported_models[model_name]

        check_model_time_step(
            model_name,
            model_object,
            self.plant_config["plant"]["simulation"]["dt"],
        )

        om_model_object = tech_group.add_subsystem(
            model_name,
            model_object(
                driver_config=self.driver_config,
                plant_config=self.plant_config,
                tech_config=individual_tech_config,
            ),
            promotes=None if isinstance(tech_group, _PostPlantCostGroup) else ["*"],
        )

        # Some controllers read performance-model outputs (e.g.
        # ``rated_<commodity>_production``) as inputs, which creates a
        # controller<->performance data cycle within the technology group. Add a
        # nonlinear solver so this coupling is resolved instead of using stale
        # (default) values on a single execution pass.
        if model_type == "control_strategy" and getattr(
            model_object, "_reads_performance_outputs", False
        ):
            tech_group.nonlinear_solver = om.NonlinearBlockGS()
            tech_group.linear_solver = om.DirectSolver()
            finance_name = individual_tech_config.get("finance_model", {}).get("model")
            if finance_name is not None and not self._separate_finance:
                self._unsupported_finance.append(
                    f"Technology-specific finance model '{finance_name}' for technology "
                    f"'{tech_group.name}' is not supported inside an iterative technology "
                    "group, where the control strategy reads performance outputs."
                )

        return om_model_object

    def _add_passthrough_controller(self, tech_group, perf_comp, individual_tech_config):
        """Automatically add a PassthroughController to a tech group if appropriate.

        A controller is auto-inserted only when:

        - the technology has no user-defined ``control_strategy`` in its config,
        - the performance model exposes a ``_control_classifier`` of
          ``"flexible"``, ``"dispatchable"``, or ``"storage"``,
        - the performance model has set ``commodity`` and ``commodity_rate_units``
          attributes (typically set in its ``initialize()``), or those values
          can be read from the individual tech config.

        The controller's ``{commodity}_set_point`` input becomes the tech group's
        external set-point-input promoted at the tech group level, and its
        ``{commodity}_command_value`` output is auto-connected (via promotion) to the
        performance model's ``{commodity}_command_value`` input if one exists.
        """
        # Skip if the user has already specified a control strategy for this tech;
        # their explicit choice takes precedence over the auto-injected passthrough.
        if "control_strategy" in individual_tech_config:
            return

        # Only flexible/dispatchable/storage techs accept an externally
        # provided demand signal. Fixed, feedstock, combiner, and splitter techs are
        # handled elsewhere (fixed/feedstock have no demand input) and must
        # not get a passthrough.
        classifier = getattr(perf_comp, "_control_classifier", None)
        if classifier not in ("flexible", "dispatchable", "storage"):
            return

        # The performance model must declare the commodity it produces and the
        # units of its set-point so the PassthroughController can size its I/O
        # consistently. If they aren't yet set on the component (some models
        # only assign these in ``setup()``), fall back to reading them from the
        # individual tech config's model_inputs.
        commodity = getattr(perf_comp, "commodity", None)
        commodity_rate_units = getattr(perf_comp, "commodity_rate_units", None)
        if commodity is None or commodity_rate_units is None:
            model_inputs = individual_tech_config.get("model_inputs", {})
            shared = model_inputs.get("shared_parameters", {})
            perf_inputs = model_inputs.get("performance", {})
            if commodity is None:
                commodity = perf_inputs.get("commodity", shared.get("commodity"))
            if commodity_rate_units is None:
                commodity_rate_units = perf_inputs.get(
                    "commodity_rate_units", shared.get("commodity_rate_units")
                )
        if commodity is None or commodity_rate_units is None:
            return

        # Build the controller sized to the plant's simulation horizon so its
        # vector I/O matches the performance model's time-series I/O.
        n_timesteps = int(self.plant_config["plant"]["simulation"]["n_timesteps"])
        controller = PassthroughController(
            commodity=commodity,
            n_timesteps=n_timesteps,
            commodity_rate_units=commodity_rate_units,
        )

        # Promote all controller variables so:
        #   - `{commodity}_set_point` becomes the tech group's external input
        #     (this is what the system-level controller connects to), and
        #   - `{commodity}_command_value` is auto-connected by name to the
        #     performance model's matching input via promotion.
        om_controller = tech_group.add_subsystem("controller", controller, promotes=["*"])
        self.control_strategies.append(om_controller)

        # Ensure the controller runs before the performance/cost models that
        # consume its command_value output. Subsystem creation order otherwise
        # places the controller last in the group's execution order, which
        # would delay the command_value by one solver iteration.
        existing_order = list(tech_group._static_subsystems_allprocs.keys())
        if "controller" in existing_order:
            new_order = ["controller"] + [n for n in existing_order if n != "controller"]
            tech_group.set_order(new_order)

    def create_finance_model(self):
        """
        Create and configure the finance model(s) for the plant.

        This method initializes finance subsystems for the plant based on the
        configuration provided in ``self.plant_config["finance_parameters"]``. It
        supports both default (single-model) setups and multiple/distinct (subgroup-specific)
        finance models.

        Within this framework, a finance subgroup serves as a flexible grouping mechanism for
        calculating finance metrics across different subsets of technologies.
        These groupings can draw on varying finance inputs or models within the same simulation.
        To support a wide range of use cases, such as evaluating metrics for only part of a larger
        system, finance subgroups may reference multiple finance_groups and may overlap
        partially or fully with the technologies included in other finance subgroups.

        Behavior:
            * If ``finance_parameters`` is not defined in the plant configuration,
              no finance model is created.
            * If no subgroups are defined, all technologies are grouped together
              under a default finance group. ``commodity`` and ``finance_model`` are
              required in this case.
            * If subgroups are provided, each subgroup defines its own set of
              technologies, associated commodity, and finance model(s).
              Each subgroup is nested under a unique name of your choice under
              ["finance_parameters"]["subgroups"] in the plant configuration.
            * Subsystems such as ``AdjustedCapexOpexComp`` and
              ``GenericProductionSummerPerformanceModel``, and the selected finance
              models are added to each subgroup's finance group.
            * If `commodity_stream` is provided for a subgroup, the output of the
              technology specified as the `commodity_stream` must be the same as the
              specified commodity for that subgroup.
            * Supports both global finance models and technology-specific finance
              models. Technology-specific finance models are defined in the technology
              configuration.

        Raises:
            ValueError:
                If ["finance_parameters"]["finance_group"] is incomplete (e.g., missing
                ``commodity`` or ``finance_model``) when no subgroups are defined.
            ValueError:
                If a subgroup has an invalid technology.
            ValueError:
                If a specified finance model is not found in
                ``self.supported_models``.

        Side Effects:
            * Updates ``self.plant_config["finance_parameters"]["finance_group"]`` if only a
              single finance model is provided (wraps it in a default finance subgroup).
            * Constructs OpenMDAO finance subsystem groups under names
              ``finance_subgroup_<subgroup_name>``.
            * Stores processed subgroup configurations in
              ``self.finance_subgroups``.

        Example:
            Suppose ``plant_config["finance_parameters"]["finance_group"]`` defines a single finance
            model without subgroups:

            >>> self.plant_config["finance_parameters"]["finance_group"] = {
            ...     "commodity": "hydrogen",
            ...     "finance_model": "ProFastLCO",
            ...     "model_inputs": {"discount_rate": 0.08},
            ... }
            >>> self.create_finance_model()
            # Creates a default subgroup containing all technologies and
            # attaches a ProFAST finance model component to the plant.

        """

        from h2integrate.finances.finances import AdjustedCapexOpexComp, AdjustedCapacityFactorComp

        # if there aren't any finance parameters don't setup a finance model
        if "finance_parameters" not in self.plant_config:
            return

        subgroups = self.plant_config["finance_parameters"].get("finance_subgroups", None)

        if "finance_groups" not in self.plant_config["finance_parameters"]:
            raise ValueError("plant_config['finance_parameters'] must define 'finance_groups'.")

        finance_subgroups = {}

        default_finance_group_name = "default"
        # only one finance model is being used with subgroups
        if (
            "finance_model" in self.plant_config["finance_parameters"]["finance_groups"]
            and "model_inputs" in self.plant_config["finance_parameters"]["finance_groups"]
        ):
            if (
                default_finance_group_name
                in self.plant_config["finance_parameters"]["finance_groups"]
            ):
                # throw an error if the user has an unused finance group named "default".
                msg = (
                    "Invalid key `default` in "
                    "plant_config['finance_parameters']['finance_groups']. "
                    "Please rename the `default` key to something else or remove it. "
                    "The name `default` will be used to reference the finance model group."
                )
                raise ValueError(msg)
            default_model_name = self.plant_config["finance_parameters"]["finance_groups"].pop(
                "finance_model"
            )
            default_model_inputs = self.plant_config["finance_parameters"]["finance_groups"].pop(
                "model_inputs"
            )
            default_model_dict = {
                default_finance_group_name: {
                    "finance_model": default_model_name,
                    "model_inputs": default_model_inputs,
                }
            }
            self.plant_config["finance_parameters"]["finance_groups"].update(default_model_dict)

        if subgroups is None:
            # --- Default behavior ---
            commodity = self.plant_config["finance_parameters"]["finance_groups"].get("commodity")
            finance_model_name = (
                self.plant_config["finance_parameters"]["finance_groups"]
                .get(default_finance_group_name, {})
                .get("finance_model")
            )
            commodity_stream = self.plant_config["finance_parameters"]["finance_groups"].get(
                "commodity_stream"
            )

            if not commodity or not finance_model_name:
                raise ValueError(
                    "plant_config['finance_parameters']['finance_groups'] "
                    "must define 'commodity' and 'finance_model' "
                    "if no finance_subgroups are provided."
                )

            # Collect all technologies into one subgroup
            all_techs = list(self.technology_config["technologies"].keys())
            subgroup = {
                "commodity": commodity,
                "finance_groups": [default_finance_group_name],
                "technologies": all_techs,
            }
            if commodity_stream is not None:
                subgroup["commodity_stream"] = commodity_stream
            subgroups = {default_finance_group_name: subgroup}

        # --- Normal subgroup handling ---
        for subgroup_name, subgroup_params in subgroups.items():
            commodity = subgroup_params.get("commodity", None)
            commodity_desc = subgroup_params.get("commodity_desc", "")
            finance_group_names = subgroup_params.get(
                "finance_groups", [default_finance_group_name]
            )
            tech_names = subgroup_params.get("technologies")
            commodity_stream = subgroup_params.get("commodity_stream", None)
            if isinstance(finance_group_names, str):
                finance_group_names = [finance_group_names]

            # check commodity type
            if commodity is None:
                raise ValueError(
                    f"Required parameter ``commodity`` not provided in subgroup {subgroup_name}."
                )

            tech_configs = {}
            for tech in tech_names:
                if tech in self.technology_config["technologies"]:
                    tech_configs[tech] = self.technology_config["technologies"][tech]
                else:
                    raise KeyError(
                        f"Technology '{tech}' not found in the technology configuration, "
                        f"but is listed in subgroup '{subgroup_name}', "
                        "Available "
                        f"technologies: {list(self.technology_config['technologies'].keys())}"
                    )
            if commodity_stream is not None:
                commodity_stream_has_cost = (
                    self.technology_config["technologies"]
                    .get(commodity_stream, {})
                    .get("cost_model", False)
                )
                if commodity_stream_has_cost and commodity_stream not in tech_names:
                    raise UserWarning(
                        f"The technology specific for the commodity_stream '{commodity_stream}' "
                        f"is not included in subgroup '{subgroup_name}' technologies list."
                        f" Subgroup '{subgroup_name}' includes technologies: {tech_names}."
                    )

            finance_subgroups.update(
                {
                    subgroup_name: {
                        "tech_configs": tech_configs,
                        "commodity": commodity,
                        "commodity_stream": commodity_stream,
                        "is_system_finance_model": True,
                        "use_commodity_stream_timeseries": subgroup_params.get(
                            "use_commodity_stream_timeseries", False
                        ),
                        "commodity_stream_output": subgroup_params.get(
                            "commodity_stream_output", None
                        ),
                    }
                }
            )

            finance_subgroup = om.Group()

            # ``commodity_stream`` identifies the technology whose output is used as
            # the commodity-production signal for this subgroup's finance model. It
            # must be supplied explicitly by the user — there is no default mapping
            # from commodity to tech name.
            if commodity_stream is None:
                msg = (
                    f"Finance subgroup '{subgroup_name}' (commodity '{commodity}') is "
                    "missing the required `commodity_stream` field. Please specify "
                    "which technology's output should be used as the commodity stream "
                    "for this subgroup."
                )
                raise ValueError(msg)

            # Add adjusted capex/opex
            adjusted_capex_opex_comp = AdjustedCapexOpexComp(
                driver_config=self.driver_config,
                tech_configs=tech_configs,
                plant_config=self.plant_config,
            )

            finance_subgroup.add_subsystem(
                "adjusted_capex_opex_comp", adjusted_capex_opex_comp, promotes=["*"]
            )

            # Initialize counter to check if invalid combination of finance
            # groups exist within a finance subgroup
            n_tech_finances_in_group = 0
            for finance_group_name in finance_group_names:
                # check if using tech-specific finance model
                if any(
                    tech_name == finance_group_name
                    for tech_name, tech_params in tech_configs.items()
                ):
                    tech_finance_group_name = (
                        tech_configs.get(finance_group_name).get("finance_model", {}).get("model")
                    )

                    # this is created in create_technology_models()
                    if tech_finance_group_name is not None:
                        n_tech_finances_in_group += 1
                        # tech specific finance models are created in create_technology_models()
                        # and do not need to be included in the system finance models.
                        # set commodity_stream to None so that inputs needed for system-level
                        # finance models are not connected to tech-specific finance models.
                        # finance_subgroups[subgroup_name].update({"commodity_stream": None})
                        finance_subgroups[subgroup_name].update({"is_system_finance_model": False})
                        continue

                # if not using a tech-specific finance group, get the finance model and inputs for
                # the finance model group specified by finance_group_name
                finance_group_config = self.plant_config["finance_parameters"][
                    "finance_groups"
                ].get(finance_group_name)
                model_name = finance_group_config.get("finance_model")  # finance model
                fin_model_inputs = finance_group_config.get(
                    "model_inputs"
                )  # inputs to finance model

                # get finance model component definition
                fin_model = self.supported_models.get(model_name)

                if fin_model is None:
                    raise ValueError(f"finance model '{model_name}' not found.")

                # filter the plant_config so the finance_parameters only includes data for
                # this finance model group

                # first, grab information from the plant config, except the finance parameters
                filtered_plant_config = {
                    k: v for k, v in self.plant_config.items() if k != "finance_parameters"
                }

                # then, reformat the finance_parameters to only include inputs for the
                # finance group specified by finance_group_name
                filtered_plant_config.update(
                    {
                        "finance_parameters": {
                            "finance_model": model_name,  # unused by the finance model
                            "model_inputs": fin_model_inputs,  # inputs for finance model
                        }
                    }
                )

                commodity_desc = subgroup_params.get("commodity_desc", "")
                commodity_output_desc = subgroup_params.get("commodity_desc", "")

                # check if multiple finance models are specified for the subgroup
                if len(finance_group_names) > 1:
                    # check that the finance model groups do not include tech-specific finances
                    finance_groups = self.plant_config["finance_parameters"]["finance_groups"]
                    non_tech_finances = [k for k in finance_group_names if k in finance_groups]
                    tech_finances = [k for k in finance_group_names if k not in finance_groups]

                    if n_tech_finances_in_group > 0 and non_tech_finances:
                        msg = (
                            f"Cannot run a tech-specific finance model ({tech_finances}) in the "
                            f"same finance subgroup as a system-level finance model "
                            f"({non_tech_finances}). Please modify the finance_groups in finance "
                            f"subgroup {subgroup_name}."
                        )
                        raise ValueError(msg)
                    # if multiple non-tech specific finance model groups are specified for the
                    # subgroup, the outputs of the finance model must have unique names to
                    # avoid errors.
                    if len(non_tech_finances) > 1:
                        # finance models name their outputs based on the description and commodity
                        # update the description to include the finance model name to ensure
                        # uniquely named outputs
                        commodity_output_desc = commodity_output_desc + f"_{finance_group_name}"

                if finance_subgroups[subgroup_name]["use_commodity_stream_timeseries"]:
                    if (
                        finance_subgroups[subgroup_name].get("commodity_stream_output", None)
                        is None
                    ):
                        msg = (
                            "`commodity_stream_output` is a required input if "
                            f"`use_commodity_stream_timeseries` is True. Please add the "
                            f"`commodity_stream_output` for finance subgroup `{subgroup_name}`"
                        )
                        raise ValueError(msg)

                    adj_cf_comp = AdjustedCapacityFactorComp(
                        plant_config=filtered_plant_config,
                        commodity_type=commodity,
                    )
                    finance_subgroup.add_subsystem("adjusted_cf_comp", adj_cf_comp, promotes=["*"])

                # create the finance component
                fin_comp = fin_model(
                    driver_config=self.driver_config,
                    tech_config=tech_configs,
                    plant_config=filtered_plant_config,
                    commodity_type=commodity,
                    description=commodity_output_desc,
                )

                # name the finance component based on the commodity and description
                finance_subsystem_name = (
                    f"{commodity}_finance_{finance_group_name}"
                    if commodity_desc == ""
                    else f"{commodity}_{commodity_desc}_finance_{finance_group_name}"
                )

                # add the finance component to the finance group
                finance_subgroup.add_subsystem(finance_subsystem_name, fin_comp, promotes=["*"])

            subgroup_system_name = f"finance_subgroup_{subgroup_name}"
            if self._separate_finance:
                # Add the finance subgroup to model, not plant, so it runs after the plant
                # without entering the plant's residual norm.
                self.model.add_subsystem(subgroup_system_name, finance_subgroup)
                self._downstream_finance_names.add(subgroup_system_name)
            else:
                self.plant.add_subsystem(subgroup_system_name, finance_subgroup)

        self.finance_subgroups = finance_subgroups

    @staticmethod
    def _next_connection_index(counts, tech_name):
        """Increment and return the 1-based connection index tracked for `tech_name`."""
        counts[tech_name] = counts.get(tech_name, 0) + 1
        return counts[tech_name]

    def _connect_multivariable_stream(
        self, source_tech, dest_tech, stream_name, combiner_counts, splitter_counts
    ):
        """Connect a multivariable stream between source and destination technologies.

        Handles combiner indexing (numbered inputs), splitter indexing (numbered outputs),
        and direct connections. Updates combiner_counts/splitter_counts dicts in-place.

        Args:
            source_tech (str): Name of the source technology.
            dest_tech (str): Name of the destination technology.
            stream_name (str): Name of the multivariable stream (key in multivariable_streams).
            combiner_counts (dict): Tracks the next input index per combiner technology.
            splitter_counts (dict): Tracks the next output index per splitter technology.
        """
        if self.tech_control_classifiers.get(dest_tech) == "combiner":
            stream_index = self._next_connection_index(combiner_counts, dest_tech)
            for var_name in multivariable_streams[stream_name]:
                self.plant.connect(
                    f"{source_tech}.{stream_name}:{var_name}_out",
                    f"{dest_tech}.{stream_name}:{var_name}_in{stream_index}",
                )
        elif self.tech_control_classifiers.get(source_tech) == "splitter":
            stream_index = self._next_connection_index(splitter_counts, source_tech)
            for var_name in multivariable_streams[stream_name]:
                self.plant.connect(
                    f"{source_tech}.{stream_name}:{var_name}_out{stream_index}",
                    f"{dest_tech}.{stream_name}:{var_name}_in",
                )
        else:
            for var_name in multivariable_streams[stream_name]:
                self.plant.connect(
                    f"{source_tech}.{stream_name}:{var_name}_out",
                    f"{dest_tech}.{stream_name}:{var_name}_in",
                )

    def connect_technologies(self):
        """Connect technologies to each other via `technology_interconnections`.

        Each connection is either 4 elements (source, dest, item, transport type), which creates
        a transport component, or 3 elements (source, dest, parameter), which connects
        variables directly.
        """
        technology_interconnections = self.plant_config.get("technology_interconnections", [])

        combiner_counts = {}
        splitter_counts = {}
        demand_defaults = set()

        self_loops = list(nx.selfloop_edges(self.technology_graph))
        if self_loops:
            raise NotImplementedError(
                f"Technology self-connections are not supported: {self_loops}"
            )

        # loop through each linkage and instantiate an OpenMDAO object (assume it exists) for
        # the connection type (e.g. cable, pipeline, etc)
        for connection in technology_interconnections:
            if len(connection) == 4:
                self._connect_technologies_with_transport(
                    connection, combiner_counts, splitter_counts
                )
            elif len(connection) == 3:
                self._connect_technologies_directly(
                    connection, combiner_counts, splitter_counts, demand_defaults
                )
            else:
                err_msg = f"Invalid connection: {connection}"
                raise ValueError(err_msg)

    def _connect_technologies_with_transport(self, connection, combiner_counts, splitter_counts):
        """Connect two technologies through a transport component.

        Args:
            connection (list): `[source_tech, dest_tech, transport_item, transport_type]`.
            combiner_counts (dict): Tracks the next input index per combiner technology.
            splitter_counts (dict): Tracks the next output index per splitter technology.
        """
        source_tech, dest_tech, transport_item, transport_type = connection

        # Check if this is a multivariable stream connection
        # Format: [source, dest, stream_name, transport_type]
        if transport_item in multivariable_streams:
            self._connect_multivariable_stream(
                source_tech,
                dest_tech,
                transport_item,
                combiner_counts,
                splitter_counts,
            )
            return

        if transport_type in self.tech_names:
            # if the transport type is already a technology, skip creating a new component
            connection_name = f"{transport_type}"
        else:
            # make the connection_name based on source, dest, item, type
            connection_name = f"{transport_item}_{source_tech}_to_{dest_tech}_{transport_type}"

        # Get the performance model of the source_tech
        source_tech_config = self.technology_config["technologies"].get(source_tech, {})
        perf_model_name = source_tech_config.get("performance_model", {}).get("model")
        cost_model_name = source_tech_config.get("cost_model", {}).get("model", "")

        # If the source is a feedstock, make sure to connect the amount of
        # feedstock consumed from the technology back to the feedstock cost model
        if "FeedstockCostModel" in cost_model_name:
            connection_owner = self.model if source_tech in self._post_plant_costs else self.plant
            connection_owner.connect(
                f"{dest_tech}.{transport_item}_consumed",
                f"{source_tech}.{transport_item}_consumed",
            )
            # Connect the feedstock performance model output to the cost model input
            connection_owner.connect(
                f"{source_tech}_source.{transport_item}_out",
                f"{source_tech}.{transport_item}_out",
            )

        if perf_model_name == "FeedstockPerformanceModel":
            source_tech = f"{source_tech}_source"

        # Create the transport object, unless the transport type is already a technology
        if transport_type not in self.tech_names:
            connection_component = self.supported_models[transport_type](
                transport_item=transport_item, plant_config=self.plant_config
            )

            # Add the connection component to the model
            check_model_time_step(
                transport_type,
                connection_component,
                self.plant_config["plant"]["simulation"]["dt"],
            )
            self.plant.add_subsystem(connection_name, connection_component)

            # Reorder the subsystems so transporters comes after their source technology
            # NOTE: the private method must be used because setup() has not been called
            subsystem_names = list(self.plant._static_subsystems_allprocs)
            subsystem_names.remove(connection_name)
            insert_idx = subsystem_names.index(source_tech) + 1
            subsystem_names.insert(insert_idx, connection_name)
            self.plant.set_order(subsystem_names)

        # Connect the source technology to the connection component, using the numbered
        # output if the source is a splitter
        if self.tech_control_classifiers.get(source_tech) == "splitter":
            source_index = self._next_connection_index(splitter_counts, source_tech)
            source_variable = f"{source_tech}.{transport_item}_out{source_index}"
        else:
            source_variable = f"{source_tech}.{transport_item}_out"
        self.plant.connect(source_variable, f"{connection_name}.{transport_item}_in")

        # Connect the connection component to the destination technology, using the numbered
        # input (and extra design info) if the destination is a combiner
        if self.tech_control_classifiers.get(dest_tech) == "combiner":
            dest_index = self._next_connection_index(combiner_counts, dest_tech)
            self.plant.connect(
                f"{connection_name}.{transport_item}_out",
                f"{dest_tech}.{transport_item}_in{dest_index}",
            )
            # Connect the source tech design and performance info to the combiner
            self.plant.connect(
                f"{source_tech}.rated_{transport_item}_production",
                f"{dest_tech}.rated_{transport_item}_production{dest_index}",
            )
            self.plant.connect(
                f"{source_tech}.capacity_factor",
                f"{dest_tech}.{transport_item}_capacity_factor{dest_index}",
            )
        else:
            self.plant.connect(
                f"{connection_name}.{transport_item}_out",
                f"{dest_tech}.{transport_item}_in",
            )

    def _connect_technologies_directly(
        self, connection, combiner_counts, splitter_counts, demand_defaults
    ):
        """Connect variables directly between two technologies.

        Args:
            connection (list): `[source_tech, dest_tech, connected_parameter]`, where
                `connected_parameter` is a shared name or a `[source_name, dest_name]` pair,
                optionally with `src_indices` slicing.
            combiner_counts (dict): Tracks the next input index per combiner technology.
            splitter_counts (dict): Tracks the next output index per splitter technology.
            demand_defaults (set): Source demand inputs already initialized, avoiding repeated
                defaults and override warnings when one source feeds multiple destinations.
        """
        source_tech, dest_tech, connected_parameter = connection
        src_indices = None

        # initialize src_indices to allow connections between different shaped variables
        if isinstance(connected_parameter, list):
            connected_parameter, src_indices = split_indices_from_connected_parameter_definition(
                connected_parameter
            )

        if isinstance(connected_parameter, tuple | list):
            source_parameter, dest_parameter = connected_parameter
        else:
            source_parameter = dest_parameter = connected_parameter

        if source_parameter in multivariable_streams:
            self._connect_multivariable_stream(
                source_tech,
                dest_tech,
                source_parameter,
                combiner_counts,
                splitter_counts,
            )
        else:
            # Use the top-level model, rather than self.plant, so Auto-IVC can resolve
            # input-to-input technology connections
            self.model.connect(
                f"{source_tech}.{source_parameter}",
                f"{dest_tech}.{dest_parameter}",
                src_indices=src_indices,
            )
            source_input = f"{source_tech}.{source_parameter}"
            # Only demand-profile input-to-input connections need this shared default
            if source_input not in demand_defaults and self._is_demand_input_profile(
                source_tech, source_parameter
            ):
                profile, units = self._get_demand_input_profile(source_tech)
                # Set metadata for the shared Auto-IVC output, not the component input itself.
                # Register once per input port to avoid override warnings when it feeds
                # multiple destinations.
                self.model.set_input_defaults(source_input, val=profile, units=units)
                demand_defaults.add(source_input)

    def _is_demand_input_profile(self, tech_name: str, parameter: str) -> bool:
        """Check whether a connection source is a demand component's demand input.

        Args:
            tech_name (str): Source technology name.
            parameter (str): Source parameter name with any slice notation removed.

        Returns:
            bool: Whether the source is a DemandComponentBase demand input whose configured
            profile should initialize the shared input.
        """
        tech_config = self.technology_config["technologies"].get(tech_name)
        if tech_config is None or self.tech_control_classifiers.get(tech_name) != "demand":
            return False

        model_name = tech_config["performance_model"]["model"]
        if not issubclass(self.supported_models[model_name], DemandComponentBase):
            return False

        params = merge_shared_inputs(tech_config["model_inputs"], "performance")
        commodity = params["commodity"].strip()
        return parameter == f"{commodity}_demand"

    def _get_demand_input_profile(self, tech_name: str) -> tuple[np.ndarray, str]:
        """Read a demand component's configured profile and units.

        Args:
            tech_name (str): Demand technology identified by ``_is_demand_input_profile``.

        Returns:
            tuple[np.ndarray, str]: Full simulation-length demand profile and commodity rate
            units, including shared parameters and performance-specific overrides.

        Raises:
            ValueError: If the configured profile cannot broadcast to the simulation length.
        """
        tech_config = self.technology_config["technologies"][tech_name]
        params = merge_shared_inputs(tech_config["model_inputs"], "performance")
        n_timesteps = int(self.plant_config["plant"]["simulation"]["n_timesteps"])
        profile = np.broadcast_to(np.asarray(params["demand_profile"]), (n_timesteps,))
        return profile, params["commodity_rate_units"].strip()

    def connect_sites_to_techs(self):
        """Connect site resource models to technologies via `site_to_tech_connections`."""
        if "sites" not in self.plant_config:
            return

        site_to_tech_connections = self.plant_config.get("site_to_tech_connections", [])

        check_resource_models_are_connected(self.plant_config["sites"], site_to_tech_connections)

        for connection in site_to_tech_connections:
            if len(connection) != 3:
                err_msg = f"Invalid resource to tech connection: {connection}"
                raise ValueError(err_msg)

            resource_name, tech_name, variable = connection

            # Normalize both forms (paired [site_param, tech_param] vs a single shared
            # name) into a common site_parameter/tech_parameter pair so the connection
            # and latitude/longitude checks below only need to be written once.
            is_pair = isinstance(variable, list | tuple)
            if is_pair:
                site_parameter, tech_parameter = variable
            else:
                site_parameter = tech_parameter = variable

            self.model.connect(f"{resource_name}.{site_parameter}", f"{tech_name}.{tech_parameter}")

            if site_parameter not in ["latitude", "longitude"]:
                continue

            # If site_parameter is latitude, make sure destination is not longitude
            # (and vice versa)
            other_loc_var = "longitude" if site_parameter == "latitude" else "latitude"
            if is_pair:
                # NOTE: this assumes that technologies with location inputs use full
                # names, rather than shorthand versions like 'lat' and 'lon'
                if other_loc_var in tech_parameter:
                    # connecting site latitude to tech longitude or
                    # site longitude to tech latitude
                    msg = (
                        f"Invalid connection of {site_parameter} to {other_loc_var} "
                        f"(from {resource_name} to {tech_name}). Please update the "
                        f"connection so that {site_parameter} is connected to "
                        f"{tech_parameter.replace(other_loc_var, site_parameter)}."
                    )
                    raise ValueError(msg)
                other_variable = [
                    other_loc_var,
                    tech_parameter.replace(site_parameter, other_loc_var),
                ]
            else:
                other_variable = other_loc_var

            # If latitude is connected, make sure longitude is also connected
            other_connection = [resource_name, tech_name, other_variable]
            if other_connection not in site_to_tech_connections:
                msg = (
                    f"{site_parameter} is connected between {resource_name} and "
                    f"{tech_name}, but {other_loc_var} is not. Please ensure that "
                    f"both latitude and longitude are connected from "
                    f"'{resource_name}' to technology '{tech_name}'"
                )
                raise ValueError(msg)

    def connect_techs_to_finance(self):
        """Connect technology cost outputs to their finance subgroups."""
        if "finance_parameters" not in self.plant_config:
            return

        # Finance and technology may be siblings rather than children of the plant.
        connection_owner = self.model if self._separate_finance else self.plant

        # Connect the outputs of the technology models to the appropriate finance groups
        for group_id, group_configs in self.finance_subgroups.items():
            tech_configs = group_configs.get("tech_configs")
            primary_commodity_type = group_configs.get("commodity")
            commodity_stream = group_configs.get("commodity_stream")
            is_system_finance_model = group_configs.get("is_system_finance_model")

            if is_system_finance_model:
                if group_configs.get("use_commodity_stream_timeseries", False):
                    # TODO: finish this logic
                    connection_owner.connect(
                        f"{commodity_stream}.{group_configs.get('commodity_stream_output')}",
                        f"finance_subgroup_{group_id}.{primary_commodity_type}_produced",
                    )
                else:
                    # Connect the rated commodity production and capacity factor
                    # for system-level finance models
                    connection_owner.connect(
                        f"{commodity_stream}.rated_{primary_commodity_type}_production",
                        f"finance_subgroup_{group_id}.rated_{primary_commodity_type}_production",
                    )

                    connection_owner.connect(
                        f"{commodity_stream}.capacity_factor",
                        f"finance_subgroup_{group_id}.capacity_factor",
                    )

            # Only connect technologies that are included in the finance stackup
            for tech_name in tech_configs.keys():
                # Skip technologies whose models doesn't add costs
                perf_model = tech_configs[tech_name].get("performance_model").get("model")
                cost_model = tech_configs[tech_name].get("cost_model", {}).get("model")
                if perf_model in no_cost_models and cost_model is None:
                    continue

                connection_owner.connect(
                    f"{tech_name}.CapEx",
                    f"finance_subgroup_{group_id}.capex_{tech_name}",
                )
                connection_owner.connect(
                    f"{tech_name}.OpEx", f"finance_subgroup_{group_id}.opex_{tech_name}"
                )
                connection_owner.connect(
                    f"{tech_name}.VarOpEx", f"finance_subgroup_{group_id}.varopex_{tech_name}"
                )
                connection_owner.connect(
                    f"{tech_name}.cost_year",
                    f"finance_subgroup_{group_id}.cost_year_{tech_name}",
                )

                if is_system_finance_model and perf_model not in no_replacement_schedule_models:
                    # connect replacement schedule to system-level finance models
                    connection_owner.connect(
                        f"{tech_name}.replacement_schedule",
                        f"finance_subgroup_{group_id}.replacement_schedule_{tech_name}",
                    )

    def connect_dispatch_rules(self):
        """Connect dispatch rule functions via `tech_to_dispatch_connections`."""

        # initialize dispatch rules connection list
        tech_to_dispatch_connections = self.plant_config.get("tech_to_dispatch_connections", [])

        for connection in tech_to_dispatch_connections:
            if len(connection) != 2:
                err_msg = f"Invalid tech to dispatching_tech_name connection: {connection}"
                raise ValueError(err_msg)

            tech_name, dispatching_tech_name = connection

            if tech_name == dispatching_tech_name:
                continue
            else:
                # Only connect dispatch rules if they are defined in the tech_config
                tech_dispatch_rule = (
                    self.technology_config["technologies"]
                    .get(tech_name, {})
                    .get("dispatch_rule_set", False)
                )
                if tech_dispatch_rule:
                    # Connect the dispatch rules output to the dispatching_tech_name input
                    self.model.connect(
                        f"{tech_name}.dispatch_block_rule_function",
                        f"{dispatching_tech_name}.dispatch_block_rule_function_{tech_name}",
                    )

    def finalize_connections(self):
        """Let OpenMDAO order the plant and add solvers if the technology graph has loops."""
        self.plant.options["auto_order"] = True
        if self._separate_finance:
            # Order site, operations, and finance by their actual dependencies.
            self.model.options["auto_order"] = True

    def set_plant_solver(self):
        """Configures solvers on the plant group according to the needs of the run case.

        The plant group nonlinear solver is explicitly defined and attributed to the plant group if
        a system level controller is defined, the technology graph has a cycle, or the
        time-marching simulation framework is utilized.
        """

        simulation_config = self.plant_config["plant"]["simulation"]

        if self._is_time_marching:
            # Assign custom nonlinear solver to plant group to manage time-marching simulation
            check_model_is_steppable(
                self.control_strategies,
                self.performance_models,
                system_level_controller=getattr(self.plant, "system_level_controller", None),
            )
            self.plant.nonlinear_solver = TimeMarchingPlantSolver(plant_config=self.plant_config)

            return

        if self.slc or self._has_cycles:
            # Because the controller creates a feedback loop (controller outputs become technology
            # inputs, whose outputs feed back to the controller), a nonlinear solver is required.
            # Solver type and options are read from
            # ``plant_config["plant"]["simulation"]["nl_solver_options"]`` via
            # ``NLSolverOptionsConfig``. A ``DirectSolver`` is set as the linear solver and is
            # largely inconsequential as we're not propagating derivatives at this time.
            # If loops are present in the technology graph, add solvers to resolve the coupling
            solver_options = simulation_config.get("nl_solver_options", {})
            solver_config = NLSolverOptionsConfig.from_dict(solver_options)
            solver_cls = solver_config.return_nonlinear_solver()
            solver = solver_cls()
            solver_options = solver_config.get_solver_options()
            if self._downstream_finance_names:
                # Do not evaluate finance after an unconverged plant solve.
                if solver_options["maxiter"] <= 0:
                    raise ValueError(
                        "maxiter must be positive when finance is evaluated "
                        "after a coupled plant solve."
                    )
                if solver_options.get("err_on_non_converge") is False:
                    raise ValueError(
                        "err_on_non_converge cannot be disabled when finance is evaluated "
                        "after a coupled plant solve."
                    )
                solver_options["err_on_non_converge"] = True
            for k, v in solver_options.items():
                solver.options[k] = v
            self.plant.nonlinear_solver = solver
            self.plant.linear_solver = om.DirectSolver()
            return

        # eventually, could allow for solver option to be specified for NonlinearRunOnce solver
        return

    def create_driver_model(self):
        """
        Add the driver to the OpenMDAO model and add recorder.
        """

        from h2integrate.core.pose_optimization import PoseOptimization

        myopt = PoseOptimization(self.driver_config)
        if "driver" in self.driver_config:
            myopt.set_driver(self.prob)
            myopt.set_objective(self.prob)
            myopt.set_design_variables(self.prob)
            myopt.set_constraints(self.prob)
        # Add a recorder if specified in the driver config
        if "recorder" in self.driver_config:
            self.recorder_path = myopt.set_recorders(self.prob)

    @property
    def state(self):
        """Current lifecycle state of the model."""
        if hasattr(self, "model"):
            return self.model.state
        return self._state

    @state.setter
    def state(self, value):
        if hasattr(self, "model"):
            self.model.state = value
        else:
            self._state = value

    def setup(self):
        """Set up the OpenMDAO problem, run H2Integrate validations, and mark setup complete."""
        self.state = State.INITIALIZED
        validate_technology_interconnections(
            self.plant_config.get("technology_interconnections", []),
            self.technology_graph,
            self.tech_control_classifiers,
        )
        if self._unsupported_finance:
            raise NotImplementedError("\n".join(self._unsupported_finance))

        self.prob.setup()

        if self._downstream_finance_names or self._post_plant_costs:
            # Use resolved connections so this also covers programmatic connections.
            graph = self.model.compute_sys_graph()
            cost_groups = {post_plant_cost_group_name(name) for name in self._post_plant_costs}
            downstream = self._downstream_finance_names | cost_groups
            for cycle in nx.strongly_connected_components(graph):
                if len(cycle) < 2 or not cycle.intersection(downstream):
                    continue
                if "plant" in cycle and cycle.intersection(self._downstream_finance_names):
                    message = "Feedback between the plant and separated finance is not supported."
                else:
                    message = "Feedback involving post-plant costs or finance is not supported."
                raise ValueError(
                    f"{message} Break the cycle involving: {', '.join(sorted(cycle))}."
                )
            if nx.ancestors(graph, "plant").intersection(cost_groups):
                raise ValueError("A cost model with run_after_plant cannot feed the plant.")

        for tech, tech_info in self.technology_config["technologies"].items():
            check_inputs(self.prob, tech, tech_info, self.tech_config_path)
        check_technology_connections(
            self.prob,
            self.technology_config,
            self.technology_graph,
            self.plant_config_path,
        )
        self.state = State.SETUP

    def run(self):
        # do model setup based on the driver config
        # might add a recorder, driver, set solver tolerances, etc
        if self.state < State.SETUP:
            self.setup()

        if self.state < State.RUN:
            # OpenMDAO will skip this step if it encounters an issue leading to silent failures
            # TODO: remove this step when OpenMDAO implements cursor closure
            if self.recorder_path is not None:
                self.recorder_path.unlink(missing_ok=True)

        self.prob.run_driver()
        self.state = State.RUN

    def post_process(self, print_results=True, summarize_sql=False, show_plots=False):
        """Post-process the results of the OpenMDAO model.

        Prints the inputs and outputs to all systems in the model, excluding any
        variables with "resource_data" in the name since those are large dictionary
        variables that are not correctly formatted when printing.

        Args:
            print_results (bool): If True, print a summary of all model inputs
                and outputs. Defaults to True.
            summarize_sql (bool): If True and a recorder file was written,
                convert the SQL recorder file to a CSV summary. Defaults to False.
            show_plots (bool): If True, run post-processing plots for any
                performance models that support them. Defaults to False.
        """
        if self.state < State.RUN:
            raise RuntimeError("`run` not called, so `post_process` cannot be called.")
        if print_results:
            # Use custom summary printer instead of OpenMDAO's built-in printing so we can
            # suppress internal value printing and display only mean values.
            print_model_results(self.prob.model, excludes=["*resource_data"])

        if summarize_sql and self.recorder_path is not None:
            from h2integrate.postprocess.sql_to_csv import convert_sql_to_csv_summary

            convert_sql_to_csv_summary(self.recorder_path, save_to_file=True)

        for model in self.performance_models:
            if hasattr(model, "post_process") and callable(model.post_process):
                model.post_process(show_plots=show_plots)
                if show_plots:
                    import matplotlib.pyplot as plt

                    plt.show()
        self.state = State.POST_PROCESS

    def create_xdsm(self, outfile="connections_xdsm"):
        """Create an XDSM diagram from the plant technology interconnections."""
        create_xdsm_utility(self.plant_config, outfile=outfile)
