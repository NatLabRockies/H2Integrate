from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest
import openmdao.api as om
from pytest import fixture

from h2integrate.converters.solar.solar_pysam import (
    PYSAMSolarPlantPerformanceModel,
    PYSAMSolarPlantPerformanceModelConfig,
)
from h2integrate.resource.solar.nlr_developer_goes_api_models import GOESAggregatedSolarAPI


@pytest.mark.unit
class TestCalcTiltAngle:
    """Unit tests for PYSAMSolarPlantPerformanceModel.calc_tilt_angle
    with various latitudes including southern hemisphere (negative) values.
    """

    def _make_model(self, tilt_angle_setting, tilt=None, create_model_from="default"):
        """Create a lightweight mock of PYSAMSolarPlantPerformanceModel
        with the minimum attributes needed by calc_tilt_angle."""
        model = MagicMock(spec=PYSAMSolarPlantPerformanceModel)
        model.config = MagicMock()
        model.config.tilt_angle_setting = tilt_angle_setting
        model.config.tilt = tilt
        model.config.create_model_from = create_model_from
        model.config.pysam_options = {}
        model.system_model = MagicMock()
        model.system_model.value.return_value = 20.0  # default tilt from PySAM model
        return model

    # --- tilt_angle_setting = "lat" ---
    @pytest.mark.parametrize(
        "latitude, expected_tilt",
        [
            (30.0, 30.0),
            (-30.0, 30.0),
            (0.0, 0.0),
            (90.0, 90.0),
            (-90.0, 90.0),
        ],
    )
    def test_lat_mode(self, latitude, expected_tilt):
        model = self._make_model(tilt_angle_setting="lat")
        result = PYSAMSolarPlantPerformanceModel.calc_tilt_angle(model, latitude)
        assert result == pytest.approx(expected_tilt)

    # --- tilt_angle_setting = "lat-func" ---
    @pytest.mark.parametrize(
        "latitude, expected_tilt",
        [
            # |lat| <= 25: tilt = 0.87 * |lat|
            (10.0, 10.0 * 0.87),
            (-10.0, 10.0 * 0.87),
            (25.0, 25.0 * 0.87),
            (-25.0, 25.0 * 0.87),
            (0.0, 0.0),
            # 25 < |lat| <= 50: tilt = 0.76 * |lat| + 3.1
            (30.0, 30.0 * 0.76 + 3.1),
            (-30.0, 30.0 * 0.76 + 3.1),
            (50.0, 50.0 * 0.76 + 3.1),
            (-50.0, 50.0 * 0.76 + 3.1),
            # |lat| > 50: tilt = |lat|
            (60.0, 60.0),
            (-60.0, 60.0),
        ],
    )
    def test_lat_func_mode(self, latitude, expected_tilt):
        model = self._make_model(tilt_angle_setting="lat-func")
        result = PYSAMSolarPlantPerformanceModel.calc_tilt_angle(model, latitude)
        assert result == pytest.approx(expected_tilt)

    def test_lat_func_symmetric(self):
        """Verify that positive and negative latitudes produce identical tilt angles."""
        model = self._make_model(tilt_angle_setting="lat-func")
        for lat in [5, 15, 25, 30, 40, 50, 55, 70, 85]:
            pos = PYSAMSolarPlantPerformanceModel.calc_tilt_angle(model, lat)
            neg = PYSAMSolarPlantPerformanceModel.calc_tilt_angle(model, -lat)
            assert pos == pytest.approx(neg), f"Mismatch at latitude {lat}: {pos} != {neg}"

    # --- tilt_angle_setting = "none" ---
    def test_none_mode_default_with_user_tilt(self):
        model = self._make_model(tilt_angle_setting="input", tilt=15.0, create_model_from="default")
        result = PYSAMSolarPlantPerformanceModel.get_initial_angle_value(
            model, "tilt", model.system_model
        )
        assert result == pytest.approx(15.0)

    def test_none_mode_default_without_user_tilt(self):
        model = self._make_model(tilt_angle_setting="input", tilt=None, create_model_from="default")
        result = PYSAMSolarPlantPerformanceModel.get_initial_angle_value(
            model, "tilt", model.system_model
        )
        assert result == pytest.approx(20.0)  # from system_model.value("tilt")

    def test_none_mode_new_with_user_tilt(self):
        model = self._make_model(tilt_angle_setting="input", tilt=10.0, create_model_from="new")
        result = PYSAMSolarPlantPerformanceModel.get_initial_angle_value(
            model, "tilt", model.system_model
        )
        assert result == pytest.approx(10.0)

    def test_none_mode_new_without_user_tilt(self):
        model = self._make_model(tilt_angle_setting="input", tilt=None, create_model_from="new")
        model.config.pysam_options = {"SystemDesign": {"tilt": 22.0}}
        result = PYSAMSolarPlantPerformanceModel.get_initial_angle_value(
            model, "tilt", model.system_model
        )
        assert result == pytest.approx(22.0)

    def test_none_mode_new_no_tilt_anywhere(self):
        model = self._make_model(tilt_angle_setting="input", tilt=None, create_model_from="new")
        result = PYSAMSolarPlantPerformanceModel.get_initial_angle_value(
            model, "tilt", model.system_model
        )
        assert result == pytest.approx(0)  # default fallback


