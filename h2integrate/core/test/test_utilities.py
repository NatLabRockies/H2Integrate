import os
import re
from pathlib import Path

import yaml
import numpy as np
import pandas as pd
import pytest
import openmdao.api as om
from attrs import field, define

from h2integrate import (
    ROOT_DIR,
    EXAMPLE_DIR,
    INTEGRATION_TEST_DIR,
    RESOURCE_DEFAULT_DIR,
    load_tech_yaml,
    load_driver_yaml,
)
from h2integrate.core.utilities import BaseConfig, build_time_series_from_plant_config
from h2integrate.core.dict_utils import (
    check_inputs,
    percent_diff_dicts,
    dict_to_yaml_formatting,
    find_nonzero_percent_diffs,
)
from h2integrate.core.file_utils import (
    get_path,
    find_file,
    load_yaml,
    check_data_dir,
    check_resource_dir,
    make_unique_case_name,
)
from h2integrate.core.supported_models import supported_models


@pytest.mark.unit
def test_driver_schema_path_validator(subtests):
    ng_dir = EXAMPLE_DIR / "getting_started/natural_gas"
    driver_config = load_yaml(ng_dir / "driver_config.yaml")
    driver_config["general"]["folder_output"] = ng_dir / "outputs"
    driver_config_validated = load_driver_yaml(driver_config)
    with subtests.test("folder output is a path object"):
        assert isinstance(driver_config_validated["general"]["folder_output"], Path)


@pytest.fixture(scope="function")
def temp_resource_dir_env():
    """Temporarily set the `RESOURCE_DIR` environment variable to the default resource folder."""
    # NOTE: changes to this fixture can result in hard-to-debug test failures
    # in tests for resource components. Please do not modify this fixture if possible!
    resource_dir = str(RESOURCE_DEFAULT_DIR)
    original = os.environ.get("RESOURCE_DIR")
    os.environ["RESOURCE_DIR"] = resource_dir
    yield resource_dir
    os.environ.pop("RESOURCE_DIR", None)
    assert os.getenv("RESOURCE_DIR") is None
    if original is not None:
        os.environ["RESOURCE_DIR"] = original


@pytest.mark.unit
def test_get_path(subtests, monkeypatch):
    # 1. As an absolute path.
    file_abs_path = INTEGRATION_TEST_DIR / "direct_ocean_capture" / "tech_config.yaml"
    file_abs_out_path = get_path(file_abs_path)
    with subtests.test("get_path: absolute filepath for file"):
        assert file_abs_out_path == file_abs_path

    # 2. Relative to the current working directory.
    monkeypatch.chdir(INTEGRATION_TEST_DIR / "direct_ocean_capture")
    file_cwd_rel_path = "tech_config.yaml"
    file_cwd_rel_out_path = get_path(file_cwd_rel_path)
    with subtests.test("get_path: filepath relative to cwd for file"):
        assert file_cwd_rel_out_path == file_abs_path

    # 3. Relative to the H2Integrate package.
    monkeypatch.chdir(ROOT_DIR)
    file_h2i_rel_path = "../test/integration/direct_ocean_capture/tech_config.yaml"
    file_h2i_rel_out_path = get_path(file_h2i_rel_path)
    with (
        subtests.test("get_path: filepath relative to H2I package for file"),
        pytest.xfail(reason="See https://github.com/NatLabRockies/H2Integrate/issues/1045"),
    ):
        assert file_h2i_rel_out_path == file_abs_path

    # 1. As an absolute path.
    dir_abs_path = INTEGRATION_TEST_DIR / "direct_ocean_capture"
    dir_abs_out_path = get_path(dir_abs_path)
    with subtests.test("get_path: absolute filepath for folder"):
        assert dir_abs_out_path == dir_abs_path

    # 2. Relative to the current working directory.
    monkeypatch.chdir(INTEGRATION_TEST_DIR / "direct_ocean_capture")
    dir_cwd_rel_path = "."
    dir_cwd_rel_out_path = get_path(dir_cwd_rel_path)
    with subtests.test("get_path: filepath relative to cwd for folder"):
        assert dir_cwd_rel_out_path == dir_abs_path

    # 3. Relative to the H2Integrate package.
    monkeypatch.chdir(ROOT_DIR)
    dir_h2i_rel_path = "../test/integration/direct_ocean_capture"
    dir_h2i_rel_out_path = get_path(dir_h2i_rel_path)
    with (
        subtests.test("get_path: filepath relative to H2I package for folder"),
        pytest.xfail(reason="See https://github.com/NatLabRockies/H2Integrate/issues/1045"),
    ):
        assert dir_h2i_rel_out_path == dir_abs_path


