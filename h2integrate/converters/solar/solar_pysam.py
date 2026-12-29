import warnings

import numpy as np
import PySAM.Pvwattsv8 as Pvwatts
from attrs import field, define, validators

from h2integrate.core.utilities import BaseConfig, merge_shared_inputs
from h2integrate.converters.tools import check_pysam_input_params, check_pysam_lifetime_options
from h2integrate.core.supported_models import register
from h2integrate.converters.solar.solar_baseclass import SolarPerformanceBaseClass


@define(kw_only=True)
class PYSAMSolarPlantPerformanceModelConfig(BaseConfig):
    """Configuration class for design parameters of the solar pv plant.
        PYSAMSolarPlantPerformanceModel which uses the Pvwattsv8 module
        available in PySAM. PySAM documentation can be found
        `here <https://nrel-pysam.readthedocs.io/en/main/modules/Pvwattsv8.html#pvwattsv8>`__


    Attributes:
        pv_capacity_kWdc (float): Required, DC system capacity in kW-dc.
        dc_ac_ratio (float | None): Also known as inverter loading ratio, ratio of max DC
            output of PV to max AC output of inverter. If None, then uses the default
            value associated with config_name.
        create_model_from (str):
            - 'default': instantiate Pvwattsv8 model from the default config 'config_name'
            - 'new': instantiate new Pvwattsv8 model (default). Requires pysam_options.
        config_name (str,optional): PySAM.Pvwattsv8 configuration name for non-hybrid PV systems.
            Defaults to 'PVWattsSingleOwner'. Only used if create_model_from='default'.
        tilt (float | None): Panel tilt angle in the range (0.0, 90.0).
            If None, then uses the default value associated with config_name if create_model_from
            is 'default' unless tilt_angle_setting is either set to 'lat' or 'lat-func'.
        tilt_angle_setting (str): setting for calculating tilt angle, defaults to 'input'
            - 'input': set 'tilt_angle' as an openmdao input and use value specified in ``tilt``.
            - 'lat-func': optimal tilt angle based on the latitude.
            - 'lat': tilt angle equal to the latitude of the solar resource.
        azimuth (float | None): Panel azimuth angle in the range (-360.0, 360.0).
            If None, then uses the default value associated with config_name if create_model_from
            is 'default' unless azimuth_angle_setting is either set to 'lat-func'.
        azimuth_angle_setting (str):
            - 'lat-func': calculate azimuth angle based on site latitude
            - 'input': set 'azimuth_angle' as an openmdao input and use value from inputs
        pysam_options (dict, optional): dictionary of Pvwatts input parameters with
            top-level keys corresponding to the different Pvwattsv8 variable groups.
            (please refer to Pvwattsv8 documentation
            `here <https://nrel-pysam.readthedocs.io/en/main/modules/Pvwattsv8.html>`__
            )

    See :class:`PYSAMSolarPlantPerformanceModel` and
    :doc:`/technology_models/pvwattsv8_solar_pv`.
    """

    pv_capacity_kWdc: float = field()

    dc_ac_ratio: float = field(
        default=None, validator=validators.optional((validators.ge(0), validators.le(2)))
    )  # default value depends on config

    create_model_from: str = field(
        default="new",
        validator=validators.in_(["default", "new"]),
        converter=(str.strip, str.lower),
    )

    tilt: float = field(
        default=None, validator=validators.optional((validators.ge(0), validators.le(90)))
    )

    tilt_angle_setting: str = field(
        default="input",
        validator=validators.in_(["lat-func", "lat", "input"]),
        converter=(str.strip, str.lower),
    )

    azimuth: float = field(
        default=None, validator=validators.optional((validators.ge(-360.0), validators.le(360.0)))
    )

    azimuth_angle_setting: str = field(
        default="lat-func",
        validator=validators.in_(["lat-func", "input"]),
        converter=(str.strip, str.lower),
    )

    config_name: str = field(
        default="PVWattsSingleOwner",
        validator=validators.in_(
            [
                "PVWattsCommercial",
                "PVWattsCommunitySolar",
                "PVWattsHostDeveloper",
                "PVWattsMerchantPlant",
                "PVWattsNone",
                "PVWattsResidential",
                "PVWattsSaleLeaseback",
                "PVWattsSingleOwner",
                "PVWattsThirdParty",
                "PVWattsAllEquityPartnershipFlip",
            ]
        ),
    )

    pysam_options: dict = field(default={})

    def __attrs_post_init__(self):
        if self.create_model_from == "new" and not bool(self.pysam_options):
            msg = (
                "To create a new Pvwattsv8 object, please provide a dictionary "
                "of Pvwattsv8 design variables for the 'pysam_options' key."
            )
            raise ValueError(msg)

        self.check_pysam_options()

        if self.azimuth_angle_setting == "input" and self.azimuth is None:
            msg = (
                "If using an `azimuth_angle_setting` of 'input', it is suggested to "
                "provide a value for `azimuth`. To calculate the azimuth angle based "
                "on the site latitude, set `azimuth_angle_setting` to 'lat-func'."
            )
            warnings.warn(msg, UserWarning, stacklevel=3)

    def check_pysam_options(self):
        """Check PySAM option groups and reject user-supplied system capacity.

        Raises:
            ValueError: If option groups are invalid or system capacity is provided.
        """

        valid_groups = [
            "SolarResource",
            "Lifetime",
            "SystemDesign",
            "Shading",
            "AdjustmentFactors",
            "SpectralCorrection",
            "HybridCosts",
        ]
        if bool(self.pysam_options):
            invalid_groups = [k for k in self.pysam_options if k not in valid_groups]
            if len(invalid_groups) > 0:
                msg = (
                    f"Invalid group(s) found in pysam_options: {invalid_groups}. "
                    f"Valid groups are: {valid_groups}."
                )
                raise ValueError(msg)
            if self.pysam_options.get("SystemDesign", {}).get("system_capacity", None) is not None:
                msg = (
                    "Please do not specify system_capacity in the pysam_options dictionary. "
                    "The solar-PV capacity (in kW-dc) should be set with the 'pv_capacity_kWdc' "
                    "performance parameter."
                )
                raise ValueError(msg)
        return

    def create_input_dict(self):
        """Create dictionary of inputs to over-write the default values
            associated with the specified PVWatts configuration.

        Returns:
           dict: dictionary of SystemDesign and SolarResource parameters from user-input.
        """

        full_dict = self.as_dict()
        design_cols = ["dc_ac_ratio", "tilt", "azimuth"]
        design_dict = {k: v for k, v in full_dict.items() if k in design_cols and v is not None}
        return {"SystemDesign": design_dict}


