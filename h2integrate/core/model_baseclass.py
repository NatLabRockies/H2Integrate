import copy
import hashlib
import functools
from pathlib import Path

import dill
import numpy as np
import openmdao.api as om
from attrs import field, define

from h2integrate.core.utilities import BaseConfig
from h2integrate.tools.constants import SECONDS_PER_YEAR
from h2integrate.core.annualization import (
    VALID_ANNUAL_EXTRAPOLATION_METHODS,
    _expand_to_plant_life,
    _project_capacity_factors,
    extrapolate_annual_values,
    time_weighted_annual_means,
    _build_replacement_schedule,
    classify_simulation_horizon,
    _degraded_replacement_cycles,
    _observed_replacement_schedule,
    _validate_annualization_inputs,
)


class SkippableComputeMixin:
    """Mixin that lets a component's ``compute()`` be skipped via an option.

    Any subclass's ``compute()`` is automatically wrapped so it is skipped
    whenever ``self.options["skip_compute"]`` is True. This lets the
    time-marching simulation solver
    (:class:`~h2integrate.core.time_marching_solver.TimeMarchingPlantSolver`)
    avoid recomputing timestep-independent quantities (e.g. cost and finance
    models) on every intermediate simulation step, without requiring each
    model to check the flag itself.
    """

    def initialize(self):
        super().initialize()

        self.options.declare(
            "skip_compute",
            types=bool,
            default=False,
            desc=(
                "When True, compute() is skipped entirely. Set by the time-marching "
                "simulation solver to avoid recomputing timestep-independent "
                "quantities during intermediate simulation steps."
            ),
        )

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)

        # Skip the rest of this setup if subclass is flagged as steppable
        if getattr(cls, "_is_steppable", False):
            return

        # Collect compute method from child class.
        user_compute = cls.__dict__.get("compute")
        if user_compute is None or getattr(user_compute, "_skips_when_flagged", False):
            return

        # Create a new compute method that wraps the child's compute method.
        @functools.wraps(user_compute)
        def compute(self, *args):
            # Steppable simulation is managed by a custom openmdao nonlinear solver, which sets
            # the skip_compute option to False for all but the last simulation slice so the child
            # class' compute method is skipped until the very end to avoid extra computation.
            if self.options["skip_compute"]:
                return None
            return user_compute(self, *args)

        compute._skips_when_flagged = True

        # Replace the child class's compute method with the wrapped compute method. Now, the
        # skip_compute behavior is enabled without modifying the child class's compute method nor
        # the way its compute method is called.
        cls.compute = compute


