from pathlib import Path

import attrs
import numpy as np
import openmdao.api as om
from attrs import field, define, validators

from h2integrate.core.utilities import BaseConfig, attr_filter, attr_serializer
from h2integrate.finances.tools import check_plant_config_and_profast_params
from h2integrate.core.dict_utils import update_defaults
from h2integrate.core.file_utils import write_yaml, make_unique_case_name, dict_to_yaml_formatting
from h2integrate.tools.profast_tools import (
    convert_pf_to_dict,
    create_years_of_operation,
    create_and_populate_profast,
)
from h2integrate.core.model_baseclass import SkippableComputeMixin


# Mapping between user-facing finance parameters and ProFAST internal parameter names
finance_to_pf_param_mapper = {
    # "income tax rate": "total income tax rate",
    "debt equity ratio": "debt equity ratio of initial financing",
    "discount rate": "leverage after tax nominal discount rate",
    "plant life": "operating life",
    "sales tax rate": "sales tax",
    "cash onhand months": "cash onhand",
    "topc": "TOPC",
    "installation time": "installation months",
    "inflation rate": "general inflation rate",
}


def format_params_for_profast_config(param_dict):
    """Format a parameter dictionary for BasicProFASTParameterConfig.

    This function standardizes dictionary key names so that top-level keys
    use underscores instead of spaces, while nested dictionary keys use spaces.

    Args:
        param_dict (dict): Input dictionary of financing parameters.

    Returns:
        dict: Reformatted dictionary compatible with BasicProFASTParameterConfig.
    """
    param_dict_reformatted = {}
    for k, v in param_dict.items():
        k_new = k.replace(" ", "_")  # Standardize top-level keys
        if isinstance(v, dict):
            # Convert nested dictionary keys to use spaces
            v_new = {vk.replace("_", " "): vv for vk, vv in v.items()}
            param_dict_reformatted[k_new] = v_new
        else:
            param_dict_reformatted[k_new] = v
    return param_dict_reformatted


def check_parameter_inputs(finance_params, plant_config):
    """Validate and format financing parameter inputs for ProFAST.

    This function:
      1. Detects duplicated keys that differ only by spaces or underscores.
      2. Ensures that synonymous parameters (e.g., "installation time" and
         "installation months") do not have conflicting values.
      3. Reformats the parameters for compatibility with ProFAST.

    Args:
        finance_params (dict): Financing parameters provided by the user.
        plant_config (dict): Plant configuration dictionary.

    Raises:
        ValueError: If duplicated keys are input.
        ValueError: If two equivalent keys have different values.

    Returns:
        dict: Validated and reformatted financing parameters for ProFAST.
    """
    # make consistent formatting for keys
    fin_params = {k.replace("_", " "): v for k, v in finance_params.items()}

    # check for duplicated entries differing only by underscores/spaces
    # (ex. 'analysis_start_year' and 'analysis start year')
    if len(fin_params) != len(finance_params):
        finance_keys = [k.replace("_", " ") for k, v in finance_params.items()]
        fin_keys = list(fin_params.keys())
        duplicated_entries = [k for k in fin_keys if finance_keys.count(k) > 1]
        # NOTE: not an issue if both values are the same,
        # but better to inform users earlier on to prevent accidents
        err_info = "\n".join(
            f"{d}: both `{d}` and `{d.replace('_', '')}` map to {d}" for d in duplicated_entries
        )

        msg = f"Duplicate entries found in ProFastLCO params. Duplicated entries are: {err_info}"
        raise ValueError(msg)

    # Check for conflicts between nickname/realname pairs
    # check if duplicate entries were input, like "installation time" AND "installation months"
    for nickname, realname in finance_to_pf_param_mapper.items():
        has_nickname = any(k == nickname for k, v in fin_params.items())
        has_realname = any(k == realname for k, v in fin_params.items())
        # check for duplicate entries
        if has_nickname and has_realname:
            check_plant_config_and_profast_params(fin_params, fin_params, nickname, realname)

    # Validate consistency between plant life and operating life
    if "operating life" in fin_params:
        check_plant_config_and_profast_params(
            plant_config["plant"], fin_params, "plant_life", "operating life"
        )

    # Re-map ProFAST parameters back to finance-style keys if needed
    if any(k in list(finance_to_pf_param_mapper.values()) for k, v in fin_params.items()):
        pf_param_to_finance_mapper = {v: k for k, v in finance_to_pf_param_mapper.items()}
        pf_params = {}
        for k, v in fin_params.items():
            if k.replace("_", " ") in pf_param_to_finance_mapper:
                pf_params[pf_param_to_finance_mapper[k]] = v
            else:
                pf_params[k] = v
        fin_params = dict(pf_params.items())

    # Final format for ProFAST configuration
    fin_params = format_params_for_profast_config(fin_params)
    fin_params.update({"plant_life": plant_config["plant"]["plant_life"]})

    return fin_params


