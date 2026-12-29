# Writing and Running Tests

Ideally 3 types of tests should be written for new functionality: unit, regression, and
integration, which will be covered later in this section. Each of these test types should cover as
much of the written code as possible. When adding new tests they should be decorated with one of
the following to allow for code maintainers to track test coverage
for the varying test types: `@pytest.mark.unit`, `@pytest.mark.regression`, or
`pytest.mark.integration`. In practice this looks like:

```python
@pytest.mark.unit
def test_simple_numeric_conversion():
    ... # test contents
```

For further information on how to write or run a test, please see the
[`pytest` documentation](https://docs.pytest.org/en/stable/index.html), which outlines many
useful features for both writing and running tests.

When running tests (or building the docs) OpenMDAO produces a significant number of outputs files
and folders, which can be cleaned up using `openmdao clean`. This will prompt you to confirm every
folder, so if you don't need to review the OpenMDAO output files, they can be universally wiped
without prompts using the `-f` flag. Use `--help` for further usage instructions.

## Chunking Lengthy or Complex Tests

At times these tests can be lengthy because many checks could be required in a single test function,
so it can be helpful to chunk these into subtests to allow the whole test to be run and fail at the end
rather than failing at the first unsuccessful check. This is especially helpful when testing around
complex logic and other subtests can provide insight into the nature of the failure. For these we
utilize the [subtests](https://docs.pytest.org/en/stable/how-to/subtests.html) functionality. The
example below will show the most basic usage to get started.

```python
# h2integrate/core/test/test_utilities.py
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

    ... # rest of the test
```

Tests must be marked with at least one of `unit`, `regression`, `integration`, `hpc`, or `examples`. The test configuration rejects unknown markers, and `test/conftest.py` fails collection for unmarked tests.

## Parallel Test Execution

Install the `develop` extra from the `pyproject.toml` to include `pytest-xdist`.
Tests run in parallel by default using `-n auto --dist=loadfile`, which keeps tests from the same file on one worker so they can reuse module-scoped fixtures.
The automatic worker count considers core count and reported available memory.
CI caps the automatic count at four workers per job.

Use `pytest -n 0` to run serially, including when debugging.
Use `pytest -n <num_workers>` to request a specific number of workers, or set `PYTEST_XDIST_AUTO_NUM_WORKERS` to override the automatic count.
Use `pytest --maxprocesses=2` to cap the automatic count without bypassing the budget.

Workers have separate process state but share the repository and other external resources.
Tests must use temporary paths for generated files, restore changes to the working directory,
and not depend on execution order.
Each worker performs its own collection, so parameter values and test IDs must have a consistent order. `pytest-cov` combines coverage from the workers.

## Debugging Tests in VS Code

The debugger may stop in `lazy_exports` on an `AttributeError` for `pytest_plugins` or another missing attribute.
These lookups can be normal: pytest checks for optional attributes and handles the resulting exception.

In the Run and Debug view's **Breakpoints** section, disable **Raised Exceptions** and **User Uncaught Exceptions**, while leaving **Uncaught Exceptions** enabled. Re-enable the other options when needed to stop on exceptions handled by pytest or other libraries.

## Unit Tests

Unit tests should test the correctness of the code in isolation from the rest of the system.
At a minimum, this involves testing data handling, utility methods, setup, and error handling. Care
should also be taken to test around the edges of the program being written to ensure code can't
silently fail by producing erroneous results or failing unexpectedly.

Run `pytest -m unit` to run only the unit test suite or `pytest -m "not unit"` to skip the unit tests.

An example of a unit test is in the example below where there is only a validation of the location
of the output directory and subdirectory, and not the contents of those files.

:::{literalinclude} ../../h2integrate/core/test/test_utilities.py
:start-at: @pytest.mark.unit
:end-at: assert output_dir == expected_output_dir
:::

## Regression Tests

In an analysis-focused code base, regression tests should test the results of running the code to
ensure changes made do not alter expected results. These should not encapsulate more than the focal
system if it can be helped.

Run `pytest -m regression` to run only the regression test suite or `pytest -m "not regression"` to
skip the regression tests.

An example of a regression test is in the example below where the model's outputs are checked
for stability with some tolerance.

:::{literalinclude} ../../h2integrate/converters/co2/marine/test/test_doc.py
:start-after: fencepost start
:end-before: fencepost end
:::

## Integration Tests

Integration tests should test the integration of the new code into other systems in the code base.
For a new model or technology, this will run it in conjunction with other technologies or models
and, similar to regression tests, will test the results of that code, ensuring the combination of
multiple components does not cause unexpected changes in any of the involved components.

An example would be to test that a model configuration that contributed to a publication always
produces the same results, ensuring the legitimacy of those results and the underlying modeled
systems.

Run `pytest -m integration` to run only the integration test suite or `pytest -m "not integration"`
to skip the integration tests.

For examples of integration tests, please see the
`h2integrate/control/control_strategies/storage/test/test_openloop_storage_integration.py` module,
where storage performance models and their controllers are connected and run together over a short
simulation.

## Example Tests

Tests that run a full example from the `examples/` folder are marked with `@pytest.mark.examples`.
These tests are the most expensive part of the test suite, so they do not run with the unit,
regression, and integration tests on every pull request. Instead, the
[Examples workflow](https://github.com/NatLabRockies/H2Integrate/actions/workflows/examples.yml)
runs them nightly on `develop`, on pull requests that change files in `examples/`, and on demand
from the GitHub Actions tab. When a nightly run fails, the workflow opens (or comments on) an issue
labeled `nightly-examples`, and it closes that issue once the examples pass again.

There are two example test modules:

- `examples/test/test_all_examples.py` builds and runs each example model and checks key outputs,
  such as levelized costs and annual production, for stability.
- `examples/test/test_example_scripts.py` runs every `run_*.py` script in `examples/` from a
  temporary copy of its folder, the same way a user would from the command line, to make sure
  plotting and post-processing code keeps working. New example scripts must be named `run_*.py`
  so they are picked up automatically.

Run `pytest -m examples` to run the example tests locally. Because these tests do not run on every
pull request, run the example tests that use any model you change before requesting a review, for
example `pytest examples/test/test_all_examples.py -k steel`.

## Test coverage

To test the code coverage of the testing suite, we use the
[`pytest-cov`](https://pytest-cov.readthedocs.io/en/latest) package. To produce a coverage report in the terminal after the tests complete, simply
run pytest as you normally would, with the following added to the end:
`--cov=h2integrate`.

Additional helpful options are `--cov-report=html --no-cov-on-fail` will produce a detailed HTML
report in `htmlcov/` that can be viewed in the browser (open
`/path/to/H2INTEGRATE/htmlcov/index.html`) and skip the coverage report if a test fails.
More options exist, or the highlighted ones can be modified, for example to create a coverage report
for a specific folder or file (e.g., `--cov=h2integrate/core/utilities`), which is especially
helpful when developing tests for a new module.

CI uploads each unit, regression, and integration coverage report to
[Coveralls](https://coveralls.io/), which reports pull-request coverage changes. Repository
maintainers must configure the minimum and change-coverage thresholds in Coveralls and require its
status check in branch protection if a coverage decrease should block merging.

## Shared Fixtures

In each test directory (or even subdirectory) there are a variety of common fixtures provided in
each `conftest.py`. You may even notice that some top-level configuration and fixtures are imported
insubsequent `conftest.py`. These fixtures and common setups enable streamlined setup and teardown
for individual tests.

In general, it is highly encouraged to define general fixtures that can be reused many times in place
of single-use fixtures by parameterizing them. In the below example (taken from
`h2integrate/resource/test/conftest.py`), the timezone argument is able to be parameterized by
individual tests. For this particular example there are only 2 variations actually used, however,
by writing the fixture once, it allows for a consistent and simplified setup for easier to
maintain tests.

```{literalinclude} ../../h2integrate/resource/test/conftest.py
:start-after: fencepost start
:end-before: fencepost end
```

The `plant_simulation` fixture (this variation is for `h2integrate/resource` can now be used in the
solar resource tests, like in the example below for `h2integrate/resource/solar/test/test_resource_models.py`
`test_nrel_solar_resource_file_downloads`, which uses a combination of parameterizations, including
the `plant_simulation` fixture.

```{literalinclude} ../../h2integrate/resource/solar/test/test_resource_models.py
:start-after: fencepost start
:end-before: fencepost end
```

## Using temporary directories to avoid saving output data

For tests that utilize caching or non-openmdao outputs (i.e., plots, data, etc.),
the `temp_dir` fixture should be utilized for 2 reasons.

1. The `temp_dir` fixture successfully removes the temporarily created files after running a module,
   including if a test fails.
2. It avoids locally saving and manually removing example data or tested output files.

`temp_dir` can be incorporated into anything accepts fixtures (i.e., other fixtures and tests).
In the first example, we pass the `temp_dir` to the driver configuration fixture so that the outputs are not
stored until manually cleaned, and the common setup can be recycled for all applicable tests.

:::{literalinclude} ../../h2integrate/converters/co2/marine/test/conftest.py
:start-after: fencepost start
:end-before: fencepost end
:lineno-match:
:::

In the second example, we pass the fixture to another test to show that we can still access the
output data and work with it.

:::{literalinclude} ../../h2integrate/core/test/test_framework.py
:start-after: fencepost start
:end-before: fencepost end
:lineno-match:
:::

The other feature for working more extensively with examples is the `temp_copy_of_example`
located in `examples/test/test_all_examples.py`. This fixture creates a temporary copy
of the example so that an example can be run as it's included in the examples directory.
The example below demonstrates how to make use of the fixture and still have access to all the
examples outputs during the test.

:::{literalinclude} ../../examples/test/test_all_examples.py
:start-after: fencepost start
:end-before: fencepost end
:lineno-match:
:::
