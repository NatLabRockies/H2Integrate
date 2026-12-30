import pytest

from h2integrate import INTEGRATION_TEST_DIR, load_driver_yaml

# ruff: disable[F401]
from test.conftest import (
    temp_dir,
    temp_copy_of_example,
    pytest_collection_modifyitems,
    temp_copy_of_integration_data,
)


# ruff: enable[F401]


@pytest.fixture
def driver_config(temp_dir):  # noqa: F811 # NOTE: no idea why this error is raised
    driver_config = load_driver_yaml(INTEGRATION_TEST_DIR / "iron_dri" / "driver_config.yaml")
    driver_config["general"]["folder_output"] = temp_dir
    return driver_config