@define(kw_only=True)
class BasicProFASTParameterConfig(BaseConfig):
    """Configuration class for financial parameters used in ProFAST models.

    This class defines default financing parameters, including discount rate,
    tax structure, inflation, and cost categories. Values are validated using
    range and type constraints.

    Attributes:
        plant_life (int): operating life of plant in years
        analysis_start_year (int): calendar year to start financial analysis
        installation_time (int): time between `analysis_start_year` and operation start in months
        discount_rate (float): leverage after tax nominal discount rate
        debt_equity_ratio (float): debt to equity ratio of initial financing.
        property_tax_and_insurance (float): property tax and insurance
        total_income_tax_rate (float): income tax rate
        capital_gains_tax_rate (float): tax rate fraction on capital gains
        sales_tax_rate (float): sales tax fraction
        debt_interest_rate (float): interest rate on debt
        inflation_rate (float): escalation rate. Set to zero for a nominal analysis.
        cash_onhand_months (int): number of months with cash onhand.
        admin_expense (float): administrative expense as a fraction of sales
        non_depr_assets (float, optional): cost (in `$`) of nondepreciable assets, such as land.
            Defaults to 0.
        end_of_proj_sale_non_depr_assets (float, optional): cost (in `$`) of nondepreciable assets
            that are sold at the end of the project. Defaults to 0.
        tax_loss_carry_forward_years (int, optional): Defaults to 0.
        tax_losses_monetized (bool, optional): Defaults to True.
        sell_undepreciated_cap (bool, optional): Defaults to True.
        credit_card_fees (float, optional): credit card fees as a fraction.
        demand_rampup (float, optional): Defaults to 0.
        debt_type (str, optional): must be either "Revolving debt" or "One time loan".
            Defaults to "Revolving debt".
        loan_period_if_used (int, optional): Loan period in years.
            Only used if `debt_type` is "One time loan". Defaults to 0.
        commodity (dict, optional): Product sold by the model, including its name, unit, initial
            price, and price escalation.
        installation_cost  (dict, optional):
            - **value** (*float*): installation cost in USD. Defaults to 0.
            - **depr type** (*str*): either "Straight line" or "MACRS". Defaults to "Straight line"
            - **depr period** (*int*): depreciation period in years. Defaults to 4.
            - **depreciable** (*bool*): True if cost depreciates. Defaults to False.
        topc (dict, optional): Take-or-pay contract assumptions, including unit price, decay,
            sunset years, and supported utilization.
        annual_operating_incentive (dict, optional): Annual operating incentive amount and its
            decay, sunset, and taxability assumptions.
        incidental_revenue (dict, optional): Other annual revenue and its escalation rate.
        road_tax (dict, optional): Annual road tax expense and its escalation rate.
        labor (dict, optional): Annual labor expense, labor rate, and escalation rate.
        maintenance (dict, optional): Annual maintenance expense and its escalation rate.
        rent (dict, optional): Annual rent expense and its escalation rate.
        license_and_permit (dict, optional): License and permit expense and its escalation rate.
        one_time_cap_inct (dict, optional): One-time capital investment tax credit, including its
            amount and depreciation assumptions.
    """

    # --- Primary finance parameters ---
    plant_life: int = field(converter=int, validator=validators.ge(0))
    analysis_start_year: int = field(
        converter=int, validator=(validators.ge(1000), validators.le(4000))
    )
    installation_time: int = field(converter=int, validator=validators.ge(0))

    discount_rate: float = field(validator=(validators.ge(0), validators.le(1)))
    debt_equity_ratio: float = field(validator=validators.gt(0))
    property_tax_and_insurance: float = field(validator=(validators.ge(0), validators.le(1)))

    total_income_tax_rate: float = field(validator=(validators.ge(0), validators.le(1)))
    capital_gains_tax_rate: float = field(validator=(validators.ge(0), validators.le(1)))
    sales_tax_rate: float = field(validator=(validators.ge(0), validators.le(1)))
    debt_interest_rate: float = field(validator=(validators.ge(0), validators.le(1)))

    inflation_rate: float = field(validator=(validators.ge(0), validators.le(1)))

    cash_onhand_months: int = field(converter=int)  # int?

    admin_expense: float = field(validator=(validators.ge(0), validators.le(1)))

    # --- Optional parameters ---
    non_depr_assets: float = field(default=0.0, validator=validators.ge(0))
    end_of_proj_sale_non_depr_assets: float = field(default=0.0, validator=validators.ge(0))

    tax_loss_carry_forward_years: int = field(default=0, validator=validators.ge(0))
    tax_losses_monetized: bool = field(default=True)
    sell_undepreciated_cap: bool = field(default=True)

    credit_card_fees: float = field(default=0.0)
    demand_rampup: float = field(default=0.0, validator=validators.ge(0))

    # --- Debt configuration ---
    debt_type: str = field(
        default="Revolving debt", validator=validators.in_(["Revolving debt", "One time loan"])
    )
    loan_period_if_used: int = field(default=0, validator=validators.ge(0))

    # --- Nested dictionaries (financial categories) ---
    commodity: dict = field(
        default={
            "name": None,
            "unit": None,
            "initial price": 100,
            "escalation": None,
        }
    )

    installation_cost: dict = field(
        default={
            "value": 0.0,
            "depr type": "Straight line",
            "depr period": 4,
            "depreciable": False,
        }
    )
    topc: dict = field(
        default={
            "unit price": 0.0,
            "decay": 0.0,
            "sunset years": 0,
            "support utilization": 0.0,
        }
    )

    annual_operating_incentive: dict = field(
        default={
            "value": 0.0,
            "decay": 0.0,
            "sunset years": 0,
            "taxable": True,
        }
    )
    incidental_revenue: dict = field(default={"value": 0.0, "escalation": None})
    road_tax: dict = field(default={"value": 0.0, "escalation": None})
    labor: dict = field(default={"value": 0.0, "rate": 0.0, "escalation": None})
    maintenance: dict = field(default={"value": 0.0, "escalation": None})
    rent: dict = field(default={"value": 0.0, "escalation": None})
    license_and_permit: dict = field(default={"value": 0.0, "escalation": None})
    one_time_cap_inct: dict = field(
        default={"value": 0.0, "depr type": "MACRS", "depr period": 3, "depreciable": False}
    )

    def as_dict(self) -> dict:
        """Return a dictionary formatted for ProFAST initialization.

        Converts the configuration to a ProFAST-compatible dictionary, replacing
        underscores with spaces, applying inflation defaults, and mapping keys
        to internal ProFAST parameter names.

        Returns:
            dict: Formatted parameter dictionary.
        """
        # Convert attrs object to serializable dict
        pf_params_init = attrs.asdict(self, filter=attr_filter, value_serializer=attr_serializer)

        # Rename underscores to spaces for ProFAST compatibility
        pf_params = {k.replace("_", " "): v for k, v in pf_params_init.items()}

        # If a user provides a non-default escalation value, track it before
        # updating it to the inflation rate
        input_escalation_params = {}
        for k, v in pf_params.items():
            if isinstance(v, dict) and ("escalation" in v):
                if v.get("escalation", None) is not None:
                    input_escalation_params[k] = v.copy()

        # Apply inflation rate defaults to escalation fields
        pf_params = update_defaults(pf_params, "escalation", self.inflation_rate)
        # Ensure that user-specified escalation values are not over-written to `inflation_rate``
        # when `update_defaults` is called
        pf_params |= input_escalation_params

        # Remap finance keys to ProFAST names where applicable
        params = {}
        for keyname, vals in pf_params.copy().items():
            if keyname in finance_to_pf_param_mapper:
                params[finance_to_pf_param_mapper[keyname]] = vals
            else:
                params[keyname] = vals
        return params


