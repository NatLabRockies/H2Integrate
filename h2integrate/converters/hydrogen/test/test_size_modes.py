import pytest

from h2integrate import H2IntegrateModel, load_tech_yaml, load_plant_yaml, load_driver_yaml


@pytest.fixture
def input_config(temp_dir, temp_copy_of_example):
    example_folder = temp_copy_of_example
    driver_config = load_driver_yaml(example_folder / "driver_config.yaml")
    driver_config["general"]["folder_output"] = str(temp_dir)
    plant_config = load_plant_yaml(example_folder / "plant_config.yaml")
    tech_config = load_tech_yaml(example_folder / "tech_config.yaml")
    input_config = {
        "name": "H2Integrate_config",
        "system_summary": "hybrid plant containing ammonia plant and electrolyzer",
        "driver_config": driver_config,
        "plant_config": plant_config,
        "technology_config": tech_config,
    }
    yield input_config


@pytest.mark.unit
@pytest.mark.parametrize(
    "example_folder,resource_example_folder", [("advanced/sizing_modes", None)]
)
def test_resize_by_max_feedstock(input_config, subtests):
    # Create a H2Integrate model, modifying tech_config as necessary
    input_config["technology_config"]["technologies"]["electrolyzer"]["model_inputs"][
        "performance_parameters"
    ]["size_mode"] = "resize_by_max_feedstock"
    input_config["technology_config"]["technologies"]["electrolyzer"]["model_inputs"][
        "performance_parameters"
    ]["flow_used_for_sizing"] = "electricity"
    input_config["technology_config"]["technologies"]["electrolyzer"]["model_inputs"][
        "performance_parameters"
    ]["max_feedstock_ratio"] = 1.0
    model = H2IntegrateModel(input_config)

    model.run()

    with subtests.test("Check electrolyzer size"):
        assert (
            pytest.approx(
                model.prob.get_val("electrolyzer.electrolyzer_size_mw", units="MW")[0],
                rel=1e-3,
            )
            == 1040
        )


@pytest.mark.unit
@pytest.mark.parametrize(
    "example_folder,resource_example_folder", [("advanced/sizing_modes", None)]
)
def test_resize_by_max_commodity(input_config, subtests):
    # Create a H2Integrate model, modifying tech_config as necessary
    input_config["technology_config"]["technologies"]["electrolyzer"]["model_inputs"][
        "performance_parameters"
    ]["size_mode"] = "resize_by_max_commodity"
    input_config["technology_config"]["technologies"]["electrolyzer"]["model_inputs"][
        "performance_parameters"
    ]["flow_used_for_sizing"] = "hydrogen"
    input_config["technology_config"]["technologies"]["electrolyzer"]["model_inputs"][
        "performance_parameters"
    ]["max_commodity_ratio"] = 1.0
    input_config["plant_config"]["technology_interconnections"] = [
        ["electricity_feedstock", "electricity_splitter", "electricity", "cable"],
        ["electricity_splitter", "electrolyzer", "electricity", "cable"],
        ["electrolyzer", "ammonia", "hydrogen", "pipe"],
        ["ammonia", "electrolyzer", "max_hydrogen_capacity"],
        ["n2_feedstock", "ammonia", "nitrogen", "pipe"],
        ["electricity_splitter", "ammonia", "electricity", "cable"],
    ]
    model = H2IntegrateModel(input_config)
    model.run()

    with subtests.test("Check electrolyzer size"):
        assert (
            pytest.approx(
                model.prob.get_val("electrolyzer.electrolyzer_size_mw", units="MW")[0],
                rel=1e-3,
            )
            == 560
        )
