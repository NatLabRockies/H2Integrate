from attrs import field, define, validators
from numpy import inf
from openmdao.utils import units

from h2integrate.core.utilities import merge_shared_inputs
from h2integrate.core.model_baseclass import CostModelBaseClass, CostModelBaseConfig
from h2integrate.core.supported_models import register


@define(kw_only=True)
class ATBBatteryCostConfig(CostModelBaseConfig):
    """Configuration class for the ATBBatteryCostModel with costs based on storage
    capacity and charge rate. More information on ATB methodology and representative
    battery technologies can be found
    `here <https://atb.nlr.gov/electricity/2024/utility-scale_battery_storage>`_
    Reference cost values can be found on the `Utility-Scale Battery Storage`,
    `Commercial Battery Storage`, and `Residential Battery Storage` sheets of the
    `NLR ATB workbook <https://atb.nlr.gov/electricity/2024/data>`_.

    Attributes:
        energy_capex (float|int): battery energy capital cost in $/kWh
        power_capex (float|int): battery power capital cost in $/kW
        opex_fraction (float): annual operating cost as a fraction of the total system cost.
        cost_year (int): dollar year corresponding to input costs
        max_capacity (float): Maximum storage capacity of the battery (in non-rate units,
            e.g., "kW*h" if `commodity_rate_units` is "kW").
        max_charge_rate (float): Maximum rate at which the battery can be charged (in units
            per time step, e.g., "kW/time step").
        commodity_rate_units (str): Units of the electricity resource used to define the
            max_capacity and max_charge_rate. Must have a base of Watts ('W').
        commodity_amount_units (str | None, optional): Units of the commodity as an amount
            (i.e., kW*h or kg). If not provided, defaults to commodity_rate_units*h.

    See :class:`ATBBatteryCostModel` and :doc:`/storage/storage_models_index`.
    """

    energy_capex: float | int = field(validator=validators.ge(0))
    power_capex: float | int = field(validator=validators.ge(0))
    opex_fraction: float = field(validator=(validators.ge(0), validators.le(1)))
    max_capacity: float = field()
    max_charge_rate: float = field()
    commodity_rate_units: str = field(validator=validators.in_(["W", "kW", "MW", "GW", "TW"]))
    commodity_amount_units: str = field(default=None)

    def __attrs_post_init__(self):
        if self.commodity_amount_units is None:
            self.commodity_amount_units = f"({self.commodity_rate_units})*h"


@register
class ATBBatteryCostModel(CostModelBaseClass):
    """This cost model is based on the equations in the "Utility-Scale Battery Storage"
    sheet in the ATB 2024 workbook.

    - Cell E29 has the equation for CapEx. Also found in the cells for the CapEx section.
    - Cell G121 (all the cells in the Fixed Operation and Maintenance Expenses
        section) include the equation to calculate fixed o&m costs.

    Total_CapEx = Energy_CapEx * Storage_Hours + Power_CapEx

    - Total_CapEx: Total System Cost (USD/kW)
    - Storage_Hours: Storage Duration (hr)
    - Energy_CapEx: Battery Energy Cost (USD/kWh)
    - Power_CapEx: Battery Power Cost (USD/kW)

    See :class:`ATBBatteryCostConfig` and :doc:`/storage/storage_models_index` for
    configuration, inputs, and outputs.
    """

    _time_step_bounds = (
        1e-6,
        inf,
    )  # (min, max) time step lengths (in seconds) compatible with this model. The ATB
    # cost model is time-step independent (it only uses storage capacity and charge
    # rate), so it accepts any sub-hourly-to-hourly time step.
    # (min, max) permitted simulation duration in years
    _simulation_duration_bounds = (0.0, float("inf"))

    def setup(self):
        self.config = ATBBatteryCostConfig.from_dict(
            merge_shared_inputs(self.options["tech_config"]["model_inputs"], "cost"),
            strict=False,
            additional_cls_name=self.__class__.__name__,
        )

        super().setup()

        self.add_input(
            "max_charge_rate",
            val=self.config.max_charge_rate,
            units=self.config.commodity_rate_units,
            desc="Battery charge/discharge rate",
        )
        self.add_input(
            "storage_capacity",
            val=self.config.max_capacity,
            units=self.config.commodity_amount_units,
            desc="Battery storage capacity",
        )
        self.add_input(
            "energy_capex",
            val=self.config.energy_capex,
            units="USD/(kW*h)",
            desc="Battery energy capex",
        )
        self.add_input(
            "power_capex",
            val=self.config.power_capex,
            units="USD/kW",
            desc="Battery power capex",
        )

    def compute(self, inputs, outputs, discrete_inputs, discrete_outputs):
        storage_duration_hrs = 0.0

        # convert the input capacity to units of kW*h
        max_capacity_kWh = units.convert_units(
            inputs["storage_capacity"], self.config.commodity_amount_units, "kW*h"
        )

        # convert the input charge rate to units of kW
        max_charge_rate_kW = units.convert_units(
            inputs["max_charge_rate"], self.config.commodity_rate_units, "kW"
        )

        if max_charge_rate_kW > 0:
            storage_duration_hrs = max_capacity_kWh / max_charge_rate_kW
        if max_charge_rate_kW < 0:
            msg = (
                f"max_charge_rate cannot be less than zero and has value of {max_charge_rate_kW} kW"
            )
            raise UserWarning(msg)
        # CapEx equation from Cell E29
        total_system_cost = (storage_duration_hrs * inputs["energy_capex"][0]) + inputs[
            "power_capex"
        ][0]
        capex = total_system_cost * max_charge_rate_kW
        # OpEx equation from cells in the Fixed Operation and Maintenance Expenses section
        opex = self.config.opex_fraction * capex
        outputs["CapEx"] = capex
        outputs["OpEx"] = opex