@define(kw_only=True)
class ProFASTDefaultCapitalItem(BaseConfig):
    """Default configuration for ProFAST capital cost items.

    Represents capital investment items such as equipment or infrastructure,
    with associated cost, depreciation, and sales tax options.

    Attributes:
        depr_period (int): depreciation period in years if using MACRS depreciation.
            Must be either 3, 5, 7, 10, 15 or 20.
        depr_type (str, optional): depreciation "MACRS" or "Straight line". Defaults to 'MACRS'.
        refurb (list[float], optional): Replacement schedule as a fraction of the capital cost.
            Defaults to [0.].
        replacement_cost_percent (float, optional): Replacement cost as a fraction of CapEx.
            Defaults to 0.0

    """

    depr_period: int = field(converter=int, validator=validators.in_([3, 5, 7, 10, 15, 20]))
    depr_type: str = field(
        converter=str.strip, validator=validators.in_(["MACRS", "Straight line"])
    )
    refurb: int | float | list[float] = field(default=[0.0])
    replacement_cost_percent: float = field(
        default=0.0, validator=(validators.ge(0), validators.le(1))
    )

    def create_dict(self):
        """Create a ProFAST-compatible dictionary of attributes.

        Excludes attributes not used by the ProFAST configuration file.

        Returns:
            dict: Dictionary containing ProFAST-compatible fields.
        """
        # Remove attributes not required by ProFAST input schema
        non_profast_attrs = ["replacement_cost_percent"]
        full_dict = self.as_dict()
        d = {k: v for k, v in full_dict.items() if k not in non_profast_attrs}
        return d


@define(kw_only=True)
class ProFASTDefaultFixedCost(BaseConfig):
    """Default configuration for ProFAST fixed operating costs.

    Represents recurring annual costs such as maintenance, rent, or insurance
    that do not vary with production level.

    Attributes:
        escalation (float | int, optional): annual escalation of price.
            Defaults to 0.
        unit (str): unit of the cost. Defaults to `$/year`.
        usage (float, optional): Usage multiplier, likely should be set to 1.
            Defaults to 1.0.
    """

    escalation: float | int = field()
    unit: str = field(default="$/year")
    usage: float | int = field(default=1.0)

    def create_dict(self):
        """Return a dictionary representation for ProFAST.

        Returns:
            dict: Dictionary of fixed cost attributes.
        """
        # Convert attributes to standard dictionary
        return self.as_dict()