@pytest.mark.unit
class TestCalcAzimuthAngle:
    """Unit tests for PYSAMSolarPlantPerformanceModel.calc_tilt_angle
    with various latitudes including southern hemisphere (negative) values.
    """

    def _make_model(self, azimuth: float | None = None):
        """Create a lightweight mock of PYSAMSolarPlantPerformanceModel
        with the minimum attributes needed by calc_tilt_angle."""
        model = MagicMock(spec=PYSAMSolarPlantPerformanceModel)
        model.config = MagicMock()
        model.config.tilt_angle_setting = "input"
        model.config.tilt = 0.0
        model.config.create_model_from = "default"
        model.config.azimuth_angle_setting = "lat-func"
        model.config.azimuth = None
        if azimuth is not None:
            model.config.pysam_options = {"SystemDesign": {"azimuth": azimuth}}
        else:
            model.config.pysam_options = {}
        model.system_model = MagicMock()
        model.system_model.value.return_value = 20.0  # default tilt from PySAM model
        return model

    # --- tilt_angle_setting = "lat" ---
    @pytest.mark.parametrize(
        "latitude, user_input_azimuth, expected_azimuth",
        [
            (30.0, None, 180.0),
            (-30.0, None, 0.0),
            (30.0, 90.0, 90.0),
            (-30.0, 90.0, 90.0),
        ],
    )
    def test_azimuth_angle(self, latitude, user_input_azimuth, expected_azimuth):
        model = self._make_model(azimuth=user_input_azimuth)
        result = PYSAMSolarPlantPerformanceModel.calc_azimuth_angle(model, latitude)
        assert result == pytest.approx(expected_azimuth)

    def test_southern_hemisphere_azimuth_warning(self):
        latitude = -30.0  # southern hemisphere
        user_input_azimuth = 180  # south-facing
        model = self._make_model(azimuth=user_input_azimuth)

        expected_str = f"Site is located in southern hemisphere (latitude of {latitude})"
        with pytest.warns(UserWarning) as excinfo:
            PYSAMSolarPlantPerformanceModel.calc_azimuth_angle(model, latitude)
        assert expected_str in str(excinfo.list[0].message)

    def test_northern_hemisphere_azimuth_warning(self):
        latitude = 30.0  # northern hemisphere
        user_input_azimuth = 0  # north-facing
        model = self._make_model(azimuth=user_input_azimuth)
        expected_str = f"Site is located in northern hemisphere (latitude of {latitude})"
        with pytest.warns(UserWarning) as excinfo:
            PYSAMSolarPlantPerformanceModel.calc_azimuth_angle(model, latitude)
        assert expected_str in str(excinfo.list[0].message)


@fixture
def basic_pysam_options():
    pysam_options = {
        "SystemDesign": {
            "array_type": 2,
            "azimuth": 180,
            "bifaciality": 0.65,
            "inv_eff": 96.0,
            "losses": 14.0757,
            "module_type": 0,
            "rotlim": 45.0,
            "gcr": 0.3,
        },
    }
    return pysam_options


