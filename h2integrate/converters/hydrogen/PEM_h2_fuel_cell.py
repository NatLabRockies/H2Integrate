import numpy as np
from attrs import field, define, validators

from h2integrate.core.utilities import BaseConfig, merge_shared_inputs
from h2integrate.tools.constants import H_MW, O2_MW, faraday
from h2integrate.core.model_baseclass import PerformanceModelBaseClass
from h2integrate.core.supported_models import register


@define(kw_only=True)
class PEMH2FuelCellPerformanceConfig(BaseConfig):
    """Configuration class for the hydrogen fuel cell performance model.

    Attributes:
        system_capacity_kw (float): The capacity of the fuel cell system in kilowatts (kW).
        n_stacks (int): The number of stacks in the fuel cell system.
        stack_temperature_K (float): The operating temperature of the fuel cell stack in Kelvin (K).
        hhv (float): Higher heating value of hydrogen in kWh/kg.
        uptime_hours_until_eol (int): Number of "on" hours until the fuel cell reaches EOL.
            Defaults to "80000.0" hours.
        include_degradation_penalty (bool): Flag to include degradation of the fuel cell due to
            operational wear.
        degradation_penalty (float): Degradation penalty applied to the fuel cell performance due to
            operational wear. Degradation is defined in units of voltage drop per hour of operation.
            Degradation is defined as a positive value that is subtracted from fuel cell voltage.
            Defaults to "0.0".
        eol_eff_fraction_loss (float): End-of-life (EOL) defined as a fraction change in efficiency
            from beginning-of-life (BOL). Defaults to "0.1".
    See :class:`PEMH2FuelCellPerformanceModel` and :doc:`/technology_models/PEM_h2_fuel_cell`.
    """

    system_capacity_kw: float = field(validator=validators.ge(0))
    n_stacks: int = field(validator=validators.ge(0))
    stack_temperature_K: float = field(validator=validators.ge(0))
    hhv: float = field(validator=validators.ge(0))
    uptime_hours_until_eol: int = field(default=80000.0, validator=validators.ge(0))
    include_degradation_penalty: bool = field(default=False)
    degradation_penalty: float = field(default=0.0, validator=validators.ge(0))
    eol_eff_fraction_loss: float = field(
        default=0.1, validator=validators.and_(validators.ge(0), validators.le(1))
    )
    # min_system_power_fraction_kw: float

    # Check degradation inputs
    def __attrs_post_init__(self):
        # Check degradation inputs
        if self.include_degradation_penalty and self.degradation_penalty == 0:
            # Raise an error if degradation penalty is enabled but not positive
            raise ValueError(
                "Degradation penalty must be greater than 0 if include_degradation_penalty is True."
            )
        elif self.degradation_penalty > 0 and not self.include_degradation_penalty:
            # Raise an error if degradation penalty is set but not included
            raise ValueError("Degradation penalty is set but include_degradation_penalty is False.")