@define(kw_only=True)
class ProFASTDefaultVariableCost(BaseConfig):
    """Default configuration for ProFAST variable costs.

    Represents costs that scale with production or feedstock usage.
    The total cost is calculated as ``usage * cost``.

    Attributes:
        escalation (float | int, optional): annual escalation of price.
            Defaults to 0.
        unit (str): unit of the cost, only used for reporting. The cost should be input in
            USD/unit of commodity.
        usage (float, optional): Usage of feedstock per unit of commodity.
            Defaults to 1.0.
    """

    escalation: float | int = field()
    unit: str = field()
    usage: float | int = field(default=1.0)

    def create_dict(self):
        """Return a dictionary representation for ProFAST.

        Returns:
            dict: Dictionary of variable cost attributes.
        """
        # Prepare dictionary for ProFAST configuration input
        return self.as_dict()


@define(kw_only=True)
class ProFASTDefaultCoproduct(BaseConfig):
    """Default configuration for ProFAST coproduct settings.

    Represents additional revenue sources or byproducts associated with
    the primary process. The total value is calculated as ``usage * cost``.

    Attributes:
        escalation (float | int, optional): annual escalation of price.
            Defaults to 0.
        unit (str): unit of the cost, only used for reporting. The cost should be input in
            USD/unit of commodity.
        usage (float, optional): Usage of feedstock per unit of commodity.
            Defaults to 1.0.
    """

    escalation: float | int = field()
    unit: str = field()
    usage: float | int = field(default=1.0)

    def create_dict(self):
        """Return a dictionary representation for ProFAST.

        Returns:
            dict: Dictionary of coproduct attributes.
        """
        # Prepare dictionary for ProFAST configuration input
        return self.as_dict()


@define(kw_only=True)
class ProFASTDefaultIncentive(BaseConfig):
    """Default configuration for ProFAST production-based incentives.

        Represents financial incentives (e.g., tax credits or subsidies)
        applied per unit of production over a defined period.

    Attributes:
        decay (float): rate of decay of incentive value.
            Recommended to set as -1*general inflation rate.
        sunset_years (int, optional): number of years incentive is active. Defaults to 10.
        tax_credit (bool, optional): Whether the incentive is a tax credit. Defaults to True.

    """

    decay: float | int = field()
    sunset_years: int = field(default=10, converter=int)
    tax_credit: bool = field(default=True)

    def create_dict(self):
        """Return a dictionary representation for ProFAST.

        Returns:
            dict: Dictionary of incentive attributes.
        """
        # Prepare dictionary for ProFAST configuration input
        return self.as_dict()


@define(kw_only=True)
class ProFASTOptions(BaseConfig):
    """Configuration class to manage options for saving outputs from the ProFAST model.

    Attributes:
        profast_output_description (str): Description to include in filenames for any
            results that are saved. Defaults to the name of the finance class
            ('ProFastLCO' or 'ProFastNPV')
        save_profast_config (bool, optional): Whether to save the inputs to ProFAST
            to a .yaml file (which can be used to re-run ProFAST). Defaults to False.
        save_profast_results (bool, optional): Whether to save ProFAST results
            Results saved depend on the finance model being used. Defaults to False.
        overwrite_config (bool, optional): If True, will overwrite any previously saved
            configuration files with the same filename. Defaults to False.
        overwrite_results (bool, optional): If True, will overwrite any previously saved
            results files with the same filename. Defaults to False.
        profast_outputs_dir (str | Path | None, optional): Folder to save the output files to
            (if enabled). If None, the 'folder_output' in the driver configuration will be used.
            Defaults to None.
        profast_outputs_format (str, optional): Organization structure for saving output files,
            must be either 'file' or 'folder', defaults to 'file'. The 'file' option saves all files
            to the 'profast_outputs_dir', whereas the 'folder' option saves files into a nested
            folder structure that represents the finance group and subgroup organization.
    """

    profast_output_description: str = field()
    save_profast_config: bool = field(default=False)
    save_profast_results: bool = field(default=False)
    overwrite_config: bool = field(default=False)
    overwrite_results: bool = field(default=False)
    profast_outputs_dir: str | Path | None = field(default=None)
    profast_outputs_format: str = field(
        default="file", validator=validators.in_(["file", "folder"])
    )