@pytest.mark.unit
def test_pysam_options_accept_spectral_correction():
    """Accept the SpectralCorrection group added in PySAM 8."""
    config = PYSAMSolarPlantPerformanceModelConfig(
        pv_capacity_kWdc=1000.0,
        create_model_from="default",
        pysam_options={"SpectralCorrection": {}},
    )

    assert config.pysam_options == {"SpectralCorrection": {}}


@pytest.mark.unit
def test_pvwatts_outputs(basic_pysam_options, solar_resource_dict, plant_config, subtests):
    basic_pysam_options["SystemDesign"].update({"tilt": 0.0})
    pv_design_dict = {
        "pv_capacity_kWdc": 250000.0,
        "dc_ac_ratio": 1.23,
        "create_model_from": "default",
        "config_name": "PVWattsSingleOwner",
        "tilt": 0.0,
        "tilt_angle_setting": "input",  # "lat-func",
        "pysam_options": basic_pysam_options,
    }

    tech_config_dict = {
        "model_inputs": {
            "performance_parameters": pv_design_dict,
        }
    }

    prob = om.Problem()
    solar_resource = GOESAggregatedSolarAPI(
        plant_config=plant_config,
        resource_config=solar_resource_dict,
        driver_config={},
    )
    comp = PYSAMSolarPlantPerformanceModel(
        plant_config=plant_config,
        tech_config=tech_config_dict,
        driver_config={},
    )
    prob.model.add_subsystem("solar_resource", solar_resource, promotes=["*"])
    prob.model.add_subsystem("comp", comp, promotes=["*"])
    prob.setup()
    prob.run_model()

    commodity = "electricity"
    commodity_amount_units = "kW*h"
    commodity_rate_units = "kW"
    plant_life = int(plant_config["plant"]["plant_life"])
    n_timesteps = int(plant_config["plant"]["simulation"]["n_timesteps"])

    # Below are the base outputs that should be tested
    # base_outputs = ["capacity_factor", "replacement_schedule", "operational_life"]
    # base_outputs += [
    #     f"rated_{commodity}_production",
    #     f"annual_{commodity}_produced",
    #     f"total_{commodity}_produced",
    #     f"{commodity}_out",
    # ]

    # Check that replacement schedule is between 0 and 1
    with subtests.test("replacement_schedule >= 0"):
        assert np.all(prob.get_val("comp.replacement_schedule", units="unitless") >= 0)

    with subtests.test("replacement_schedule <= 1"):
        assert np.all(prob.get_val("comp.replacement_schedule", units="unitless") <= 1)

    with subtests.test("replacement_schedule length"):
        assert len(prob.get_val("comp.replacement_schedule", units="unitless")) == plant_life

    # Check that capacity factor is between 0 and 1 with units of "unitless"
    with subtests.test("capacity_factor (unitless) >= 0"):
        assert np.all(prob.get_val("comp.capacity_factor", units="unitless") >= 0)

    with subtests.test("capacity_factor (unitless) <= 1"):
        assert np.all(prob.get_val("comp.capacity_factor", units="unitless") <= 1)

    # Check that capacity factor is between 1 and 100 with units of "percent"
    with subtests.test("capacity_factor (percent) >= 1"):
        assert np.all(prob.get_val("comp.capacity_factor", units="percent") >= 1)

    with subtests.test("capacity_factor (percent) <= 100"):
        assert np.all(prob.get_val("comp.capacity_factor", units="percent") <= 100)

    with subtests.test("capacity_factor length"):
        assert len(prob.get_val("comp.capacity_factor", units="unitless")) == plant_life

    # Test that rated commodity production is greater than zero
    with subtests.test(f"rated_{commodity}_production > 0"):
        assert np.all(
            prob.get_val(f"comp.rated_{commodity}_production", units=commodity_rate_units) > 0
        )

    with subtests.test(f"rated_{commodity}_production length"):
        assert (
            len(prob.get_val(f"comp.rated_{commodity}_production", units=commodity_rate_units)) == 1
        )

    # Test that total commodity production is greater than zero
    with subtests.test(f"total_{commodity}_produced > 0"):
        assert np.all(
            prob.get_val(f"comp.total_{commodity}_produced", units=commodity_amount_units) > 0
        )
    with subtests.test(f"total_{commodity}_produced length"):
        assert (
            len(prob.get_val(f"comp.total_{commodity}_produced", units=commodity_amount_units)) == 1
        )

    # Test that annual commodity production is greater than zero
    with subtests.test(f"annual_{commodity}_produced > 0"):
        assert np.all(
            prob.get_val(f"comp.annual_{commodity}_produced", units=f"{commodity_amount_units}/yr")
            > 0
        )

    with subtests.test(f"annual_{commodity}_produced[1:] == annual_{commodity}_produced[0]"):
        annual_production = prob.get_val(
            f"comp.annual_{commodity}_produced", units=f"{commodity_amount_units}/yr"
        )
        assert np.all(annual_production[1:] == annual_production[0])

    with subtests.test(f"annual_{commodity}_produced length"):
        assert len(annual_production) == plant_life

    # Test that commodity output has some values greater than zero
    with subtests.test(f"Some of {commodity}_out > 0"):
        assert np.any(prob.get_val(f"comp.{commodity}_out", units=commodity_rate_units) > 0)

    with subtests.test(f"{commodity}_out length"):
        assert len(prob.get_val(f"comp.{commodity}_out", units=commodity_rate_units)) == n_timesteps

    # Test default values
    with subtests.test("operational_life default value"):
        assert prob.get_val("comp.operational_life", units="yr") == plant_life
    with subtests.test("replacement_schedule value"):
        assert np.all(prob.get_val("comp.replacement_schedule", units="unitless") == 0)


