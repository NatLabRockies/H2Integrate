from attrs import field, define, validators

from h2integrate.core.utilities import merge_shared_inputs
from h2integrate.core.model_baseclass import CostModelBaseClass, CostModelBaseConfig
from h2integrate.core.supported_models import register


@define(kw_only=True)
class ATBUtilityPVCostModelConfig(CostModelBaseConfig):
    """Configuration class for the ATBUtilityPVCostModel with costs based on AC capacity.
    Recommended to use with utility-scale PV models. More information on
    ATB methodology and representative utility-scale PV technologies can be found
    `here <https://atb.nlr.gov/electricity/2024/utility-scale_pv>`_
    Reference cost values can be found on the `Solar - Utility PV` sheet of the
    `NLR ATB workbook <https://atb.nlr.gov/electricity/2024/data>`_.

    Attributes:
        capex_per_kWac (float|int): capital cost of solar-PV system in $/kW-AC
        opex_per_kWac_per_year (float|int): annual operating cost of solar-PV
            system in $/kW-AC/year
        cost_year (int): dollar year corresponding to input costs

    See :class:`ATBUtilityPVCostModel` and :doc:`/technology_models/atb_costs_pv`.
    """

    capex_per_kWac: float | int = field(validator=validators.gt(0))
    opex_per_kWac_per_year: float | int = field(validator=validators.gt(0))


@register
class ATBUtilityPVCostModel(CostModelBaseClass):
    """Estimate utility PV costs from AC capacity.

    See :class:`ATBUtilityPVCostModelConfig` and :doc:`/technology_models/atb_costs_pv`.
    """

    _time_step_bounds = (
        900,
        14400,
    )  # (min, max) time step lengths (in seconds) compatible with this model
    # (min, max) permitted simulation duration in years
    _simulation_duration_bounds = (0.0, float("inf"))

    _is_steppable = True

    def setup(self):
        self.config = ATBUtilityPVCostModelConfig.from_dict(
            merge_shared_inputs(self.options["tech_config"]["model_inputs"], "cost"),
            additional_cls_name=self.__class__.__name__,
        )
        super().setup()

        self.add_input("system_capacity_AC", val=0.0, units="kW", desc="PV rated capacity in AC")
        self.add_input(
            "unit_capex_AC",
            val=self.config.capex_per_kWac,
            units="USD/kW",
            desc="Capital cost of solar-PV system",
        )
        self.add_input(
            "unit_opex_AC",
            val=self.config.opex_per_kWac_per_year,
            units="USD/kW/year",
            desc="Annual operating cost of solar-PV system",
        )

    def compute(self, inputs, outputs, discrete_inputs, discrete_outputs):
        capacity = inputs["system_capacity_AC"][0]
        capex = inputs["unit_capex_AC"][0] * capacity
        opex = inputs["unit_opex_AC"][0] * capacity
        outputs["CapEx"] = capex
        outputs["OpEx"] = opex
