import math

import PySAM.MhkCosts as MhkCost
from attrs import field, define, validators

from h2integrate.core.utilities import merge_shared_inputs
from h2integrate.core.model_baseclass import CostModelBaseClass, CostModelBaseConfig
from h2integrate.core.supported_models import register


@define(kw_only=True)
class PySAMMarineCostConfig(CostModelBaseConfig):
    """Configuration class for the PySAMMarineCostModel.

    Attributes:
        device_rating_kw (float): Rated power of the MHK device [kW]
        num_devices (int): Number of MHK tidal devices in the system
        reference_model_number (int): Reference model number from the
            Department of Energy Reference Model Project
            (1, 2, 3, 5 or 6).
        water_depth (float): Water depth in meters.
        distance_to_shore (float): Distance to shore in meters.
        number_rows (int): Number of rows in the device layout.
        device_spacing (float): Spacing between devices in a row in meters.
        row_spacing (float): Spacing between rows in meters.
        cable_system_overbuild: Cable system overbuild percentage.
        pysam_cost_options (dict, optional): dictionary of MhkCosts input parameters with
            top-level keys corresponding to the different MhkCosts variable groups.
            (please refer to MhkCosts documentation
            `here <https://nrel-pysam.readthedocs.io/en/main/modules/MhkCosts.html>`__
            )
        cost_year (int): Dollar year for the PySAM cost output; currently fixed at 2022.

    See :class:`PySAMMarineCostModel` and :doc:`/technology_models/marine_hydrokinetic`.

        Note:
        More information about the reference models and their
        associated costs can be found in the
        [Reference Model Project](https://energy.sandia.gov/programs/renewable-energy/water-power/projects/reference-model-project-rmp/)

        The supported reference models in this cost model are:
            - Reference Model 1: Tidal Current Turbine
            - Reference Model 2: River Current Turbine
            - Reference Model 3: Wave Point Absorber
            - Reference Model 5: Oscillating Surge Flap
            - Reference Model 6: Oscillating Water Column

        Additional MHK cost model information can be found
        through the [System Advisor Model](https://sam.nlr.gov/)
    """

    device_rating_kw: float = field(validator=validators.gt(0))
    num_devices: int = field(validator=validators.gt(0))
    reference_model_number: int = field(validator=validators.in_([1, 2, 3, 5, 6]))
    water_depth: float = field(validator=validators.gt(0))
    distance_to_shore: float = field(validator=validators.gt(0))
    number_rows: int = field(validator=validators.gt(0))
    device_spacing: float = field(validator=validators.gt(0))
    row_spacing: float = field(validator=validators.gt(0))
    cable_system_overbuild: float = field(validator=(validators.ge(0), validators.le(100)))
    pysam_cost_options: dict = field(default={})
    cost_year: int = field(
        default=2022, converter=int, validator=validators.in_([2022])
    )  # TODO update based on feedback from SAM team

    def __attrs_post_init__(self):
        # if pysam_cost_options is not an empty dictionary
        if not self.pysam_cost_options:
            self.check_pysam_cost_options()

    def check_pysam_cost_options(self):
        """Checks that top-level keys of pysam_cost_options dictionary are valid and that
        system capacity is not given in pysam_cost_options.

        Raises:
           ValueError: if top-level keys of pysam_cost_options are not valid.
           ValueError: if device_rated_power is provide in pysam_cost_options["MHKCosts"]
        """
        valid_groups = [
            "MHKCosts",
        ]
        if bool(self.pysam_cost_options):
            invalid_groups = [k for k in self.pysam_cost_options if k not in valid_groups]
            if len(invalid_groups) > 0:
                msg = (
                    f"Invalid group(s) found in pysam_cost_options: {invalid_groups}. "
                    f"Valid groups are: {valid_groups}."
                )
                raise ValueError(msg)

            if (
                self.pysam_cost_options.get("MHKCosts", {}).get("device_rated_power", None)
                is not None
            ):
                msg = (
                    "Please do not specify device_rated_power in the pysam_cost_options "
                    "dictionary. The device rated power should be set with the "
                    "'device_rating' in the cost parameter."
                )
                raise ValueError(msg)
        return

    def create_input_dict(self):
        """Create dictionary of inputs to over-write the default values
            associated with the specified MHKCosts configuration.

        Returns:
           dict: dictionary of MHKCosts group parameters from user-input.
        """
        design_dict = {
            "MHKCosts": {
                "device_rated_power": self.device_rating_kw,
            },
        }

        # check if custom cost values are input
        cost_keys_map = [
            "structural_assembly_cost",
            "power_takeoff_system_cost",
            "mooring_found_substruc_cost",
            "development_cost",
            "eng_and_mgmt_cost",
            "assembly_and_install_cost",
            "other_infrastructure_cost",
            "plant_commissioning_cost",
            "site_access_port_staging_cost",
            "project_contingency_cost",
            "insurance_during_construction_cost",
            "reserve_accounts_cost",
            "other_financial_cost",
            "operations_cost",
            "maintenance_cost",
        ]

        for key in cost_keys_map:
            design_dict["MHKCosts"][f"{key}_method"] = 2  # used modeled values
            design_dict["MHKCosts"][f"{key}_input"] = 0
        design_dict["MHKCosts"]["elec_infras_cost_method"] = 2

        return design_dict