@pytest.mark.unit
def test_pvwatts_singleowner_notilt(
    basic_pysam_options, solar_resource_dict, plant_config, subtests
):
    """Test `PYSAMSolarPlantPerformanceModel` with a basic input scenario:

    - `pysam_options` is provided
    - `create_model_from` is set to 'default'
    - `config_name` is 'PVWattsSingleOwner', this is used to create the starting system model
        because `create_model_from` is default.
    - `tilt_angle_setting` is "input" and tilt is provided (in two separate places) as zero.
    """

    basic_pysam_options["SystemDesign"].update({"tilt": 0.0})
    pv_design_dict = {
        "pv_capacity_kWdc": 250000.0,
        "dc_ac_ratio": 1.23,
        "create_model_from": "default",
        "config_name": "PVWattsSingleOwner",
        "tilt": 0.0,
        "tilt_angle_setting": "input",  # "lat-func",
        "pysam_options": basic_pysam_options,
    }

    tech_config_dict = {
        "model_inputs": {
            "performance_parameters": pv_design_dict,
        }
    }

    prob = om.Problem()
    solar_resource = GOESAggregatedSolarAPI(
        plant_config=plant_config,
        resource_config=solar_resource_dict,
        driver_config={},
    )
    comp = PYSAMSolarPlantPerformanceModel(
        plant_config=plant_config,
        tech_config=tech_config_dict,
        driver_config={},
    )
    prob.model.add_subsystem("solar_resource", solar_resource, promotes=["*"])
    prob.model.add_subsystem("pv_perf", comp, promotes=["*"])
    prob.setup()
    prob.run_model()

    aep = prob.get_val("pv_perf.annual_electricity_produced", units="kW*h/year")[0]
    system_capacity_AC = prob.get_val("pv_perf.system_capacity_AC", units="kW")[0]
    system_capacity_DC = prob.get_val("pv_perf.system_capacity_DC", units="kW")[0]

    with subtests.test("AEP"):
        assert pytest.approx(aep, rel=1e-6) == 527345996

    with subtests.test("Capacity in kW-AC"):
        assert (
            pytest.approx(system_capacity_AC, rel=1e-6)
            == system_capacity_DC / pv_design_dict["dc_ac_ratio"]
        )

    with subtests.test("Capacity in kW-DC"):
        assert pytest.approx(system_capacity_DC, rel=1e-6) == pv_design_dict["pv_capacity_kWdc"]


