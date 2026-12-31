import numpy as np
from attrs import field, define, validators

from h2integrate.core.utilities import BaseConfig, merge_shared_inputs
from h2integrate.tools.constants import H_MW, O2_MW, faraday
from h2integrate.core.model_baseclass import PerformanceModelBaseClass
from h2integrate.core.supported_models import register


# Set constants for molar masses and electron transfer numbers
M_H2 = H_MW * 2 / 1000  # Molar mass of H2 in kg/mol
M_O2 = O2_MW / 1000  # Molar mass of O2 in kg/mol
M_H2O = M_H2 + M_O2 / 2  # Molar mass of H2O in kg/mol
n_H2 = 2  # number of electrons transferred per mole of H2
n_O2 = 4  # number of electrons transferred per mole of O2
n_H2O = 2  # number of electrons transferred per mole of H2O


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
            from beginning-of-life (BOL). Defaults to "0.0".
    See :class:`PEMH2FuelCellPerformanceModel` and :doc:`/technology_models/PEM_h2_fuel_cell`.
    """

    system_capacity_kw: float = field(validator=validators.ge(0))
    n_stacks: int = field(validator=validators.ge(0))
    stack_temperature_K: float = field(validator=validators.ge(0))
    hhv: float = field(validator=validators.ge(0))
    uptime_hours_until_eol: int = field(default=80000.0, validator=validators.ge(0))
    include_degradation_penalty: bool = field(default=False)
    eol_eff_fraction_loss: float = field(
        default=0.0, validator=validators.and_(validators.ge(0), validators.le(1))
    )
    # min_system_power_fraction_kw: float

    # Check degradation inputs
    def __attrs_post_init__(self):
        # Check degradation inputs
        if self.include_degradation_penalty and self.eol_eff_fraction_loss == 0:
            # Raise an error if degradation penalty is enabled but not positive
            raise ValueError(
                "EOL efficiency fraction loss must be greater than 0 if "
                "include_degradation_penalty is True."
            )
        elif self.eol_eff_fraction_loss > 0 and not self.include_degradation_penalty:
            # Raise an error if degradation penalty is set but not included
            raise ValueError(
                "EOL efficiency fraction loss is set but include_degradation_penalty is False."
            )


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

        # Define undegraded reference J-V curve
        # The current density and voltage values are from the fuel cell data collected here: https://github.com/ECSIM/pem-dataset1
        # Using the data from the "Activation Test MEA Standard Protocol (Repeat)" case
        self.J_curve = np.array(
            [0.0, 0.0356, 0.05413333, 0.0796, 0.11366667, 0.244, 0.454]
        )  # in A/cm^2
        self.V_curve = np.array([1.0, 0.987, 0.936, 0.884, 0.838, 0.786, 0.736])  # in V
        self.cell_active_area = 400  # [cm^2] from Battelle (https://www.energy.gov/sites/prod/files/2018/02/f49/fcto_battelle_mfg_cost_analysis_1%20_to_25kw_pp_chp_fc_systems_jan2017_0.pdf)

        self.d_eol = self.calc_eol_degradation_voltage()
        if self.config.include_degradation_penalty:
            self.steady_deg_rate = self.calc_steady_degradation_rate()
        else:
            self.steady_deg_rate = 0.0

    # def calc_eol_degradation_volatge_from_voltage_change(self):
    #     # percent decrease is BOL - EOL / BOL
    #     eol_voltage_decrease = self.config.eol_voltage_percent_decrease/100
    #     V_cell_rated_bol = self.V_curve[-1]
    #     V_cell_rated_eol = V_cell_rated_bol*(1 - eol_voltage_decrease)
    #     eol_degradation = V_cell_rated_bol - V_cell_rated_eol
    #     return eol_degradation

    def calc_eol_degradation_voltage(self):
        """Calculate the degradation cell voltage (:math:`d_{eol}`) that represents
        end-of-life and requires a system replacement :math:`V_{cell} = V_{cell,bol} - d_{eol}`.
        The end-of-life degradation voltage is measured from the rated and un-degraded cell voltage
        (:math:`V_{cell,bol}`). End-of-life is defined as the change in efficiency measured from
        rated operation (represented with the config attribute :py:attr:`eol_eff_fraction_loss`)

        Returns:
            float: end-of-life degradation voltage in V/cell
        """
        eol_efficiency_ratio = self.config.eol_eff_fraction_loss

        # calculate the degradation voltage that mean's the the system has reached end-of-life
        J_cell_rated_bol = self.J_curve[-1]  # A/cm^2
        V_cell_rated_bol = self.V_curve[-1]  # V/cell
        I_cell_rated_bol = J_cell_rated_bol * self.cell_active_area  # A/cell

        P_cell_rated_bol = V_cell_rated_bol * I_cell_rated_bol  # W

        H2_cell_rated_bol_kgh = (I_cell_rated_bol * M_H2 / (n_H2 * faraday)) * 3600  # kg/h
        BOL_rated_efficiency = P_cell_rated_bol / H2_cell_rated_bol_kgh  # kWh/kg

        EOL_rated_efficiency = BOL_rated_efficiency * (1 + eol_efficiency_ratio)
        # H2 consumption increases
        H2_cell_rated_eol_kgh = P_cell_rated_bol / EOL_rated_efficiency
        # Current increases (reverse faraday)
        I_cell_rated_eol = n_H2 * faraday * (H2_cell_rated_eol_kgh / (3600 * M_H2))
        V_cell_rated_eol = P_cell_rated_bol / I_cell_rated_eol  # EOL voltage
        # alt: V_cell_rated_eol = V_J_curve(I_cell_rated_eol/self.cell_active_area)
        eol_degradation = V_cell_rated_eol - V_cell_rated_bol
        return eol_degradation

    def calc_steady_degradation_rate(self):
        """Calculate the steady degradation so that the system would reach end-of-life after
        it's been operated at rated power for :py:attr`uptime_hours_until_eol` hours.

        Returns:
            float: steady degradation rate as a ratio of the un-degraded cell voltage per timestep.
        """
        eol_degradation = self.calc_eol_degradation_voltage()
        steady_deg_rate = eol_degradation / (
            self.V_curve[-1] * self.config.uptime_hours_until_eol * 3600
        )
        # steady_deg_rate is in fraction of cell voltage/sec
        return steady_deg_rate

    def estimate_lifetime_performance(self, cell_voltage_nominal, I_from_inputs, I_stack):
        """Estimate the lifetime performance including degradation impacts.
        As the fuel cell degrades the voltage decreases. The maintain the same electricity
        production as the undegraded system, the fuel cell can consume more hydrogen and oxygen
        (represented with increased current) **if there is enough available**. If there is
        not enough hydrogen and oxygen to prevent power losses, the electricity production
        is reduced. This method does the following:

        1. Tile the input cell voltage and stack currents to represent the entire plant life
        2. Calculate the up-time degradation voltage and indices where it reaches end-of-life
        3. Create the replacement schedule (number of replacements per year of the plant life)
        4. Adjust the degradation voltage to represent degradation resetting after a replacement
        5. Calculate the degradation-adjusted stack current
        6. Calculate the average number of hours between replacements

        Args:
            cell_voltage_nominal (np.ndarray): nominal cell voltage (without degradation)
                of length :py:attr:`n_timesteps` in V/cell
            I_from_inputs (np.ndarray): stack current based on the available hydrogen and
                oxygen and has a length of :py:attr:`n_timesteps` and in units of Amps
            I_stack (np.ndarray): stack current based on the available hydrogen, oxygen,
                and the electricity command. Has a length of :py:attr:`n_timesteps` and
                in units of Amps

        Returns:
            tuple[np.ndarray, np.ndarray, np.ndarray, float]: 4 element tuple containing

            - **I_per_year** (_np.ndarray_): 2D-array of the stack current in Amps,
                each row contains timeseries information for a year.
            - **V_per_year** (_np.ndarray_): : 2D-array of the cell voltage in V/cell,
                each row contains timeseries information for a year.
            - **replacement_schedule** (_np.ndarray_): array of length :py:attr:`plant_life`
                that includes the number of system replacements in that year
            - **replacement_period_hrs** (_float_): average number of hours between replacements.
        """
        # 1. Tile the input cell voltage and stack currents to represent the entire plant life
        # Calculate the number of simulations/timesteps required to represent the lifetime
        timesteps_per_hour = 3600 / self.dt
        timesteps_per_year = timesteps_per_hour * 8760
        timesteps_per_life = timesteps_per_year * self.plant_life
        n_simulations_per_life = timesteps_per_life / self.n_timesteps

        # Tile the input arrays to be the length of the plant lifetime
        voltage_signal = np.tile(cell_voltage_nominal, int(np.ceil(n_simulations_per_life)))[
            : int(timesteps_per_life)
        ]
        current_signal = np.tile(I_stack, int(np.ceil(n_simulations_per_life)))[
            : int(timesteps_per_life)
        ]
        current_available = np.tile(I_from_inputs, int(np.ceil(n_simulations_per_life)))[
            : int(timesteps_per_life)
        ]
        # Calculate the un-degraded power production per cell (P = IV)
        nominal_power_per_cell = voltage_signal * current_signal  # W

        # 2. Calculate the up-time degradation voltage and indices where it reaches end-of-life
        # Calculate the on/off status (1: on, 0: off)
        on_off_status = np.where(current_signal > 0, 1, 0)

        # Calculate the degradation voltage in V/cell
        V_deg_uptime = np.cumsum(voltage_signal * on_off_status * self.steady_deg_rate * self.dt)[
            :-1
        ]
        # Shift the degradation profile so that no degradation is applied at hour 0
        V_deg = np.concat([np.zeros(1), V_deg_uptime])

        # Calculate the number of full replacements during the lifetime, using
        # the degradation at the end of the lifetime (prior to be adjusted for replacements)
        n_replacements = int(V_deg[-1] / self.d_eol)

        # Get the indices where replacements occur (V_deg >= replacement_number*d_eol)
        i_replacement = [
            int(np.argwhere((V_deg / self.d_eol) > i).flatten()[0])
            for i in range(1, n_replacements + 1)
        ]

        # NOTE: unsure if the rest of the function works if theres no replacements?
        # if not bool(i_replacement):
        #     return  # TODO: return values if no degradation

        # 3. Create the replacement schedule (number of replacements per year of the plant life)
        # Convert the replacement indices to years
        years_replaced = np.array(i_replacement) / timesteps_per_year
        # Round down because replacement occurs during the year
        years_with_replacements = np.floor(years_replaced)
        # Count the number of replacements per year
        # (in case there are multiple replacements per year)
        yrs, n_reps = np.unique(years_with_replacements, return_counts=True)

        # Build the replacement schedule
        replacement_schedule = np.zeros(self.plant_life)
        for y, n_rep in zip(yrs, n_reps):
            replacement_schedule[int(y)] = n_rep

        # 4. Adjust the degradation voltage profile to represent replacements
        # (degradation resets to near 0 after a replacement)

        # Iterate through the replacements
        i_rep_start = [0, *i_replacement]
        i_rep_end = [*i_replacement, len(V_deg)]

        # simulate replacements
        V_deg_lifetime = np.zeros(len(V_deg))
        for i_start, i_end in zip(i_rep_start, i_rep_end):
            # Subtract the degradation during the replacement from the following interval
            V_deg_lifetime[i_start:i_end] = V_deg[i_start:i_end] - V_deg[i_start]

        # 5. Calculate the degradation-adjusted stack current

        # Calculate the total cell voltage (nominal - degradation)
        # Voltage decreases as the system degrades
        voltage_signal_deg = (voltage_signal - V_deg_lifetime) * on_off_status

        # Re-calculate the 'nominal' stack current based on the degraded cell voltage
        # (current increases with degradation)
        I_deg = np.where(voltage_signal_deg > 0, nominal_power_per_cell / voltage_signal_deg, 0)

        # When feedstock limited, current can't increase and degradation results in power losses
        I_deg_final = np.where(I_deg > current_available, current_available, I_deg)

        # Get the indices where the year ends
        idx_year_end = np.arange(
            int(timesteps_per_year), int(timesteps_per_life), int(timesteps_per_year)
        )

        # Split the lifetime current and lifetime voltage signals so that they have a shape of
        # (timesteps_per_year, plant_life)
        I_per_year = np.array(np.split(I_deg_final, idx_year_end))
        V_per_year = np.array(np.split(voltage_signal_deg, idx_year_end))

        # Get the average time between replacements
        average_n_timesteps_replaced = np.diff(i_replacement).mean()

        # Convert the time between replacements from dt to hours
        replacement_period_hrs = average_n_timesteps_replaced / timesteps_per_hour

        return I_per_year, V_per_year, replacement_schedule, replacement_period_hrs

    def calc_feedstock_consumption(self, I_stack, n_cells):

        h2_consumed = ((I_stack * M_H2 * n_cells) / (n_H2 * faraday)) * (
            self.dt * self.config.n_stacks
        )  # kg/time step
        o2_consumed = ((I_stack * M_O2 * n_cells) / (n_O2 * faraday)) * (
            self.dt * self.config.n_stacks
        )  # kg/time step

        return h2_consumed, o2_consumed

    def calc_water_production(self, I_stack, n_cells):
        rated_h2o_out = ((I_stack * M_H2O * n_cells) / (n_H2O * faraday)) * (
            self.dt * self.config.n_stacks
        )  # kg/time step
        return rated_h2o_out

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

        # Sizing the cells
        # P = I*V = (J*A)*V
        rated_cell_power_kW = (self.J_curve[-1] * self.cell_active_area * self.V_curve[-1]) / 1e3
        stack_size = inputs["system_capacity"][0] / self.config.n_stacks

        n_cells = np.round(stack_size / rated_cell_power_kW)
        # Recalculate the rated power production based on final fuel cell sizing
        rated_power_production = rated_cell_power_kW * n_cells * self.config.n_stacks

        # Calculate the rated outputs of the system
        rated_I_stack, _ = self.calc_current(
            rated_power_production * 1e3, self.cell_active_area, n_cells, self.config.n_stacks
        )  # in A per stack

        # kg/time step
        rated_h2_consumed, rated_o2_consumed = self.calc_feedstock_consumption(
            rated_I_stack, n_cells
        )
        rated_h2o_out = self.calc_water_production(rated_I_stack, n_cells)
        rated_heat_out = rated_h2_consumed * self.config.hhv - rated_power_production  # in kW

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
        I_stack_from_h2 = (h2_in_kg_per_s * n_H2 * faraday) / (
            M_H2 * self.config.n_stacks * n_cells
        )
        I_stack_from_o2 = (o2_in_kg_per_s * n_O2 * faraday) / (
            M_O2 * self.config.n_stacks * n_cells
        )

        # 4. Take minimum current from power reference, hydrogen available, and oxygen available
        I_stack = np.minimum.reduce([commanded_I_stack, I_stack_from_h2, I_stack_from_o2])
        # in Amps per stack

        # 5. Calculate current density and voltage from I-V curve, all of these are per stack
        J_cell = I_stack / (self.cell_active_area)  # in A/cm^2

        # Calculate voltage and current
        if self.config.include_degradation_penalty:
            # 5a. Apply voltage degradation
            V_bol = V_J_curve(J_cell)  # in V

            I_from_inputs = np.minimum.reduce([I_stack_from_h2, I_stack_from_o2])
            I_for_power, V_cell, replacement_schedule, avg_replacement_time = (
                self.estimate_lifetime_performance(V_bol, I_from_inputs, I_stack.copy())
            )
            outputs["time_until_replacement"] = avg_replacement_time
            # transpose so we can use axis=0
            # V_cell = np.transpose(V_cell)
            # I_for_power = np.transpose(I_for_power)
            # h2_consumed, o2_consumed = self.calc_feedstock_consumption(I_deg_final, n_cells)
            # h2o_generated = self.calc_water_production(I_deg_final, n_cells)
            # power_generated = I_deg_final*V_cell*self.config.n_stacks*n_cells/1e3 # kW

            # # h2_consumed, o2_consumed, replacement_schedule, h2o_generated, power_generated
            # energy_generated = power_generated * (self.dt / 3600) # kWh
            # h2_consumed_kg = h2_consumed * (3600/self.dt) # kg/h
            # heat_generated = (h2_consumed_kg*self.config.hhv) - energy_generated # kWh
            # power_out = power_generated.flatten()[:self.n_timesteps]
            # outputs["annual_electricity_produced"] = energy_generated.sum(axis=1)

            # TODO: add outputs for below
            # outputs["annual_hydrogen_consumed"] = h2_consumed_kg.sum(axis=1)
            # outputs["annual_oxygen_consumed"] = (o2_consumed * (3600/self.dt)).sum(axis=1)
            # outputs["annual_water_produced"] = (h2o_generated* (3600/self.dt)).sum(axis=1)
            # outputs["annual_heat_produced"] = heat_generated.sum(axis=1)

        else:
            I_for_power = I_stack.copy().reshape(1, self.n_timesteps)
            V_cell = V_J_curve(J_cell)  # in V
            V_cell = V_cell.reshape(1, self.n_timesteps)
            replacement_schedule = np.zeros(self.plant_life)

        # 6. Calculate power output from current and voltage
        power_out = V_cell * I_for_power * n_cells * self.config.n_stacks / 1e3  # kW
        energy_out = power_out * (self.dt / 3600)  # kWh

        # 7. Calculate hydrogen and oxygen consumed and water produced
        #  based on electrochemical reactions (in kg/timestep)
        h2_consumed, o2_consumed = self.calc_feedstock_consumption(I_for_power, n_cells)
        h2o_generated = self.calc_water_production(I_stack, n_cells)

        # 8. Calculate heat generation from fuel cell
        heat_generated = (h2_consumed * (3600 / self.dt) * self.config.hhv) - energy_out  # in kW

        # Set Outputs
        # clip the electricity output to the system capacity
        outputs["rated_electricity_production"] = rated_power_production
        outputs["electricity_out"] = np.minimum(
            power_out.flatten()[: self.n_timesteps], rated_power_production
        )
        outputs["total_electricity_produced"] = np.sum(outputs["electricity_out"]) * (
            self.dt / 3600
        )

        max_power_generation = np.full(power_out.shape, rated_power_production).sum(axis=1)
        outputs["capacity_factor"] = power_out.sum(axis=1) / max_power_generation

        if self.config.include_degradation_penalty:
            # included degradation, have 2D outputs of lifetime performance
            outputs["annual_electricity_produced"] = energy_out.sum(axis=1)

        else:
            # did not include degradation, did not run lifetime performance
            outputs["annual_electricity_produced"] = outputs["total_electricity_produced"] * (
                1 / self.fraction_of_year_simulated
            )

        outputs["hydrogen_consumed"] = h2_consumed.flatten()[: self.n_timesteps]
        outputs["oxygen_consumed"] = o2_consumed.flatten()[: self.n_timesteps]
        outputs["water_out"] = h2o_generated.flatten()[: self.n_timesteps]
        outputs["heat_out"] = heat_generated.flatten()[: self.n_timesteps]

        # Set rated outputs
        outputs["rated_h2_consumed"] = rated_h2_consumed
        outputs["rated_o2_consumed"] = rated_o2_consumed
        outputs["rated_water_production"] = rated_h2o_out
        outputs["rated_heat_production"] = rated_heat_out
        outputs["rated_stack_efficiency"] = rated_power_production / (
            rated_heat_out + rated_power_production
        )

        # Set replacement parameters
        outputs["replacement_schedule"] = replacement_schedule
        # The replacement_schedule is the fraction of the total capacity that is replaced per year
        # The replacement_schedule may be used in the finance model if the replacement_cost_percent
        # is specified in the tech_config under
        # ['model_inputs']['finance_parameters']['capital_items']['replacement_cost_percent']

    # def create_bol_curve(
    #     self, rated_h2_consumed, rated_I_stack, rated_power_production, n_cells, n_stacks
    # ):
    #     """
    #     Create the beginning-of-life (BOL) efficiency curve for the fuel cell stack.

    #     Args:
    #         rated_h2_consumed (float): rated hydrogen consumption in kg/time step
    #         rated_I_stack (float): rated stack current
    #         rated_power_production (float): rated power production in kWh
    #         n_cells (int): number of cells in the stack
    #         n_stacks (int): number of stacks in the system

    #     Returns:
    #         None
    #     Creates an entry in the stack_info dictionary with the BOL efficiency curve information.
    #     """

    #     # Calculate the stack current and voltage based on the rated power production
    #     stack_I, JV_curve = self.calc_current(
    #         rated_power_production * 1000, self.cell_active_area, n_cells, n_stacks
    #     )
    #     stack_J = stack_I / self.cell_active_area
    #     stack_V = JV_curve(stack_J)

    #     # Calculate the efficiency in kg of H2 consumed per kWh of power produced
    #     kg_per_kWh = rated_h2_consumed / rated_power_production

    #     # Store the calculated efficiency in the stack info dictionary
    #     data = {
    #         "Power [kWh]": rated_power_production,
    #         "Current": stack_I,
    #         "Cell Voltage": stack_V,
    #         "H2 Consumed": rated_h2_consumed,
    #         "Efficiency [kg/kWh]": kg_per_kWh,
    #     }
    #     self.stack_info["BOL Efficiency Curve Info"] = data

    # def calculate_eol_drops(self, eol_rated_eff_drop_percent, n_cells, n_stacks):
    #     """
    #     Calculate the voltage and current drops at the end of life (EOL) based on the
    #     rated efficiency drop.

    #     Args:
    #         eol_rated_eff_drop_percent (float): efficiency drop at EOL in percent
    #         n_cells (int): number of cells in the stack
    #         n_stacks (int): number of stacks in the system

    #     Returns:
    #         tuple (float, float): voltage drop and current drop at EOL
    #     """
    #     # Calculate the voltage and current drops at EOL
    #     rated_power = self.stack_info["BOL Efficiency Curve Info"]["Power [kWh]"]
    #     rated_current = self.stack_info["BOL Efficiency Curve Info"]["Current"]
    #     rated_voltage = self.stack_info["BOL Efficiency Curve Info"]["Cell Voltage"]
    #     rated_h2_consumed = self.stack_info["BOL Efficiency Curve Info"]["H2 Consumed"]
    #     bol_eff_kg_per_kWh = self.stack_info["BOL Efficiency Curve Info"]["Efficiency [kg/kWh]"]
    #     # Calculate the EOL efficiency from the BOL efficiency and the rated efficiency drop
    #     eol_eff_kg_per_kWh = bol_eff_kg_per_kWh * (1 - eol_rated_eff_drop_percent / 100)
    #     # Apply the EOL efficiency to calculate the consumed hydrogen at EOL
    #     eol_h2_consumed = (
    #         eol_eff_kg_per_kWh * rated_power
    #     )  # assuming rated_power is in kWh and eol_eff_kg_per_kWh is in kg/kWh
    #     # Calculate the total current and voltage at EOL based on the consumed hydrogen
    #     #   and rated power
    #     I_tot_eol = rated_current * (rated_h2_consumed / eol_h2_consumed)
    #     v_tot_eol = (rated_power * 1000) / (I_tot_eol * n_stacks * n_cells)
    #     # Find the voltage and current difference at EOL from the rated values
    #     v_d_eol = v_tot_eol - rated_voltage  # Note: voltage drops, so this should be negative
    #     i_d_eol = I_tot_eol - rated_current

    #     return v_d_eol, i_d_eol

    # def current_efficiency_adjustment_for_degradation(
    #     self, I_in, I_stack_from_h2, I_stack_from_o2, V_bol, V_deg
    # ):
    #     """
    #     Adjust the input current based on the voltage degradation.

    #     Args:
    #         I_in (np.ndarray): input current
    #         I_stack_from_h2 (np.ndarray): max current allowed from hydrogen supply
    #         I_stack_from_o2 (np.ndarray): max current allowed from oxygen supply
    #         V_bol (np.ndarray): voltage at beginning of life
    #         V_deg (np.ndarray): degraded voltage

    #     Returns:
    #         np.ndarray: adjusted current
    #     """
    #     # Adjust current with an efficiency factor based on voltage degradation
    #     V_ratio = V_deg / V_bol
    #     I_adj = I_in / V_ratio
    #     # Ensure the adjusted current does not exceed the max allowed from H2 and O2
    #     I_adj = np.minimum.reduce([I_adj, I_stack_from_h2, I_stack_from_o2])
    #     return I_adj

    # def calculate_degradation(self, degradation_penalty, voltage_signal):
    #     """
    #     Calculate the voltage degradation over time based on the degradation penalty.

    #     Args:
    #         degradation_penalty (float): degradation rate per timestep
    #         voltage_signal (np.ndarray): voltage signal over time

    #     Returns:
    #         tuple (np.ndarray, np.ndarray): voltage degradation and number of operating timesteps
    #     """

    #     # calculate the number of hours the system is operating
    #     on_off_status = np.where(voltage_signal > 0, 1, 0)
    #     # calculate the uptime degradation
    #     V_deg_uptime = np.cumsum(voltage_signal*on_off_status*degradation_penalty*self.dt)[:-1]
    #     V_deg = np.concat([np.zeros(1), V_deg_uptime]) # no degradation at hour 0
    #     voltage_signal_deg = (voltage_signal*on_off_status) - V_deg

    #     return voltage_signal_deg, np.sum(on_off_status)
    #     []

    #     # # Apply degradation based on the degradation rate
    #     # voltage_degradation = np.zeros(self.n_timesteps)
    #     # if degradation_penalty == 0:
    #     #     return voltage_degradation, None
    #     # fc_operating = voltage_signal != 0
    #     # n_operating = np.cumsum(fc_operating) - 1
    #     # # TODO: what units is degradation_penalty in? Is it per timestep or per hour?
    #     # voltage_degradation = np.where(
    #     #     fc_operating, voltage_signal - (degradation_penalty * n_operating), 0.0
    #     # )
    #     # # Find the difference between the original voltage and the degraded voltage
    #     # v_diff = voltage_signal - voltage_degradation
    #     # return v_diff, n_operating

    # def calc_stack_replacement_info(self, deg_signal):
    #     """Stack life optimistic estimate based on rated efficiency
    #     Args:
    #         deg_signal (np.ndarray): degradation signal over time

    #     Returns:
    #         tuple (float, float): time until replacement based on existence and operation

    #     """
    #     # [V] degradation at end of simulation
    #     d_sim = -deg_signal[-1]

    #     # fraction of life that has been "spent" during simulation
    #     frac_of_life_used = d_sim / self.eol_voltage_drop

    #     print("Fraction of life used: ", frac_of_life_used)
    #     print("Degradation signal at end of simulation: ", d_sim)
    #     print("EOL voltage drop: ", self.eol_voltage_drop)
    #     # number of hours simulated
    #     sim_time_dt = len(deg_signal)
    #     # number of hours operating (not always equal to simulation time)
    #     # bases eol on the number of timesteps where the fuel cell was active
    #     operational_time_dt = self.n_operating[-1] + 1

    #     # time between replacement [hrs] based on number of hours operating
    #     t_eod_operation_based = (1 / frac_of_life_used) * operational_time_dt  # [hrs]
    #     # time between replacement [hrs] based on simulation length
    #     t_eod_existance_based = (1 / frac_of_life_used) * sim_time_dt
    #     # CF shouldn't be different
    #     # just report out one capacity factor
    #     self.frac_of_life_used = frac_of_life_used
    #     self.percent_of_sim_operating = operational_time_dt / sim_time_dt

    #     print("Time until replacement (operation based): ", t_eod_operation_based)
    #     print("Time until replacement (existence based): ", t_eod_existance_based)

    #     return t_eod_existance_based, t_eod_operation_based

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

        J_curve = np.array([0.0, 0.0356, 0.05413333, 0.0796, 0.11366667, 0.244, 0.454])  # in A/cm^2
        voltage_curve = np.array([1.0, 0.987, 0.936, 0.884, 0.838, 0.786, 0.736])  # in V
        power_curve = (
            np.array(
                [
                    0.0,
                    35.16666667,
                    50.53333333,
                    70.33333333,
                    95.46666667,
                    191.66666667,
                    334.33333333,
                ]
            )
            / 1e3
        )  # in W/cm^2

        # IV curves as a function of time
        # Function to calculate voltage from current density
        V_coefs = np.polyfit(J_curve, voltage_curve, 3)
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
