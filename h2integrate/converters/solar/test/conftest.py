import pytest

from h2integrate import RESOURCE_DEFAULT_DIR

# ruff: disable[F401]
from test.conftest import (
    temp_dir,
    temp_copy_of_example,
    pytest_collection_modifyitems,
    temp_copy_of_integration_data,
)


# ruff: enable[F401]


@pytest.fixture
def plant_config():
    plant = {
        "plant": {
            "plant_life": 30,
            "simulation": {
                "dt": 3600,
                "n_timesteps": 8760,
                "start_time": "01/01/1900 00:30:00",
                "timezone": 0,
            },
        },
        "site": {"latitude": 30.6617, "longitude": -101.7096, "resources": {}},
    }

    return plant


@pytest.fixture
def solar_resource_dict():
    pv_resource_dir = RESOURCE_DEFAULT_DIR / "solar"
    pv_filename = "30.6617_-101.7096_psmv3_60_2013.csv"
    pv_resource_dict = {
        "resource_year": 2013,
        "resource_dir": pv_resource_dir,
        "resource_filename": pv_filename,
    }
    return pv_resource_dict