class ProFastBase(SkippableComputeMixin, om.ExplicitComponent):
    """
    Base component for using the ProFAST financial model within OpenMDAO.

    This component aggregates capital, fixed, variable, and coproduct costs from
    user-defined technologies to compute financial metrics using ProFAST.

    Reference:
        ProFAST Documentation:
        https://www.nlr.gov/hydrogen/profast-access


    Attributes:
        tech_config (dict): Technology-specific model configurations included in the
            financial calculation.
        plant_config (dict): Plant configuration and financial parameter settings.
        driver_config (dict): Driver configuration parameters (not directly used in calculations).
        commodity_type (str): Type of commodity analyzed. Supports electricity and mass-based
            commodities.
        params (BasicProFASTParameterConfig): Financial parameters used in the ProFAST analysis.
        capital_item_settings (ProFASTDefaultCapitalItem): Default capital cost parameters.
        fixed_cost_settings (ProFASTDefaultFixedCost): Default fixed operating cost parameters.
        variable_cost_settings (ProFASTDefaultVariableCost): Default variable operating cost
            parameters.
        coproduct_cost_settings (ProFASTDefaultCoproduct): Default coproduct cost parameters.

    Inputs:
        capex_adjusted_{tech} (float): Adjusted capital expenditure for each
            user-defined technology, in USD.
        opex_adjusted_{tech} (float): Adjusted operational expenditure for each
            user-defined technology, in USD/year.
        varopex_adjusted_{tech} (np.ndarray): Adjusted variable operational expenditure
            for each user-defined technology, in USD/year.
        rated_{commodity}_production (float): Rated production of the selected commodity
            (units depend on commodity type).
        capacity_factor (np.ndarray): Capacity factor of the commodity producing tech(s)
            per year of the plant life.
        replacement_schedule_{tech} (np.ndarray): Fraction of the technology capacity that
            is replaced in each year of the plant life.
    """

    _is_steppable = False

    def initialize(self):
        """Declare OpenMDAO component options."""
        super().initialize()
        self.options.declare("driver_config", types=dict)
        self.options.declare("plant_config", types=dict)
        self.options.declare("tech_config", types=dict)
        self.options.declare("commodity_type", types=str)
        self.options.declare("description", types=str, default="")

    def add_model_specific_outputs(self):
        """Placeholder for subclass-defined outputs."""
        raise NotImplementedError("This method should be implemented in a subclass.")

    def setup(self):
        """Set up component inputs and outputs based on plant and technology configurations."""

        # Construct output name based on commodity and optional description
        # this is necessary to allow for financial subgroups
        self.description = (
            f"_{self.options['description'].strip('_()-')}"
            if self.options["description"].strip("_()-") != ""
            else ""
        )
        self.output_txt = f"{self.options['commodity_type'].lower()}{self.description}"

        plant_life = int(self.options["plant_config"]["plant"]["plant_life"])

        # Add rated capacity and capacity factor inputs
        self.add_input(
            f"rated_{self.options['commodity_type']}_production",
            val=0.0,
            units_by_conn=True,
            shape=1,
            require_connection=True,
        )

        # Placeholders
        self.commodity_amount_units = "unit_amount"
        self.price_units = f"USD/({self.commodity_amount_units})"

        # Add model-specific outputs defined by subclass

        self.add_model_specific_outputs()

        self.add_input(
            "capacity_factor",
            val=0.0,
            units="unitless",
            shape=plant_life,
            require_connection=True,
        )

        # Add inputs for CapEx, OpEx, and variable OpEx for each technology

        tech_config = self.tech_config = self.options["tech_config"]
        for tech in tech_config:
            self.add_input(f"capex_adjusted_{tech}", val=0.0, units="USD")
            self.add_input(f"opex_adjusted_{tech}", val=0.0, units="USD/year")
            self.add_input(f"varopex_adjusted_{tech}", val=0.0, shape=plant_life, units="USD/year")
            self.add_input(
                f"replacement_schedule_{tech}", val=0.0, shape=plant_life, units="unitless"
            )

        # Load plant configuration and financial parameters
        plant_config = self.options["plant_config"]
        finance_params = plant_config["finance_parameters"]["model_inputs"]["params"]
        fin_params = check_parameter_inputs(finance_params, plant_config)

        # initialize financial parameters
        self.params = BasicProFASTParameterConfig.from_dict(
            fin_params,
            additional_cls_name=self.__class__.__name__,
        )

        # initialize default capital item parameters
        capital_item_params = plant_config["finance_parameters"]["model_inputs"].get(
            "capital_items", {}
        )
        self.capital_item_settings = ProFASTDefaultCapitalItem.from_dict(capital_item_params)

        # initialize default fixed cost parameters
        fixed_cost_params = plant_config["finance_parameters"]["model_inputs"].get(
            "fixed_costs", {}
        )
        fixed_cost_params.setdefault("escalation", self.params.inflation_rate)
        self.fixed_cost_settings = ProFASTDefaultFixedCost.from_dict(fixed_cost_params)

        # initialize default variable cost parameters (same as feedstocks)
        variable_cost_params = plant_config["finance_parameters"]["model_inputs"].get(
            "variable_costs", {}
        )
        variable_cost_params.setdefault("escalation", self.params.inflation_rate)
        variable_cost_params.setdefault("unit", self.price_units.replace("USD", "$"))
        self.variable_cost_settings = ProFASTDefaultVariableCost.from_dict(variable_cost_params)

        # initialize default coproduct cost parameters (same as feedstocks)
        coproduct_cost_params = plant_config["finance_parameters"]["model_inputs"].get(
            "coproducts", {}
        )
        coproduct_cost_params.setdefault("escalation", self.params.inflation_rate)
        coproduct_cost_params.setdefault("unit", self.price_units.replace("USD", "$"))
        self.coproduct_cost_settings = ProFASTDefaultCoproduct.from_dict(coproduct_cost_params)

        # initialize default options for saving results or files
        profast_options = {
            k: v
            for k, v in plant_config["finance_parameters"]["model_inputs"].items()
            if not isinstance(v, dict)
        }
        # make sure to not include model-specific top-level inputs, only the ones for saving results
        profast_options = {
            k: v for k, v in profast_options.items() if "profast" in k or "overwrite" in k
        }
        profast_options.setdefault("profast_output_description", self.__class__.__name__)
        self.profast_options = ProFASTOptions.from_dict(profast_options)

    def weighted_array_adjustment(self, lifetime_arr, operating_ratio):
        """Extrapolate results over the plant life based on the fraction of the financial
        year that it's operating. This takes a weighted average of values across years.
        The sum of the returned value equals the sum of the ``lifetime_arr``

        Args:
            lifetime_arr (np.ndarray): array containing operational results per year of the
                plant life
            operating_ratio (np.ndarray): operating ratio of each year in the financial plant life,
                must be either the same length as lifetime_arr or have a length of
                ``len(lifetime_arr) + 1``

        Raises:
            ValueError: operating_ratio is incompatible length.

        Returns:
            np.ndarray: lifetime_arr results extrapolated to be the same length as the
            operating_ratios.
        """

        if len(operating_ratio) == len(lifetime_arr):
            # no need to extrapolate values, return as-is
            return lifetime_arr

        if len(operating_ratio) > (len(lifetime_arr) + 1):
            msg = (
                f"Cannot do weighted array with when `operating_ratio`"
                f"islength {len(operating_ratio)} (should be length {len(lifetime_arr)} "
                f"or {len(lifetime_arr) + 1})"
            )
            raise ValueError(msg)

        # sum(weights) is 1
        # weights = [operating_ratio[-1], operating_ratio[0]]
        weights = [operating_ratio[0], operating_ratio[-1]]

        # below is one method
        # weighted_arr = np.zeros(len(operating_ratio))
        # # year 0: operating_frac[0]*utilization
        # weighted_arr[0] = lifetime_arr[0] * operating_ratio[0]
        # # year -1: operation_frac[0]*utilization
        # weighted_arr[-1] = lifetime_arr[-1] * operating_ratio[-1]
        # n_midyrs = int(len(lifetime_arr) - 1)
        # mid_yr_utilization_weighted = [
        #     np.average(lifetime_arr[i : i + 2], weights=weights) for i in range(n_midyrs)
        # ]
        # weighted_arr[1 : len(lifetime_arr)] = mid_yr_utilization_weighted

        # NOTE: could update this function to take in a pad_value number for the start
        # and end (useful for ProFastNPV model)
        # below is an alternative method (more dependent on numpy)
        v1 = np.concat([np.array(lifetime_arr), np.zeros(1)])
        v2 = np.concat([np.zeros(1), np.array(lifetime_arr)])
        offset_yrs = np.hstack([v1.reshape(len(v1), 1), v2.reshape(len(v2), 1)])
        weighted_arr = np.average(offset_yrs, axis=1, weights=weights)

        # should check that the sum of the original array and the weighted array are close
        return weighted_arr

    def populate_profast(self, inputs):
        """Populate and configure the ProFAST financial model for analysis.

        This is called during the `compute` method of the inheriting class.

        Args:
            inputs (dict): OpenMDAO input values for technology CapEx, OpEx, and production levels.

        Returns:
            ProFAST: A fully configured ProFAST financial model object ready for execution.
        """

        self.variable_cost_settings.__setattr__("unit", self.price_units.replace("USD", "$"))
        self.coproduct_cost_settings.__setattr__("unit", self.price_units.replace("USD", "$"))

        # create years of operation list
        years_of_operation, operating_ratio = create_years_of_operation(
            self.params.plant_life,
            self.params.analysis_start_year,
            self.params.installation_time,
        )

        # create list of years between analysis start year and first year of operation
        install_yrs = np.arange(
            self.params.analysis_start_year, int(years_of_operation[0]), 1
        ).tolist()
        construction_years = [f"{int(y)}" for y in install_yrs]

        # create list of 0.0 to reflect no replacements during construction years
        non_replacement_years = [0.0] * len(construction_years)
        # update parameters with commodity, capacity, and utilization
        profast_params = self.params.as_dict()
        profast_params["commodity"].update({"name": self.options["commodity_type"]})
        profast_params["commodity"].update({"unit": self.commodity_amount_units})

        # calculate capacity and total production based on commodity type
        capacity = inputs[f"rated_{self.options['commodity_type']}_production"][0] * 24
        capacity_factor = self.weighted_array_adjustment(inputs["capacity_factor"], operating_ratio)
        utilization = dict(zip(years_of_operation, capacity_factor))
        total_production = (
            capacity_factor * inputs[f"rated_{self.options['commodity_type']}_production"] * 8760
        )

        # define profast parameters for capacity and utilization
        profast_params["capacity"] = capacity
        profast_params["long term utilization"] = utilization

        # initialize profast dictionary
        pf_dict = {"params": profast_params, "capital_items": {}, "fixed_costs": {}}

        # initialize dictionary of capital items and fixed costs
        capital_items = {}
        fixed_costs = {}
        variable_costs = {}
        coproduct_costs = {}

        # create default capital item and fixed cost entries
        capital_item_defaults = self.capital_item_settings.create_dict()
        fixed_cost_defaults = self.fixed_cost_settings.create_dict()
        variable_cost_defaults = self.variable_cost_settings.create_dict()
        coproduct_cost_defaults = self.coproduct_cost_settings.create_dict()

        # loop through technologies and create cost entries
        for tech in self.tech_config:
            # get tech-specific capital item parameters
            tech_model_inputs = self.tech_config[tech].get("model_inputs")
            if tech_model_inputs is None:
                continue  # Skip this tech if no model_inputs
            tech_capex_info = tech_model_inputs.get("financial_parameters", {}).get(
                "capital_items", {}
            )

            # add CapEx cost to tech-specific capital item entry
            tech_capex_info.update({"cost": float(inputs[f"capex_adjusted_{tech}"][0])})

            # see if any refurbishment information was input
            if "replacement_cost_percent" in tech_capex_info:
                if "refurbishment_period_years" in tech_capex_info:
                    # Calculate replacement schedule using a user-defined replacement period
                    refurb_schedule = np.zeros(self.params.plant_life)
                    refurb_period = tech_capex_info["refurbishment_period_years"]
                    # Multiply the replacement schedule by the replacement cost
                    # replacement_cost_percent is fraction of original CAPEX (e.g., 0.15 = 15%)
                    refurb_schedule[refurb_period : self.params.plant_life : refurb_period] = (
                        tech_capex_info["replacement_cost_percent"]
                    )

                else:
                    # Use the replacement schedule from the technology performance model
                    refurb_schedule = (
                        inputs[f"replacement_schedule_{tech}"]
                        * tech_capex_info["replacement_cost_percent"]
                    )

                refurb_schedule = self.weighted_array_adjustment(refurb_schedule, operating_ratio)
                # refurbishment should be a dictionary to prevent replacements in construction years
                refurb_dict_keys = construction_years + years_of_operation
                refurb_dict_vals = non_replacement_years + list(refurb_schedule)
                # add refurbishment schedule to tech-specific capital item entry
                tech_capex_info["refurb"] = dict(zip(refurb_dict_keys, refurb_dict_vals))

            # update any unset capital item parameters with the default values
            for cap_item_key, cap_item_val in capital_item_defaults.items():
                tech_capex_info.setdefault(cap_item_key, cap_item_val)
            capital_items[tech] = tech_capex_info

            # get tech-specific fixed cost parameters
            tech_opex_info = (
                self.tech_config[tech]["model_inputs"]
                .get("financial_parameters", {})
                .get("fixed_costs", {})
            )

            # add CapEx cost to tech-specific fixed cost entry
            tech_opex_info.update({"cost": float(inputs[f"opex_adjusted_{tech}"][0])})

            # update any unset fixed cost parameters with the default values
            for fix_cost_key, fix_cost_val in fixed_cost_defaults.items():
                tech_opex_info.setdefault(fix_cost_key, fix_cost_val)
            fixed_costs[tech] = tech_opex_info

            # get tech-specific variable cost parameters
            tech_varopex_info = (
                self.tech_config[tech]["model_inputs"]
                .get("financial_parameters", {})
                .get("variable_costs", {})
            )

            # add VarOpEx cost to tech-specific variable cost entry

            # if VarOpEx is positive, treat as a feedstock
            # varopex_adjusted_tech = inputs[f"varopex_adjusted_{tech}"]
            varopex_adjusted_tech = self.weighted_array_adjustment(
                inputs[f"varopex_adjusted_{tech}"], operating_ratio
            )

            if np.any(varopex_adjusted_tech >= 0):
                varopex_cost_per_unit_commodity = varopex_adjusted_tech / total_production
                varopex_dict = dict(zip(years_of_operation, varopex_cost_per_unit_commodity))
                tech_varopex_info.update({"cost": varopex_dict})

                # update any unset variable cost parameters with the default values
                for var_cost_key, var_cost_val in variable_cost_defaults.items():
                    tech_varopex_info.setdefault(var_cost_key, var_cost_val)
                variable_costs[tech] = tech_varopex_info

            # if VarOpEx is negative, treat as a coproduct
            else:
                tech_coproduct_info = (
                    self.tech_config[tech]["model_inputs"]
                    .get("financial_parameters", {})
                    .get("coproducts", {})
                )
                # make it positive
                coproduct_cost_per_unit_commodity = -1 * varopex_adjusted_tech / total_production
                coproduct_dict = dict(zip(years_of_operation, coproduct_cost_per_unit_commodity))
                tech_coproduct_info.update({"cost": coproduct_dict})

                # update any unset variable cost parameters with the default values
                for coprod_cost_key, coprod_cost_val in coproduct_cost_defaults.items():
                    tech_coproduct_info.setdefault(coprod_cost_key, coprod_cost_val)
                coproduct_costs[tech] = tech_coproduct_info

        # add capital costs and fixed costs to pf_dict
        pf_dict["capital_items"] = capital_items
        pf_dict["fixed_costs"] = fixed_costs
        pf_dict["feedstocks"] = variable_costs
        pf_dict["coproducts"] = coproduct_costs

        # create ProFAST object
        pf = create_and_populate_profast(pf_dict)
        return pf

    def get_output_folder_and_filename_description(self):
        """Get the output folder to save results to and create the folder if it
        doesn't already exist. If ``profast_options.profast_outputs_format``
        is 'file', creates a unique filename description based on the
        finance subgroup, commodity description and/or finance group.

        If ``profast_options.profast_outputs_format`` is 'folder', creates a unique
        folder structure based on the finance group and finance subgroup, with a filename
        based on the commodity and description. The finance group name is inferred from
        the ``pathname`` attribute.

        Returns:
            tuple[Path, str]: output folder and a filename descriptor unique to the
                finance subgroup, commodity description, and finance group or class.

        """
        # If no output dir was provided, use the folder_output from the driver config
        if (output_dir := self.profast_options.profast_outputs_dir) is None:
            output_dir = self.options["driver_config"]["general"]["folder_output"]

        output_dir = Path(output_dir)
        if not output_dir.exists():
            # make output folder if it doesn't exist
            output_dir.mkdir(parents=True, exist_ok=True)

        # extract the name of the finance subgroup from the pathname
        subgroup_desc = self.pathname.split("finance_subgroup", 1)[-1].strip("_").split(".", 1)[0]
        pf_output_desc = self.profast_options.profast_output_description

        if self.profast_options.profast_outputs_format == "file":
            # Create a base-filename, including the profast_output_description
            # self.output_txt is formatted as `{commodity}{description}` and ensures that there
            # is unique naming for finance subgroups that use multiple finance groups
            fbasename = f"{pf_output_desc}_finance_subgroup_{subgroup_desc}-{self.output_txt}"

            return output_dir, fbasename

        # using folder output naming convention, which uses the finance group name
        # folder-based file saving means output folder is:
        # output_dir/finance_group_{finance_group_name}/finance_subgroup_{subgroup_desc}
        group_commodity_desc = self.pathname.split(f"finance_subgroup_{subgroup_desc}.")[-1]
        if "_finance_" not in group_commodity_desc:
            # the finance model is being run outside of the H2IntegrateModel framework and doesn't
            # follow the same naming conventions
            # so, assume the top-level folder is whatever description follows `finance_subgroup_.`
            folder_output = (
                output_dir
                / f"finance_group_{group_commodity_desc}"
                / f"finance_subgroup_{subgroup_desc}"
            )
            fname_base = f"{pf_output_desc}_{self.output_txt}"
        else:
            # finance model is being run within H2IntegrateModel framework
            if "_finance_" not in self.output_txt:
                # this will properly separate the `commodity_desc` from the `finance_group`
                # the group_commodity_desc is formatted as
                # `{commodity}_{commodity_desc}_finance_{finance_group_name}`
                commodity_with_desc, fin_group_name = group_commodity_desc.split("_finance_", 1)
            else:
                # special handling for case if 'commodity_desc' includes '_finance' or the
                # finance group name includes '_finance_' and multiple finance models are being
                # run with this subgroup. This can result in a bit weird naming in unlikely
                # edge-cases but does not cause errors.
                output_txt_parts = self.output_txt.split("_")
                # split the output text into pieces
                for i_split in range(1, len(output_txt_parts)):
                    # iterate through the parts of output_text to determine which part of the output
                    # text is the commodity and description and which part is the finance group name
                    commodity_with_desc = "_".join(k for k in output_txt_parts[:i_split])
                    fin_group_name = "_".join(k for k in output_txt_parts[i_split:])
                    if f"{commodity_with_desc}_finance_{fin_group_name}" == group_commodity_desc:
                        # everything before _finance_ is the commodity and the commodity_desc
                        # everything after _finance_ is the finance group name
                        break

            folder_output = (
                output_dir / f"finance_group_{fin_group_name}" / f"finance_subgroup_{subgroup_desc}"
            )
            fname_base = f"{pf_output_desc}_{commodity_with_desc}"

        if not folder_output.exists():
            folder_output.mkdir(parents=True, exist_ok=True)

        return folder_output, fname_base

    def export_profast_config_to_file(self, pf):
        """Save ProFAST inputs object to a .yaml file that can be used to re-run ProFAST

        Args:
            pf (ProFAST): ProFAST object populated with all cost and finance items.
        """
        if not self.profast_options.save_profast_config:
            return

        output_dir, fbasename = self.get_output_folder_and_filename_description()

        config_fpath = Path(output_dir) / f"{fbasename}_config.yaml"
        if not self.profast_options.overwrite_config:
            # make a unique filename config to not overwrite any previously saved configs
            config_fname = make_unique_case_name(output_dir, config_fpath.name, config_fpath.suffix)
            # update the config fpath to use the unique filename
            config_fpath = output_dir / config_fname

        # make dictionary of ProFAST config
        pf_config_dict = convert_pf_to_dict(pf)
        pf_config_dict = dict_to_yaml_formatting(pf_config_dict)

        # save config to a .yaml file
        write_yaml(pf_config_dict, config_fpath)

    def compute(self, inputs, outputs, discrete_inputs, discrete_outputs):
        """Placeholder for the OpenMDAO compute step."""
        raise NotImplementedError("This method should be implemented in a subclass.")