class PerformanceModelBaseClass(om.ExplicitComponent):
    # (min, max) permitted simulation duration in years; default is annual-only.
    _simulation_duration_bounds = (1.0, 1.0)
    # Flag to indicate steppability. This flag should be overwritten by a subclass when that
    # subclass performance model is capable of steppable simulation.
    _is_steppable = False

    def initialize(self):
        self.options.declare("driver_config", types=dict)
        self.options.declare("plant_config", types=dict)
        self.options.declare("tech_config", types=dict)

    def setup(self):
        # Below should be done in a subclass that produces hydrogen
        # self.commodity = "hydrogen"
        # self.commodity_rate_units = "kg/h"
        # self.commodity_amount_units = "kg"
        # super().setup()

        # Below should be done in a subclass that produces electricity
        # self.commodity = "electricity"
        # self.commodity_rate_units = "kW"
        # self.commodity_amount_units = "kW*h"
        # super().setup()

        # n_timesteps is number of timesteps in a simulation
        self.n_timesteps = self.options["plant_config"]["plant"]["simulation"]["n_timesteps"]

        # n_timesteps_window is the number of timesteps simulated per compute call
        self.n_timesteps_window = int(
            self.options["plant_config"]["plant"]["simulation"].get(
                "n_timesteps_window", self.n_timesteps
            )
        )

        # dt is seconds per timestep
        self.dt = int(self.options["plant_config"]["plant"]["simulation"]["dt"])
        self.annual_extrapolation_method = self.options["plant_config"]["plant"]["simulation"].get(
            "annual_extrapolation_method"
        )

        # plant_life is number of years the plant is expected to operate for
        self.plant_life = self.options["plant_config"]["plant"]["plant_life"]

        # hours simulated is the number of hours in a simulation
        hours_simulated = (self.dt / 3600) * self.n_timesteps

        # fraction_of_year_simulated is the ratio of simulation length to length of year
        # and may be used to estimate annual performance from simulation performance
        hours_per_year = 8760
        self.fraction_of_year_simulated = hours_simulated / hours_per_year

        # Check that the required attributes have been instantiated
        required = ("commodity", "commodity_rate_units", "commodity_amount_units")
        missing = [el for el in required if not hasattr(self, el)]

        if missing:
            # Throw error if any attributes are missing.
            cls_name = self.msginfo.split("<class ")[-1].strip("<>")
            missing = ", ".join(missing)
            msg = (
                f"{cls_name} is missing the following required attributes: {missing}."
                f"Please ensure that the attributes: {missing}"
                f"are set in the `setup()` method of {cls_name}."
                "Further documentation can be found in the `PerformanceModelBaseClass` "
                "documentation."
            )
            raise NotImplementedError(msg)

        # The index to start the simulation slice when compute is called.
        self.add_input("timestep_index", val=0, desc="Time step index")

        # timeseries profiles
        self.add_output(
            f"{self.commodity}_out",
            val=0.0,
            shape=self.n_timesteps,
            units=self.commodity_rate_units,
        )
        # sum over simulation
        self.add_output(
            f"total_{self.commodity}_produced", val=0.0, units=self.commodity_amount_units
        )
        # annual performance estimate for commodity produced
        self.add_output(
            f"annual_{self.commodity}_produced",
            val=0.0,
            shape=self.plant_life,
            units=f"({self.commodity_amount_units})/year",
        )
        # lifetime estimate of item replacements, represented as a fraction of the capacity.
        self.add_output("replacement_schedule", val=0.0, shape=self.plant_life, units="unitless")
        # capacity factor is the ratio of actual production / maximum production possible
        self.add_output(
            "capacity_factor",
            val=0.0,
            shape=self.plant_life,
            units="unitless",
            desc="Capacity factor",
        )
        # rated/maximum commodity production, this would be used to calculate the maximum
        # production possible over the simulation
        self.add_output(
            f"rated_{self.commodity}_production", val=0.0, units=self.commodity_rate_units
        )
        # operational life of the technology if the technology cannot be replaced
        self.add_output("operational_life", val=self.plant_life, units="yr")

        # Flexible models get additional I/O for command-value-based curtailment
        if getattr(self, "_control_classifier", None) == "flexible":
            self.add_input(
                f"{self.commodity}_command_value",
                val=1.0,
                shape=self.n_timesteps,
                units=self.commodity_rate_units,
                desc=f"Command value for {self.commodity} production (curtailment limit)",
            )
            self.add_output(
                f"uncurtailed_{self.commodity}_out",
                val=1.0,
                shape=self.n_timesteps,
                units=self.commodity_rate_units,
                desc=f"Full (uncurtailed) {self.commodity} output",
            )

    def _get_compute_time_range(self, time_index):
        """
        This method gets the range of timestep indices that are simulated in a
        single call to compute.

        Args:
            time_index (numpy array): Starting time index of the simulation range.

        Returns:
            range: range of time indices
        """
        ti = int(time_index[0])
        return range(ti, ti + self.n_timesteps_window)

    def apply_curtailment(self, inputs, outputs):
        """Apply curtailment to ``{commodity}_out`` based on ``{commodity}_command_value``.

        Copies the current ``{commodity}_out`` into ``uncurtailed_{commodity}_out``,
        then clips ``{commodity}_out`` to ``min(uncurtailed, command_value)`` element-wise.

        Only operates when the model has ``_control_classifier == "flexible"``.
        Should be called at the end of each flexible model's ``compute()`` method
        after the raw production has been written to ``outputs[f"{commodity}_out"]``.
        """
        if "system_level_control" in self.options["plant_config"]:
            if getattr(self, "_control_classifier", None) != "flexible":
                return

            simulation_range = self._get_compute_time_range(inputs["timestep_index"])

            commodity_out_key = f"{self.commodity}_out"
            uncurtailed_key = f"uncurtailed_{self.commodity}_out"
            command_value_key = f"{self.commodity}_command_value"

            uncurtailed = np.array(outputs[commodity_out_key])
            outputs[uncurtailed_key][simulation_range] = uncurtailed[simulation_range]

            command_value = self._inputs[command_value_key]
            outputs[commodity_out_key][simulation_range] = np.minimum(uncurtailed, command_value)[
                simulation_range
            ]

    def calculate_annual_cf_and_replacement_schedule(
        self,
        performance_timeseries,
        rated_performance,
        state_of_health_timeseries,
        eol_soh,
        annual_extrapolation_method=None,
        soh_cycle_repetition="all_soh_cycles",
    ):
        """Project annual capacity factors and replacement counts across plant life.

        The simulated horizon can be any positive length up to plant life. Behavior:

        - When the simulation covers one year without ``state_of_health_timeseries``, its
          capacity factor is repeated across plant life and no replacements occur.
        - When the simulation covers the full plant life, capacity factors are time-weighted
          means of each plant year. With SOH, replacements are counted at each upward SOH
          jump greater than 1e-9 (a reset), binned into ``[year, year + 1)``.

        One-year simulations with SOH, and simulations covering any other horizon, are
        projected across plant life:

        - Without ``state_of_health_timeseries``, capacity factors are time-weighted means of
          each simulated plant year (the last may be partial) and are extended to plant life
          with the selected extrapolation method. No replacements occur.
        - With SOH, the simulation is split into replacement cycles. A cycle ends at an upward
          SOH jump greater than 1e-9 (a reset). The final cycle is extended by projecting SOH
          forward at its average loss per timestep over the last year of that cycle (or the
          whole cycle if shorter), until SOH reaches ``eol_soh`` or plant life is covered.
          Projected CF is the average CF over the same samples, reduced in proportion to
          projected SOH over last observed SOH.
          EOL is checked at timestep boundaries without interpolation, and nothing is inferred
          from fewer than two post-reset samples or from stalled degradation.
        - Completed cycles are then repeated per ``soh_cycle_repetition`` and averaged into
          fixed 365-day plant years. Replacements are integer counts binned into
          ``[year, year + 1)``; initial installation and retirement are not counted.

        Projection beyond the simulated horizon has two limitations:

        - Reducing CF with SOH assumes output is capacity-limited. When dispatch is set by a
          controller with spare capacity (e.g. a battery that never uses its full energy
          range), CF stays nearly constant as SOH falls, so the projection understates CF.
        - SOH fade that slows over time (e.g. square-root-of-time calendar aging) is
          overestimated by a constant average loss rate, so projected replacements occur
          too early.

        Neither assumption affects simulated years. When either limitation matters,
        simulate the full plant life so no projection is needed.

        Args:
            performance_timeseries (array-like): timestep-level performance values used
                to compute annual capacity factors over the simulated horizon.
            rated_performance (float): rated performance value used in capacity-factor
                calculation.
            state_of_health_timeseries (array-like | None): timestep-level state-of-health
                values. Values should be between 0 and 1. 0 represents a completely degraded
                state. 1 represents a fully healthy state. These values are absolute, not
                dependent on eol_soh. If None, no degradation/replacement projection is applied.
                When provided, SOH is used to determine replacement timing.
            eol_soh (float | None): State-of-health threshold. If state_of_health_timeseries
                falls below eol_soh the technology is assumed replaced. Only required when
                ``state_of_health_timeseries`` is provided.
            annual_extrapolation_method (str | None): Extrapolation strategy when
                ``state_of_health_timeseries`` is None. Required only when multiple simulated
                annual values must be extended to cover the remaining plant life. Options:

                - ``"tile"``: repeat simulated annual values cyclically.
                - ``"final_sim_value"``: hold the last simulated annual value constant for
                  the rest of the plant life beyond simulated years.
                - ``"time_averaged_sim_value"``: hold simulated average annual value constant for
                  the rest of the plant life beyond simulated years.
            soh_cycle_repetition (str): When ``state_of_health_timeseries`` is provided,
                controls what repeats after the simulated (and completed) cycle history.
                All simulated data is always preserved at the front of the timeline.
                Options:

                - ``"all_soh_cycles"``: repeat the full ordered set of simulated cycles.
                - ``"final_soh_cycle"``: repeat only the final completed cycle.

        Returns:
            tuple[np.ndarray, np.ndarray]: projected annual capacity factors and
            replacement schedule.
        """

        if annual_extrapolation_method is None:
            annual_extrapolation_method = getattr(self, "annual_extrapolation_method", None)

        (
            performance_timeseries,
            rated_performance,
            state_of_health_timeseries,
            use_degradation,
        ) = _validate_annualization_inputs(
            performance_timeseries,
            rated_performance,
            state_of_health_timeseries,
            eol_soh,
            annual_extrapolation_method,
            soh_cycle_repetition,
        )

        plant_life = self.plant_life
        horizon = classify_simulation_horizon(performance_timeseries.size, self.dt, plant_life)

        # Full-life simulations, and single-year simulations without SOH, are annualized
        # directly from simulated data.
        if horizon == "full_life" or (horizon == "single_year" and not use_degradation):
            annual_capacity_factors, _ = time_weighted_annual_means(
                performance_timeseries / rated_performance, self.dt
            )
            annual_capacity_factors = _expand_to_plant_life(annual_capacity_factors, plant_life)
            replacement_schedule = np.zeros(plant_life, dtype=int)
            if use_degradation:
                replacement_schedule = _observed_replacement_schedule(
                    state_of_health_timeseries, self.dt, plant_life
                )
            return annual_capacity_factors, replacement_schedule

        # Single-year simulations with SOH and all other horizons are projected across plant life.
        # Without degradation, no replacements occur and capacity factors are simply
        # extrapolated across the plant life.
        if not use_degradation:
            (
                simulated_annual_capacity_factors,
                simulated_durations_years,
            ) = time_weighted_annual_means(performance_timeseries / rated_performance, self.dt)
            annual_capacity_factors = extrapolate_annual_values(
                simulated_annual_capacity_factors,
                plant_life,
                annual_extrapolation_method,
                simulated_durations_years=simulated_durations_years,
            )
            return annual_capacity_factors, np.zeros(plant_life, dtype=int)

        # With degradation, both outputs derive from the same decomposition of the simulated
        # years into replacement cycles.
        (
            cycle_cf_segments,
            cycle_has_replacement,
            cycle_segment_durations,
        ) = _degraded_replacement_cycles(
            performance_timeseries / rated_performance,
            state_of_health_timeseries,
            eol_soh,
            self.dt,
            plant_life,
        )
        annual_capacity_factors = _project_capacity_factors(
            cycle_cf_segments, soh_cycle_repetition, plant_life, cycle_segment_durations
        )
        replacement_schedule = _build_replacement_schedule(
            cycle_cf_segments,
            cycle_has_replacement,
            soh_cycle_repetition,
            plant_life,
            cycle_segment_durations=cycle_segment_durations,
        )
        return annual_capacity_factors, replacement_schedule

    def compute(self, inputs, outputs, discrete_inputs, discrete_outputs):
        """
        Computation for the OM component.

        For a template class this is not implement and raises an error.
        """

        raise NotImplementedError("This method should be implemented in a subclass.")