@pytest.mark.unit
def test_find_file(subtests, monkeypatch):
    # 1. As an absolute path.
    file_abs_path = INTEGRATION_TEST_DIR / "direct_ocean_capture" / "tech_config.yaml"
    file_abs_out_path = find_file(file_abs_path)
    with subtests.test("find_file: absolute filepath"):
        assert file_abs_out_path == file_abs_path

    # 2. Relative to the current working directory.
    monkeypatch.chdir(INTEGRATION_TEST_DIR / "direct_ocean_capture")
    file_cwd_rel_path = "tech_config.yaml"
    file_cwd_rel_out_path = find_file(file_cwd_rel_path)
    with subtests.test("find_file: filepath relative to cwd"):
        assert file_cwd_rel_out_path == file_abs_path

    # 3. Relative to the H2Integrate package.
    monkeypatch.chdir(ROOT_DIR / "core" / "inputs")
    file_h2i_rel_path = "../test/integration/direct_ocean_capture/tech_config.yaml"
    with pytest.xfail(reason="See https://github.com/NatLabRockies/H2Integrate/issues/1045"):
        file_h2i_rel_out_path = find_file(file_h2i_rel_path)
        with subtests.test("find_file: filepath relative to H2I package"):
            assert file_h2i_rel_out_path == file_abs_path

    # 3. Relative to the root_folder (outside of it)
    file_root_rel_path = "../test/integration/direct_ocean_capture/tech_config.yaml"
    file_root_rel_out_path = find_file(file_root_rel_path, root_folder=ROOT_DIR)
    with subtests.test("find_file: filepath relative (outside) of root_folder"):
        assert file_root_rel_out_path.resolve() == file_abs_path

    # 4. Relative to the root_folder (inside of it)
    file_root_in_rel_path = "tech_config.yaml"
    ex_root = INTEGRATION_TEST_DIR / "direct_ocean_capture"
    file_root_in_rel_out_path = find_file(file_root_in_rel_path, root_folder=ex_root)
    with subtests.test("find_file: filepath relative (inside) to root_folder"):
        assert file_root_in_rel_out_path.resolve() == file_abs_path


@pytest.mark.unit
def test_make_unique_filename(subtests):
    unique_yaml_name = make_unique_case_name(EXAMPLE_DIR, "tech_config.yaml", ".yaml")
    unique_py_name = make_unique_case_name(ROOT_DIR.parent, "conftest.py", ".py")
    unique_csv_name = make_unique_case_name(
        RESOURCE_DEFAULT_DIR, "34.22_-102.75_2013_wtk_v2_60min_local_tz.csv", ".csv"
    )

    yaml_files = list(Path(EXAMPLE_DIR).glob(f"**/{unique_yaml_name}"))
    py_files = list(Path(ROOT_DIR.parent).glob(f"**/{unique_py_name}"))
    csv_files = list(Path(RESOURCE_DEFAULT_DIR).glob(f"**/{unique_csv_name}"))

    with subtests.test("Uniquely named .yaml file"):
        assert len(yaml_files) == 0
    with subtests.test("Uniquely named .py file"):
        assert len(py_files) == 0
    with subtests.test("Uniquely named .csv file"):
        assert len(csv_files) == 0


@pytest.mark.unit
def test_check_data_dir_no_dir(subtests):
    output_dir = check_data_dir(data_type="resource")
    output_resource_dir = check_resource_dir()
    with subtests.test("No data_dir, no data_subdir"):
        assert output_resource_dir == output_dir
        assert output_resource_dir == RESOURCE_DEFAULT_DIR

    output_dir = check_resource_dir(data_subdir="wind")
    with subtests.test("No data_dir, with data_subdir"):
        expected_output_dir = RESOURCE_DEFAULT_DIR / "wind"
        assert output_dir == expected_output_dir


