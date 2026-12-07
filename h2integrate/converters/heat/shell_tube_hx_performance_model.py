import warnings
from math import log
from pathlib import Path
from functools import lru_cache

import numpy as np
import openmdao.api as om
from attrs import field, define, validators
from scipy.optimize import root_scalar
from CoolProp.CoolProp import PT_INPUTS, PropsSI, AbstractState, extract_backend, extract_fractions

from h2integrate.core.utilities import BaseConfig, merge_shared_inputs
from h2integrate.core.model_baseclass import PerformanceModelBaseClass
from h2integrate.core.supported_models import register
from h2integrate.core.commodity_stream_definitions import (
    multivariable_streams,
    add_multivariable_output,
)


@lru_cache(maxsize=256)
def fluid_temperature_limits_C(fluid_name: str, P_bar: float) -> tuple[float, float]:
    """Return the single-phase liquid temperature window of a CoolProp fluid.

    Args:
        fluid_name (str): CoolProp fluid name, e.g. "Water" or "INCOMP::MEG-30%".
        P_bar (float): Absolute pressure in bar.

    Returns:
        tuple[float, float]: ``(T_min_C, T_sat_C)``. ``T_min_C`` is the lowest temperature
        CoolProp supports for the fluid (the triple point for water). ``T_sat_C`` is the
        saturated-liquid (boiling) temperature at ``P_bar``; it is ``inf`` when the
        pressure is at or above the critical pressure, or when CoolProp has no
        saturation data for the fluid (e.g. incompressible mixtures).
    """
    T_min_C = PropsSI("Tmin", fluid_name) - 273.15
    try:
        if P_bar * 1e5 >= PropsSI("pcrit", fluid_name):
            return T_min_C, np.inf
        T_sat_C = PropsSI("T", "P", P_bar * 1e5, "Q", 0, fluid_name) - 273.15
    except ValueError:
        T_sat_C = np.inf
    return T_min_C, T_sat_C


@define(kw_only=True)
class ShellTubeHXPerformanceModelConfig(BaseConfig):
    """
    Configuration class for the ShellTubeHXPerformanceModel.

    The heat exchanger connects two multivariable fluid streams:

    * ``process_fluid`` — tube-side fluid; the fluid heated/cooled by the HX
      that continues to a downstream component.
    * ``working_fluid`` — shell-side fluid; the utility fluid that brings
      heat to (or removes heat from) the process fluid.

    Attributes:
        process_fluid_temp_C (float): Default process (tube-side) inlet temperature in degC. Must be
            within the single-phase liquid range of ``process_fluid_name`` at
            ``process_fluid_pressure_bar`` (at or above the fluid's minimum temperature and
            below its boiling point).
        working_fluid_temp_C (float): Default working (shell-side) inlet temperature in degC. Must
            be within the single-phase liquid range of ``working_fluid_name`` at
            ``working_fluid_pressure_bar``.
        process_fluid_mass_flow_kg_s (float): Default process mass flow rate in kg/s.
        working_fluid_mass_flow_kg_s (float): Default working mass flow rate in kg/s.
        process_fluid_pressure_bar (float): Default process inlet pressure in bar. Defaults to 1.0.
        working_fluid_pressure_bar (float): Default working inlet pressure in bar. Defaults to 1.0.
        N_tubes (int): Number of tubes in the heat exchanger.
        N_passes (int): Number of tube passes.
        L_tube_m (float): Length of each tube in meters.
        D_o_m (float): Outer diameter of the tubes in meters.
        t_wall_m (float): Wall thickness of the tubes in meters.
        D_shell_m (float): Diameter of the shell in meters.
        tube_material (str): Material of the tubes in the heat exchanger. Possible values are:
            "carbon_steel", "stainless_304", "copper". Defaults to "carbon_steel".
        shell_material (str): Material of the shell in the heat exchanger. Possible values are:
            "carbon_steel", "stainless_304", "copper". Defaults to "carbon_steel".
        process_fluid_name (str): CoolProp fluid name for the process stream. Defaults to "Water".
        working_fluid_name (str): CoolProp fluid name for the working stream. Defaults to "Water".
        k_wall_W_mK (float): Tube wall thermal conductivity in W/m-K. If None, the value
            is taken from ``tube_material``. Defaults to None.
        t_shell_m (float): Shell wall thickness in meters. Defaults to 0.02.
        N_seg (int): Number of axial segments used to discretize the HX. Defaults to 20.
        R_fi_m2K_W (float): Tube-side (inner) fouling resistance in m^2-K/W. Defaults to 1e-4.
        R_fo_m2K_W (float): Shell-side (outer) fouling resistance in m^2-K/W. Defaults to 2e-4.
        pitch_m (float): Tube pitch in meters. If None, ``1.1 * D_o_m`` is used. Defaults to None.
        baffle_spacing_m (float): Shell-side baffle spacing in meters. Defaults to 0.20.
        baffle_cut (float): Baffle cut as a fraction of the shell diameter (0-1). Defaults to 0.20.
        layout (str): Tube layout. Possible values are: "triangular", "square".
            Defaults to "triangular".
        shell_model (str): Shell-side heat transfer correlation. Possible values are:
            "kern".
            Defaults to "kern".
        F_shell (float): Correction factor applied to the shell-side heat transfer coefficient.
            Defaults to 0.8.
        use_SiederTate_tube (bool): Whether to use the Sieder-Tate correlation for turbulent
            tube-side flow (otherwise Dittus-Boelter). Defaults to True.
        use_wall_viscosity_correction (bool): Whether to apply the wall viscosity correction
            in the Sieder-Tate correlation. Defaults to True.
        Re_laminar_max (float): Upper Reynolds number limit for laminar flow. Defaults to 2300.
        Re_turb_min (float): Lower Reynolds number limit for turbulent flow. Defaults to 4000.
        eta_pump (float): Pump efficiency (0-1] used to compute pumping power. Defaults to 0.7.
        U_loss_W_m2K (float): Overall heat loss coefficient from shell to ambient in W/m^2-K.
            Defaults to 0.0 (adiabatic shell).
        T_amb_C (float): Ambient temperature for shell heat loss in degC. Defaults to 25.0.
        T0_env_K (float): Dead-state (environment) temperature for exergy analysis in K.
            Defaults to 298.15.
        pinch_threshold_K (float): Minimum temperature approach below which a pinch warning
            is flagged, in K. Defaults to 3.0.
        min_inlet_temp_diff_K (float): Inlet temperature difference, in K, below which a timestep
            is treated as having no heat transfer (outlet temperatures equal inlet
            temperatures). Must be greater than 0.002 K. Defaults to 0.01.
        fzero_tol (float): Absolute cold-outlet temperature tolerance in degC for the
            shooting-method bisection, in addition to SciPy's relative tolerance.
            Defaults to 1e-6.
        fzero_maxit (int): Maximum number of iterations for the shooting-method bisection.
            Defaults to 50.
        enable_plot (bool): Whether to enable plotting of the HX performance. Defaults to False.
        plot_dir (str | None): Directory to save plots if plotting is enabled. Defaults to None.
        show_plot (bool): Whether to display plots interactively. Defaults to False.
        print_summary (bool): Whether to print a detailed summary at each timestep.
            Defaults to False.
    """

    process_fluid_temp_C: float = field()
    working_fluid_temp_C: float = field()
    process_fluid_mass_flow_kg_s: float = field(validator=validators.gt(0))
    working_fluid_mass_flow_kg_s: float = field(validator=validators.gt(0))
    process_fluid_pressure_bar: float = field(default=1.0, validator=validators.gt(0))
    working_fluid_pressure_bar: float = field(default=1.0, validator=validators.gt(0))
    N_tubes: int = field(validator=validators.gt(0))
    N_passes: int = field(validator=validators.gt(0))
    L_tube_m: float = field(validator=validators.gt(0))
    D_o_m: float = field(validator=validators.gt(0))
    t_wall_m: float = field(validator=validators.gt(0))
    D_shell_m: float = field(validator=validators.gt(0))
    tube_material: str = field(default="carbon_steel")
    shell_material: str = field(default="carbon_steel")
    process_fluid_name: str = field(default="Water")
    working_fluid_name: str = field(default="Water")
    k_wall_W_mK: float | None = field(default=None, validator=validators.optional(validators.gt(0)))
    t_shell_m: float = field(default=0.02, validator=validators.gt(0))
    N_seg: int = field(default=20, validator=validators.gt(0))
    R_fi_m2K_W: float = field(default=1e-4, validator=validators.ge(0))
    R_fo_m2K_W: float = field(default=2e-4, validator=validators.ge(0))
    pitch_m: float | None = field(default=None, validator=validators.optional(validators.gt(0)))
    baffle_spacing_m: float = field(default=0.20, validator=validators.gt(0))
    baffle_cut: float = field(default=0.20, validator=[validators.ge(0), validators.lt(1)])
    layout: str = field(default="triangular", validator=validators.in_(["triangular", "square"]))
    shell_model: str = field(
        default="kern",
        converter=str.lower,
        validator=validators.in_(["kern"]),
    )
    F_shell: float = field(default=0.8, validator=validators.gt(0))
    use_SiederTate_tube: bool = field(default=True)
    use_wall_viscosity_correction: bool = field(default=True)
    Re_laminar_max: float = field(default=2300.0, validator=validators.gt(0))
    Re_turb_min: float = field(default=4000.0, validator=validators.gt(0))
    eta_pump: float = field(default=0.7, validator=[validators.gt(0), validators.le(1)])
    U_loss_W_m2K: float = field(default=0.0, validator=validators.ge(0))
    T_amb_C: float = field(default=25.0)
    T0_env_K: float = field(default=298.15, validator=validators.gt(0))
    pinch_threshold_K: float = field(default=3.0, validator=validators.ge(0))
    # The shooting bracket is [Tc_in + 1e-3, Th_in - 1e-3], so it needs more than 2 mK
    min_inlet_temp_diff_K: float = field(default=0.01, validator=validators.gt(2e-3))
    fzero_tol: float = field(default=1e-6, validator=validators.gt(0))
    fzero_maxit: int = field(default=50, validator=validators.gt(0))
    enable_plot: bool = field(default=False)
    plot_dir: str | None = field(default=None)
    show_plot: bool = field(default=False)
    print_summary: bool = field(default=False)

    def __attrs_post_init__(self):
        for stream in ("process_fluid", "working_fluid"):
            fluid = getattr(self, f"{stream}_name")
            T_C = getattr(self, f"{stream}_temp_C")
            P_bar = getattr(self, f"{stream}_pressure_bar")
            T_min_C, T_sat_C = fluid_temperature_limits_C(fluid, P_bar)
            if not T_min_C <= T_C < T_sat_C:
                raise ValueError(
                    f"{stream}_temp_C = {T_C} degC is outside the single-phase liquid range "
                    f"of {fluid} at {P_bar} bar: [{T_min_C:.2f}, {T_sat_C:.2f}) degC."
                )