def _calculate_default_electrical_infrastructure_cost(
    config: PySAMMarineCostConfig, device_rating_kw: float, num_devices: float
) -> float:
    """Estimate electrical infrastructure cost using the MHK cost relationships from
    `PySAM v7 <https://github.com/NatLabRockies/ssc/blob/2025.4.7.r0.ssc.301/ssc/cmod_mhk_costs.cpp>`_.

    Args:
        config (dict-like): Cost-model configuration.
        device_rating_kw (float): Rated power per device in kW.
        num_devices (int): Number of devices in the system.

    Returns:
        float: Estimated electrical infrastructure cost in dollars.
    """
    devices_per_row = num_devices / config.number_rows

    # Inter-array cable length, m
    # The total length of cable used within the array of devices
    inter_array_length = (devices_per_row - 1) * (
        config.device_spacing * config.number_rows
    ) + config.row_spacing * (config.number_rows - 1)

    # Export cable length, m
    # The length of cable between the array and onshore grid connection point
    export_length = (config.water_depth + config.distance_to_shore) * (
        1 + config.cable_system_overbuild / 100
    )
    # Riser cable length, m
    # The length of cable from the seabed to the water surface that
    # connects the floating device to the seabed cabling.
    # Applies only to floating array
    riser_length = (
        1.5 * config.water_depth * num_devices * (1 + config.cable_system_overbuild / 100)
    )
    system_capacity_mw = device_rating_kw * num_devices / 1000
    array_cable_cost = (
        4.40 * (device_rating_kw * devices_per_row / 1000) + 162.81
    ) * inter_array_length + (4.40 * (device_rating_kw / 1000) + 162.81) * riser_length
    export_cable_cost = (4.40 * system_capacity_mw + 162.81) * export_length
    onshore_substation_cost = 75000.0 * system_capacity_mw
    offshore_substation_cost = 100000.0 * system_capacity_mw
    other_electrical_infrastructure_cost = 47966.16 * system_capacity_mw + 665841.0

    return (
        array_cable_cost
        + export_cable_cost
        + onshore_substation_cost
        + offshore_substation_cost
        + other_electrical_infrastructure_cost
    )