@pytest.mark.unit
def test_check_data_dir_relative_dir_exists(subtests, monkeypatch):
    monkeypatch.chdir(ROOT_DIR.parent)
    relative_dir = "resource_files"
    expected_dir = RESOURCE_DEFAULT_DIR
    output_dir = check_resource_dir(data_dir=relative_dir)
    with subtests.test("Relative data_dir, no data_subdir"):
        assert output_dir == expected_dir

    relative_dir = "resource_files"
    expected_dir = RESOURCE_DEFAULT_DIR / "wind"
    output_dir = check_resource_dir(data_dir=relative_dir, data_subdir="wind")
    with subtests.test("Relative data_dir, with data_subdir"):
        assert output_dir == expected_dir


@pytest.mark.unit
def test_check_data_dir_full_dir_exists(subtests):
    expected_dir = RESOURCE_DEFAULT_DIR
    output_dir = check_resource_dir(data_dir=expected_dir)
    with subtests.test("Full data_dir, no data_subdir"):
        assert output_dir == expected_dir

    output_dir = check_data_dir(data_type="resource", data_dir=expected_dir, data_subdir="wind")
    with subtests.test("Full data_dir, with data_subdir"):
        assert str(output_dir) == str(expected_dir / "wind")


@pytest.mark.unit
def test_check_resource_dir_environment_var(subtests, temp_resource_dir_env):
    # NOTE: changes to this test can result in hard-to-debug test failures!
    # Please do not modify this test if possible.

    data_dir = temp_resource_dir_env
    output_dir = check_resource_dir()
    with subtests.test("Environment variable data_dir, no data_subdir"):
        assert str(output_dir) == data_dir

    output_dir = check_resource_dir(data_subdir="wind")
    with subtests.test("Environment variable data_dir, with data_subdir"):
        assert str(output_dir) == str(Path(data_dir) / "wind")


@pytest.mark.unit
def test_simple_numeric_conversion():
    """Test conversion of simple numeric values to float."""
    input_dict = {
        "int_value": 42,
        "float_value": 3.14,
        "numpy_int": np.int32(10),
        "numpy_float": np.float64(2.718),
    }

    result = dict_to_yaml_formatting(input_dict.copy())

    # int values should remain as int (str, bool, int are preserved)
    assert result["int_value"] == 42
    assert isinstance(result["int_value"], int)

    # float values should remain as float
    assert result["float_value"] == 3.14
    assert isinstance(result["float_value"], float)

    # numpy values should be converted to float
    assert result["numpy_int"] == 10.0
    assert isinstance(result["numpy_int"], float)

    assert result["numpy_float"] == 2.718
    assert isinstance(result["numpy_float"], float)


@pytest.mark.unit
def test_string_and_boolean_preservation():
    """Test that strings and booleans are preserved unchanged."""
    input_dict = {
        "string_value": "hello world",
        "bool_true": True,
        "bool_false": False,
        "empty_string": "",
    }

    result = dict_to_yaml_formatting(input_dict.copy())

    assert result["string_value"] == "hello world"
    assert isinstance(result["string_value"], str)

    assert result["bool_true"]
    assert isinstance(result["bool_true"], bool)

    assert not result["bool_false"]
    assert isinstance(result["bool_false"], bool)

    assert result["empty_string"] == ""
    assert isinstance(result["empty_string"], str)


@pytest.mark.unit
def test_list_and_array_conversion():
    """Test conversion of lists and numpy arrays."""
    input_dict = {
        "int_list": [1, 2, 3, 4],
        "float_list": [1.1, 2.2, 3.3],
        "mixed_list": [1, 2.5, 3],
        "numpy_array": np.array([10, 20, 30]),
        "numpy_float_array": np.array([1.5, 2.5, 3.5]),
        "mixed_types_list": [1, "hello", True, 4.5],
    }

    result = dict_to_yaml_formatting(input_dict.copy())

    # Lists with numeric values should be converted to floats
    expected_int_list = [1.0, 2.0, 3.0, 4.0]
    assert result["int_list"] == expected_int_list

    expected_float_list = [1.1, 2.2, 3.3]
    assert result["float_list"] == expected_float_list

    expected_mixed_list = [1.0, 2.5, 3.0]
    assert result["mixed_list"] == expected_mixed_list

    # Numpy arrays should be converted to lists of floats
    expected_numpy = [10.0, 20.0, 30.0]
    assert result["numpy_array"] == expected_numpy
    assert isinstance(result["numpy_array"], list)

    expected_numpy_float = [1.5, 2.5, 3.5]
    assert result["numpy_float_array"] == expected_numpy_float

    # Mixed types list - preserve strings and bools, convert numbers to float
    expected_mixed_types = [1.0, "hello", True, 4.5]
    assert result["mixed_types_list"] == expected_mixed_types


