"""
Simple-Cycle Natural Gas Plant
==============================

Connecting demand and a natural gas plant to determine plant size viability.

This example runs a simulation of a simple-cycle natural gas plant with one
239 MW turbine that tries to serve a flat 200 MW load at the NLR Flatirons
Campus in Boulder, CO, where thermodynamic effects mean the performance of the
natural gas plant can vary significantly with ambient conditions.

The example connects demand to the natural gas plant, and then the results are
piped through the statistical components to analyze the demand satisfaction as
well as summary statistics of the headroom of the natural gas plant.

Overall, this demonstrates that 239 MW of natural gas capacity may not always
be sufficient to meet a flat 200 MW load due to ambient condition variability.
The statistical analysis components help quantify this variability and provide
insights into the reliability of the natural gas plant under different ambient
conditions.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["natural-gas", "goes-aggregated", "solar", "profast", "headroom"]  # noqa: E501
# sphinx_gallery_end_ignore

import matplotlib.pyplot as plt

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import load_yaml, temp_chdir


# configuration
do_plots = False  # flip to True to show the plots

# import the configuration files and create an H2Integrate model
example_dir = EXAMPLE_DIR / "advanced/natural_gas_statistical"
driver_config = load_yaml(example_dir / "driver_config.yaml")
tech_config = load_yaml(example_dir / "tech_config.yaml")
plant_config = load_yaml(example_dir / "plant_config.yaml")
with temp_chdir(example_dir):
    h2i = H2IntegrateModel(
        {
            "name": "natural_gas_statistical",
            "driver_config": driver_config,
            "technology_config": tech_config,
            "plant_config": plant_config,
        }
    )
    h2i.run()

# print the electricity surplus and deficit statistics
print("OUTPUT STATISTICS")
print(
    f"\tNET SURPLUS: "
    f"{h2i.model.get_val('output_stats.net_electricity_surplus', units='MW*h')[0]:.2f} MWh"
)
print(
    f"\tNET DEFICIT: "
    f"{h2i.model.get_val('output_stats.net_electricity_deficit', units='MW*h')[0]:.2f} MWh"
)
print(
    f"\tHOURS MEETING DEMAND: "
    f"{h2i.model.get_val('output_stats.ratio_timestep_electricity_surplus')[0] * 100.0:.2f}%"
)
print(
    f"\tHOURS BELOW DEMAND: "
    f"{h2i.model.get_val('output_stats.ratio_timestep_electricity_deficit')[0] * 100.0:.2f}%"
)

# print the headroom statistics
print("HEADROOM STATISTICS:")
print(f"\tMIN: {h2i.model.get_val('headroom_stats.electricity_min', units='MW')[0]:.2f} MW")
print(f"\tMEDIAN: {h2i.model.get_val('headroom_stats.electricity_median', units='MW')[0]:.2f} MW")
print(f"\tMEAN: {h2i.model.get_val('headroom_stats.electricity_mean', units='MW')[0]:.2f} MW")
print(f"\tMAX: {h2i.model.get_val('headroom_stats.electricity_max', units='MW')[0]:.2f} MW")
for pct, val in zip(
    h2i.model.plant.headroom_stats.SummaryStatisticsPerformanceModel.config.percentiles,
    h2i.model.get_val("headroom_stats.electricity_percentiles", units="MW"),
):
    print(f"\tPERCENTILE {pct:<6.3f}: {val:.2f} MW")

if do_plots:

    def compute_density_ideal(temperature, pressure):
        R = 8.314  # Universal gas constant in J/(mol*K)
        M = 0.02897  # Molar mass of air in kg/mol
        density = (pressure * M) / (R * (temperature + 273.15))
        return density

    # plot the electricity output of the natural gas plant...
    fig, ax = plt.subplots()
    ax.plot(h2i.model.get_val("natural_gas_plant.electricity_out"))
    ax.set_xlabel("hour index of year, $h$ (hours)")
    ax.set_ylabel("NGCT power output, $P_{\\mathrm{NG}}$ (MW)")
    plt.show()

    # plot the density, natural gas consumption, and electricity output of the NG plant
    fig, axes = plt.subplots(3, 1, sharex=True)
    axes[0].plot(
        compute_density_ideal(
            h2i.model.get_val("natural_gas_plant.solar_resource_data")["temperature"],
            h2i.model.get_val("natural_gas_plant.solar_resource_data")["pressure"] * 100,
        ),
        label="density",
    )

    axes[1].plot(
        h2i.model.get_val("natural_gas_plant.natural_gas_consumed", units="MMBtu/h"), label="NG"
    )

    axes[2].plot(h2i.model.get_val("natural_gas_plant.electricity_out"))

    axes[0].set_ylabel("density, \n $\\rho$ (kg/m$^3$)")
    axes[1].set_ylabel("NG consumption, \n $Q_{\\mathrm{NG}}$ (MMBtu/h)")
    axes[2].set_ylabel("NGCT power \n output, $P_{\\mathrm{NG}}$ (MW)")
    axes[-1].set_xlabel("hour index of year, $h$ (hours)")
    plt.show()
