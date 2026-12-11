import numpy as np
import openmdao.api as om
import matplotlib.pyplot as plt

from h2integrate.converters.hydrogen.PEM_h2_fuel_cell import PEMH2FuelCellPerformanceModel


def calc_current(
    system_power_reference, cell_area, n_cells, n_stacks, fc_degradation_schedule=None
):
    """_summary_

    Args:
        system_power_reference (np.ndarray): power demanded of the entire system in W
        cell_area (float): cell active area in cm^2
        n_cells (int): number of cells per stack
        n_stacks (int): number of stacks in the system
        fc_degradation_schedule (np.ndarray, optional): degradation schedule of the fuel cell
            over time. Defaults to None.

    Returns:
            tuple(np.ndarray, np.poly1d): stack current and
                function to convert from current density to voltage
    """
    # Calculates the current and voltage from IV curve based on power reference
    # Applies degradation schedule if provided
    #   These current, voltage and power values are from the fuel cell data collected here: https://github.com/ECSIM/pem-dataset1
    #   Using the data from the "Activation Test MEA Standard Protocol (Repeat)" case
    if fc_degradation_schedule is not None:
        fc_degradation_schedule = np.array(fc_degradation_schedule)
    else:
        fc_degradation_schedule = np.zeros_like(system_power_reference)

    J_curve = np.array([0.0356, 0.05413333, 0.0796, 0.11366667, 0.244, 0.454])  # in A/cm^2
    voltage_curve = np.array([0.987, 0.936, 0.884, 0.838, 0.786, 0.736])  # in V
    power_curve = (
        np.array([35.16666667, 50.53333333, 70.33333333, 95.46666667, 191.66666667, 334.33333333])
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


J_curve = np.array([0.0356, 0.05413333, 0.0796, 0.11366667, 0.244, 0.454])
voltage_curve = np.array([0.987, 0.936, 0.884, 0.838, 0.786, 0.736])
power_curve = (
    np.array([35.16666667, 50.53333333, 70.33333333, 95.46666667, 191.66666667, 334.33333333]) / 1e3
)  # in W/cm^2

# adjust this to work in this script
cell_area = 400  # cm^2, adjust this to the actual cell area
initial_I = J_curve * cell_area
eol_rated_efficiency = 10
n_stacks = 60
n_cells = 178
rated_power_production = 1500  # adjust this to the rated power of your system
power_command_signal = np.arange(0.1, 1.1, 0.1) * rated_power_production
stack_I, JV_curve = calc_current(power_command_signal * 1000, cell_area, n_cells, n_stacks)
stack_J = stack_I / cell_area
stack_V = JV_curve(stack_J)


rated_current = stack_I[-1]  # adjust this to the rated current of your system
rated_voltage = stack_V[-1]  # adjust this to the rated voltage of your system
rated_hydrogen = 76.5
bol_eff_kg_per_kWh = rated_hydrogen / rated_power_production
eol_eff_kg_per_kWh = bol_eff_kg_per_kWh * (1 - eol_rated_efficiency / 100)
eol_h2_consumed = (
    eol_eff_kg_per_kWh * rated_power_production
)  # assuming rated_power is in kWh and eol_eff_kg_per_kWh is in kg/kWh
I_tot_eol = rated_current * (rated_hydrogen / eol_h2_consumed)
new_I = stack_I * (rated_hydrogen / eol_h2_consumed)
v_tot_eol = (rated_power_production * 1000) / (I_tot_eol * n_stacks * n_cells)
new_V = (power_command_signal * 1000) / (new_I * n_stacks * n_cells)
v_d_eol = v_tot_eol - rated_voltage  # Note: voltage drops, so this should be negative
i_d_eol = I_tot_eol - rated_current

print("EOL Voltage Drop: ", v_d_eol)
print("EOL Current Drop: ", i_d_eol)

v_check = stack_V - 0.04
check_eff = v_check / stack_V
i_check = stack_I / check_eff

v_eol_curve = stack_V + v_d_eol
check_eff_eol = v_eol_curve / stack_V
i_eol_curve_approx = stack_I / check_eff_eol

# print("v_check: ", v_check)
# print("check_eff: ", check_eff)
# print("i_check: ", i_check)
# print("v_eol_curve: ", v_eol_curve)
# print("check_eff_eol: ", check_eff_eol)
# print("i_eol_curve_approx: ", i_eol_curve_approx)
# print("Initial I: ", stack_I)
# print("Initial V: ", stack_V)


# calculate voltage drop value per hour
total_voltage_drop = v_d_eol
voltage_drop_per_hour = -0.07 / 20000
print("Voltage drop per hour: ", voltage_drop_per_hour)


plt.figure(figsize=(8, 5))
plt.plot(initial_I, voltage_curve, marker="o", linestyle="-", linewidth=2, label="Stack V-I, data")
plt.plot(stack_I, stack_V, marker=".", linestyle="-", linewidth=2, label="Curve fit V-I")
plt.plot(new_I, new_V, marker="x", linestyle="--", linewidth=2, label="New V-I from efficiency")
plt.plot(i_check, v_check, marker="s", linestyle=":", linewidth=2, label="V Check, mid-drop approx")
plt.plot(
    i_eol_curve_approx,
    v_eol_curve,
    marker="d",
    linestyle="--",
    linewidth=2,
    label="EOL V-I, approx",
)
plt.xlabel("Current ($A$)")
plt.ylabel("Voltage (V)")
plt.title("Polarization Curve")
plt.grid(True, linestyle="--", alpha=0.6)
plt.tight_layout()
plt.ylim(0.5, 1.1)
plt.xlim(0, 250)
plt.legend()

# plt.show()

# run FC model to test
n_timesteps = 24 * 7
n_timesteps = 8760
plant_config = {
    "plant": {
        "plant_life": 30,
        "simulation": {
            "n_timesteps": n_timesteps,
            "dt": 3600,
        },
    },
}
config = {
    "model_inputs": {
        "performance_parameters": {
            "system_capacity_kw": 1500.0,
            "n_stacks": 60,
            "stack_temperature_K": 278.0,
            "hhv": 39.4,  # kWh/kg
            "eol_eff_percent_loss": 10.0,  # percent
            "include_degradation_penalty": False,
            "degradation_penalty": 0,  # example value, adjust as needed
        }
    }
}

prob = om.Problem()
print("Tech Config: ", config)
print("Plant Config: ", plant_config)

fuel_cell = PEMH2FuelCellPerformanceModel(
    plant_config=plant_config, tech_config=config, driver_config={}
)

prob.model.add_subsystem("fuel_cell", fuel_cell, promotes=["*"])

prob.setup()

# Provide ample hydrogen and oxygen to run at the default command (rated capacity)
hydrogen_input = np.ones(n_timesteps) * 200.0  # kg/h
oxygen_input = np.ones(n_timesteps) * 2000.0  # kg/h

prob.set_val("fuel_cell.hydrogen_in", hydrogen_input, units="kg/h")
prob.set_val("fuel_cell.oxygen_in", oxygen_input, units="kg/h")
prob.set_val("fuel_cell.electricity_command_value", np.ones(n_timesteps) * 1000.0, units="kW")

prob.run_model()

electricity_output_1 = prob.get_val("fuel_cell.electricity_out", units="kW")
hydrogen_consumed_1 = prob.get_val("fuel_cell.hydrogen_consumed", units="kg/h")
oxygen_consumed = prob.get_val("fuel_cell.oxygen_consumed", units="kg/h")
water_out = prob.get_val("fuel_cell.water_out", units="kg/h")
print("Electricity Output: ", electricity_output_1)
print("Hydrogen Consumed: ", hydrogen_consumed_1)
print("Oxygen Consumed: ", oxygen_consumed)
print("Water Out: ", water_out)
print("Time until replacement: ", prob.get_val("fuel_cell.time_until_replacement"))
print("Replacement Schedule: ", prob.get_val("fuel_cell.replacement_schedule"))

prob = om.Problem()

config = {
    "model_inputs": {
        "performance_parameters": {
            "system_capacity_kw": 1500.0,
            "n_stacks": 60,
            "stack_temperature_K": 278.0,
            "hhv": 39.4,  # kWh/kg
            "eol_eff_percent_loss": 10.0,  # percent
            "include_degradation_penalty": True,
            "degradation_penalty": voltage_drop_per_hour
            * -1
            * 0.35,  # example value, adjust as needed
        }
    }
}

print("Tech Config: ", config)
print("Plant Config: ", plant_config)

fuel_cell = PEMH2FuelCellPerformanceModel(
    plant_config=plant_config, tech_config=config, driver_config={}
)

prob.model.add_subsystem("fuel_cell", fuel_cell, promotes=["*"])

prob.setup()

# Provide ample hydrogen and oxygen to run at the default command (rated capacity)
hydrogen_input = np.ones(n_timesteps) * 200.0  # kg/h
oxygen_input = np.ones(n_timesteps) * 2000.0  # kg/h

prob.set_val("fuel_cell.hydrogen_in", hydrogen_input, units="kg/h")
prob.set_val("fuel_cell.oxygen_in", oxygen_input, units="kg/h")
prob.set_val("fuel_cell.electricity_command_value", np.ones(n_timesteps) * 1000.0, units="kW")

prob.run_model()

electricity_output_2 = prob.get_val("fuel_cell.electricity_out", units="kW")
hydrogen_consumed_2 = prob.get_val("fuel_cell.hydrogen_consumed", units="kg/h")
oxygen_consumed = prob.get_val("fuel_cell.oxygen_consumed", units="kg/h")
water_out = prob.get_val("fuel_cell.water_out", units="kg/h")
print("Electricity Output: ", electricity_output_2)
print("Hydrogen Consumed: ", hydrogen_consumed_2)
print("Oxygen Consumed: ", oxygen_consumed)
print("Water Out: ", water_out)
# print("Oxygen Consumed: ", oxygen_consumed)
# print("Water Out: ", water_out)
print("Time until replacement: ", prob.get_val("fuel_cell.time_until_replacement"))
print("Replacement Schedule: ", prob.get_val("fuel_cell.replacement_schedule"))


prob = om.Problem()

config = {
    "model_inputs": {
        "performance_parameters": {
            "system_capacity_kw": 1500.0,
            "n_stacks": 60,
            "stack_temperature_K": 278.0,
            "hhv": 39.4,  # kWh/kg
            "eol_eff_percent_loss": 10.0,  # percent
            "include_degradation_penalty": True,
            # "degradation_penalty": 0,  # example value, adjust as needed
            "degradation_penalty": voltage_drop_per_hour * -1,  # example value, adjust as needed
        }
    }
}

print("Tech Config: ", config)
print("Plant Config: ", plant_config)

fuel_cell = PEMH2FuelCellPerformanceModel(
    plant_config=plant_config, tech_config=config, driver_config={}
)

prob.model.add_subsystem("fuel_cell", fuel_cell, promotes=["*"])

prob.setup()

# Provide ample hydrogen and oxygen to run at the default command (rated capacity)
hydrogen_input = np.ones(n_timesteps) * 200.0  # kg/h
oxygen_input = np.ones(n_timesteps) * 2000.0  # kg/h

prob.set_val("fuel_cell.hydrogen_in", hydrogen_input, units="kg/h")
prob.set_val("fuel_cell.oxygen_in", oxygen_input, units="kg/h")
prob.set_val("fuel_cell.electricity_command_value", np.ones(n_timesteps) * 1000.0, units="kW")

prob.run_model()

electricity_output_3 = prob.get_val("fuel_cell.electricity_out", units="kW")
hydrogen_consumed_3 = prob.get_val("fuel_cell.hydrogen_consumed", units="kg/h")
oxygen_consumed = prob.get_val("fuel_cell.oxygen_consumed", units="kg/h")
water_out = prob.get_val("fuel_cell.water_out", units="kg/h")
print("Electricity Output: ", electricity_output_3)
print("Hydrogen Consumed: ", hydrogen_consumed_3)
print("Oxygen Consumed: ", oxygen_consumed)
print("Water Out: ", water_out)
print("Time until replacement: ", prob.get_val("fuel_cell.time_until_replacement"))
print("Replacement Schedule: ", prob.get_val("fuel_cell.replacement_schedule"))

# plot the two electricity outputs and compare

plt.figure()
plt.plot(electricity_output_1, label="Electricity without degradation")
plt.plot(electricity_output_2, label="Electricity with degradation - 60000 hour life")
plt.plot(electricity_output_3, label="Electricity with degradation - 20000 hour life")
plt.xlabel("Time Step")
plt.ylabel("Electricity Output (kW)")
plt.ylim(910, 1090)
plt.grid(True)
plt.legend()

# plot hydrogen consumed for each case
plt.figure()
plt.plot(hydrogen_consumed_1, label="Hydrogen Consumed - no degradation")
plt.plot(hydrogen_consumed_2, label="Hydrogen Consumed - 60000 hour life")
plt.plot(hydrogen_consumed_3, label="Hydrogen Consumed - 20000 hour life")
plt.xlabel("Time Step")
plt.ylabel("Hydrogen Consumed (kg/h)")
plt.grid(True)
plt.legend()
plt.ylim([45, 55])
plt.show()