@pytest.mark.unit
def test_nested_dictionaries():
    """Test recursive processing of nested dictionaries."""
    input_dict = {
        "level1": {
            "level2": {
                "numeric_value": np.int64(100),
                "array_value": np.array([1, 2, 3]),
                "string_value": "nested_string",
            },
            "simple_value": 42.0,
        },
        "top_level_array": [10, 20, 30],
    }

    result = dict_to_yaml_formatting(input_dict.copy())

    # Check nested conversion
    assert result["level1"]["level2"]["numeric_value"] == 100.0
    assert result["level1"]["level2"]["array_value"] == [1.0, 2.0, 3.0]
    assert result["level1"]["level2"]["string_value"] == "nested_string"
    assert result["level1"]["simple_value"] == 42.0
    assert result["top_level_array"] == [10.0, 20.0, 30.0]


@pytest.mark.unit
def test_list_with_nested_dictionaries():
    """Test lists containing dictionaries."""
    input_dict = {
        "complex_list": [
            {"name": "item1", "value": np.int32(10)},
            {"name": "item2", "value": np.array([1, 2])},
            "simple_string",
            42,
        ]
    }

    result = dict_to_yaml_formatting(input_dict.copy())

    expected = [
        {"name": "item1", "value": 10.0},
        {"name": "item2", "value": [1.0, 2.0]},
        "simple_string",
        42.0,
    ]

    assert result["complex_list"] == expected


@pytest.mark.unit
def test_empty_containers():
    """Test handling of empty lists, arrays, and dictionaries."""
    input_dict = {
        "empty_list": [],
        "empty_array": np.array([]),
        "empty_dict": {},
        "dict_with_empty": {"empty_nested": []},
    }

    result = dict_to_yaml_formatting(input_dict.copy())

    assert result["empty_list"] == []
    assert result["empty_array"] == []
    assert result["empty_dict"] == {}
    assert result["dict_with_empty"]["empty_nested"] == []


@pytest.mark.unit
def test_yaml_serialization_compatibility(temp_dir):
    """Test that the formatted dictionary can be properly serialized to YAML."""
    input_dict = {
        "plant_config": {
            "capacity": np.float64(100.5),
            "efficiency": np.array([0.85, 0.90, 0.95]),
            "technologies": ["wind", "solar"],
            "active": True,
            "metadata": {"version": "1.0", "parameters": np.array([1, 2, 3, 4])},
        },
        "cost_data": [
            {"component": "turbine", "cost": np.int32(1000000)},
            {"component": "inverter", "cost": np.float32(50000.5)},
        ],
    }

    # Format the dictionary
    formatted_dict = dict_to_yaml_formatting(input_dict.copy())

    # Try to serialize to YAML file
    temp_yaml_path = Path(temp_dir) / "test_output.yaml"

    with temp_yaml_path.open("w") as yaml_file:
        yaml.dump(formatted_dict, yaml_file, default_flow_style=False)

    # Verify file was created and can be read back
    assert temp_yaml_path.exists()

    with temp_yaml_path.open() as yaml_file:
        loaded_dict = yaml.safe_load(yaml_file)

    # Verify the loaded data matches expected structure
    assert loaded_dict["plant_config"]["capacity"] == 100.5
    assert loaded_dict["plant_config"]["efficiency"] == [0.85, 0.90, 0.95]
    assert loaded_dict["plant_config"]["technologies"] == ["wind", "solar"]
    assert loaded_dict["plant_config"]["active"]
    assert loaded_dict["plant_config"]["metadata"]["version"] == "1.0"
    assert loaded_dict["plant_config"]["metadata"]["parameters"] == [1.0, 2.0, 3.0, 4.0]


