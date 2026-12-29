import warnings
from collections.abc import Iterable

import numpy as np
from openmdao.utils.units import convert_units, simplify_unit

from h2integrate.finances.tools import _compute_rate_units
from h2integrate.tools.profast_tools import create_years_of_operation
from h2integrate.core.supported_models import register
from h2integrate.finances.profast_baseclass import ProFastBase


@register
class ProFastNPV(ProFastBase):
    """Calculates the Net Present Value (NPV) of a commodity using ProFAST.

    This component extends `ProFastBase` to compute the NPV based on the user-defined
    commodity and its sell price. The NPV output reflects the present value of future
    cash flows, given the financial configuration of the plant.

    See :class:`~h2integrate.finances.profast_baseclass.ProFastBase` and
    :doc:`/finance_models/ProFastNPV`.

    Attributes:
        output_txt (str): Label used for naming outputs based on commodity type.
        lco_units (str): Units for pricing inputs (USD/kg or USD/kWh, depending on commodity).

    Outputs:
        NPV_<commodity> (float): Net Present Value of the commodity in USD.

    Notes:
        If ``save_profast_config`` is True in the finance ``model_inputs``, the ProFAST config
        and the sell price profile passed to ``pf.cash_flow`` are written to a single .yaml file.
    """

    _simulation_duration_bounds = (0.0, float("inf"))

    def add_model_specific_outputs(self):
        """Define NPV output variable for the model.

        Creates an output variable named `NPV_<commodity>` in USD.

        Returns:
            None
        """
        self.add_output(
            f"NPV_{self.output_txt}",
            val=0.0,
            units="USD",
        )

        return

    def setup(self):
        """Set up inputs for the NPV calculation.

        Retrieves the commodity sell price and its units from the plant configuration
        and registers it as an input for the component. Calls the base `setup()` method
        to initialize other ProFAST inputs and outputs. The commodity sell price can be
        either a scalar value or a list with the same length as plant life.

        Raises:
            ValueError: If `commodity_sell_price` or `commodity_sell_price_units` is not
                provided in the configuration.

        Returns:
            None
        """
        model_inputs = self.options["plant_config"]["finance_parameters"]["model_inputs"]
        self.commodity_sell_price = model_inputs.get("commodity_sell_price", None)
        self.commodity_sell_price_units = model_inputs.get("commodity_sell_price_units", None)

        if self.commodity_sell_price_units is None:
            raise ValueError(
                "commodity_sell_price_units is missing as an input. "
                "ProFastNPV requires the user to specify the units of "
                "commodity_sell_price explicitly in "
                "plant_config['finance_parameters']['model_inputs']."
            )

        super().setup()

        if self.commodity_sell_price is None:
            raise ValueError("commodity_sell_price is missing as an input")

        if isinstance(self.commodity_sell_price, Iterable):
            if len(self.commodity_sell_price) != int(self.params.plant_life):
                raise ValueError(
                    f"`commodity_sell_price` has an invalid length of "
                    f"{len(self.commodity_sell_price)}. `commodity_sell_price`"
                    f"must be the same length as the plant life ({self.params.plant_life}) "
                    "or a single value."
                )

        self.add_input(
            f"sell_price_{self.output_txt}",
            val=self.commodity_sell_price,
            shape=int(self.params.plant_life),
            units=self.commodity_sell_price_units,
        )

        if self.profast_options.save_profast_results:
            msg = (
                "The 'ProFastNPV' model does not have saving results enabled. "
                "To save the ProFAST config, set 'save_profast_config' to True."
            )
            warnings.warn(msg, UserWarning, stacklevel=2)

    def compute(self, inputs, outputs):
        """Compute the NPV of the commodity using ProFAST cash flows.

        Args:
            inputs (dict): Model inputs, including `sell_price_<commodity>`.
            outputs (dict): Model outputs to populate with NPV results.

        Returns:
            None
        """
        io_meta_data = self.get_io_metadata()
        self.price_units = io_meta_data[f"sell_price_{self.output_txt}"]["units"]
        self.commodity_amount_units = simplify_unit(f"USD/({self.price_units})")

        # compute rate_units from the price
        rate_units_from_price = _compute_rate_units(
            self.commodity_sell_price_units, check_conversion=False
        )
        rate_units_capacity = io_meta_data[f"rated_{self.options['commodity_type']}_production"][
            "units"
        ]
        conversion_ratio = convert_units(1, rate_units_from_price, rate_units_capacity)

        non_pos_prod = inputs[f"rated_{self.options['commodity_type']}_production"][0] <= 0
        has_zero_cf = np.any(inputs["capacity_factor"] == 0.0)

        if non_pos_prod or has_zero_cf:
            # Has either zero rated production or zero capacity factor
            outputs[f"NPV_{self.output_txt}"] = -1e20
            bug_desc = "capacity" if non_pos_prod else "capacity factor"
            msg = (
                f"Commodity stream for finance group has a zero {bug_desc}. "
                "If you recieve this warning multiple times, there may be a problem "
                "with your setup. ProFAST is not being run on this iteration and the "
                f"NPV_{self.output_txt} is being set to default value of -1e20"
            )
            warnings.warn(msg, UserWarning)
            return
        # ensure that sell price units are compatible with the rate units
        if float(conversion_ratio) != 1.0:
            # convert rate units to units compatible with the price_units
            inputs_adjusted = dict(inputs.items())
            capacity_converted = convert_units(
                inputs[f"rated_{self.options['commodity_type']}_production"],
                rate_units_capacity,
                rate_units_from_price,
            )
            inputs_adjusted[f"rated_{self.options['commodity_type']}_production"] = (
                capacity_converted
            )
            pf = self.populate_profast(inputs_adjusted)
        else:
            pf = self.populate_profast(inputs)

        years_of_operation, operating_ratio = create_years_of_operation(
            self.params.plant_life,
            self.params.analysis_start_year,
            self.params.installation_time,
        )

        non_op_Nyears = int(years_of_operation[0]) - self.params.analysis_start_year + 1

        # ProFAST will calc revenue as sell_price*capacity_factor*capacity
        # Adjust the sell_price so that ProFAST calculates the correct revenue
        # weight the price by the capacity factor
        cf_weighted_sell_price = inputs["capacity_factor"] * inputs[f"sell_price_{self.output_txt}"]
        sell_price_weighted = self.weighted_array_adjustment(
            cf_weighted_sell_price, operating_ratio
        )
        cf = self.weighted_array_adjustment(inputs["capacity_factor"], operating_ratio)
        # unweight the sell-price
        sell_price = sell_price_weighted / cf
        # now, (cf*sell_price).sum() should equal cf_weighted_sell_price.sum()

        sell_profile = np.concatenate([np.zeros(non_op_Nyears), sell_price])

        # ProFAST will apply the commodity escalation to the price
        pf.vals["commodity"]["initial price"] = sell_profile

        outputs[f"NPV_{self.output_txt}"] = pf.cash_flow(price=sell_profile)

        if self.profast_options.save_profast_config:
            self.export_profast_config_to_file(pf)