@define(kw_only=True)
class CostModelBaseConfig(BaseConfig):
    """Base configuration for cost models.

    Attributes:
        cost_year (int): Dollar year used for the reported costs.
    """

    cost_year: int = field(converter=int)


class CostModelBaseClass(SkippableComputeMixin, om.ExplicitComponent):
    """Baseclass to be used for all cost models. The built-in outputs
    are used by the finance model and must be outputted by all cost models.

    Subclasses should use CostModelBaseConfig for their configuration class.

    Outputs:
        - CapEx (float): capital expenditure costs in $
        - OpEx (float): annual fixed operating expenditure costs in $/year
        - VarOpEx (float): annual variable operating expenditure costs in $/year

    Discrete Outputs:
        - cost_year (int): dollar-year corresponding to CapEx and OpEx values.
            This may be inherent to the cost model, or may depend on user provided input values.

    Options:
        - skip_compute (bool): see :class:`SkippableComputeMixin`.
    """

    # (min, max) permitted simulation duration in years; default is annual-only.
    _simulation_duration_bounds = (1.0, 1.0)
    # Flag to indicate steppability. This flag should be overwritten by a subclass when that
    # subclass cost model is capable of steppable simulation.
    _is_steppable = False

    def initialize(self):
        super().initialize()
        self.options.declare("driver_config", types=dict)
        self.options.declare("plant_config", types=dict)
        self.options.declare("tech_config", types=dict)

    def setup(self):
        # n_timesteps is number of timesteps in a simulation
        self.n_timesteps = int(self.options["plant_config"]["plant"]["simulation"]["n_timesteps"])
        # dt is seconds per timestep
        self.dt = int(self.options["plant_config"]["plant"]["simulation"]["dt"])
        self.annual_extrapolation_method = self.options["plant_config"]["plant"]["simulation"].get(
            "annual_extrapolation_method"
        )
        # plant_life is number of years the plant is expected to operate for
        self.plant_life = self.options["plant_config"]["plant"]["plant_life"]

        # fraction_of_year_simulated is the ratio of simulation length to length of year
        # and may be used to estimate annual performance from simulation performance
        hours_per_year = 8760
        hours_simulated = (self.dt / 3600) * self.n_timesteps
        self.fraction_of_year_simulated = hours_simulated / hours_per_year
        # Define outputs: CapEx and OpEx costs
        self.add_output("CapEx", val=0.0, units="USD", desc="Capital expenditure")
        self.add_output("OpEx", val=0.0, units="USD/year", desc="Fixed operational expenditure")
        self.add_output(
            "VarOpEx",
            val=0.0,
            shape=self.plant_life,
            units="USD/year",
            desc="Variable operational expenditure",
        )
        # Define discrete outputs: cost_year
        self.add_discrete_output(
            "cost_year", val=self.config.cost_year, desc="Dollar year for costs"
        )

        # Marginal cost output for dispatch decisions
        model_inputs = self.options["tech_config"].get("model_inputs", {})
        shared = model_inputs.get("shared_parameters", {})
        commodity_rate_units = shared.get("commodity_rate_units", "kW")

        self.add_output(
            "marginal_cost",
            val=getattr(self.config, "marginal_cost", 0.0),
            units=f"USD/({commodity_rate_units}*h)",
            desc="Marginal cost of production for dispatch decisions",
        )

    def calculate_annual_varopex(
        self,
        varopex_timeseries,
        annual_extrapolation_method=None,
        **kwargs,
    ):
        """Project annual variable OpEx across plant life from timestep-level costs.

        Args:
            varopex_timeseries (array-like): variable operating cost values per timestep of the
                simulation in USD/dt (dollars per timestep)
            annual_extrapolation_method (str | None): Extrapolation strategy after the simulated
                horizon. Required only when multiple simulated annual values must be extended to
                cover the remaining plant life. Options are ``"tile"``, ``"final_sim_value"``, and
                ``"time_averaged_sim_value"``.

        Returns:
            np.ndarray: annualized variable OpEx for each year of plant life.
        """
        varopex_timeseries = np.asarray(varopex_timeseries, dtype=float)
        if varopex_timeseries.size == 0:
            raise ValueError("varopex_timeseries must contain at least one value.")

        if annual_extrapolation_method is None:
            annual_extrapolation_method = getattr(self, "annual_extrapolation_method", None)

        if (
            annual_extrapolation_method is not None
            and annual_extrapolation_method not in VALID_ANNUAL_EXTRAPOLATION_METHODS
        ):
            raise ValueError(
                "annual_extrapolation_method must be one of "
                f"{VALID_ANNUAL_EXTRAPOLATION_METHODS}; got {annual_extrapolation_method!r}."
            )

        mean_timestep_costs, simulated_durations_years = time_weighted_annual_means(
            varopex_timeseries, self.dt
        )
        simulated_annual_varopex = mean_timestep_costs * (SECONDS_PER_YEAR / self.dt)

        horizon = classify_simulation_horizon(varopex_timeseries.size, self.dt, self.plant_life)
        if horizon != "partial":
            return _expand_to_plant_life(simulated_annual_varopex, self.plant_life)

        return extrapolate_annual_values(
            simulated_annual_varopex,
            self.plant_life,
            annual_extrapolation_method,
            simulated_durations_years=simulated_durations_years,
        )

    def compute(self, inputs, outputs, discrete_inputs, discrete_outputs):
        """
        Computation for the OM component.

        For a template class this is not implement and raises an error.
        """

        raise NotImplementedError("This method should be implemented in a subclass.")