@pytest.mark.unit
def test_pvwatts_singleowner_notilt_different_site(basic_pysam_options, plant_config, subtests):
    """Test `PYSAMSolarPlantPerformanceModel` with a basic input scenario:

    - `pysam_options` is provided
    - `create_model_from` is set to 'default'
    - `config_name` is 'PVWattsSingleOwner', this is used to create the starting system model
        because `create_model_from` is default.
    - `tilt_angle_setting` is "input" and tilt is provided (in two separate places) as zero.
    """

    driver_config = {
        "driver": {"parameter_sweep": {"flag": True}},
        "design_variables": {
            "site": {
                "latitude": {},
                "longitude": {},
            }
        },
    }
    plant_config["site"].update({"latitude": 35.2018863, "longitude": -101.945027})

    basic_pysam_options["SystemDesign"].update({"tilt": 0.0})
    pv_design_dict = {
        "pv_capacity_kWdc": 250000.0,
        "dc_ac_ratio": 1.23,
        "create_model_from": "default",
        "config_name": "PVWattsSingleOwner",
        "tilt": 0.0,
        "tilt_angle_setting": "input",  # "lat-func",
        "pysam_options": basic_pysam_options,
    }

    tech_config_dict = {
        "model_inputs": {
            "performance_parameters": pv_design_dict,
        }
    }

    solar_resource_dict = {
        "resource_year": 2012,
        "resource_dir": None,
        "resource_filename": "35.2018863_-101.945027_psmv3_60_2012.csv",
    }

    prob = om.Problem()
    solar_resource = GOESAggregatedSolarAPI(
        plant_config=plant_config,
        resource_config=solar_resource_dict,
        driver_config=driver_config,
    )
    comp = PYSAMSolarPlantPerformanceModel(
        plant_config=plant_config,
        tech_config=tech_config_dict,
        driver_config={},
    )
    prob.model.add_subsystem("solar_resource", solar_resource, promotes=["*"])
    prob.model.add_subsystem("pv_perf", comp, promotes=["*"])
    prob.setup()

    prob.model.set_val("solar_resource.latitude", 34.22)
    prob.model.set_val("solar_resource.longitude", -102.75)
    prob.run_model()

    aep = prob.get_val("pv_perf.annual_electricity_produced", units="kW*h/year")[0]
    system_capacity_AC = prob.get_val("pv_perf.system_capacity_AC", units="kW")[0]
    system_capacity_DC = prob.get_val("pv_perf.system_capacity_DC", units="kW")[0]

    with subtests.test("Got updated site lat"):
        resource_lat = prob.get_val("pv_perf.solar_resource_data").get("site_lat", 0)
        assert pytest.approx(resource_lat, rel=1e-3) == 34.21

    with subtests.test("Got updated site lon"):
        resource_lat = prob.get_val("pv_perf.solar_resource_data").get("site_lon", 0)
        assert pytest.approx(resource_lat, rel=1e-3) == -102.74

    with subtests.test("AEP"):
        assert pytest.approx(aep, rel=1e-6) == 553283237

    with subtests.test("Capacity in kW-AC"):
        assert (
            pytest.approx(system_capacity_AC, rel=1e-6)
            == system_capacity_DC / pv_design_dict["dc_ac_ratio"]
        )

    with subtests.test("Capacity in kW-DC"):
        assert pytest.approx(system_capacity_DC, rel=1e-6) == pv_design_dict["pv_capacity_kWdc"]