@pytest.mark.unit
def test_numpy_dtypes_conversion():
    """Test conversion of various numpy data types."""
    input_dict = {
        "int8": np.int8(8),
        "int16": np.int16(16),
        "int32": np.int32(32),
        "int64": np.int64(64),
        "float16": np.float16(16.5),
        "float32": np.float32(32.5),
        "float64": np.float64(64.5),
        "bool_np": np.bool_(True),
    }

    result = dict_to_yaml_formatting(input_dict.copy())

    # All numeric numpy types should be converted to float
    assert result["int8"] == 8.0
    assert isinstance(result["int8"], float)

    assert result["int16"] == 16.0
    assert isinstance(result["int16"], float)

    assert result["int32"] == 32.0
    assert isinstance(result["int32"], float)

    assert result["int64"] == 64.0
    assert isinstance(result["int64"], float)

    assert result["float16"] == 16.5
    assert isinstance(result["float16"], float)

    assert result["float32"] == 32.5
    assert isinstance(result["float32"], float)

    assert result["float64"] == 64.5
    assert isinstance(result["float64"], float)

    # numpy bool should be converted to float
    assert result["bool_np"] == 1.0
    assert isinstance(result["bool_np"], float)


@pytest.mark.unit
def test_comprehensive_realistic_example(temp_dir):
    """Test with a realistic plant configuration example."""
    input_dict = {
        "plant_configuration": {
            "name": "Wind-Solar-H2 Plant",
            "location": {
                "latitude": np.float64(39.7392),
                "longitude": np.float64(-104.9903),
                "elevation": np.int32(1609),
            },
            "technologies": {
                "wind": {
                    "capacity_mw": np.array([50, 75, 100]),
                    "hub_height": np.float32(100.0),
                    "active": True,
                    "efficiency_curve": np.array([0.0, 0.25, 0.85, 0.95, 0.85, 0.0]),
                },
                "solar": {
                    "capacity_mw": np.int64(200),
                    "tilt_angle": np.float64(30.5),
                    "tracking": False,
                },
                "electrolyzer": {
                    "capacity_mw": np.float32(150.0),
                    "efficiency": np.array([0.65, 0.70, 0.75]),
                    "operating_pressure": np.int32(30),
                },
            },
            "financial": {
                "project_life": 25,
                "discount_rate": np.float64(0.08),
                "installation_costs": [
                    {"component": "wind", "cost_per_mw": np.int32(1500000)},
                    {"component": "solar", "cost_per_mw": np.int32(1000000)},
                ],
            },
        }
    }

    result = dict_to_yaml_formatting(input_dict.copy())

    # Test that the result can be serialized to YAML
    temp_yaml_path = Path(temp_dir) / "comprehensive_test.yaml"

    with temp_yaml_path.open("w") as yaml_file:
        yaml.dump(result, yaml_file, default_flow_style=False)

    # Verify file exists and can be loaded
    assert temp_yaml_path.exists()

    with temp_yaml_path.open() as yaml_file:
        loaded_dict = yaml.safe_load(yaml_file)

    # Spot check some key values
    plant_config = loaded_dict["plant_configuration"]
    assert plant_config["name"] == "Wind-Solar-H2 Plant"
    assert plant_config["location"]["latitude"] == 39.7392
    assert plant_config["location"]["elevation"] == 1609.0
    assert plant_config["technologies"]["wind"]["capacity_mw"] == [50.0, 75.0, 100.0]
    assert plant_config["technologies"]["wind"]["active"]
    assert plant_config["financial"]["project_life"] == 25
    assert plant_config["financial"]["discount_rate"] == 0.08


@define
class DemoConfig(BaseConfig):
    """Test class for the basic functionality of `BaseConfig`."""

    x: int = field()
    y: str = field(default="y")


class BaseDemoModel:
    """Demo base model for testing."""

    def __init__(self, config: dict):
        self.config = DemoConfig.from_dict(
            config, strict=False, additional_cls_name=self.__class__.__name__
        )


class BaseDemoModelStrict:
    """Demo base model for testing."""

    def __init__(self, config: dict):
        self.config = DemoConfig.from_dict(config, strict=True)


class BaseDemoModelStrictAdditional:
    """Demo base model for testing."""

    def __init__(self, config: dict):
        self.config = DemoConfig.from_dict(
            config, strict=True, additional_cls_name=self.__class__.__name__
        )


class BaseDemoModelAdditional:
    """Demo base model for testing."""

    def __init__(self, config: dict):
        super().__init__(config)