@define(kw_only=True)
class ResizeablePerformanceModelBaseConfig(BaseConfig):
    """Configuration for performance-model resizing behavior.

    Attributes:
        size_mode (str): Sizing method: ``"normal"``, ``"resize_by_max_feedstock"``,
            or ``"resize_by_max_commodity"``.
        flow_used_for_sizing (str | None): Feedstock or commodity flow used to determine
            capacity when ``size_mode`` is not ``"normal"``.
        max_feedstock_ratio (float): Maximum fraction of available feedstock the model
            may consume when resizing by feedstock.
        max_commodity_ratio (float): Maximum fraction of downstream commodity demand
            the model may produce when resizing by commodity.
    """

    size_mode: str = field(default="normal")
    flow_used_for_sizing: str | None = field(default=None)
    max_feedstock_ratio: float = field(default=1.0)
    max_commodity_ratio: float = field(default=1.0)

    def __attrs_post_init__(self):
        """Validate sizing parameters after initialization."""
        valid_modes = ["normal", "resize_by_max_feedstock", "resize_by_max_commodity"]
        if self.size_mode not in valid_modes:
            raise ValueError(
                f"Sizing mode '{self.size_mode}' is not a valid sizing mode. "
                f"Options are {valid_modes}."
            )

        if self.size_mode != "normal":
            if self.flow_used_for_sizing is None:
                raise ValueError(
                    "'flow_used_for_sizing' must be set when size_mode is "
                    "'resize_by_max_feedstock' or 'resize_by_max_commodity'"
                )