@pytest.mark.unit
def test_pvwatts_singleowner_withtilt(
    basic_pysam_options, solar_resource_dict, plant_config, subtests
):
    """Test PYSAMSolarPlantPerformanceModel with tilt angle calculated using 'lat-func' option.
    The AEP of this test should be higher than the AEP in `test_pvwatts_singleowner_notilt`.
    """

    pv_design_dict = {
        "pv_capacity_kWdc": 250000.0,
        "dc_ac_ratio": 1.23,
        "create_model_from": "default",
        "config_name": "PVWattsSingleOwner",
        "tilt_angle_setting": "lat-func",
        "pysam_options": basic_pysam_options,
    }

    tech_config_dict = {
        "model_inputs": {
            "performance_parameters": pv_design_dict,
        }
    }

    prob = om.Problem()
    solar_resource = GOESAggregatedSolarAPI(
        plant_config=plant_config,
        resource_config=solar_resource_dict,
        driver_config={},
    )
    comp = PYSAMSolarPlantPerformanceModel(
        plant_config=plant_config,
        tech_config=tech_config_dict,
        driver_config={},
    )
    prob.model.add_subsystem("solar_resource", solar_resource, promotes=["*"])
    prob.model.add_subsystem("pv_perf", comp, promotes=["*"])
    prob.setup()
    prob.run_model()

    aep = prob.get_val("pv_perf.annual_electricity_produced", units="kW*h/year")[0]
    system_capacity_AC = prob.get_val("pv_perf.system_capacity_AC", units="kW")[0]
    system_capacity_DC = prob.get_val("pv_perf.system_capacity_DC", units="kW")[0]

    with subtests.test("AEP"):
        assert pytest.approx(aep, rel=1e-6) == 556443491
    with subtests.test("single-year output is the default"):
        assert comp.design_dict["Lifetime"]["system_use_lifetime_output"] == 0

    with subtests.test("Capacity in kW-AC"):
        assert (
            pytest.approx(system_capacity_AC, rel=1e-6)
            == system_capacity_DC / pv_design_dict["dc_ac_ratio"]
        )

    with subtests.test("Capacity in kW-DC"):
        assert pytest.approx(system_capacity_DC, rel=1e-6) == pv_design_dict["pv_capacity_kWdc"]


def _synthetic_solar_resource(n_timesteps):
    """Build a synthetic hourly solar resource dict of length ``n_timesteps``."""
    idx = pd.date_range("2012-01-01 00:30", periods=n_timesteps, freq="1h")
    daylight = np.clip(np.sin((idx.hour.to_numpy() - 6) / 12 * np.pi), 0, None)
    ghi = 900.0 * daylight
    return {
        "year": idx.year.to_numpy().astype(float),
        "month": idx.month.to_numpy().astype(float),
        "day": idx.day.to_numpy().astype(float),
        "hour": idx.hour.to_numpy().astype(float),
        "minute": idx.minute.to_numpy().astype(float),
        "ghi": ghi,
        "dni": ghi * 0.85,
        "dhi": ghi * 0.15,
        "temperature": 15.0 + 10.0 * daylight,
        "wind_speed": np.full(n_timesteps, 3.0),
        "pressure": np.full(n_timesteps, 1013.0),
        "site_lat": 33.0,
        "site_lon": -101.0,
        "data_tz": 0.0,
        "elevation": 1000.0,
    }


def _run_non_annual_solar(n_timesteps):
    """Run the PySAM solar model standalone at a given horizon with synthetic data."""
    tech_config_dict = {
        "model_inputs": {
            "performance_parameters": {
                "pv_capacity_kWdc": 100000.0,
                "dc_ac_ratio": 1.2,
                "create_model_from": "default",
                "config_name": "PVWattsSingleOwner",
                "tilt": 20.0,
            }
        }
    }
    plant_config = {
        "plant": {
            "plant_life": 30,
            "simulation": {
                "dt": 3600,
                "n_timesteps": n_timesteps,
                "timezone": 0,
                "annual_extrapolation_method": "tile",
            },
        },
        "site": {"latitude": 33.0, "longitude": -101.0, "resources": {}},
    }
    comp = PYSAMSolarPlantPerformanceModel(
        plant_config=plant_config, tech_config=tech_config_dict, driver_config={}
    )
    prob = om.Problem()
    prob.model.add_subsystem("pv", comp, promotes=["*"])
    prob.setup()
    prob.set_val("solar_resource_data", _synthetic_solar_resource(n_timesteps))
    prob.run_model()
    return prob