@register
class PySAMMarineCostModel(CostModelBaseClass):
    """An OpenMDAO component for calculating the costs associated
    with Marine Hydrokinetic (MHK) energy systems.

    The class initializes and configures cost calculations for MHK systems.
        It uses the PySAM library for cost modeling which is based on industry
        input as well as the Department of Energy
        [Reference Model Project](https://energy.sandia.gov/programs/renewable-energy/water-power/projects/reference-model-project-rmp/).
        Additional MHK cost model information can be found
        through the [System Advisor Model](https://sam.nlr.gov/).

    See :class:`PySAMMarineCostConfig` and :doc:`/technology_models/marine_hydrokinetic`.

    Note:
        The supported reference models in this cost model are:
            - Reference Model 1: Tidal Current Turbine
            - Reference Model 2: River Current Turbine
            - Reference Model 3: Wave Point Absorber
            - Reference Model 5: Oscillating Surge Flap
            - Reference Model 6: Oscillating Water Column

    """

    _time_step_bounds = (
        3600,
        3600,
    )  # (min, max) time step lengths (in seconds) compatible with this model

    def setup(self):
        self.config = PySAMMarineCostConfig.from_dict(
            merge_shared_inputs(self.options["tech_config"]["model_inputs"], "cost"),
            additional_cls_name=self.__class__.__name__,
        )
        super().setup()

        self.add_input(
            "device_rating",
            val=self.config.device_rating_kw,
            units="kW",
            desc="Rated power of the MHK device",
        )

        self.add_input(
            "num_devices",
            val=self.config.num_devices,
            units="unitless",
            desc="Number of MHK devices in the system",
        )

        self.cost_model = MhkCost.new()

        design_dict = self.config.create_input_dict()
        if bool(self.config.pysam_cost_options):
            for group, group_parameters in self.config.pysam_cost_options.items():
                if group in design_dict:
                    design_dict[group].update(group_parameters)
                else:
                    design_dict.update({group: group_parameters})
        self.cost_model.assign(design_dict)

    def _get_electrical_infrastructure_cost(
        self, device_rating_kw: float, num_devices: float
    ) -> float:
        """Calculate the electrical infrastructure cost and assign to the cost model.
        The electricial infrastructure cost is not output by the MhkCosts model in PySAM.
        This method calculates the electrical infrastructure cost as shown in the version 8
        `Source code <https://github.com/natlabrockies/ssc/blob/develop/ssc/cmod_mhk_costs.cpp>`_.

        Args:
            device_rating_kw (float): Rated power per device in kW.
            num_devices (int): Number of devices in the system.

        Returns:
            float: Electrical infrastructure cost in dollars.
        """
        cost_options = self.config.pysam_cost_options.get("MHKCosts", {})

        method = int(cost_options.get("elec_infras_cost_method", 2))

        if method == 2:
            # elec_infras_cost_modeled is used if the method is 2
            modeled_cost = cost_options.get("elec_infras_cost_modeled")
            if modeled_cost is None:
                # calculate with v7 equations
                modeled_cost = _calculate_default_electrical_infrastructure_cost(
                    self.config, device_rating_kw, num_devices
                )
            # below line is unnecessary for PySAM calcs
            self.cost_model.value("elec_infras_cost_modeled", modeled_cost)
            return modeled_cost

        cost_input = cost_options.get("elec_infras_cost_input")
        system_capacity_kw = device_rating_kw * num_devices

        if method in [0, 1, 4] and cost_input is None:
            # elec_infras_cost_input is used if the method is 0/1/4
            raise ValueError(f"elec_infras_cost_input is required when the method is {method}.")

        if method == 0:
            return cost_input * system_capacity_kw
        if method == 1:
            return cost_input
        if method == 3:
            # elec_infras_cost_total is used if the method is 3
            cost_total = cost_options.get("elec_infras_cost_total")
            if cost_total is None:
                raise ValueError("elec_infras_cost_total is required when the method is 3.")
            return cost_total
        if method == 4:
            r_value = cost_options.get("elec_infras_cost_rvalue")
            if r_value is None or not 0 <= r_value < 1:
                # elec_infras_cost_rvalue is required if method is 4
                raise ValueError("elec_infras_cost_rvalue must be in the range [0, 1).")
            return cost_input * -math.log1p(-r_value) / math.log(2)

        raise ValueError(f"Unsupported elec_infras_cost_method: {method}")

    def compute(self, inputs, outputs, discrete_inputs, discrete_outputs):
        # Assign
        number_devices = inputs["num_devices"][0]
        device_rating = inputs["device_rating"][0]
        self.cost_model.value("device_rated_power", device_rating)
        self.cost_model.value("system_capacity", device_rating * number_devices)

        if number_devices < self.config.number_rows:
            raise Exception("number_of_rows exceeds num_devices")
        else:
            if (number_devices / self.config.number_rows).is_integer():
                self.cost_model.value("devices_per_row", number_devices / self.config.number_rows)
            else:
                raise Exception(
                    "Layout must be square or rectangular. Modify 'number_rows' or 'num_devices'."
                )

        electrical_infrastructure_cost = self._get_electrical_infrastructure_cost(
            device_rating, number_devices
        )

        # Assign type of MHK device
        ref_model_num = f"RM{self.config.reference_model_number}"
        self.cost_model.value("lib_wave_device", ref_model_num)
        if ref_model_num == "RM3" or ref_model_num == "RM5" or ref_model_num == "RM6":
            self.cost_model.value("marine_energy_tech", 0)  # Wave
            self.cost_model.value("lib_wave_device", ref_model_num)
        elif ref_model_num == "RM1" or ref_model_num == "RM2":
            self.cost_model.value("marine_energy_tech", 1)  # Tidal
            self.cost_model.value("lib_tidal_device", ref_model_num)
        else:
            self.cost_model.value("marine_energy_tech", 0)  # Generic
        self.cost_model.value("library_or_input_wec", 0)

        self.cost_model.execute(1)

        cost_dict = self.cost_model.Outputs.export()

        capex = (
            cost_dict["structural_assembly_cost"]
            + cost_dict["power_takeoff_system_cost"]
            + cost_dict["mooring_found_substruc_cost"]
        )
        bos = (
            cost_dict["development_cost"]
            + cost_dict["eng_and_mgmt_cost"]
            + cost_dict["plant_commissioning_cost"]
            + cost_dict["site_access_port_staging_cost"]
            + cost_dict["assembly_and_install_cost"]
            + cost_dict["other_infrastructure_cost"]
        )
        elec_infrastruc_costs = electrical_infrastructure_cost
        financial = (
            cost_dict["project_contingency_cost"]
            + cost_dict["insurance_during_construction_cost"]
            + cost_dict["reserve_accounts_cost"]
        )

        total_installed_cost = capex + bos + elec_infrastruc_costs + financial

        outputs["CapEx"] = total_installed_cost

        opex = cost_dict["maintenance_cost"] + cost_dict["operations_cost"]

        outputs["OpEx"] = opex