@pytest.mark.unit
def test_BaseConfig(subtests):
    """Tests the BaseConfig class."""

    with subtests.test("Check basic passing inputs"):
        demo = BaseDemoModel({"x": 1})
        assert demo.config.x == 1
        assert demo.config.y == "y"

    with subtests.test("Check allowed inputs overload"):
        demo = BaseDemoModel({"x": 1, "z": 2})
        assert demo.config.x == 1
        assert demo.config.y == "y"

    with subtests.test("Check prohibited inputs overload with additional"):
        msg = (
            "BaseDemoModelStrictAdditional setup failed as a result of DemoConfig"
            " receiving extraneous inputs"
        )
        with pytest.raises(AttributeError, match=msg):
            demo = BaseDemoModelStrictAdditional({"x": 1, "z": 2})

    with subtests.test("Check prohibited inputs overload w/o additional"):
        msg = "The initialization for DemoConfig was given extraneous inputs"
        with pytest.raises(AttributeError, match=msg):
            demo = BaseDemoModelStrict({"x": 1, "z": 2})
        assert demo.config.y == "y"

    with subtests.test("Check undefined inputs overload with additional"):
        msg = (
            "BaseDemoModelStrictAdditional setup failed as a result of DemoConfig"
            " missing the following inputs"
        )
        with pytest.raises(AttributeError, match=msg):
            demo = BaseDemoModelStrictAdditional({})

    with subtests.test("Check prohibited inputs overload w/o additional"):
        msg = "The class definition for DemoConfig is missing the following inputs"
        with pytest.raises(AttributeError, match=msg):
            demo = BaseDemoModelStrict({})

    with subtests.test("Check instance is returned back"):
        demo = DemoConfig(x=13, y=12)
        assert demo == DemoConfig.from_dict(demo)


@pytest.mark.unit
def test_yaml_no_duplicate_keys(subtests):
    inputs = Path(__file__).parent / "inputs"
    with subtests.test("Check for duplicate in original file"):
        fn = "duplicate_keys.yaml"
        msg = (
            f"Duplicate key found in {re.escape(str(inputs / fn))}:"
            " Duplicate 'performance_parameters' key found at line 95"
        )
        with pytest.raises(ValueError, match=msg):
            load_yaml(inputs / fn)

    with subtests.test("Check for duplicates in included file"):
        fn = "no_duplicates_use_include.yaml"
        fn_err = "duplicate_keys_included.yaml"
        msg = (
            f"Duplicate key found in {re.escape(str(inputs / fn_err))}:"
            " Duplicate 'wake_velocity_parameters' key found at line 70"
        )
        with pytest.raises(ValueError, match=msg):
            load_yaml(inputs / fn)

    def traverse_dict(sample_dict):
        for key, value in sample_dict.items():
            assert not key.startswith("__line__"), f"Invalid line numbering key found at: {key}"
            if isinstance(value, dict):
                traverse_dict(value)

    with subtests.test(
        "Ensure no __line__ properties are included in either intermediary or final results"
    ):
        fn = "no_duplicates.yaml"
        sample = load_yaml(inputs / fn)
        traverse_dict(sample)
        load_tech_yaml(inputs / fn)


@pytest.mark.unit
def test_build_time_series_from_plant_config():
    plant_config = {
        "plant": {
            "simulation": {
                "n_timesteps": 5,
                "dt": 1800,
                "start_time": "2025-01-01 06:30:00",
                "timezone": 0,
            }
        }
    }

    ts = build_time_series_from_plant_config(plant_config)

    expected = pd.to_datetime(
        [
            "2025-01-01 06:30:00+00:00",
            "2025-01-01 07:00:00+00:00",
            "2025-01-01 07:30:00+00:00",
            "2025-01-01 08:00:00+00:00",
            "2025-01-01 08:30:00+00:00",
        ]
    ).to_pydatetime()

    assert (ts == expected).all()


def create_om_problem(tech_config):
    plant_config_base = {
        "plant": {
            "plant_life": 30,
            "simulation": {
                "dt": 3600,
                "n_timesteps": 8760,
            },
        },
        "tech_to_dispatch_connections": [
            ["wind", "battery"],
            ["battery", "battery"],
        ],
    }

    prob = om.Problem(reports=False)
    model = prob.model
    plant_group = om.Group()
    plant = model.add_subsystem("plant", plant_group, promotes=["*"])

    model_types = [
        "dispatch_rule_set",
        "control_strategy",
        "performance_model",
        "cost_model",
    ]
    for tech_name, individual_tech_config in tech_config["technologies"].items():
        tech_group = plant.add_subsystem(tech_name, om.Group())

        for model_type in model_types:
            if model_type in individual_tech_config:
                if model_type == "control_strategy":
                    control_params = individual_tech_config["model_inputs"].get(
                        "control_parameters", {}
                    )
                    control_params["tech_name"] = tech_name
                    individual_tech_config["model_inputs"].update(
                        {"control_parameters": control_params}
                    )
                model_name = individual_tech_config[model_type]["model"]
                model_object = supported_models[model_name]
                tech_group.add_subsystem(
                    model_name,
                    model_object(
                        driver_config={},
                        plant_config=plant_config_base,
                        tech_config=individual_tech_config,
                    ),
                    promotes=["*"],
                )

    prob.setup()
    return prob