@pytest.mark.unit
@pytest.mark.parametrize("n_timesteps", [4380, 17520])
def test_pvwatts_non_annual_horizon(n_timesteps, subtests):
    """Pvwattsv8 supports non-annual horizons; ``ac_annual`` is unavailable there, so the
    model annualizes the simulated AC energy instead."""
    prob = _run_non_annual_solar(n_timesteps)

    gen = prob.get_val("pv.electricity_out", units="kW")
    annual = prob.get_val("pv.annual_electricity_produced", units="kW*h/yr")
    total = prob.get_val("pv.total_electricity_produced", units="kW*h")[0]
    capacity_factor = prob.get_val("pv.capacity_factor", units="unitless")
    n_sim_years = (n_timesteps + 8759) // 8760

    with subtests.test("electricity_out length matches horizon"):
        assert gen.size == n_timesteps
    with subtests.test("some generation is produced"):
        assert np.any(gen > 0)
    with subtests.test("annual production is positive"):
        assert np.all(annual > 0)
    with subtests.test("annual production reconstructs the simulated energy"):
        if n_sim_years == 1:
            # sub-annual: the single simulated year is annualized to a full-year equivalent
            fraction_of_year = n_timesteps * 3600 / 31_536_000
            assert annual[0] == pytest.approx(total / fraction_of_year, rel=1e-9)
        else:
            # whole-year multi-year: the simulated years' annual energies sum to the total
            assert annual[:n_sim_years].sum() == pytest.approx(total, rel=1e-9)
    with subtests.test("capacity factor >= 0"):
        assert np.all(capacity_factor >= 0)
    with subtests.test("capacity factor <= 1"):
        assert np.all(capacity_factor <= 1)


@pytest.mark.unit
def test_pvwatts_input_tilt_azimuth(
    basic_pysam_options, solar_resource_dict, plant_config, subtests
):
    """Test PYSAMSolarPlantPerformanceModel with tilt angle calculated using 'lat-func' option.
    The AEP of this test should be higher than the AEP in `test_pvwatts_singleowner_notilt`.
    """

    basic_pysam_options["SystemDesign"].update({"tilt": 0.0})
    pv_design_dict = {
        "pv_capacity_kWdc": 250000.0,
        "dc_ac_ratio": 1.23,
        "create_model_from": "default",
        "config_name": "PVWattsSingleOwner",
        "tilt_angle_setting": "input",
        "tilt": 0.0,
        "azimuth_angle_setting": "input",
        "pysam_options": basic_pysam_options,
    }

    tech_config_dict = {
        "model_inputs": {
            "performance_parameters": pv_design_dict,
        }
    }

    prob = om.Problem()
    solar_resource = GOESAggregatedSolarAPI(
        plant_config=plant_config,
        resource_config=solar_resource_dict,
        driver_config={},
    )
    comp = PYSAMSolarPlantPerformanceModel(
        plant_config=plant_config,
        tech_config=tech_config_dict,
        driver_config={},
    )
    prob.model.add_subsystem("solar_resource", solar_resource, promotes=["*"])
    prob.model.add_subsystem("pv_perf", comp, promotes=["*"])
    prob.setup()
    prob.run_model()

    aep0 = prob.get_val("pv_perf.annual_electricity_produced", units="kW*h/year")[0]

    with subtests.test("aep with 0 deg tilt, 180 deg azimuth, 1.23 dc/ac ratio"):
        assert pytest.approx(aep0, rel=1e-6) == 527345996.21472853

    with subtests.test("DC/AC ratio based on system capacity (1.23)"):
        calc_dc_ac_ratio = (
            prob.get_val("pv_perf.system_capacity_DC", units="kW")[0]
            / prob.get_val("pv_perf.system_capacity_AC", units="kW")[0]
        )
        assert (
            pytest.approx(calc_dc_ac_ratio, rel=1e-10)
            == prob.get_val("pv_perf.dc_ac_ratio", units="unitless")[0]
        )
        assert (
            pytest.approx(prob.get_val("pv_perf.dc_ac_ratio", units="unitless")[0], rel=1e-6)
            == 1.23
        )

    # Change tilt angle
    prob.set_val("pv_perf.tilt_angle", 45.0, units="deg")
    prob.run_model()
    aep1 = prob.get_val("pv_perf.annual_electricity_produced", units="kW*h/year")[0]
    with subtests.test("aep with 45 deg tilt, 180 deg azimuth, 1.23 dc/ac ratio"):
        assert pytest.approx(aep1, rel=1e-6) == 534645475.55370224

    # Change azimuth angle
    prob.set_val("pv_perf.azimuth_angle", 135.0, units="deg")
    prob.run_model()
    aep2 = prob.get_val("pv_perf.annual_electricity_produced", units="kW*h/year")[0]
    with subtests.test("aep with 45 deg tilt, 135 deg azimuth, 1.23 dc/ac ratio"):
        assert pytest.approx(aep2, rel=1e-6) == 474555682.8764362

    # Change dc/ac ratio
    prob.model.set_val("pv_perf.dc_ac_ratio", 1.34, units="unitless")
    prob.run_model()
    aep3 = prob.get_val("pv_perf.annual_electricity_produced", units="kW*h/year")[0]

    with subtests.test("aep with 45 deg tilt, 135 deg azimuth, 1.34 dc/ac ratio"):
        assert pytest.approx(aep3, rel=1e-6) == 464658159.38561577

    with subtests.test("DC/AC ratio based on system capacity (1.34)"):
        calc_dc_ac_ratio = (
            prob.get_val("pv_perf.system_capacity_DC", units="kW")[0]
            / prob.get_val("pv_perf.system_capacity_AC", units="kW")[0]
        )
        assert (
            pytest.approx(calc_dc_ac_ratio, rel=1e-10)
            == prob.get_val("pv_perf.dc_ac_ratio", units="unitless")[0]
        )
        assert (
            pytest.approx(prob.get_val("pv_perf.dc_ac_ratio", units="unitless")[0], rel=1e-6)
            == 1.34
        )


