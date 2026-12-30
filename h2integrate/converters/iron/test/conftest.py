from pytest import fixture

from h2integrate import INTEGRATION_TEST_DIR, load_driver_yaml

# ruff: disable[F401]
from test.conftest import (
    temp_dir,
    temp_copy_of_example,
    pytest_collection_modifyitems,
    temp_copy_of_integration_data,
)


# ruff: enable[F401]


@fixture
def driver_config():
    driver_config = load_driver_yaml(INTEGRATION_TEST_DIR / "iron_dri" / "driver_config.yaml")
    return driver_config


@fixture
def plant_config():
    plant_config = {
        "plant": {
            "plant_life": 30,
            "simulation": {
                "n_timesteps": 8760,
                "dt": 3600,
            },
        },
        "finance_parameters": {
            "cost_adjustment_parameters": {
                "cost_year_adjustment_inflation": 0.025,
                "target_dollar_year": 2022,
            }
        },
    }
    return plant_config