@register
class PYSAMSolarPlantPerformanceModel(SolarPerformanceBaseClass):
    """
    An OpenMDAO component that wraps a SolarPlant model.
    It takes solar parameters as input and outputs power generation data.

    See :class:`PYSAMSolarPlantPerformanceModelConfig` and
    :doc:`/technology_models/pvwattsv8_solar_pv`.
    """

    _time_step_bounds = (
        900,
        14400,
    )  # (min, max) time step lengths (in seconds) compatible with this model
    # (min, max) permitted simulation duration in years
    _simulation_duration_bounds = (0.0, float("inf"))

    _is_steppable = True

    def setup(self):
        super().setup()

        self.config = PYSAMSolarPlantPerformanceModelConfig.from_dict(
            merge_shared_inputs(self.options["tech_config"]["model_inputs"], "performance"),
            strict=True,
            additional_cls_name=self.__class__.__name__,
        )
        self.add_input(
            "system_capacity_DC",
            val=self.config.pv_capacity_kWdc,
            units="kW",
            desc="PV rated capacity in DC",
        )
        self.add_input(
            "dc_ac_ratio",
            val=self.config.dc_ac_ratio,
            units="unitless",
            desc="Ratio of DC to AC capacity",
        )

        self.add_output("system_capacity_AC", val=0.0, units="kW", desc="PV rated capacity in AC")

        design_dict = self.config.create_input_dict()

        # unless user-specified, don't run a lifetime simulation
        design_dict["Lifetime"] = {"system_use_lifetime_output": 0}

        # update design_dict if user provides non-empty design information
        if bool(self.config.pysam_options):
            check_pysam_input_params(design_dict, self.config.pysam_options)

            for group, group_parameters in self.config.pysam_options.items():
                if group in design_dict:
                    design_dict[group].update(group_parameters)
                else:
                    design_dict.update({group: group_parameters})

        check_pysam_lifetime_options(design_dict, self.plant_life, "dc_degradation")

        self.design_dict = design_dict

        # Unset input angles use the configured default model as their fallback
        needs_default_angle = self.config.create_model_from == "default" and (
            (self.config.tilt_angle_setting == "input" and self.config.tilt is None)
            or (self.config.azimuth_angle_setting == "input" and self.config.azimuth is None)
        )
        system_model = None
        if needs_default_angle:
            system_model = Pvwatts.default(self.config.config_name)
            # Apply user options before reading the configured angle defaults
            system_model.assign(design_dict)

        # Flag to avoid unnecessary re-calculation of PySAM model
        self._PYSAM_model_has_been_executed = False

        if self.config.tilt_angle_setting == "input":
            tilt = self.get_initial_angle_value("tilt", system_model)
            self.add_input(
                "tilt_angle",
                val=tilt,
                units="deg",
                desc="Solar panel tilt angle in degrees",
            )

        if self.config.azimuth_angle_setting == "input":
            azimuth = self.get_initial_angle_value("azimuth", system_model)
            self.add_input(
                "azimuth_angle",
                val=azimuth,
                units="deg",
                desc="Solar panel azimuth angle in degrees",
            )

    def get_initial_angle_value(self, angle_name: str, system_model):
        """Get the initial value to use for 'angle_name', based on either:

        - the user-input value at the top-level of the config (i.e., `config.angle_name`)
        - the user-input value in `config.pysam_options['SystemDesign'][angle_name]`
        - the value from a default model configuration
        - or a generic default value (0 for tilt, 180 for azimuth)

        Args:
            angle_name (str): Either 'tilt' or azimuth'
            system_model (PvWattsv8): PvWattsv8 object

        Raises:
            ValueError: if angle_name is not 'tilt' or 'azimuth'

        Returns:
           float: Initial value to use for the 'angle_name' input when it's defined in `setup()`
        """
        if angle_name not in ["tilt", "azimuth"]:
            msg = (
                "This method can only be used for an `angle_name` "
                f"of 'tilt' or 'azimuth' (not {angle_name})"
            )
            raise ValueError(msg)
        if getattr(self.config, f"{angle_name}_angle_setting") != "input":
            msg = f"This method should only be called if '{angle_name}_angle_setting' is 'input'"
            warnings.warn(msg, UserWarning, stacklevel=3)

        default_vals = {
            "tilt": 0,
            "azimuth": 180.0,
        }

        if (angle_val := getattr(self.config, angle_name)) is not None:
            # Return user-specified tilt or azimuth
            return angle_val

        # If using a default PySAM model, get tilt or azimuth from model if not specified
        if self.config.create_model_from == "default":
            # Return the default tilt or azimuth from the system model
            return system_model.value(angle_name)

        # If creating a new PySAM model, get tilt or azimuth from pysam_options or default value
        if self.config.create_model_from == "new":
            # Return tilt or azimuth from pysam_options if provided, else use default value
            return self.config.pysam_options.get("SystemDesign", {}).get(
                angle_name, default_vals[angle_name]
            )

    def calc_tilt_angle(self, latitude):
        """
        Calculates the tilt angle of the PV panel based on the tilt option described by
        config.tilt_angle_setting. This should only be used if `tilt_angle_setting`
        is not 'input'.

        Returns:
            float: tilt angle of the PV panel in degrees.
        """

        if self.config.tilt_angle_setting == "input":
            msg = "Tilt angle should not be calculated when 'tilt_angle_setting' in input."
            raise ValueError(msg)
        # Use absolute value of latitude for tilt calculations
        # to support southern hemisphere (negative) latitudes
        abs_latitude = abs(latitude)

        # If tilt angle function is 'lat', use the latitude as the tilt
        if self.config.tilt_angle_setting == "lat":
            return abs_latitude

        # If tilt angle function is 'lat-func', use empirical formulas based on latitude
        if self.config.tilt_angle_setting == "lat-func":
            if abs_latitude <= 25:
                # For latitudes <= 25, use 0.87 * latitude
                return abs_latitude * 0.87
            if 25 < abs_latitude <= 50:
                # For latitudes between 25 and 50, use 0.76 * latitude + 3.1
                return (abs_latitude * 0.76) + 3.1
            # For latitudes > 50, use latitude directly
            return abs_latitude

    def calc_azimuth_angle(self, latitude):
        """
        Calculates the azimuth angle of the PV panel based on the site latitude and user inputs.
        If a user specifies the azimuth angle in `config.pysam_options.SystemDesign.azimuth`,
        that value will be returned. If the user-specified azimuth angle seems incorrect based on
        the site latitude, a UserWarning will be raised. If the user does not specify the azimuth
        angle explicitly, then the azimuth angle will be returned as:

        - 180 degrees (south-facing) if the site is in the northern hemisphere (latitude>=0)
        - 0 degrees (north-facing) if the site is in the southern hemisphere (latitude<0)

        Args:
            latitude (float): latitude of the site in degrees.

        Returns:
            float: azimuth angle of the solar panels in degrees.
        """

        if self.config.azimuth_angle_setting == "input":
            msg = "Azimuth angle should not be calculated when 'azimuth_angle_setting' in input."
            raise ValueError(msg)

        if self.config.azimuth is not None:
            azimuth = self.config.azimuth
        else:
            azimuth = self.config.pysam_options.get("SystemDesign", {}).get("azimuth", None)

        if azimuth is not None:
            # User did explicitly define azimuth angle
            if latitude < 0.0 and float(azimuth) == 180.0:
                # Southern hemisphere with south-facing azimuth angle
                msg = (
                    f"Site is located in southern hemisphere (latitude of {latitude}) "
                    f"and solar-PV azimuth angle is set to {azimuth} degrees. For sites in the "
                    "southern hemisphere, it is recommended to use an north-facing azimuth angle "
                    "of 0 degrees. Solar-PV generation may be lower than expected. "
                )
                warnings.warn(msg, UserWarning, stacklevel=3)
            if latitude > 0.0 and float(np.abs(azimuth)) == 0.0:
                # Northern hemisphere with north-facing azimuth angle
                msg = (
                    f"Site is located in northern hemisphere (latitude of {latitude}) "
                    f"and solar-PV azimuth angle is set to {azimuth} degrees. For sites in the "
                    "northern hemisphere, it is recommended to use an south-facing azimuth angle "
                    "of 180 degrees. Solar-PV generation may be lower than expected. "
                )
                warnings.warn(msg, UserWarning, stacklevel=3)

            return azimuth

        # User did not explicitly define azimuth angle
        if latitude <= 0.0:
            # North-facing for southern-hemisphere
            return 0.0
        return 180.0  # South-facing for northern hemisphere

    def format_resource_data(self, solar_resource_data):
        """Format solar resource data into the format required for the
        PySAM PvWattsv8 module. This method includes:

        1. Renaming solar resource data keys to the keynames
        expected by the PvWattsv8 modules
        2. Remove any solar resource data that PvWattsv8 does not use.

        Args:
            solar_resource_data (dict): solar resource data dictionary

        Returns:
            dict: PySAM formatted solar resource data
        """

        resource_name_mapper = {
            "elevation": "elev",
            "site_lat": "lat",
            "site_lon": "lon",
            "data_tz": "tz",
            "year": "year",
            "month": "month",
            "day": "day",
            "hour": "hour",
            "minute": "minute",
            "dni": "dn",
            "dhi": "df",
            "ghi": "gh",
            "wind_speed": "wspd",
            "temperature": "tdry",
            "wind_direction": "wdir",
            "pressure": "pres",
            "dew_point": "tdew",
            "relative_humidity": "rhum",
            "surface_albedo": "alb",
            "snow_depth": "snow",
        }

        reformatted_data = {}
        for old_key, values in solar_resource_data.items():
            if old_key in resource_name_mapper:
                new_key = resource_name_mapper[old_key]
                if not isinstance(values, float | int | str | bool):
                    reformatted_data.update({new_key: values.astype(float).tolist()})
                else:
                    reformatted_data.update({new_key: values})
        return reformatted_data

    def _compute_outputs(self, inputs, outputs):
        # Range object for the slice of the total simulation to run in this
        # compute call
        simulation_range = self._get_compute_time_range(inputs["timestep_index"])

        # assign outputs
        pv_capacity_kWdc = self.system_model.value("system_capacity")
        dc_ac_ratio = self.system_model.value("dc_ac_ratio")
        outputs["system_capacity_AC"] = pv_capacity_kWdc / dc_ac_ratio
        outputs["rated_electricity_production"] = outputs["system_capacity_AC"]
        if bool(self.design_dict.get("Lifetime", {}).get("system_use_lifetime_output", 0)):
            # using lifetime results
            # split the generation profile to have results per-year
            generation_per_year = np.split(np.array(self.system_model.Outputs.gen), self.plant_life)
            # sum the generation per-year
            aep_per_year = np.array(generation_per_year).sum(axis=1)
            # get the number of timesteps per year (should be the same for all years)
            n_timesteps_per_year = np.array([len(k) for k in generation_per_year])
            # output the first n_timesteps of the generation profile
            outputs["electricity_out"][simulation_range] = np.array(self.system_model.Outputs.gen)[
                : self.n_timesteps
            ][simulation_range.start : simulation_range.stop]
            # make production is the max production per-year
            max_production = (
                outputs["rated_electricity_production"] * n_timesteps_per_year * (self.dt / 3600)
            )
            outputs["annual_electricity_produced"] = aep_per_year
            outputs["capacity_factor"] = outputs["annual_electricity_produced"] / max_production
            outputs["total_electricity_produced"] = outputs["electricity_out"].sum() * (
                self.dt / 3600
            )

        else:
            # Use PySAM's annual output for a one-year simulation; otherwise project
            # per-year capacity factors from the complete simulated profile.
            seconds_per_year = 31_536_000  # 8760 h/year * 3600 s/h
            rated_production = outputs["rated_electricity_production"][0]
            outputs["electricity_out"][simulation_range] = self.system_model.Outputs.gen[
                simulation_range.start : simulation_range.stop
            ]  # kW-AC
            outputs["total_electricity_produced"] = outputs["electricity_out"].sum() * (
                self.dt / 3600
            )
            if abs(self.fraction_of_year_simulated - 1.0) < (self.dt / 2) / seconds_per_year:
                max_production = rated_production * self.n_timesteps * (self.dt / 3600)
                outputs["capacity_factor"] = outputs["total_electricity_produced"] / max_production
                outputs["annual_electricity_produced"] = self.system_model.value("ac_annual")
            else:
                capacity_factor, replacement_schedule = (
                    self.calculate_annual_cf_and_replacement_schedule(
                        performance_timeseries=outputs["electricity_out"],
                        rated_performance=rated_production,
                        state_of_health_timeseries=None,
                        eol_soh=None,
                    )
                )
                outputs["capacity_factor"] = capacity_factor
                outputs["replacement_schedule"] = replacement_schedule
                # per-year annual production is the per-year capacity factor at full-year output
                outputs["annual_electricity_produced"] = capacity_factor * rated_production * 8760

        # Apply curtailment based on set_point
        self.apply_curtailment(inputs, outputs)

    def compute(self, inputs, outputs, discrete_inputs, discrete_outputs):
        if inputs["system_capacity_DC"][0] <= 0:
            outputs["electricity_out"] = np.zeros(self.n_timesteps)
            outputs["system_capacity_AC"] = 0.0
            outputs["rated_electricity_production"] = 0.0
            outputs["total_electricity_produced"] = 0.0
            outputs["annual_electricity_produced"] = 0.0
            outputs["capacity_factor"] = 0.0
            self.apply_curtailment(inputs, outputs)
            return

        simulation_range = self._get_compute_time_range(inputs["timestep_index"])

        if (not self._PYSAM_model_has_been_executed) and (simulation_range.start == 0):
            # PYSAM model setup and execution should only be done at the start of the simulation.

            if self.config.create_model_from == "default":
                self.system_model = Pvwatts.default(self.config.config_name)
            elif self.config.create_model_from == "new":
                self.system_model = Pvwatts.new(self.config.config_name)

            self.system_model.assign(self.design_dict)

            if "tilt_angle" in inputs:
                tilt_angle = inputs["tilt_angle"][0]
            else:
                # calculate the tilt angle based on site latitude (use 0 if site
                # latitude is not input)
                tilt = self.calc_tilt_angle(
                    discrete_inputs["solar_resource_data"].get("site_lat", 0)
                )
                # over-write the tilt angle if it was specified in the design dict
                tilt_angle = self.design_dict.get("SystemDesign", {}).get("tilt", tilt)
            # assign the tilt angle
            self.system_model.value("tilt", tilt_angle)

            if "azimuth_angle" in inputs:
                azimuth = inputs["azimuth_angle"][0]
            else:
                # calculate the azimuth angle based on site latitude or get user input azimuth angle
                azimuth = self.calc_azimuth_angle(
                    discrete_inputs["solar_resource_data"].get("site_lat", 0)
                )

            # assign the azimuth angle
            self.system_model.value("azimuth", azimuth)

            # assign the dc_ac_ratio
            self.system_model.value("dc_ac_ratio", inputs["dc_ac_ratio"][0])

            # set the system capacity
            self.system_model.value("system_capacity", inputs["system_capacity_DC"][0])

            solar_resource_data = discrete_inputs["solar_resource_data"]
            # format solar resource data into the necessary format for PySAM
            solar_resource = self.format_resource_data(solar_resource_data)
            self.system_model.value("solar_resource_data", solar_resource)

            # run the model
            self.system_model.execute(0)

            self._PYSAM_model_has_been_executed = True

        # Re-set model execution flag at the end of the simulation
        if simulation_range.stop >= self.n_timesteps:
            self._PYSAM_model_has_been_executed = False

        self._compute_outputs(inputs, outputs)