@pytest.mark.unit
def test_pvwatts_with_lifetime_performance(
    basic_pysam_options, solar_resource_dict, plant_config, subtests
):
    """Test `PYSAMSolarPlantPerformanceModel` with a basic input scenario:

    - `pysam_options` is provided
    - `create_model_from` is set to 'default'
    - `config_name` is 'PVWattsSingleOwner', this is used to create the starting system model
        because `create_model_from` is default.
    - `tilt_angle_setting` is "input" and tilt is provided (in two separate places) as zero.
    """

    basic_pysam_options["SystemDesign"].update({"tilt": 0.0})
    basic_pysam_options["Lifetime"] = {
        "system_use_lifetime_output": 1,
        "analysis_period": 30,
        "dc_degradation": np.cumsum(np.full(30, 0.025)).tolist(),
    }
    pv_design_dict = {
        "pv_capacity_kWdc": 250000.0,
        "dc_ac_ratio": 1.23,
        "create_model_from": "default",
        "config_name": "PVWattsSingleOwner",
        "tilt": 0.0,
        "tilt_angle_setting": "input",  # "lat-func",
        "pysam_options": basic_pysam_options,
    }

    tech_config_dict = {
        "model_inputs": {
            "performance_parameters": pv_design_dict,
        }
    }

    prob = om.Problem()
    solar_resource = GOESAggregatedSolarAPI(
        plant_config=plant_config,
        resource_config=solar_resource_dict,
        driver_config={},
    )
    comp = PYSAMSolarPlantPerformanceModel(
        plant_config=plant_config,
        tech_config=tech_config_dict,
        driver_config={},
    )
    prob.model.add_subsystem("solar_resource", solar_resource, promotes=["*"])
    prob.model.add_subsystem("pv_perf", comp, promotes=["*"])
    prob.setup()
    prob.run_model()

    aep = prob.get_val("pv_perf.annual_electricity_produced", units="kW*h/year")
    cf = prob.get_val("pv_perf.capacity_factor", units="unitless")
    with subtests.test("AEP at year 0 < AEP at year 1"):
        assert aep[1] < aep[0]
    with subtests.test("AEP year 0"):
        assert pytest.approx(aep[0], rel=1e-6) == 527216534.92436135
    with subtests.test("AEP year 30"):
        assert pytest.approx(aep[-1], rel=1e-6) == 523444808.25535893
    with subtests.test("AEP is always decreasing"):
        assert all(v < 0 for v in np.diff(aep))
    with subtests.test("CF is always decreasing"):
        assert all(v < 0 for v in np.diff(cf))