@register
class ShellTubeHXPerformanceModel(PerformanceModelBaseClass):
    """
    An OpenMDAO component that contains a steady state shell-and-tube heat exchanger model.

    **Note:** This component assumes steady-state operation and does not account for
        dynamic effects. Additionally, it enforces that heat is transfered from  the
        hotter fluid to colder fluid, but other physical checks are currently limited.
        The user is warned to use physically reasonable values for inputs and to check
        results with utilities such as the plotting or printing functions.

    **Input guardrails:** At each timestep the inlet mass flows must be positive, the
        inlet pressures must be positive (absolute), and the inlet temperatures must be
        within the single-phase liquid range of each fluid at its inlet pressure. The
        outlet pressures must also stay positive. Violations raise ``om.AnalysisError``
        so that drivers can treat the point as a failed evaluation. An ``om.AnalysisError``
        naming the timestep is also raised if the solver's trial temperatures leave the
        fluid property range. Timesteps whose inlet temperatures differ by less than
        ``min_inlet_temp_diff_K`` are passed through with no heat transfer and flagged in
        ``no_heat_transfer``. An unbracketed or unconverged shooting solve raises
        ``om.AnalysisError``. Temperature profiles that cross are flagged in
        ``solver_warning``. A ``UserWarning`` lists affected timesteps and timesteps
        whose pinch is below ``pinch_threshold_K``.

    The component exposes two multivariable-stream inlet ports
    (``process_fluid`` on the tube side and ``working_fluid`` on the shell side) and
    the corresponding two multivariable-stream outlet ports. Each stream carries
    ``mass_flow`` (kg/s), ``temperature`` (degC), and ``pressure`` (bar) as
    time-series of length ``n_timesteps``. The steady HX solver is evaluated
    independently at each timestep.

    The standard ``heat_out`` is the heat transferred between the streams, not
    heat generated by the exchanger. ``rated_heat_production`` is estimated as
    the peak simulated transfer rate, not an independently specified design rating.
    """

    _time_step_bounds = (
        3600,
        3600,
    )  # (min, max) time step lengths (in seconds) compatible with this model
    _control_classifier = "fixed"

    def initialize(self):
        super().initialize()
        self.commodity = "heat"
        self.commodity_rate_units = "kW"
        self.commodity_amount_units = "kW*h"

    def setup(self):
        super().setup()
        # Load in user config from input file
        self.config = ShellTubeHXPerformanceModelConfig.from_dict(
            merge_shared_inputs(self.options["tech_config"]["model_inputs"], "performance"),
            additional_cls_name=self.__class__.__name__,
        )

        # Multivariable-stream inputs (both inlet streams). The variables are
        # setup directly (rather than via ``add_multivariable_input``) so that
        # the inlet defaults can be seeded from the config — this lets the
        # component run stand-alone (e.g. in # unit tests) without an
        # upstream connection.
        inlet_defaults = {
            "process_fluid": {
                "mass_flow": self.config.process_fluid_mass_flow_kg_s,
                "temperature": self.config.process_fluid_temp_C,
                "pressure": self.config.process_fluid_pressure_bar,
            },
            "working_fluid": {
                "mass_flow": self.config.working_fluid_mass_flow_kg_s,
                "temperature": self.config.working_fluid_temp_C,
                "pressure": self.config.working_fluid_pressure_bar,
            },
        }
        for stream_name, defaults in inlet_defaults.items():
            for var_name, var_props in multivariable_streams[stream_name].items():
                self.add_input(
                    f"{stream_name}:{var_name}_in",
                    val=np.full(self.n_timesteps, defaults[var_name]),
                    shape=self.n_timesteps,
                    units=var_props.get("units"),
                    desc=var_props.get("desc", ""),
                )

        # Multivariable-stream outputs (both outlet streams). Mass flow is
        # conserved through the HX; temperature and pressure change.
        add_multivariable_output(self, "process_fluid", self.n_timesteps)
        add_multivariable_output(self, "working_fluid", self.n_timesteps)

        # Additional performance outputs (time-series)
        ts = {"shape": self.n_timesteps, "val": 0.0}
        self.add_output(
            "total_heat_transfer_rate", units="kW", desc="Total heat transfer rate", **ts
        )
        self.add_output(
            "hx_effectiveness", units="unitless", desc="Effectiveness of the heat exchanger", **ts
        )
        self.add_output(
            "number_of_transfer_units", units="unitless", desc="Number of transfer units", **ts
        )
        self.add_output(
            "heat_capacity_rate_ratio", units="unitless", desc="Heat capacity rate ratio", **ts
        )
        self.add_output(
            "overall_heat_transfer_coefficient",
            units="W/m**2/K",
            desc="Overall heat transfer coefficient",
            **ts,
        )
        self.add_output(
            "pressure_drop_process_fluid",
            units="Pa",
            desc="Process-side (tube) pressure drop",
            **ts,
        )
        self.add_output(
            "pressure_drop_working_fluid",
            units="Pa",
            desc="Working-side (shell) pressure drop",
            **ts,
        )
        self.add_output("pump_power", units="kW", desc="Total pump power required", **ts)
        self.add_output(
            "entropy_generation_rate", units="W/K", desc="Entropy generation rate", **ts
        )
        self.add_output("exergy_destruction_rate", units="kW", desc="Exergy destruction rate", **ts)
        self.add_output(
            "roles_swapped",
            units="unitless",
            desc=(
                "Per-timestep flag (0/1). 1 indicates the working fluid entered "
                "hotter than the process fluid at that timestep and the two "
                "streams were routed into the solver with swapped hot/cold "
                "roles so the LMTD bisection remained valid."
            ),
            **ts,
        )
        self.add_output(
            "no_heat_transfer",
            units="unitless",
            desc=(
                "Per-timestep flag (0/1). 1 indicates the inlet temperatures differed by "
                "less than min_inlet_temp_diff_K, so the streams passed through with no "
                "heat transfer. Thermal outputs are 0 at these timesteps; pressure drops "
                "and pump power are still computed."
            ),
            **ts,
        )
        self.add_output(
            "solver_warning",
            units="unitless",
            desc=(
                "Per-timestep flag (0/1). 1 indicates the hot and cold temperature "
                "profiles cross, so results at that timestep are unreliable."
            ),
            **ts,
        )

    # ----------------------------------------------------------------------
    # 1) Main HX model
    # ----------------------------------------------------------------------
    def compute(self, inputs, outputs):
        """
        Steady-state shell-and-tube heat exchanger model, solved independently at
        each timestep.

        Geometry, material, and solver settings are taken from ``self.config``.
        The per-timestep stream state (inlet mass flow, temperature, and pressure)
        is taken from the multivariable-stream inputs.
        """
        cfg = self.config
        n = self.n_timesteps

        m_dot_process = inputs["process_fluid:mass_flow_in"]
        T_process = inputs["process_fluid:temperature_in"]
        P_process = inputs["process_fluid:pressure_in"]

        m_dot_working = inputs["working_fluid:mass_flow_in"]
        T_working = inputs["working_fluid:temperature_in"]
        P_working = inputs["working_fluid:pressure_in"]

        self._validate_inlet_states(inputs)
        no_heat_transfer = np.abs(T_process - T_working) < cfg.min_inlet_temp_diff_K
        solver_warning_steps = []
        pinch_warning_steps = []

        # Geometry
        N_tubes = int(cfg.N_tubes)
        N_passes = int(cfg.N_passes)
        L_tube = float(cfg.L_tube_m)
        D_o = float(cfg.D_o_m)
        t_wall = float(cfg.t_wall_m)
        D_i = D_o - 2.0 * t_wall
        D_shell = float(cfg.D_shell_m)

        # Discretization
        N_seg = int(cfg.N_seg)

        # Fouling
        R_fi = float(cfg.R_fi_m2K_W)
        R_fo = float(cfg.R_fo_m2K_W)

        # Shell-side parameters
        shell = {
            "pitch": cfg.pitch_m if cfg.pitch_m is not None else 1.1 * D_o,
            "baffle_spacing": cfg.baffle_spacing_m,
            "baffle_cut": cfg.baffle_cut,
            "layout": cfg.layout,
        }

        # Pump efficiency
        eta_pump = float(cfg.eta_pump)

        # Pinch threshold
        pinch_threshold = float(cfg.pinch_threshold_K)

        # Physics switches
        use_SiederTate_tube = bool(cfg.use_SiederTate_tube)
        use_wall_viscosity_correction = bool(cfg.use_wall_viscosity_correction)
        F_shell = float(cfg.F_shell)
        shell_model = cfg.shell_model
        T0_env = float(cfg.T0_env_K)

        # External shell loss
        U_loss = float(cfg.U_loss_W_m2K)
        T_amb = float(cfg.T_amb_C)

        # fzero options
        fzero_tol = float(cfg.fzero_tol)
        fzero_maxit = int(cfg.fzero_maxit)

        # Materials
        tube_material = cfg.tube_material
        shell_material = cfg.shell_material

        t_shell = float(cfg.t_shell_m)

        # Reynolds thresholds
        Re_laminar_max = float(cfg.Re_laminar_max)
        Re_turb_min = float(cfg.Re_turb_min)

        # Metal props
        tube_k, tube_rho, tube_cp = self.metal_props(tube_material)
        _shell_k, shell_rho, shell_cp = self.metal_props(shell_material)

        # Tube wall conductivity: user override, otherwise from tube material
        k_wall = float(cfg.k_wall_W_mK) if cfg.k_wall_W_mK is not None else tube_k

        # Geometry and areas
        A_tube_flow = (np.pi * D_i**2 / 4.0) * (N_tubes / N_passes)
        A_o_total = np.pi * D_o * L_tube * N_tubes
        A_seg = A_o_total / N_seg

        A_shell_free = (np.pi * D_shell**2 / 4.0) - N_tubes * (np.pi * D_o**2 / 4.0)
        if A_shell_free <= 0.0:
            raise ValueError("Shell is too small for the given number/size of tubes.")

        P_wet_shell = np.pi * D_shell + N_tubes * np.pi * D_o
        D_h_shell = 4.0 * A_shell_free / P_wet_shell

        D_shell_in = D_shell
        D_shell_out = D_shell + 2.0 * t_shell

        V_tube_metal = (np.pi / 4.0) * (D_o**2 - D_i**2) * L_tube * N_tubes
        V_shell_metal = (np.pi / 4.0) * (D_shell_out**2 - D_shell_in**2) * L_tube

        V_tube_fluid = (np.pi / 4.0) * D_i**2 * L_tube * N_tubes
        V_shell_fluid = A_shell_free * L_tube

        S_m = D_shell * shell["baffle_spacing"] * (1.0 - shell["baffle_cut"])

        geom = {
            "N_tubes": N_tubes,
            "N_passes": N_passes,
            "L_tube": L_tube,
            "D_i": D_i,
            "D_o": D_o,
            "D_shell": D_shell,
            "A_tube_flow": A_tube_flow,
            "A_shell_free": A_shell_free,
            "D_h_shell": D_h_shell,
            "A_o_total": A_o_total,
            "A_seg": A_seg,
            "N_seg": N_seg,
            "A_shell_outer_total": np.pi * D_shell * L_tube,
            "S_m": S_m,
        }
        geom["A_shell_outer_seg"] = geom["A_shell_outer_total"] / N_seg

        # ------------------------------------------------------------------
        # Per-timestep steady solve
        # ------------------------------------------------------------------
        for i in range(n):
            # Fluid-property callables at this timestep's inlet pressures
            fluid_process_fun = self.make_coolprop_fluid(
                fluid_name=cfg.process_fluid_name,
                P_bar=float(P_process[i]),
            )
            fluid_working_fun = self.make_coolprop_fluid(
                fluid_name=cfg.working_fluid_name,
                P_bar=float(P_working[i]),
            )

            # ---- Role-swap safeguard ----
            # The steady solver assumes ``hot`` enters warmer than ``cold``
            # (its LMTD bisection requires dT > 0 throughout). The nominal
            # assignment is process → hot (tube side), working → cold (shell
            # side). When the working fluid enters hotter than the process
            # fluid we swap the two streams' roles for this timestep so the
            # solver still converges; the swap is undone when writing the
            # outputs back to the process/working streams. This means the
            # tube-side vs shell-side geometry is applied to whichever
            # stream is hotter at that timestep — an explicit modeling
            # assumption for design-oriented HX studies.
            swap = float(T_working[i]) > float(T_process[i])

            if swap:
                Th_in, m_dot_h, fluid_hot_fun = (
                    float(T_working[i]),
                    float(m_dot_working[i]),
                    fluid_working_fun,
                )
                Tc_in, m_dot_c, fluid_cold_fun = (
                    float(T_process[i]),
                    float(m_dot_process[i]),
                    fluid_process_fun,
                )
            else:
                Th_in, m_dot_h, fluid_hot_fun = (
                    float(T_process[i]),
                    float(m_dot_process[i]),
                    fluid_process_fun,
                )
                Tc_in, m_dot_c, fluid_cold_fun = (
                    float(T_working[i]),
                    float(m_dot_working[i]),
                    fluid_working_fun,
                )

            if no_heat_transfer[i]:
                # No driving temperature difference: the streams pass through unchanged,
                # but they still flow, so pressure drops and pump power are computed.
                _, dp_tube_total, dp_shell_total, P_pump_tube, P_pump_shell = self.hydraulics(
                    m_dot_h,
                    m_dot_c,
                    fluid_hot_fun(Th_in),
                    fluid_cold_fun(Tc_in),
                    geom,
                    shell,
                    eta_pump,
                    Re_laminar_max,
                )
                C_hot = m_dot_h * fluid_hot_fun(Th_in)["cp"]
                C_cold = m_dot_c * fluid_cold_fun(Tc_in)["cp"]
                self._write_timestep_outputs(
                    outputs,
                    i,
                    inputs,
                    swap=swap,
                    T_hot_out=Th_in,
                    T_cold_out=Tc_in,
                    dp_tube=dp_tube_total,
                    dp_shell=dp_shell_total,
                    Q_total_W=0.0,
                    epsilon=0.0,
                    NTU=0.0,
                    C_r=min(C_hot, C_cold) / max(C_hot, C_cold),
                    U_global=0.0,
                    P_pump_total_W=P_pump_tube + P_pump_shell,
                    S_gen_W_K=0.0,
                    Ex_dest_W=0.0,
                )
                outputs["no_heat_transfer"][i] = 1.0
                outputs["solver_warning"][i] = 0.0
                continue

            # Shooting for counter-current
            Tc_out0_min = Tc_in + 1e-3
            Tc_out0_max = Th_in - 1e-3
            # Per-timestep stream state passed to the segment-marching solver
            stream_state = {
                "m_dot_h": m_dot_h,
                "m_dot_c": m_dot_c,
                "fluid_hot_fun": fluid_hot_fun,
                "fluid_cold_fun": fluid_cold_fun,
                "geom": geom,
                "shell": shell,
                "k_wall": k_wall,
            }

            def residual(Tc_out):
                value = self.residual_Tc_out(Tc_out, Th_in=Th_in, Tc_in=Tc_in, **stream_state)
                if not np.isfinite(value):
                    raise om.AnalysisError(
                        f"ShellTubeHXPerformanceModel: shooting solver encountered a non-finite "
                        f"residual at timestep {i}."
                    )
                return value

            # Trial outlet temperatures at the edges of the shooting bracket can march the
            # streams outside CoolProp's valid range (e.g. below freezing) even when the
            # inlet states are valid; report that as a failed evaluation for this timestep.
            try:
                solution = root_scalar(
                    residual,
                    bracket=(Tc_out0_min, Tc_out0_max),
                    method="bisect",
                    xtol=fzero_tol,
                    maxiter=fzero_maxit,
                )
                if not solution.converged:
                    raise om.AnalysisError(
                        f"ShellTubeHXPerformanceModel: shooting solver did not converge at "
                        f"timestep {i}: {solution.flag}."
                    )

                # March with final
                (
                    Th,
                    Tc,
                    Tw,
                    U_seg,
                    Q_seg,
                    Q_loss_seg,
                    Re_t_seg,
                    Re_s_seg,
                    h_i_seg,
                    h_o_seg,
                    Nu_t_seg,
                    Nu_s_seg,
                    S_gen_seg,
                ) = self.march_segments(Th_in, solution.root, **stream_state)
            except ValueError as err:
                raise om.AnalysisError(
                    f"ShellTubeHXPerformanceModel: steady solve failed at timestep {i}. "
                    f"Shooting solver or fluid property error: {err}"
                ) from err

            x = np.linspace(0.0, L_tube, N_seg + 1)
            x_mid = 0.5 * (x[:-1] + x[1:])

            Q_total = float(np.sum(Q_seg))
            Q_loss_tot = float(np.sum(Q_loss_seg))
            Th_out = float(Th[-1])
            Tc_out = float(Tc[0])

            # Global metrics
            dT1 = Th_in - Tc_out
            dT2 = Th_out - Tc_in
            LMTD_global = self.LMTD_calc(dT1, dT2)
            U_global = Q_total / (A_o_total * LMTD_global)

            hot_in = fluid_hot_fun(Th_in)
            cold_in = fluid_cold_fun(Tc_in)
            cp_h_in = hot_in["cp"]
            cp_c_in = cold_in["cp"]
            C_hot = m_dot_h * cp_h_in
            C_cold = m_dot_c * cp_c_in
            C_min = min(C_hot, C_cold)
            C_max = max(C_hot, C_cold)
            C_r = C_min / C_max

            epsilon = Q_total / (C_min * (Th_in - Tc_in))
            NTU = U_global * A_o_total / C_min

            # Energy-balance checks
            Q_hot = m_dot_h * cp_h_in * (Th_in - Th_out)
            Q_cold = m_dot_c * cp_c_in * (Tc_out - Tc_in)

            Q_ref_hot = Q_total
            Q_ref_cold = Q_total - Q_loss_tot

            energy_balance_error_hot = (Q_hot - Q_ref_hot) / abs(Q_ref_hot)
            energy_balance_error_cold = (Q_cold - Q_ref_cold) / abs(Q_ref_cold)

            # Lumped U & LMTD check
            Th_mean_bulk = 0.5 * (Th_in + Th_out)
            Tc_mean_bulk = 0.5 * (Tc_in + Tc_out)
            hot_m = fluid_hot_fun(Th_mean_bulk)
            cold_m = fluid_cold_fun(Tc_mean_bulk)
            Tw_mean = 0.5 * (Th_mean_bulk + Tc_mean_bulk)

            V_tube_mean = m_dot_h / (hot_m["rho"] * A_tube_flow)
            Re_t_mean = hot_m["rho"] * V_tube_mean * D_i / hot_m["mu"]
            Pr_h_mean = hot_m["cp"] * hot_m["mu"] / hot_m["k"]

            if Re_t_mean < Re_laminar_max:
                Nu_t_mean = 3.66
            else:
                if use_SiederTate_tube:
                    mu_b = hot_m["mu"]
                    if use_wall_viscosity_correction:
                        wall_hot_mean = fluid_hot_fun(Tw_mean)
                        mu_w = wall_hot_mean["mu"]
                    else:
                        mu_w = mu_b
                    Nu_t_mean = (
                        0.027 * Re_t_mean**0.8 * Pr_h_mean ** (1.0 / 3.0) * (mu_b / mu_w) ** 0.14
                    )
                else:
                    Nu_t_mean = 0.023 * Re_t_mean**0.8 * Pr_h_mean**0.4
            h_i_mean = Nu_t_mean * hot_m["k"] / D_i

            h_o_mean, _, _ = self.shell_h_local(cold_m, m_dot_c, geom, shell, F_shell, shell_model)

            R_o_mean = 1.0 / h_o_mean + R_fo
            R_w_mean = (D_o * log(D_o / D_i)) / (2.0 * k_wall)
            R_i_mean = D_o / (D_i * h_i_mean) + R_fi * D_o / D_i

            U_lumped = 1.0 / (R_o_mean + R_w_mean + R_i_mean)
            Q_LMTD_lumped = U_lumped * A_o_total * LMTD_global
            Q_error_frac = (Q_total - Q_LMTD_lumped) / Q_total

            # Pressure drops & pump power
            hot_mean = fluid_hot_fun(float(np.mean(Th)))
            cold_mean = fluid_cold_fun(float(np.mean(Tc)))
            V_tube, dp_tube_total, dp_shell_total, P_pump_tube, P_pump_shell = self.hydraulics(
                m_dot_h, m_dot_c, hot_mean, cold_mean, geom, shell, eta_pump, Re_laminar_max
            )
            P_pump_total = P_pump_tube + P_pump_shell

            # Inventories + time constants
            rho_hot_mean = hot_mean["rho"]
            rho_cold_mean = cold_mean["rho"]
            cp_hot_mean = hot_mean["cp"]
            cp_cold_mean = cold_mean["cp"]

            m_tube_metal = tube_rho * V_tube_metal
            m_shell_metal = shell_rho * V_shell_metal
            m_tube_fluid = rho_hot_mean * V_tube_fluid
            m_shell_fluid = rho_cold_mean * V_shell_fluid

            C_tube_metal = m_tube_metal * tube_cp
            C_shell_metal = m_shell_metal * shell_cp
            C_tube_fluid = m_tube_fluid * cp_hot_mean
            C_shell_fluid = m_shell_fluid * cp_cold_mean

            C_hot_total = C_tube_metal + C_tube_fluid
            C_cold_total = C_shell_metal + C_shell_fluid

            tau_hot = C_hot_total / (U_global * A_o_total)
            tau_cold = C_cold_total / (U_global * A_o_total)

            # Pinch & crossing
            deltaT = Th - Tc
            min_deltaT = float(np.min(deltaT))
            has_cross = bool(np.any(deltaT <= 0.0))
            pinch_warning = (not has_cross) and (min_deltaT < pinch_threshold)
            solver_warning = has_cross
            if solver_warning:
                solver_warning_steps.append(i)
            if pinch_warning:
                pinch_warning_steps.append(i)

            # 2nd law metrics
            Th_in_K = Th_in + 273.15
            Th_out_K = Th_out + 273.15
            Tc_in_K = Tc_in + 273.15
            Tc_out_K = Tc_out + 273.15

            hot_in2 = fluid_hot_fun(Th_in)
            hot_out2 = fluid_hot_fun(Th_out)
            cold_in2 = fluid_cold_fun(Tc_in)
            cold_out2 = fluid_cold_fun(Tc_out)

            cp_h_bar = 0.5 * (hot_in2["cp"] + hot_out2["cp"])
            cp_c_bar = 0.5 * (cold_in2["cp"] + cold_out2["cp"])

            S_gen_dot_bulk = m_dot_h * cp_h_bar * log(Th_out_K / Th_in_K) + (
                m_dot_c * cp_c_bar * log(Tc_out_K / Tc_in_K)
            )
            Ex_dest_dot_bulk = T0_env * S_gen_dot_bulk

            S_gen_dot_seg = float(np.sum(S_gen_seg))
            Ex_dest_dot_seg = T0_env * S_gen_dot_seg

            # Regimes
            Re_tube_min = float(np.min(Re_t_seg))
            Re_tube_max = float(np.max(Re_t_seg))
            Re_shell_min = float(np.min(Re_s_seg))
            Re_shell_max = float(np.max(Re_s_seg))

            tube_regime = self.classify_regime(
                Re_tube_min, Re_tube_max, Re_laminar_max, Re_turb_min
            )
            shell_regime = self.classify_regime(
                Re_shell_min, Re_shell_max, Re_laminar_max, Re_turb_min
            )

            V_tube_mean2 = V_tube
            G_s_mean = m_dot_c / S_m
            V_shell_mean = G_s_mean / cold_mean["rho"]

            flags = {
                "has_cross": has_cross,
                "small_pinch": pinch_warning,
                "tube_laminar": (tube_regime == "laminar"),
                "shell_laminar": (shell_regime == "laminar"),
                "low_NTU": (NTU < 0.1),
                "high_dp_tube": (dp_tube_total > 1e5),
                "high_dp_shell": (dp_shell_total > 1e4),
                "Q_LMTD_mismatch": (abs(Q_error_frac) > 0.05),
                "shooting_ok": True,
                "V_tube_low": (V_tube_mean2 < 1.0),
                "V_tube_high": (V_tube_mean2 > 3.0),
                "V_shell_low": (V_shell_mean < 0.3),
                "V_shell_high": (V_shell_mean > 1.5),
            }

            inventory = {
                "tube_material": tube_material,
                "shell_material": shell_material,
                "t_shell": t_shell,
                "V_tube_metal": V_tube_metal,
                "V_shell_metal": V_shell_metal,
                "V_tube_fluid": V_tube_fluid,
                "V_shell_fluid": V_shell_fluid,
                "m_tube_metal": m_tube_metal,
                "m_shell_metal": m_shell_metal,
                "m_tube_fluid": m_tube_fluid,
                "m_shell_fluid": m_shell_fluid,
                "C_tube_metal": C_tube_metal,
                "C_shell_metal": C_shell_metal,
                "C_tube_fluid": C_tube_fluid,
                "C_shell_fluid": C_shell_fluid,
                "C_hot_total": C_hot_total,
                "C_cold_total": C_cold_total,
            }

            res = {
                "x": x,
                "x_mid": x_mid,
                "Th": Th,
                "Tc": Tc,
                "Tw": Tw,
                "Q_seg": Q_seg,
                "Q_total": Q_total,
                "Q_loss_seg": Q_loss_seg,
                "Q_loss_tot": Q_loss_tot,
                "U_seg": U_seg,
                "U_global": U_global,
                "LMTD_global": LMTD_global,
                "epsilon": epsilon,
                "NTU": NTU,
                "C_r": C_r,
                "Q_hot": Q_hot,
                "Q_cold": Q_cold,
                "energy_balance_error_hot": energy_balance_error_hot,
                "energy_balance_error_cold": energy_balance_error_cold,
                "dp_tube_total": dp_tube_total,
                "dp_shell_total": dp_shell_total,
                "P_pump_tube": P_pump_tube,
                "P_pump_shell": P_pump_shell,
                "P_pump_total": P_pump_total,
                "min_deltaT": min_deltaT,
                "has_cross": has_cross,
                "pinch_warning": pinch_warning,
                "Re_tube": Re_t_seg,
                "Re_shell": Re_s_seg,
                "Re_tube_min": Re_tube_min,
                "Re_tube_max": Re_tube_max,
                "Re_shell_min": Re_shell_min,
                "Re_shell_max": Re_shell_max,
                "tube_regime": tube_regime,
                "shell_regime": shell_regime,
                "h_i_seg": h_i_seg,
                "h_o_seg": h_o_seg,
                "Nu_t_seg": Nu_t_seg,
                "Nu_s_seg": Nu_s_seg,
                "U_lumped": U_lumped,
                "Q_LMTD_lumped": Q_LMTD_lumped,
                "Q_error_frac": Q_error_frac,
                "S_gen_seg": S_gen_seg,
                "S_gen_dot": S_gen_dot_seg,
                "Ex_dest_dot": Ex_dest_dot_seg,
                "S_gen_dot_bulk": S_gen_dot_bulk,
                "Ex_dest_dot_bulk": Ex_dest_dot_bulk,
                "tau_hot": tau_hot,
                "tau_cold": tau_cold,
                "inventory": inventory,
                "V_tube_mean": V_tube_mean2,
                "V_shell_mean": V_shell_mean,
                "flags": flags,
                "geom": geom,
                "shell": shell,
                "params": {
                    "Th_in": Th_in,
                    "Tc_in": Tc_in,
                    "m_dot_h": m_dot_h,
                    "m_dot_c": m_dot_c,
                    "N_tubes": N_tubes,
                    "N_passes": N_passes,
                    "L_tube": L_tube,
                    "D_o": D_o,
                    "t_wall": t_wall,
                    "D_i": D_i,
                    "D_shell": D_shell,
                    "N_seg": N_seg,
                    "R_fi": R_fi,
                    "R_fo": R_fo,
                    "eta_pump": eta_pump,
                    "pinch_threshold": pinch_threshold,
                    "use_SiederTate_tube": use_SiederTate_tube,
                    "use_wall_viscosity_correction": use_wall_viscosity_correction,
                    "F_shell": F_shell,
                    "shell_model": shell_model,
                    "T0_env": T0_env,
                    "U_loss": U_loss,
                    "T_amb": T_amb,
                    "fzero_tol": fzero_tol,
                    "fzero_maxit": fzero_maxit,
                    "tube_material": tube_material,
                    "shell_material": shell_material,
                    "t_shell": t_shell,
                    "Re_laminar_max": Re_laminar_max,
                    "Re_turb_min": Re_turb_min,
                },
            }

            if cfg.enable_plot:
                self.plot_results(
                    res,
                    label=f"timestep_{i}",
                    save_dir=cfg.plot_dir,
                    show=cfg.show_plot,
                )

            if cfg.print_summary:
                self.print_summary(res)

            self._write_timestep_outputs(
                outputs,
                i,
                inputs,
                swap=swap,
                T_hot_out=Th_out,
                T_cold_out=Tc_out,
                dp_tube=dp_tube_total,
                dp_shell=dp_shell_total,
                Q_total_W=Q_total,
                epsilon=epsilon,
                NTU=NTU,
                C_r=C_r,
                U_global=U_global,
                P_pump_total_W=P_pump_total,
                S_gen_W_K=S_gen_dot_seg,
                Ex_dest_W=Ex_dest_dot_seg,
            )
            outputs["no_heat_transfer"][i] = 0.0
            outputs["solver_warning"][i] = 1.0 if solver_warning else 0.0

        heat_out = outputs["total_heat_transfer_rate"]
        total_heat = np.sum(heat_out) * self.dt / 3600.0
        rated_heat = np.max(heat_out)
        outputs["heat_out"] = heat_out
        outputs["total_heat_produced"] = total_heat
        outputs["annual_heat_produced"] = total_heat / self.fraction_of_year_simulated
        outputs["rated_heat_production"] = rated_heat
        outputs["capacity_factor"] = np.mean(heat_out) / rated_heat if rated_heat > 0 else 0.0

        self._warn_timesteps(
            np.flatnonzero(no_heat_transfer),
            f"inlet temperatures differ by less than min_inlet_temp_diff_K "
            f"({cfg.min_inlet_temp_diff_K} K); treated as no heat transfer",
        )
        self._warn_timesteps(
            solver_warning_steps,
            "temperature profiles cross; results are unreliable",
        )
        self._warn_timesteps(
            pinch_warning_steps,
            f"minimum temperature approach is below pinch_threshold_K ({pinch_threshold} K)",
        )

    @staticmethod
    def _raise_at_timesteps(bad_mask, values, msg):
        """Raise ``om.AnalysisError`` listing the timesteps (and values) where ``bad_mask``."""
        bad = np.flatnonzero(bad_mask)
        if bad.size:
            shown = bad[:10]
            more = f" (and {bad.size - shown.size} more)" if bad.size > shown.size else ""
            raise om.AnalysisError(
                f"ShellTubeHXPerformanceModel: {msg}. Violated at timestep(s) "
                f"{shown.tolist()}{more} with value(s) {np.asarray(values)[shown].tolist()}."
            )

    def _validate_inlet_states(self, inputs):
        """Check the per-timestep inlet stream states before solving.

        Raises:
            om.AnalysisError: If any inlet mass flow, temperature, or pressure is
                non-finite, if a mass flow or pressure is not positive, or if a
                temperature is outside the single-phase liquid range of its fluid at
                that timestep's inlet pressure.
        """
        for stream in ("process_fluid", "working_fluid"):
            fluid = getattr(self.config, f"{stream}_name")
            m_dot = inputs[f"{stream}:mass_flow_in"]
            T = inputs[f"{stream}:temperature_in"]
            P = inputs[f"{stream}:pressure_in"]

            for var, vals in (("mass_flow_in", m_dot), ("temperature_in", T), ("pressure_in", P)):
                self._raise_at_timesteps(~np.isfinite(vals), vals, f"{stream}:{var} must be finite")
            self._raise_at_timesteps(m_dot <= 0.0, m_dot, f"{stream}:mass_flow_in must be > 0 kg/s")
            self._raise_at_timesteps(
                P <= 0.0, P, f"{stream}:pressure_in must be > 0 bar (absolute)"
            )

            limits = np.array([fluid_temperature_limits_C(fluid, float(p)) for p in P])
            T_min_C, T_sat_C = limits[:, 0], limits[:, 1]
            self._raise_at_timesteps(
                T < T_min_C,
                T,
                f"{stream}:temperature_in must be >= {fluid} minimum temperature "
                f"({T_min_C.min():.2f} degC)",
            )
            self._raise_at_timesteps(
                T >= T_sat_C,
                T,
                f"{stream}:temperature_in must be below the {fluid} boiling point at the inlet "
                f"pressure (model is single-phase liquid)",
            )

    @staticmethod
    def _warn_timesteps(steps, msg):
        steps = [int(step) for step in steps]
        if steps:
            shown = steps[:10]
            more = f" (and {len(steps) - len(shown)} more)" if len(steps) > len(shown) else ""
            warnings.warn(
                f"ShellTubeHXPerformanceModel: {msg} at timestep(s) {shown}{more}.",
                UserWarning,
                stacklevel=2,
            )

    def _write_timestep_outputs(
        self,
        outputs,
        i,
        inputs,
        *,
        swap,
        T_hot_out,
        T_cold_out,
        dp_tube,
        dp_shell,
        Q_total_W,
        epsilon,
        NTU,
        C_r,
        U_global,
        P_pump_total_W,
        S_gen_W_K,
        Ex_dest_W,
    ):
        """Map solver-frame (hot/cold, tube/shell) results back to the streams and write them.

        Raises:
            om.AnalysisError: If either outlet pressure is not positive, i.e. the pressure
                drop exceeds the inlet pressure.
        """
        # The "tube" pressure drop belongs to whichever stream was routed into the hot
        # role; the "shell" drop belongs to the cold role.
        if swap:
            T_process_out, T_working_out = T_cold_out, T_hot_out
            dp_process, dp_working = dp_shell, dp_tube
        else:
            T_process_out, T_working_out = T_hot_out, T_cold_out
            dp_process, dp_working = dp_tube, dp_shell

        for stream, T_out, dp in (
            ("process_fluid", T_process_out, dp_process),
            ("working_fluid", T_working_out, dp_working),
        ):
            P_in = float(inputs[f"{stream}:pressure_in"][i])
            # Convert Pa drop back into a bar-scale pressure decrement
            P_out = P_in - dp / 1e5
            if P_out <= 0.0:
                raise om.AnalysisError(
                    f"ShellTubeHXPerformanceModel: {stream} pressure drop ({dp / 1e5:.4g} bar) "
                    f"exceeds its inlet pressure ({P_in:.4g} bar) at timestep {i}, giving a "
                    f"non-positive outlet pressure."
                )
            outputs[f"{stream}:mass_flow_out"][i] = float(inputs[f"{stream}:mass_flow_in"][i])
            outputs[f"{stream}:temperature_out"][i] = T_out
            outputs[f"{stream}:pressure_out"][i] = P_out

        outputs["total_heat_transfer_rate"][i] = Q_total_W / 1e3
        outputs["hx_effectiveness"][i] = float(epsilon)
        outputs["number_of_transfer_units"][i] = float(NTU)
        outputs["heat_capacity_rate_ratio"][i] = float(C_r)
        outputs["overall_heat_transfer_coefficient"][i] = float(U_global)
        outputs["pressure_drop_process_fluid"][i] = dp_process
        outputs["pressure_drop_working_fluid"][i] = dp_working
        outputs["pump_power"][i] = float(P_pump_total_W) / 1e3
        outputs["entropy_generation_rate"][i] = S_gen_W_K
        outputs["exergy_destruction_rate"][i] = Ex_dest_W / 1e3
        outputs["roles_swapped"][i] = 1.0 if swap else 0.0

    def hydraulics(self, m_dot_h, m_dot_c, hot_props, cold_props, geom, shell, eta_pump, Re_lam):
        """Tube- and shell-side pressure drops and pump power.

        Args:
            m_dot_h (float): Hot-side (tube) mass flow in kg/s.
            m_dot_c (float): Cold-side (shell) mass flow in kg/s.
            hot_props (dict): Hot-fluid properties at the representative temperature.
            cold_props (dict): Cold-fluid properties at the representative temperature.
            geom (dict): Heat exchanger geometry.
            shell (dict): Shell-side parameters.
            eta_pump (float): Pump efficiency.
            Re_lam (float): Upper Reynolds number limit for laminar tube flow.

        Returns:
            tuple: ``(V_tube, dp_tube_total, dp_shell_total, P_pump_tube, P_pump_shell)``
            with velocity in m/s, pressure drops in Pa, and pump powers in W.
        """
        D_i = geom["D_i"]
        N_passes = geom["N_passes"]

        V_tube = m_dot_h / (hot_props["rho"] * geom["A_tube_flow"])
        Re_t = hot_props["rho"] * V_tube * D_i / hot_props["mu"]
        f_t = 64.0 / Re_t if Re_t < Re_lam else 0.3164 * Re_t ** (-0.25)

        L_equiv_tube = geom["L_tube"] * N_passes
        dp_fric_tube = f_t * (L_equiv_tube / D_i) * 0.5 * hot_props["rho"] * V_tube**2

        # Inlet + exit + return bends
        K_total = 1.0 + 1.0 + 1.5 * (N_passes - 1)
        dp_minor_tube = K_total * 0.5 * hot_props["rho"] * V_tube**2

        dp_tube_total = dp_fric_tube + dp_minor_tube
        dp_shell_total = self.shell_dp_Kern(m_dot_c, cold_props, geom, shell)

        P_pump_tube = (m_dot_h / hot_props["rho"]) * dp_tube_total / eta_pump
        P_pump_shell = (m_dot_c / cold_props["rho"]) * dp_shell_total / eta_pump
        return V_tube, dp_tube_total, dp_shell_total, P_pump_tube, P_pump_shell

    # ----------------------------------------------------------------------
    # 2) CoolProp-based generic fluid properties
    # ----------------------------------------------------------------------
    def make_coolprop_fluid(self, fluid_name="Water", P_bar=1.0):
        """
        Returns a function fluid_fun(T_c) that uses CoolProp for fluid properties.

        Inputs:
            fluid_name (str): CoolProp fluid name, e.g. 'Water', 'Ethanol', 'R134a', 'MEG', etc.
            P_bar (float): Operating pressure in bar (absolute). Converted internally to Pa.

        Outputs:
            fluid_fun (callable):  fluid_fun(T_c) -> dict(rho, mu, cp, k, Pr)
                where T_c is in degC and properties are SI units:
                - rho : density [kg/m^3]
                - mu  : dynamic viscosity [Pa·s]
                - cp  : specific heat at constant pressure [J/kg-K]
                - k   : thermal conductivity [W/m-K]
                - Pr  : Prandtl number [-]

        The returned callable raises ``ValueError`` if CoolProp cannot calculate a
        property or returns a non-finite value.
        """
        P_Pa = P_bar * 1e5  # bar -> Pa
        backend, fluid_description = extract_backend(fluid_name)
        fluids, fractions = extract_fractions(fluid_description)
        fluid_names = "&".join(fluids)
        state = AbstractState(backend, fluid_names)
        if fluid_names != fluid_description:
            if backend == "INCOMP":
                state.set_mass_fractions(fractions)
            else:
                state.set_mole_fractions(fractions)

        def fluid_fun(T_c):
            T_c_arr = np.asarray(T_c, dtype=float)
            T_K = T_c_arr + 273.15
            names = ("rho", "mu", "cp", "k", "Pr")
            if T_c_arr.ndim == 0:
                state.update(PT_INPUTS, P_Pa, float(T_K))
                values = [
                    state.rhomass(),
                    state.viscosity(),
                    state.cpmass(),
                    state.conductivity(),
                    state.Prandtl(),
                ]
            else:
                values = PropsSI(["D", "V", "C", "L", "Prandtl"], "T", T_K, "P", P_Pa, fluid_name)
            properties = np.asarray(values).reshape((*T_c_arr.shape, len(names)))
            if not np.all(np.isfinite(properties)):
                raise ValueError(
                    f"CoolProp returned non-finite properties for {fluid_name} at "
                    f"{P_bar} bar and temperature(s) {T_c_arr} degC."
                )
            return dict(zip(names, np.moveaxis(properties, -1, 0), strict=True))

        return fluid_fun

    # ----------------------------------------------------------------------
    # 3) Metal properties, helper functions
    # ----------------------------------------------------------------------
    def metal_props(self, name: str):
        """
        Returns thermal conductivity (k), density (rho), and specific heat (cp) for common metals.

        Returns:
            tuple[float, float, float]:
                - k: thermal conductivity [W/m-K]
                - rho: density [kg/m^3]
                - cp: specific heat [J/kg-K]
        """
        key = name.lower().replace(" ", "_")
        if key == "carbon_steel":
            return 45.0, 7850.0, 480.0
        elif key == "stainless_304":
            return 16.0, 8000.0, 500.0
        elif key == "copper":
            return 390.0, 8960.0, 385.0
        else:
            # default carbon steel
            return 45.0, 7850.0, 480.0

    def LMTD_calc(self, dT1, dT2):
        """
        Calculate the Log Mean Temperature Difference (LMTD) for a heat exchanger.
        """
        if dT1 <= 0 or dT2 <= 0:
            raise ValueError("Non-positive temperature difference in LMTD_calc.")
        if abs(dT1 - dT2) < 1e-6:
            return 0.5 * (dT1 + dT2)
        return (dT1 - dT2) / log(dT1 / dT2)

    def classify_regime(self, Re_min, Re_max, Re_laminar_max, Re_turb_min):
        """
        Classify the flow regime based on Reynolds number.
        """
        if Re_max < Re_laminar_max:
            return "laminar"
        elif Re_min > Re_turb_min:
            return "turbulent"
        else:
            return "transition"

    def shell_h_local(self, cold_props, m_dot_c, geom, shell, F_shell, model):
        """
        Calculate the local shell-side heat transfer coefficient using the specified model.
        """
        S_m = geom["S_m"]
        D_o = geom["D_o"]
        p_t = shell["pitch"]
        D_e = 4.0 * (p_t**2 - np.pi * D_o**2 / 4.0) / (np.pi * D_o)

        G_s = m_dot_c / S_m
        Re_s = G_s * D_e / cold_props["mu"]
        Pr_c = cold_props["cp"] * cold_props["mu"] / cold_props["k"]

        model_l = model.lower()
        if model_l == "kern":
            if Re_s < 2000.0:
                L_char = max(1e-6, shell["baffle_spacing"])
                Nu_fd = 3.66
                Gz_s = Re_s * Pr_c * D_e / L_char
                Nu_s = Nu_fd * (1.0 - np.exp(-Gz_s / 20.0))
                Nu_s = max(1.0, min(Nu_fd, Nu_s))
            else:
                Nu_s = 0.36 * Re_s**0.55 * Pr_c ** (1.0 / 3.0)
        elif model_l == "bell_delaware":
            # Placeholder: same as Kern, can refine later
            if Re_s < 2000.0:
                L_char = max(1e-6, shell["baffle_spacing"])
                Nu_fd = 3.66
                Gz_s = Re_s * Pr_c * D_e / L_char
                Nu_s = Nu_fd * (1.0 - np.exp(-Gz_s / 20.0))
                Nu_s = max(1.0, min(Nu_fd, Nu_s))
            else:
                Nu_s = 0.36 * Re_s**0.55 * Pr_c ** (1.0 / 3.0)
        else:
            raise ValueError(f"Unknown shell_model '{model}'")

        h_o = Nu_s * cold_props["k"] / D_e
        h_o *= F_shell
        return h_o, Re_s, Nu_s

    def shell_dp_Kern(self, m_dot_c, cold_props, geom, shell):
        """
        Calculate the pressure drop on the shell side using the Kern method.
        """
        S_m = geom["S_m"]
        D_o = geom["D_o"]
        p_t = shell["pitch"]
        D_e = 4.0 * (p_t**2 - np.pi * D_o**2 / 4.0) / (np.pi * D_o)

        G_s = m_dot_c / S_m
        Re_s = G_s * D_e / cold_props["mu"]

        if Re_s < 2000.0:
            f_s = 64.0 / Re_s
        else:
            f_s = 0.14 * Re_s ** (-0.2)

        N_b = max(1, int(geom["L_tube"] / shell["baffle_spacing"]) - 1)
        dp_shell = 4.0 * f_s * (G_s**2 / (2.0 * cold_props["rho"])) * N_b
        return dp_shell

    def march_segments(
        self,
        Th_in_local,
        Tc_out0_local,
        m_dot_h,
        m_dot_c,
        fluid_hot_fun,
        fluid_cold_fun,
        geom,
        shell,
        k_wall,
    ):
        """
        March through the segments of the heat exchanger to calculate temperatures,
        heat transfer, and other relevant parameters for each segment.

        Args:
            Th_in_local: Hot-stream inlet temperature in degC.
            Tc_out0_local: Guessed cold-stream outlet temperature in degC (at x=0).
            m_dot_h: Hot-stream mass flow rate in kg/s.
            m_dot_c: Cold-stream mass flow rate in kg/s.
            fluid_hot_fun: Hot-stream property callable from :meth:`make_coolprop_fluid`.
            fluid_cold_fun: Cold-stream property callable from :meth:`make_coolprop_fluid`.
            geom: Geometry dict assembled in :meth:`compute`.
            shell: Shell-side parameter dict assembled in :meth:`compute`.
            k_wall: Tube wall thermal conductivity in W/m-K.
        """
        cfg = self.config
        Re_laminar_max = float(cfg.Re_laminar_max)
        use_SiederTate_tube = bool(cfg.use_SiederTate_tube)
        use_wall_viscosity_correction = bool(cfg.use_wall_viscosity_correction)
        F_shell = float(cfg.F_shell)
        shell_model = cfg.shell_model
        R_fi = float(cfg.R_fi_m2K_W)
        R_fo = float(cfg.R_fo_m2K_W)
        U_loss = float(cfg.U_loss_W_m2K)
        T_amb = float(cfg.T_amb_C)

        N_seg = geom["N_seg"]
        A_seg = geom["A_seg"]
        A_tube_flow = geom["A_tube_flow"]
        D_i = geom["D_i"]

        Th = np.zeros(N_seg + 1)
        Tc = np.zeros(N_seg + 1)
        Tw = np.zeros(N_seg)
        U_seg = np.zeros(N_seg)
        Q_seg = np.zeros(N_seg)
        Q_loss_seg = np.zeros(N_seg)
        Re_t_seg = np.zeros(N_seg)
        Re_s_seg = np.zeros(N_seg)
        h_i_seg = np.zeros(N_seg)
        h_o_seg = np.zeros(N_seg)
        Nu_t_seg = np.zeros(N_seg)
        Nu_s_seg = np.zeros(N_seg)
        S_gen_seg = np.zeros(N_seg)

        Th[0] = Th_in_local
        Tc[0] = Tc_out0_local

        A_loss = geom["A_shell_outer_seg"]
        L_seg = geom["L_tube"] / geom["N_seg"]

        for i in range(N_seg):
            Th_i = Th[i]
            Tc_i = Tc[i]

            hot = fluid_hot_fun(Th_i)
            cold = fluid_cold_fun(Tc_i)

            # Tube-side Re, Nu, h_i
            V_tube = m_dot_h / (hot["rho"] * A_tube_flow)
            Re_t = hot["rho"] * V_tube * D_i / hot["mu"]
            Pr_h = hot["cp"] * hot["mu"] / hot["k"]

            if Re_t < Re_laminar_max:
                Nu_fd = 3.66
                Gz_t = Re_t * Pr_h * D_i / max(1e-9, L_seg)
                Nu_t = Nu_fd * (1.0 - np.exp(-Gz_t / 20.0))
                Nu_t = max(1.0, min(Nu_fd, Nu_t))
            else:
                if use_SiederTate_tube:
                    mu_b = hot["mu"]
                    if use_wall_viscosity_correction:
                        Tw_guess = 0.5 * (Th_i + Tc_i)
                        wall_hot = fluid_hot_fun(Tw_guess)
                        mu_w = wall_hot["mu"]
                    else:
                        mu_w = mu_b
                    Nu_t = 0.027 * Re_t**0.8 * Pr_h ** (1.0 / 3.0) * (mu_b / mu_w) ** 0.14
                else:
                    Nu_t = 0.023 * Re_t**0.8 * Pr_h**0.4
            h_i = Nu_t * hot["k"] / D_i

            Re_t_seg[i] = Re_t
            h_i_seg[i] = h_i
            Nu_t_seg[i] = Nu_t

            # Shell-side
            h_o, Re_s, Nu_s = self.shell_h_local(cold, m_dot_c, geom, shell, F_shell, shell_model)
            Re_s_seg[i] = Re_s
            h_o_seg[i] = h_o
            Nu_s_seg[i] = Nu_s

            # Overall U
            R_o = 1.0 / h_o + R_fo
            R_w = (geom["D_o"] * log(geom["D_o"] / geom["D_i"])) / (2.0 * k_wall)
            R_i = geom["D_o"] / (geom["D_i"] * h_i) + R_fi * geom["D_o"] / geom["D_i"]

            U_i = 1.0 / (R_o + R_w + R_i)
            U_seg[i] = U_i

            dT_i = Th_i - Tc_i
            Q_i = U_i * A_seg * dT_i

            # External loss (from shell to ambient)
            Q_loss_i = U_loss * A_loss * (Tc_i - T_amb)
            Q_loss_seg[i] = Q_loss_i

            cp_h = hot["cp"]
            cp_c = cold["cp"]

            # Energy balances
            Th[i + 1] = Th_i - Q_i / (m_dot_h * cp_h)
            Tc[i + 1] = Tc_i - (Q_i - Q_loss_i) / (m_dot_c * cp_c)

            # Wall temperature
            Tw[i] = (h_i * Th_i + h_o * Tc_i) / (h_i + h_o)
            Q_seg[i] = Q_i

            # Local entropy generation
            Th_iK = Th_i + 273.15
            Tc_iK = Tc_i + 273.15
            S_gen_seg[i] = Q_i * (1.0 / Tc_iK - 1.0 / Th_iK)

        return (
            Th,
            Tc,
            Tw,
            U_seg,
            Q_seg,
            Q_loss_seg,
            Re_t_seg,
            Re_s_seg,
            h_i_seg,
            h_o_seg,
            Nu_t_seg,
            Nu_s_seg,
            S_gen_seg,
        )

    def residual_Tc_out(
        self,
        Tc_out0,
        Th_in,
        Tc_in,
        m_dot_h,
        m_dot_c,
        fluid_hot_fun,
        fluid_cold_fun,
        geom,
        shell,
        k_wall,
    ):
        """
        Residual function for the shooting method to find the correct outlet temperature of the
        cold fluid. It calculates the difference between the calculated cold outlet temperature
        at the end of the heat exchanger and the specified cold inlet temperature.
        """
        _, Tc_, *_ = self.march_segments(
            Th_in,
            Tc_out0,
            m_dot_h,
            m_dot_c,
            fluid_hot_fun,
            fluid_cold_fun,
            geom,
            shell,
            k_wall,
        )
        Tc_at_L = Tc_[-1]
        return Tc_at_L - Tc_in

    # ----------------------------------------------------------------------
    # 4) Printing summary utility
    # ----------------------------------------------------------------------
    def print_summary(self, res, label="Python + CoolProp"):
        """
        Print a detailed summary of the heat exchanger performance based on the results dictionary.
        Includes temperatures, heat transfer rates, effectiveness, NTU, overall heat transfer
        coefficients, and flow regimes.

        Args:
            res (dict): Results dictionary containing heat exchanger performance data.
            label (str, optional): Label for the summary printout. Defaults to "Python + CoolProp".
        """
        Th_in = res["params"]["Th_in"]
        Tc_in = res["params"]["Tc_in"]
        Th_out = res["Th"][-1]
        Tc_out = res["Tc"][0]

        print(f"=== HX summary (detailed, {label}) ===")
        print(f"Hot side:  Th_in  = {Th_in:6.2f} degC, Th_out = {Th_out:6.2f} degC")
        print(f"Cold side: Tc_in  = {Tc_in:6.2f} degC, Tc_out = {Tc_out:6.2f} degC\n")

        print(f"Q_total          = {res['Q_total'] / 1e3:8.1f} kW")
        print(f"Q_hot (bulk)     = {res['Q_hot'] / 1e3:8.1f} kW")
        print(f"Q_cold (bulk)    = {res['Q_cold'] / 1e3:8.1f} kW")
        print(
            f"Q_loss_tot       = {res['Q_loss_tot'] / 1e3:8.1f} kW "
            f"({100 * res['Q_loss_tot'] / max(1e-9, res['Q_total']):.2f} %)\n"
        )

        print(f"epsilon          = {res['epsilon']:.3f}")
        print(f"NTU              = {res['NTU']:.3f}")
        print(f"C_r              = {res['C_r']:.3f}")
        print(f"LMTD_global      = {res['LMTD_global']:.2f} K")
        print(f"U_global         = {res['U_global']:.1f} W/m^2-K")
        print(f"U_lumped         = {res['U_lumped']:.1f} W/m^2-K")
        print(f"Q_LMTD_lumped    = {res['Q_LMTD_lumped'] / 1e3:8.1f} kW")
        print(f"Q_error_frac     = {res['Q_error_frac']:.3f} ({100 * res['Q_error_frac']:.1f} %)\n")

        print(f"U_seg  min / max = {res['U_seg'].min():.1f} / {res['U_seg'].max():.1f} W/m^2-K")
        print(f"h_i    min / max = {res['h_i_seg'].min():.1f} / {res['h_i_seg'].max():.1f} W/m^2-K")
        print(
            f"h_o    min / max = {res['h_o_seg'].min():.1f} / {res['h_o_seg'].max():.1f} W/m^2-K\n"
        )

        print(
            f"Re_tube   min/max = {int(res['Re_tube_min']):6d} / {int(res['Re_tube_max']):6d}   "
            f"(regime: {res['tube_regime']})"
        )
        print(
            f"Re_shell  min/max = {int(res['Re_shell_min']):6d} / {int(res['Re_shell_max']):6d}   "
            f"(regime: {res['shell_regime']})"
        )
        print(f"V_tube_mean      = {res['V_tube_mean']:.3f} m/s")
        print(f"V_shell_mean     = {res['V_shell_mean']:.3f} m/s\n")

        print(f"dp_tube_total    = {res['dp_tube_total'] / 1e3:.2f} kPa")
        print(f"dp_shell_total   = {res['dp_shell_total'] / 1e3:.2f} kPa")
        print(f"P_pump_tube      = {res['P_pump_tube'] / 1e3:.3f} kW")
        print(f"P_pump_shell     = {res['P_pump_shell'] / 1e3:.3f} kW")
        print(f"P_pump_total     = {res['P_pump_total'] / 1e3:.3f} kW\n")

        print(f"tau_hot          = {res['tau_hot']:.1f} s")
        print(f"tau_cold         = {res['tau_cold']:.1f} s\n")

        print(f"min_deltaT       = {res['min_deltaT']:.2f} K")
        print(f"has_cross        = {int(res['has_cross'])}")
        print(
            f"pinch_warning    = {int(res['pinch_warning'])} "
            f"(threshold = {res['params']['pinch_threshold']:.1f} K)\n"
        )

        print(f"S_gen_dot (seg)  = {res['S_gen_dot']:.2f} W/K")
        print(f"Ex_dest_dot (seg)= {res['Ex_dest_dot'] / 1e3:.2f} kW")
        print(f"S_gen_dot_bulk   = {res['S_gen_dot_bulk']:.2f} W/K")
        print(f"Ex_dest_dot_bulk = {res['Ex_dest_dot_bulk'] / 1e3:.2f} kW\n")

        print("Flags:")
        for k, v in res["flags"].items():
            print(f"  {k:15s} = {int(v)}")
        print("============================================")

    # ----------------------------------------------------------------------
    # 5) Plotting utility
    # ----------------------------------------------------------------------
    def plot_results(self, res, label=None, save_dir=None, show=False):
        """Produce the four diagnostic figures for a single HX solve.

        Args:
            res: Per-timestep result dict assembled in :meth:`compute`.
            label: Optional label (e.g. ``"timestep_0"``) used in figure
                titles and as a filename prefix when saving.
            save_dir: If not ``None``, save each figure as a PNG in this
                directory. The directory is created if it does not exist.
            show: If ``True``, call ``plt.show()`` after all figures have
                been drawn. Not compatible with the ``"Agg"`` backend.

        Returns:
            List of the four ``matplotlib.figure.Figure`` objects created.
        """

        import matplotlib.pyplot as plt

        suffix = f" ({label})" if label else ""

        x = res["x"]
        x_mid = res["x_mid"]
        Th = res["Th"]
        Tc = res["Tc"]
        Tw = res["Tw"]
        Q_seg = res["Q_seg"]
        S_gen_seg = res["S_gen_seg"]
        U_seg = res["U_seg"]
        h_i_seg = res["h_i_seg"]
        h_o_seg = res["h_o_seg"]
        Re_t = res["Re_tube"]
        Re_s = res["Re_shell"]

        geom = res["geom"]
        L_tube = geom["L_tube"]
        N_seg = geom["N_seg"]
        L_seg = L_tube / N_seg

        # Heat-transfer per unit length [W/m]
        q_per_m = Q_seg / L_seg

        figures = []

        # --- Figure 1: Temperature profiles ---
        fig1 = plt.figure(figsize=(6, 4))
        plt.plot(x, Th, "-r", label="T_h(x)")
        plt.plot(x, Tc, "-b", label="T_c(x)")
        plt.plot(x_mid, Tw, "--k", label="T_w(x)")
        plt.grid(True)
        plt.xlabel("Axial position x [m]")
        plt.ylabel("Temperature [°C]")
        plt.title(f"Temperature profiles along HX (hot, cold, wall){suffix}")
        plt.legend()
        plt.tight_layout()
        figures.append(fig1)

        # --- Figure 2: Local q' and S_gen ---
        fig2, axes = plt.subplots(2, 1, figsize=(6, 6), sharex=True)
        axes[0].plot(x_mid, q_per_m / 1e3, "-o")
        axes[0].grid(True)
        axes[0].set_ylabel("q' [kW/m]")
        axes[0].set_title(f"Local heat transfer per unit length{suffix}")

        axes[1].plot(x_mid, S_gen_seg, "-s")
        axes[1].grid(True)
        axes[1].set_xlabel("Axial position x [m]")
        axes[1].set_ylabel("S_gen,seg [W/K]")
        axes[1].set_title("Local entropy generation per segment")

        fig2.tight_layout()
        figures.append(fig2)

        # --- Figure 3: Local h_i, h_o, and U_seg ---
        fig3, axes = plt.subplots(2, 1, figsize=(6, 6), sharex=True)
        axes[0].plot(x_mid, h_i_seg, "-r", label="h_i (tube side)")
        axes[0].plot(x_mid, h_o_seg, "-b", label="h_o (shell side)")
        axes[0].grid(True)
        axes[0].set_ylabel("h [W/m²-K]")
        axes[0].set_title(f"Local film coefficients{suffix}")
        axes[0].legend()

        axes[1].plot(x_mid, U_seg, "-k")
        axes[1].grid(True)
        axes[1].set_xlabel("Axial position x [m]")
        axes[1].set_ylabel("U [W/m²-K]")
        axes[1].set_title("Local overall heat transfer coefficient U(x)")

        fig3.tight_layout()
        figures.append(fig3)

        # --- Figure 4: Reynolds numbers ---
        fig4 = plt.figure(figsize=(6, 4))
        plt.plot(x_mid, Re_t, "-r", label="Re_tube")
        plt.plot(x_mid, Re_s, "-b", label="Re_shell")
        plt.axhline(
            res["params"]["Re_laminar_max"], linestyle="--", color="k", label="Re_laminar,max"
        )
        plt.axhline(res["params"]["Re_turb_min"], linestyle="--", color="k", label="Re_turb,min")
        plt.yscale("log")
        plt.grid(True, which="both", axis="y")
        plt.xlabel("Axial position x [m]")
        plt.ylabel("Re [-]")
        plt.title(f"Local Reynolds numbers (tube & shell){suffix}")
        plt.legend()
        plt.tight_layout()
        figures.append(fig4)

        if save_dir is not None:
            Path(save_dir).mkdir(parents=True, exist_ok=True)
            fname_prefix = f"{label}_" if label else ""
            names = [
                "temperature_profiles",
                "local_q_and_Sgen",
                "local_h_and_U",
                "reynolds_numbers",
            ]
            for fig, name in zip(figures, names):
                fig.savefig(Path(save_dir) / f"{fname_prefix}{name}.png", dpi=100)

        if show:
            plt.show()
        elif save_dir is not None:
            # Free figure memory when running headlessly across many timesteps
            for fig in figures:
                plt.close(fig)

        return figures