class ResizeablePerformanceModelBaseClass(PerformanceModelBaseClass):
    """Baseclass to be used for all resizeable performance models. The built-in inputs
    are used by the performance models to resize themselves.

    These parameters are all set as attributes within the config class, which inherits from
    ResizeablePerformanceModelBaseConfig

    Discrete Inputs:
        - size_mode (str): The mode in which the component is sized. Options:

            - "normal": The component size is taken from the tech_config.
            - "resize_by_max_feedstock": The component size is calculated relative to the
              maximum available amount of a certain feedstock or feedstocks
            - "resize_by_max_commodity": The electrolyzer size is calculated relative to the
              maximum amount of the commodity used by another tech

        - flow_used_for_sizing (str): The feedstock/commodity flow used to determine the plant
          size in "resize_by_max_feedstock" and "resize_by_max_commodity" modes

    Inputs:
        - max_feedstock_ratio (float): The ratio of the max feedstock that can be consumed by
          this component to the max feedstock available.
        - max_commodity_ratio (float): The ratio of the max commodity that can be produced by
          this component to the max commodity consumed by the downstream tech.
    """

    def setup(self):
        super().setup()
        # Parse in sizing parameters
        size_mode = self.config.size_mode
        self.add_discrete_input("size_mode", val=size_mode)

        if size_mode not in ["normal", "resize_by_max_feedstock", "resize_by_max_commodity"]:
            raise ValueError(
                f"Sizing mode '{size_mode}' is not a valid sizing mode."
                " Options are 'normal', 'resize_by_max_feedstock',"
                "'resize_by_max_commodity'."
            )

        if size_mode != "normal":
            if self.config.flow_used_for_sizing is not None:
                size_flow = self.config.flow_used_for_sizing
                self.add_discrete_input("flow_used_for_sizing", val=size_flow)
            else:
                raise ValueError(
                    "'flow_used_for_sizing' must be set when size_mode is "
                    "'resize_by_max_feedstock' or 'resize_by_max_commodity'"
                )
            if size_mode == "resize_by_max_commodity":
                comm_ratio = self.config.max_commodity_ratio
                self.add_input("max_commodity_ratio", val=comm_ratio, units="unitless")
            else:
                feed_ratio = self.config.max_feedstock_ratio
                self.add_input("max_feedstock_ratio", val=feed_ratio, units="unitless")

    def compute(self, inputs, outputs, discrete_inputs, discrete_outputs):
        """
        Computation for the OM component.

        For a template class this is not implement and raises an error.
        """

        raise NotImplementedError("This method should be implemented in a subclass.")