@register
class PEMH2FuelCellPerformanceModel(PerformanceModelBaseClass):
    """
    Performance model for a PEM hydrogen fuel cell.

    See :class:`PEMH2FuelCellPerformanceConfig` and :doc:`/technology_models/PEM_h2_fuel_cell`.

    The model simulates electrochemical conversion of hydrogen and oxygen into electricity
    and water. It calculates:
    - hydrogen and oxygen consumption based on electrochemical reactions
    - water production as a byproduct
    - electricity output based on system capacity and operational conditions

    Inputs:
    - hydrogen_in: mass flow rate of hydrogen (kg/h)
    - oxygen_in: mass flow rate of oxygen (kg/h)
    - stack_temperature: operating temperature of the fuel cell stack (K)
    - system_capacity: rated capacity of the fuel cell system (kW)

    Outputs:
    - hydrogen_consumed: hydrogen consumption rate (kg/h)
    - oxygen_consumed: oxygen consumption rate (kg/h)
    - water_out: water production rate (kg/h)
    - electricity_out: electricity output (kW)
    """

    _time_step_bounds = (
        3600,
        3600,
    )  # (min, max) time step lengths (in seconds) compatible with this model
    _control_classifier = "dispatchable"

    def initialize(self):
        super().initialize()
        self.commodity = "electricity"
        self.commodity_rate_units = "kW"
        self.commodity_amount_units = "kW*h"

    def setup(self):
        super().setup()

        self.config = PEMH2FuelCellPerformanceConfig.from_dict(
            merge_shared_inputs(self.options["tech_config"]["model_inputs"], "performance"),
            additional_cls_name=self.__class__.__name__,
        )

        self.add_input(
            "hydrogen_in",
            val=0.0,
            shape=self.n_timesteps,
            units="kg/h",
        )

        self.add_input(
            "oxygen_in",
            val=0.0,
            shape=self.n_timesteps,
            units="kg/h",
        )

        self.add_input(
            "stack_temperature",
            val=self.config.stack_temperature_K,
            units="K",
            desc="Operating temperature of the stack",
        )

        # Add rated capacity as an input with config value as default
        self.add_input(
            "system_capacity",
            val=self.config.system_capacity_kw,
            units="kW",
            desc="Rated electricity production of the PEM fuel cell system",
        )

        self.add_output(
            "hydrogen_consumed",
            val=0.0,
            shape=self.n_timesteps,
            units=f"kg/({self.dt}*s)",
            desc="Mass flow rate of hydrogen consumed by the fuel cell",
        )

        self.add_output(
            "oxygen_consumed",
            val=0.0,
            shape=self.n_timesteps,
            units=f"kg/({self.dt}*s)",
            desc="Mass flow rate of oxygen consumed by the fuel cell",
        )

        self.add_output(
            "water_out",
            val=0.0,
            shape=self.n_timesteps,
            units=f"kg/({self.dt}*s)",
            desc="Mass flow rate of water produced by the fuel cell",
        )

        self.add_output(
            "heat_out",
            val=0.0,
            shape=self.n_timesteps,
            units=self.commodity_rate_units,
            desc="Heat generated by the fuel cell",
        )

        self.add_output(
            "rated_h2_consumed",
            val=0.0,
            units=f"kg/({self.dt}*s)",
            desc="Rated hydrogen consumed by the fuel cell",
        )

        self.add_output(
            "rated_o2_consumed",
            val=0.0,
            units=f"kg/({self.dt}*s)",
            desc="Rated oxygen consumed by the fuel cell",
        )

        self.add_output(
            "rated_water_production",
            val=0.0,
            units=f"kg/({self.dt}*s)",
            desc="Rated water produced by the fuel cell",
        )

        self.add_output(
            "rated_heat_production",
            val=0.0,
            units=self.commodity_rate_units,
            desc="Rated heat generated by the fuel cell",
        )

        self.add_output(
            "rated_stack_efficiency",
            val=0.0,
            desc="Rated stack efficiency of the fuel cell",
        )

        self.add_output(
            "time_until_replacement",
            val=float(self.config.uptime_hours_until_eol),
            units="h",
            desc="Time until the fuel cell needs replacement due to operational wear",
        )

        # Default the electricity command value input as the rated capacity
        self.add_input(
            f"{self.commodity}_command_value",
            val=self.config.system_capacity_kw,
            shape=self.n_timesteps,
            units=self.commodity_rate_units,
            desc="Electricity command value for PEM fuel cell",
        )

    def compute(self, inputs, outputs):
        """
        Compute electricity output from the fuel cell based on hydrogen and oxygen input.

        Uses I-V curve characteristics to calculate fuel cell current and voltage,
        then computes hydrogen consumed, oxygen consumed, and water generated for
        each timestep based on electrochemical reactions.

        Args:
            inputs: OpenMDAO inputs object containing hydrogen_in, oxygen_in,
                stack_temperature, electricity_command_value, and system_capacity.
            outputs: OpenMDAO outputs object for electricity_out, hydrogen_consumed,
                oxygen_consumed, water_out, and various electricity production quantities.
        """

        # Set calculation constants:
        M_H2 = H_MW * 2 / 1000  # Molar mass of H2 in kg/mol
        M_O2 = O2_MW / 1000  # Molar mass of O2 in kg/mol
        M_H2O = M_H2 + M_O2 / 2  # Molar mass of H2O in kg/mol
        # Electron transfer constants
        n_h2 = 2  # number of electrons transferred per mole of H2
        n_o2 = 4  # number of electrons transferred per mole of O2
        n_h2o = 2  # number of electrons transferred per mole of H2O

        self.stack_info = {}

        # Degradation parameters
        degradation_penalty = self.config.degradation_penalty

        # Sizing the cells
        max_cell_power_density = 0.000334  # in kW/cm^2
        stack_size = inputs["system_capacity"][0] / self.config.n_stacks
        self.cell_active_area = 400  # [cm^2] from Battelle (https://www.energy.gov/sites/prod/files/2018/02/f49/fcto_battelle_mfg_cost_analysis_1%20_to_25kw_pp_chp_fc_systems_jan2017_0.pdf)
        n_cells = round(stack_size / (self.cell_active_area * max_cell_power_density))
        # Recalculate the rated power production based on final fuel cell sizing
        rated_power_production = (
            max_cell_power_density * n_cells * self.cell_active_area * self.config.n_stacks
        )

        # Calculate the rated outputs of the system
        rated_I_stack, bol_curve = self.calc_current(
            rated_power_production * 1e3, self.cell_active_area, n_cells, self.config.n_stacks
        )  # in A per stack
        stack_J = rated_I_stack / self.cell_active_area
        bol_curve(stack_J)
        rated_h2_consumed = ((rated_I_stack * M_H2 * n_cells) / (n_h2 * faraday)) * (
            self.dt * self.config.n_stacks
        )  # kg/time step
        rated_o2_consumed = ((rated_I_stack * M_O2 * n_cells) / (n_o2 * faraday)) * (
            self.dt * self.config.n_stacks
        )  # kg/time step
        rated_h2o_out = ((rated_I_stack * M_H2O * n_cells) / (n_h2o * faraday)) * (
            self.dt * self.config.n_stacks
        )  # kg/time step
        rated_heat_out = rated_h2_consumed * self.config.hhv - rated_power_production  # in kW
        (rated_h2_consumed / rated_power_production)  # in kW per kg/time step

        # Calculate EOL voltage and current drops
        self.create_bol_curve(
            rated_h2_consumed, rated_I_stack, rated_power_production, n_cells, self.config.n_stacks
        )
        self.eol_voltage_drop, self.eol_current_drop = self.calculate_eol_drops(
            self.config.eol_eff_fraction_loss, n_cells, self.config.n_stacks
        )

        ################## Model Calculations ##################
        # 1. Receive power setpoint into fuel cell
        power_reference = np.clip(
            inputs[f"{self.commodity}_command_value"], a_min=0.0, a_max=rated_power_production
        )  # in commodity rate units (kW)

        # 2. Find stack current from power reference
        commanded_I_stack, V_J_curve = self.calc_current(
            power_reference * 1e3,
            self.cell_active_area,
            n_cells,
            self.config.n_stacks,
        )  # in A

        # 3. Find available hydrogen and oxygen for each timestep
        h2_in_kg_per_s = inputs["hydrogen_in"] / 3600  # convert from kg/h to kg/s
        o2_in_kg_per_s = inputs["oxygen_in"] / 3600  # convert from kg/h to kg/s

        # convert from kg/s to A per stack - current that feedstocks in can support
        I_stack_from_h2 = (h2_in_kg_per_s * n_h2 * faraday) / (
            M_H2 * self.config.n_stacks * n_cells
        )
        I_stack_from_o2 = (o2_in_kg_per_s * n_o2 * faraday) / (
            M_O2 * self.config.n_stacks * n_cells
        )

        # 4. Take minimum current from power reference, hydrogen available, and oxygen available
        I_stack = np.minimum.reduce([commanded_I_stack, I_stack_from_h2, I_stack_from_o2])
        # in Amps per stack

        # 5. Calculate current density and voltage from I-V curve, all of these are per stack
        J_cell = I_stack / (self.cell_active_area)  # in A/cm^2
        V_cell = V_J_curve(J_cell)  # in V

        if self.config.include_degradation_penalty:
            # 5a. Apply voltage degradation
            V_bol = np.copy(V_cell)
            degradation_penalty = self.config.degradation_penalty
            voltage_degradation, self.n_operating = self.calculate_degradation(
                degradation_penalty, V_cell
            )
            V_cell -= voltage_degradation
            V_cell = np.maximum(V_cell, 0.0)  # Ensure voltage does not go below 0
            # Update current with voltage change with eol adjusted curve
            I_for_power = self.current_efficiency_adjustment_for_degradation(
                I_stack, I_stack_from_h2, I_stack_from_o2, V_bol, V_cell
            )
        else:
            I_for_power = I_stack

        # 6. Calculate power output from current and voltage
        power_out = V_cell * I_for_power * n_cells * self.config.n_stacks / 1e3
        # power_out = V_cell * I_stack * n_cells * self.config.n_stacks / 1e3
        # Calculated in Watts, then converted to kW

        # 7. Calculate hydrogen and oxygen consumed and water produced
        #       based on electrochemical reactions
        h2_consumed = ((I_for_power * M_H2 * n_cells) / (n_h2 * faraday)) * (
            self.dt * self.config.n_stacks
        )  # kg/time step
        o2_consumed = ((I_for_power * M_O2 * n_cells) / (n_o2 * faraday)) * (
            self.dt * self.config.n_stacks
        )  # kg/time step
        h2o_generated = ((I_for_power * M_H2O * n_cells) / (n_h2o * faraday)) * (
            self.dt * self.config.n_stacks
        )  # kg/time step

        # 8. Calculate heat generation from fuel cell
        heat_generated = h2_consumed * self.config.hhv - power_out  # in kW

        # 9. Calculate stack replacement information based on voltage degradation
        if self.config.include_degradation_penalty:
            # If voltage degradation penalty is applied, calculate stack replacement info
            _time_until_replacement, _stack_life = self.calc_stack_replacement_info(
                voltage_degradation
            )

        else:
            _time_until_replacement = self.config.uptime_hours_until_eol

        # Set Outputs
        # clip the electricity output to the system capacity
        outputs["rated_electricity_production"] = rated_power_production

        outputs["electricity_out"] = np.minimum(power_out, rated_power_production)
        outputs["total_electricity_produced"] = np.sum(outputs["electricity_out"]) * (
            self.dt / 3600
        )
        outputs["annual_electricity_produced"] = outputs["total_electricity_produced"] * (
            1 / self.fraction_of_year_simulated
        )
        outputs["capacity_factor"] = outputs["total_electricity_produced"] / (
            rated_power_production * self.n_timesteps * (self.dt / 3600)
        )
        outputs["hydrogen_consumed"] = h2_consumed
        outputs["oxygen_consumed"] = o2_consumed
        outputs["water_out"] = h2o_generated
        outputs["heat_out"] = heat_generated

        # Set rated outputs
        outputs["rated_h2_consumed"] = rated_h2_consumed
        outputs["rated_o2_consumed"] = rated_o2_consumed
        outputs["rated_water_production"] = rated_h2o_out
        outputs["rated_heat_production"] = rated_heat_out
        outputs["rated_stack_efficiency"] = rated_power_production / (
            rated_heat_out + rated_power_production
        )

        # Set replacement parameters
        refurb_schedule = np.zeros(self.plant_life)
        if self.config.include_degradation_penalty:
            # replacement outputs based on uptime hours until EOL
            refurb_period = round(_time_until_replacement / (24 * 365))
            outputs["time_until_replacement"] = _time_until_replacement
        else:
            refurb_period = round(float(_time_until_replacement) / (24 * 365))
            outputs["time_until_replacement"] = _time_until_replacement

        # NOTE: Round up or down? This affects the refurb schedule significantly

        refurb_schedule[refurb_period : self.plant_life : refurb_period] = 1

        # The replacement_schedule is the fraction of the total capacity that is replaced per year
        # The replacement_schedule may be used in the finance model if the replacement_cost_percent
        # is specified in the tech_config under
        # ['model_inputs']['finance_parameters']['capital_items']['replacement_cost_percent']
        outputs["replacement_schedule"] = refurb_schedule
        # NOTE: could replace above with line with below:
        # outputs["replacement_schedule"] = (H2_Results["Performance Schedules"]
        # ['Refurbishment Schedule [MW replaced/year]'].values
        # /electrolyzer_actual_capacity_MW
        # )

    def create_bol_curve(
        self, rated_h2_consumed, rated_I_stack, rated_power_production, n_cells, n_stacks
    ):
        """
        Create the beginning-of-life (BOL) efficiency curve for the fuel cell stack.

        Args:
            rated_h2_consumed (float): rated hydrogen consumption in kg/time step
            rated_I_stack (float): rated stack current
            rated_power_production (float): rated power production in kWh
            n_cells (int): number of cells in the stack
            n_stacks (int): number of stacks in the system

        Returns:
            None
        Creates an entry in the stack_info dictionary with the BOL efficiency curve information.
        """

        # Calculate the stack current and voltage based on the rated power production
        stack_I, JV_curve = self.calc_current(
            rated_power_production * 1000, self.cell_active_area, n_cells, n_stacks
        )
        stack_J = stack_I / self.cell_active_area
        stack_V = JV_curve(stack_J)

        # Calculate the efficiency in kg of H2 consumed per kWh of power produced
        kg_per_kWh = rated_h2_consumed / rated_power_production

        # Store the calculated efficiency in the stack info dictionary
        data = {
            "Power [kWh]": rated_power_production,
            "Current": stack_I,
            "Cell Voltage": stack_V,
            "H2 Consumed": rated_h2_consumed,
            "Efficiency [kg/kWh]": kg_per_kWh,
        }
        self.stack_info["BOL Efficiency Curve Info"] = data

    def calculate_eol_drops(self, eol_rated_eff_drop_fraction, n_cells, n_stacks):
        """
        Calculate the voltage and current drops at the end of life (EOL) based on the
        rated efficiency drop.

        Args:
            eol_rated_eff_drop_fraction (float): efficiency drop at EOL as a fraction
            n_cells (int): number of cells in the stack
            n_stacks (int): number of stacks in the system

        Returns:
            tuple (float, float): voltage drop and current drop at EOL
        """
        # Calculate the voltage and current drops at EOL
        rated_power = self.stack_info["BOL Efficiency Curve Info"]["Power [kWh]"]
        rated_current = self.stack_info["BOL Efficiency Curve Info"]["Current"]
        rated_voltage = self.stack_info["BOL Efficiency Curve Info"]["Cell Voltage"]
        rated_h2_consumed = self.stack_info["BOL Efficiency Curve Info"]["H2 Consumed"]
        bol_eff_kg_per_kWh = self.stack_info["BOL Efficiency Curve Info"]["Efficiency [kg/kWh]"]
        # Calculate the EOL efficiency from the BOL efficiency and the rated efficiency drop
        eol_eff_kg_per_kWh = bol_eff_kg_per_kWh * (1 - eol_rated_eff_drop_fraction)
        # Apply the EOL efficiency to calculate the consumed hydrogen at EOL
        eol_h2_consumed = (
            eol_eff_kg_per_kWh * rated_power
        )  # assuming rated_power is in kWh and eol_eff_kg_per_kWh is in kg/kWh
        # Calculate the total current and voltage at EOL based on the consumed hydrogen
        #   and rated power
        I_tot_eol = rated_current * (rated_h2_consumed / eol_h2_consumed)
        v_tot_eol = (rated_power * 1000) / (I_tot_eol * n_stacks * n_cells)
        # Find the voltage and current difference at EOL from the rated values
        v_d_eol = v_tot_eol - rated_voltage  # Note: voltage drops, so this should be negative
        i_d_eol = I_tot_eol - rated_current

        return v_d_eol, i_d_eol

    def current_efficiency_adjustment_for_degradation(
        self, I_in, I_stack_from_h2, I_stack_from_o2, V_bol, V_deg
    ):
        """
        Adjust the input current based on the voltage degradation.

        Args:
            I_in (np.ndarray): input current
            I_stack_from_h2 (np.ndarray): max current allowed from hydrogen supply
            I_stack_from_o2 (np.ndarray): max current allowed from oxygen supply
            V_bol (np.ndarray): voltage at beginning of life
            V_deg (np.ndarray): degraded voltage

        Returns:
            np.ndarray: adjusted current
        """
        # Adjust current with an efficiency factor based on voltage degradation
        V_ratio = V_deg / V_bol
        I_adj = I_in / V_ratio
        # Ensure the adjusted current does not exceed the max allowed from H2 and O2
        I_adj = np.minimum.reduce([I_adj, I_stack_from_h2, I_stack_from_o2])
        return I_adj

    def calculate_degradation(self, degradation_penalty, voltage_signal):
        """
        Calculate the voltage degradation over time based on the degradation penalty.

        Args:
            degradation_penalty (float): degradation rate per timestep
            voltage_signal (np.ndarray): voltage signal over time

        Returns:
            tuple (np.ndarray, np.ndarray): voltage degradation and number of operating timesteps
        """
        # Apply degradation based on the degradation rate
        voltage_degradation = np.zeros(self.n_timesteps)
        if degradation_penalty == 0:
            return voltage_degradation, None
        fc_operating = voltage_signal != 0
        n_operating = np.cumsum(fc_operating) - 1
        # TODO: what units is degradation_penalty in? Is it per timestep or per hour?
        voltage_degradation = np.where(
            fc_operating, voltage_signal - (degradation_penalty * n_operating), 0.0
        )
        # Find the difference between the original voltage and the degraded voltage
        v_diff = voltage_signal - voltage_degradation
        return v_diff, n_operating

    def calc_stack_replacement_info(self, deg_signal):
        """Stack life optimistic estimate based on rated efficiency
        Args:
            deg_signal (np.ndarray): degradation signal over time

        Returns:
            tuple (float, float): time until replacement based on existence and operation

        """
        # [V] degradation at end of simulation
        d_sim = -deg_signal[-1]

        # fraction of life that has been "spent" during simulation
        frac_of_life_used = d_sim / self.eol_voltage_drop

        print("Fraction of life used: ", frac_of_life_used)
        print("Degradation signal at end of simulation: ", d_sim)
        print("EOL voltage drop: ", self.eol_voltage_drop)
        # number of hours simulated
        sim_time_dt = len(deg_signal)
        # number of hours operating (not always equal to simulation time)
        # bases eol on the number of timesteps where the fuel cell was active
        operational_time_dt = self.n_operating[-1] + 1

        # time between replacement [hrs] based on number of hours operating
        t_eod_operation_based = (1 / frac_of_life_used) * operational_time_dt  # [hrs]
        # time between replacement [hrs] based on simulation length
        t_eod_existance_based = (1 / frac_of_life_used) * sim_time_dt
        # CF shouldn't be different
        # just report out one capacity factor
        self.frac_of_life_used = frac_of_life_used
        self.percent_of_sim_operating = operational_time_dt / sim_time_dt

        print("Time until replacement (operation based): ", t_eod_operation_based)
        print("Time until replacement (existence based): ", t_eod_existance_based)

        return t_eod_existance_based, t_eod_operation_based

    def calc_current(self, system_power_reference, cell_area, n_cells, n_stacks):
        """_summary_

        Args:
            system_power_reference (np.ndarray): power demanded of the entire system in W
            cell_area (float): cell active area in cm^2
            n_cells (int): number of cells per stack
            n_stacks (int): number of stacks in the system

        Returns:
                tuple(np.ndarray, np.poly1d): stack current and
                    function to convert from current density to voltage
        """
        # Calculates the current and voltage from IV curve based on power reference
        # Applies degradation schedule if provided
        #   These current, voltage and power values are from the fuel cell data collected here: https://github.com/ECSIM/pem-dataset1
        #   Using the data from the "Activation Test MEA Standard Protocol (Repeat)" case

        J_curve = np.array([0.0356, 0.05413333, 0.0796, 0.11366667, 0.244, 0.454])  # in A/cm^2
        voltage_curve = np.array([0.987, 0.936, 0.884, 0.838, 0.786, 0.736])  # in V
        power_curve = (
            np.array(
                [35.16666667, 50.53333333, 70.33333333, 95.46666667, 191.66666667, 334.33333333]
            )
            / 1e3
        )  # in W/cm^2

        # IV curves as a function of time
        # Function to calculate voltage from current density
        V_coefs = np.polyfit(J_curve, voltage_curve, 4)
        V_J_curve = np.poly1d(V_coefs)

        # Function to calculate current density from power
        stack_P_curve = power_curve * cell_area * n_cells
        J_coefs = np.polyfit(stack_P_curve, J_curve, 3)
        J_P_curve = np.poly1d(J_coefs)

        # Calculate power per stack and power density
        power_per_stack = system_power_reference / n_stacks  # in Watts

        # Create power/current density relationship curve
        stack_current_density = J_P_curve(power_per_stack)
        stack_current = stack_current_density * cell_area  # in A
        stack_current = np.clip(stack_current, a_min=0.0, a_max=None)  # clip negative values

        return stack_current, V_J_curve