@pytest.mark.unit
def test_check_inputs(subtests):
    tech_config_fpath = Path(__file__).parent / "inputs" / "no_duplicates.yaml"

    # 1: check for an unused parameter under performance_parameters
    # Tests the message thrown if `if shared_overlap` is False
    tech_config = load_tech_yaml(tech_config_fpath)
    prob = create_om_problem(tech_config)

    expected_error_01 = (
        "The parameter(s) ['system_model_source'] found in performance_parameters "
        f"are not used for the 'battery' section of {tech_config_fpath}"
    )

    with subtests.test("Situation #1"):
        for tech, tech_info in tech_config["technologies"].items():
            if tech == "battery":
                with pytest.raises(AttributeError) as excinfo:
                    check_inputs(prob, tech, tech_info, tech_config_fpath)
                assert expected_error_01 == str(excinfo.value)
            else:
                check_inputs(prob, tech, tech_info, tech_config_fpath)

    # 2: check when not-shared parameters are under shared_parameters
    # Tests the message thrown in ``if len(unnecessary_shared) == 1``
    tech_config = load_tech_yaml(tech_config_fpath)
    tech_config["technologies"]["battery"]["model_inputs"]["performance_parameters"].pop(
        "system_model_source"
    )
    prob = create_om_problem(tech_config)

    expected_error_02 = (
        "The parameter(s): ['n_control_window_hours', "
        "'system_commodity_interface_limit'] "
        "found in shared_parameters but should be in control_parameters for "
        f"the 'battery' section of {tech_config_fpath}"
    )

    with subtests.test("Situation #2"):
        for tech, tech_info in tech_config["technologies"].items():
            if tech == "battery":
                with pytest.raises(AttributeError) as excinfo:
                    check_inputs(prob, tech, tech_info, tech_config_fpath)

                assert expected_error_02 == str(excinfo.value)
            else:
                check_inputs(prob, tech, tech_info, tech_config_fpath)

    # 3: check when multiple unshared parameters from different categories are under shared\
    # Tests the message thrown in the else statement of ``if len(unnecessary_shared) == 1``
    key = "opex_fraction"
    val = tech_config["technologies"]["battery"]["model_inputs"]["cost_parameters"].pop(key)
    tech_config["technologies"]["battery"]["model_inputs"]["shared_parameters"][key] = val

    expected_error_03 = (
        "The following parameter sets were found in shared_parameters but should be"
        " contained in the following sections for the 'battery' section of "
        f"{tech_config_fpath}:"
        "\n\tcontrol_parameters should contain"
        " ['n_control_window_hours', 'system_commodity_interface_limit']"
        "\n\tcost_parameters should contain ['opex_fraction']"
    )

    with subtests.test("Situation #3"):
        for tech, tech_info in tech_config["technologies"].items():
            if tech == "battery":
                with pytest.raises(AttributeError) as excinfo:
                    check_inputs(prob, tech, tech_info, tech_config_fpath)

                assert expected_error_03 == str(excinfo.value)
            else:
                check_inputs(prob, tech, tech_info, tech_config_fpath)

    # 4: check when an unused parameter is under shared_parameters
    # Tests the message thrown in the else statement of ``if unnecessary_shared``
    tech_config = load_tech_yaml(tech_config_fpath)
    control_parameters = {}
    tech_config["technologies"]["battery"]["model_inputs"]["performance_parameters"].pop(
        "system_model_source"
    )
    control_parameters["n_control_window_hours"] = tech_config["technologies"]["battery"][
        "model_inputs"
    ]["shared_parameters"].pop("n_control_window_hours")
    control_parameters["system_commodity_interface_limit"] = tech_config["technologies"]["battery"][
        "model_inputs"
    ]["shared_parameters"].pop("system_commodity_interface_limit")
    tech_config["technologies"]["battery"]["model_inputs"].update(
        {"control_parameters": control_parameters}
    )
    # add unused parameter to shared
    tech_config["technologies"]["battery"]["model_inputs"]["shared_parameters"].update(
        {"test_unused_input": "fake"}
    )
    prob = create_om_problem(tech_config)

    expected_error_04 = (
        "The parameter(s): ['test_unused_input'] found in "
        f"shared_parameters are not used by any of the models for the "
        f"'battery' section of {tech_config_fpath}"
    )

    with subtests.test("Situation #4"):
        for tech, tech_info in tech_config["technologies"].items():
            if tech == "battery":
                with pytest.raises(AttributeError) as excinfo:
                    check_inputs(prob, tech, tech_info, tech_config_fpath)

                assert expected_error_04 == str(excinfo.value)
            else:
                check_inputs(prob, tech, tech_info, tech_config_fpath)

    # 5: check when parameters are shared but specified individually
    # Tests the `if shared_overlap` message
    combiner_tech = {
        "performance_model": {"model": "GenericCombinerPerformanceModel"},
        "dispatch_rule_set": {"model": "PyomoDispatchGenericConverter"},
        "model_inputs": {
            "performance_parameters": {"commodity": "electricity", "commodity_rate_units": "kW"},
            "dispatch_rule_parameters": {"commodity": "electricity", "commodity_rate_units": "kW"},
        },
    }

    tech_config = load_tech_yaml(tech_config_fpath)
    control_parameters = {}
    tech_config["technologies"]["battery"]["model_inputs"]["performance_parameters"].pop(
        "system_model_source"
    )
    control_parameters["n_control_window_hours"] = tech_config["technologies"]["battery"][
        "model_inputs"
    ]["shared_parameters"].pop("n_control_window_hours")
    control_parameters["system_commodity_interface_limit"] = tech_config["technologies"]["battery"][
        "model_inputs"
    ]["shared_parameters"].pop("system_commodity_interface_limit")
    tech_config["technologies"]["battery"]["model_inputs"].update(
        {"control_parameters": control_parameters}
    )
    tech_config["technologies"].update({"combiner": combiner_tech})
    prob = create_om_problem(tech_config)

    expected_error_05 = (
        "The parameter(s) ['commodity', 'commodity_rate_units'] found in "
        "performance_parameters should be under shared_parameters for "
        f"the 'combiner' section of {tech_config_fpath}"
    )
    with subtests.test("Situation #5"):
        for tech, tech_info in tech_config["technologies"].items():
            if tech == "combiner":
                with pytest.raises(AttributeError) as excinfo:
                    check_inputs(prob, tech, tech_info, tech_config_fpath)

                assert expected_error_05 == str(excinfo.value)
            else:
                check_inputs(prob, tech, tech_info, tech_config_fpath)