@define(kw_only=True)
class CacheBaseConfig(BaseConfig):
    """Configuration for model-result caching.

    Attributes:
        enable_caching (bool): Whether to read and write cached model results.
        cache_dir (str | Path): Directory used to store and retrieve cached results.
    """

    enable_caching: bool = field()
    cache_dir: str | Path = field()

    def __attrs_post_init__(self):
        # Convert cache directory to Path object
        if isinstance(self.cache_dir, str):
            self.cache_dir = Path(self.cache_dir)

        # Create a cache directory if it doesn't exist
        if self.enable_caching and not self.cache_dir.exists():
            self.cache_dir.mkdir(parents=True, exist_ok=True)


class CacheBaseClass(om.ExplicitComponent):
    """Baseclass with methods to cache results and load data from cached results.

    Subclasses should have a corresponding config class that inherits
    `CacheBaseConfig`.
    """

    def set_outputs_from_cache_dict(self, cached_dict, outputs, discrete_outputs={}):
        """Set outputs and discrete_outputs using previously cached data available in cached_dict.

        Args:
            cached_dict (dict): dictionary with top-level keys of "outputs" and "discrete_outputs".
                Top-level values are dictionaries with keys corresponding to output of discrete
                output names and values of the resulting output value.
            outputs (om.vectors.default_vector.DefaultVector): OM outputs of `compute()` method.
                The output values are set the outputs have been previously cached.
            discrete_outputs (om.core.component._DictValues, optional): OM discrete outputs of
                `compute()` method. Defaults to {}.
        """
        # Set outputs to the outputs saved in the cached results
        for output_name, default_output_val in outputs.items():
            outputs[output_name] = cached_dict.get("outputs", {}).get(
                output_name, default_output_val
            )

        # Set discrete outputs to the outputs saved in the cached results
        for discrete_output_name, discrete_default_output_val in discrete_outputs.items():
            discrete_outputs[output_name] = cached_dict.get("discrete_outputs", {}).get(
                discrete_output_name, discrete_default_output_val
            )
        return

    def create_cache_dict_from_outputs(self, outputs, discrete_outputs={}):
        """Create a dictionary of outputs and discrete outputs. The outputs and discrete_outputs
        should be set in the `compute()` prior to this function being called.

        Args:
            outputs (om.vectors.default_vector.DefaultVector): OM outputs of `compute()` method
                that have already been set with the resulting values.
            discrete_outputs (om.core.component._DictValues, optional): OM discrete outputs of
                `compute()` method that have been set with resulting values. Defaults to {}.

        Returns:
            dict: dictionary with top-level keys of "outputs" and "discrete_outputs".
                Top-level values are dictionaries with keys corresponding to output of discrete
                output names and values of the resulting output value.
        """
        cache_dict = {
            "outputs": dict(outputs.items()),
            "discrete_outputs": dict(discrete_outputs.items()),
        }
        return cache_dict

    def load_outputs(
        self, inputs, outputs, discrete_inputs={}, discrete_outputs={}, config_dict: dict = {}
    ):
        """Load previously cached computation results if they exist.

        This method generates a unique cache filename based on the current inputs and
        configuration, then checks if cached results exist for this exact combination.
        If cached results are found, the output and discrete_output values are populated
        from the cache file and the method returns True to indicate the computation can
        be skipped. If no cache file exists or caching is disabled, the method returns
        False to indicate the computation must be performed.

        Args:
            inputs (om.vectors.default_vector.DefaultVector): OM inputs to `compute()` method.
            outputs (om.vectors.default_vector.DefaultVector): OM outputs of `compute()` method.
                The output values are set the results that have been previously cached.
            discrete_inputs (om.core.component._DictValues, optional): OM discrete inputs to
                `compute()` method. Defaults to {}.
            discrete_outputs (om.core.component._DictValues, optional): OM discrete outputs of
                `compute()` method. The discrete_output values are set to the discrete_outputs
                have been previously cached. Defaults to {}.
            config_dict (dict, optional): dictionary created/updated from config class.
                Defaults to {}. If config_dict is input as an empty dictionary,
                config_dict is created from `self.config.as_dict()`

        Returns:
            bool: True if outputs were set to cached results. False if cache file
                doesn't exist and the model still needs to calculate and set the outputs.
        """

        # If not caching is not enabled, return False to indicate that outputs have not been set
        if not self.config.enable_caching:
            return False

        # If caching is enabled, check if file exists with cached results

        # Check if config_dict was input as an empty dictionary
        if not bool(config_dict):
            # If it was, create config_dict from config attribute
            config_dict = self.config.as_dict()

        # Create unique filename for cached results based on inputs and config
        cache_filename = self.make_cache_hash_filename(config_dict, inputs, discrete_inputs)

        # Check if file exists that contains cached results
        if not cache_filename.exists():
            # If file doesn't exist, return False to indicate that outputs have not been set
            return False

        # Load the cached results
        cache_path = Path(cache_filename)
        with cache_path.open("rb") as f:
            cached_data = dill.load(f)

        # Set outputs to the outputs saved in the cached results
        self.set_outputs_from_cache_dict(cached_data, outputs, discrete_outputs)

        # Return True to indicate that outputs have been set from cached results
        return True

    def cache_outputs(
        self, inputs, outputs, discrete_inputs={}, discrete_outputs={}, config_dict: dict = {}
    ):
        """Save computation results to cache for future reuse.

        This method generates a unique cache filename based on the current inputs and
        configuration, then serializes the output and discrete_output values to a pickle file.
        This allows future computations with identical inputs and configuration to skip the
        calculation by loading from cache instead. The outputs and discrete_outputs must already
        be set with their computed values before before calling this method. If caching is
        disabled, this method returns immediately without saving anything.

        Args:
            inputs (om.vectors.default_vector.DefaultVector): OM inputs to `compute()` method
            outputs (om.vectors.default_vector.DefaultVector): OM outputs of `compute()` method
                that have already been set with the resulting values
            discrete_inputs (om.core.component._DictValues, optional): OM discrete inputs to
                `compute()` method. Defaults to {}.
            discrete_outputs (om.core.component._DictValues, optional): OM discrete_outputs of
                `compute()` method that have already been set with the resulting values.
                Defaults to {}.
            config_dict (dict, optional): dictionary created/updated from config class.
                Defaults to {}. If config_dict is input as an empty dictionary,
                config_dict is created from `self.config.as_dict()`
        """
        # If not caching is not enabled, return without caching outputs
        if not self.config.enable_caching:
            return

        # Cache the results for future use if caching is enabled

        # Check if config_dict was input as an empty dictionary
        if not bool(config_dict):
            # Create config_dict from config attribute
            config_dict = self.config.as_dict()

        # Create unique filename for cached results based on inputs and config
        cache_filename = self.make_cache_hash_filename(config_dict, inputs, discrete_inputs)

        cache_path = Path(cache_filename)

        # Create dictionary of outputs and discrete_outputs
        output_dict = self.create_cache_dict_from_outputs(outputs, discrete_outputs)

        # Save outputs and discrete_outputs to pickle file
        with cache_path.open("wb") as f:
            dill.dump(output_dict, f)

    def make_cache_hash_filename(self, config, inputs, discrete_inputs={}):
        """Make valid filepath to a pickle file with a filename that is unique based on information
        available in the config, inputs, and discrete inputs.

        Args:
            config (object | dict): configuration object that inherits `BaseConfig` or dictionary.
            inputs (om.vectors.default_vector.DefaultVector): OM inputs to `compute()` method
            discrete_inputs (om.core.component._DictValues, optional): OM discrete inputs to
                `compute()` method. Defaults to {}.

        Returns:
            Path: filepath to pickle file with filename as unique cache key.
        """
        # NOTE: maybe would be good to add a string input that can specify what model this
        # cache is for (for example a technology name), this could be used in the cache
        # filename but perhaps unnecessary

        if not isinstance(config, dict):
            config_dict = config.as_dict()
        else:
            config_dict = copy.deepcopy(config)

        hash_dict_str = str(config_dict)
        hash_dict_str += str(dict(inputs.items()))
        hash_dict_str += str(dict(discrete_inputs.items()))

        # Create a unique hash for the current configuration to use as a cache key
        config_hash = hashlib.md5(hash_dict_str.encode("utf-8")).hexdigest()

        return self.config.cache_dir / f"{config_hash}.pkl"

    def compute(self, inputs, outputs, discrete_inputs, discrete_outputs):
        """
        Computation for the OM component.
        This template includes commented out code on how to use the functionality
        of this base class within a subclass.

        Please ensure this method is implemented in a subclass.
        """

        # # 1. Check if this combination of inputs and parameters has been run before
        # loaded_results = self.load_outputs(inputs, outputs, discrete_inputs, discrete_outputs)
        # if loaded_results:
        #     # Case has been run before and outputs have been set, can exit this function
        #     return

        # # 2. Run compute() method as normal and set outputs. For example:
        # outputs['my_output_var'] = inputs['my_input_var']*10

        # # 3. Save outputs to cache directory
        # self.cache_outputs(inputs, outputs, discrete_inputs, discrete_outputs)

        raise NotImplementedError("This method should be implemented in a subclass.")