@pytest.mark.unit
def test_percent_diff_dicts(subtests):
    d1 = {
        "v1": 10.5,
        "v2": np.array([1.0, 2.0, 3.5]),
        "v3": {"results": ["complicated_string", 12345]},
        "v4": "A good result",
        "v5": True,
    }
    d2 = {
        "v1": 10.5,
        "v2": np.array([1.0, 2.0, 3.5]),
        "v3": {"results": ["complicated_string", 54321]},
        "v4": "A bad result",
        "v5": False,
    }

    # Match openmdao formatting for input and output dicts.
    d1 = {k: {"val": v} for k, v in d1.items()}
    d2 = {k: {"val": v} for k, v in d2.items()}

    pd_same = percent_diff_dicts(d1, d2)
    abs_same, rel_same = find_nonzero_percent_diffs(pd_same, d1)

    with subtests.test("Same dicts case"):
        # Only the float and the array should be compared. The other values are skipped.
        assert len(pd_same) == 2

        assert pd_same["v1"] == 0
        assert pd_same["v2"] == 0

        assert len(abs_same) == 0
        assert len(rel_same) == 0

    # Change some values so there are differences between the two dicts.
    d2["v1"]["val"] = 10
    d2["v2"]["val"] = np.array([1.1, 2.0, 3.6])

    pd_different = percent_diff_dicts(d1, d2)
    abs_different, rel_different = find_nonzero_percent_diffs(pd_different, d1)

    with subtests.test("Different dicts case"):
        assert len(pd_different) == 2
        assert np.isclose(4.878048780487805, pd_different["v1"])
        assert np.isclose(9.931660555553472, pd_different["v2"])

        assert len(abs_different) == 2
        assert len(rel_different) == 2
