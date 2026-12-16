# Contributing

We welcome contributions in the form of bug reports, bug fixes, improvements to the documentation,
ideas for enhancements (or the enhancements themselves!).

You can find a [list of current issues](https://github.com/NatLabRockies/H2Integrate/issues) in the project's
GitHub repo. Feel free to tackle any existing bugs or enhancement ideas by submitting a
[pull request](https://github.com/NatLabRockies/H2Integrate/pulls).

## Bug Reports

* Please include a short (but detailed) Python snippet or explanation for reproducing the problem.
  Attach or include a link to any input files that will be needed to reproduce the error.
* Explain the behavior you expected, and how what you got differed.

## Pull Requests

* Please reference relevant GitHub issues in your commit message using `GH123` or `#123`.
* Changes should be [PEP8](http://www.python.org/dev/peps/pep-0008/) compatible.
* Keep style fixes to a separate commit to make your pull request more readable.
* Docstrings are required and should follow the
  [Google style](https://www.sphinx-doc.org/en/master/usage/extensions/example_google.html).
* Contributions are generally made against the `develop` branch. New models use the
   [`@register` decorator](https://github.com/NatLabRockies/H2Integrate/blob/develop/h2integrate/core/supported_models.py);
   see [Adding a New Technology](developer_guide/adding_a_new_technology.md) for the model requirements.
* Automated formatting and lint checks run in CI and are available through pre-commit. The
  pre-commit package is included in the developer install. Install the hooks from the repository
  directory:

  ```bash
  pre-commit install
  ```

  Run checks on changed files before opening a pull request:

  ```bash
  pre-commit run --files path/to/file.py path/to/other-file.md
  ```

  To run hooks on files changed by commits on your branch compared with `upstream/develop`, including
  their current uncommitted changes, use the following command. This is useful if you made commits
  before installing the hooks:
  ```bash
  pre-commit run --from-ref=upstream/develop --to-ref=HEAD --all-files
  ```
  The refs select files changed in the branch's committed history, so files changed only in your
  working tree are not selected. To check any specified files, including uncommitted changes, use
  `pre-commit run --files path/to/file`; to check all tracked files, use `pre-commit run --all-files`.

* The H2Integrate copyright policy is detailed in the [`LICENSE`](https://github.com/NatLabRockies/H2Integrate/blob/main/LICENSE).

### AI-assisted contributions

The use of AI tools is entirely optional. Authors are responsible for every change they submit, regardless of how it was produced.
If AI was used, complete the PR template's **AI Contributions** section with the extent of use, tools and models, and work areas. Also complete the separate **CRediT-style Contribution Statement** with a brief description of human contributors' roles using [CRediT roles](https://credit.niso.org/).
A contributor should review all AI-generated code and outputs, follow H2Integrate conventions, and be able to explain every line of the diff without AI assistance.
After reviewing AI-generated code, you may keep it unchanged if it is correct and follows project conventions. You do not need to make unnecessary edits just to show that you reviewed it.

Write the entire PR body, issue text, and review replies yourself; do not use AI to generate them.
AI may help draft changed-file paths in the **Impacted Areas of the Software** section, but the
author must verify the list and write why each notable change was needed.

## Documentation

When contributing new features, or fixing existing capabilities, be sure to add and/or update the
docstrings as needed to ensure the documentation site stays up to date with the latest changes.

To build the documentation locally, the following command can be run in your terminal in the docs
directory of the repository:

```bash
bash build_docs.sh
```

In addition to generating the documentation, be sure to check the results by opening the following
path in your browser: `file:///<path-to-h2integrate>/H2Integrate/docs/_build/html/index.html`.
Alternatively add `--show` to the end of the above command to automatically open the site in a new
tab in your open browser window.

```{note}
If the browser appears to be out of date from what you expected to be built, please try the following, roughly in order:
1. Reload the page a few times
2. Clear your browser's cache and open the page again.
3. Delete the `_build` folder and rebuild the docs
```

Please see the [documentation guide](./developer_guide/documentation.md) for more detailed information and links to
other relevant sections for creating and building documentation.

### Writing Executable Content

All executable content, such as Jupyter notebooks, should be converted to the executable markdown
format used by Jupyter Book. For users that prefer to develop examples in Jupyter notebooks, then
Jupytext (separate installation required) can be used to convert their work using the following
command. For more details, please see their documentation:
https://jupytext.readthedocs.io/en/latest/using-cli.html.

```bash
jupytext notebook.ipynb --to myst
```

Similarly, any documentation example that users wish to interact with can be converted to a notebook
using the following command.

```bash
jupytext notebook.md --to .ipynb
```

## Tests

Run tests from the repository root in an environment with the development dependencies installed.
Every test must use one of the `unit`, `regression`, `integration`, `hpc`, or `examples` markers.
Collection fails for unmarked tests. Common commands are:

```bash
pytest -m unit
pytest -m regression
pytest -m integration
pytest -m hpc
pytest -m examples
```

To run one test file or test function, provide its path and optional node ID:

```bash
pytest h2integrate/core/test/test_utilities.py
pytest h2integrate/core/test/test_utilities.py::test_function_name
```

See the [Testing Guide](developer_guide/testing.md) for test conventions, marker details, and
additional commands. Pull requests run the unit, regression, and integration tests through
[GitHub Actions](https://github.com/NatLabRockies/H2Integrate/actions). The example tests run
nightly on `develop` and on pull requests that change files in `examples/`. The documentation build
is also checked on every pull request by [Read the Docs](https://h2integrate.readthedocs.io/).

## Code Review Process

All pull requests will be reviewed by at least one other person before being merged into the develop branch.
Here are some guidelines to help with the review process, both as the person submitting the pull request, and as the reviewer.

### As the person submitting the pull request

- Quality is a priority -- take the time to ensure your code is clear, well-documented, and tested.
- Keep pull requests small enough to be reviewed in under 30 minutes; this helps reviewers give thorough feedback and makes the process more efficient.
- Value readability and understandability, but balance this with computational efficiency. Readable code is preferred unless a more abstract or optimized approach is clearly necessary and well-justified.
- Be open to discussion and feedback. If written communication becomes challenging, consider scheduling a call to clarify intent and resolve misunderstandings.
- Express appreciation for feedback, even if it's critical -- good reviews take time and effort.
- When requesting a review, notify the reviewer directly (e.g., via email or Teams) to ensure timely attention.
- Ask for a review, not just approval. The goal is to improve the codebase together and constructive feedback is an integral part of that process

### As the reviewer

- Test the code locally when possible to verify changes.
- Aim to either accept the pull request or request specific changes, rather than leaving only comments.
- Provide feedback constructively -- focus on the code and its functionality, not the person who wrote it.
- If you leave several critical suggestions, include positive feedback on aspects you appreciate.
- Communicate promptly once the PR author has addressed your feedback; aim to complete reviews within 2-3 days barring extenuating circumstances.
- Remember, communication is key -- maintain a collaborative and respectful tone throughout the process.

Follow the author's stated preferences for direct edits; by default, discuss changes with the author
before pushing directly to their branch. Comments, suggestions, and pull requests targeting the
original pull request are welcome. Human review is required; AI review is optional and does not
replace it.

```{note}
Code readability and understandability are highly valued, but not at the expense of significant inefficiency. Strive for a balance between clear code and appropriate performance with a slight preference for clear code.
```

## Release Process

### Standard

Most contributions will be into the `develop` branch, and once the threshold for a release has been
met the following steps should be taken to create a new release

1. On `develop`, bump the version appropriately, see the
   [semantic versioning guidelines](https://semver.org/) for details.
2. Open a pull request from `develop` into `main`.
3. When all CI tests pass, and the PR has been approved, merge the PR into main **and don't squash commits**.
4. Pull the latest changes from GitHub into the local copy of the main branch.
5. Tag the latest commit to match the version bump in step 1 (replace "v0.1" in all instances below),
   and push it to the repository. Assuming you have the upstream remote set to the main repository,
   you can do this with the following commands:

    ```bash
    git tag -a v0.1 -m "v0.1 release"
    git push upstream v0.1
    ```

6. Check that the
   [Test PyPI GitHub Action](https://github.com/NatLabRockies/H2Integrate/actions/workflows/publish_to_test_pypi.yml)
   has run successfully.
   1. If the action failed, identify and fix the issue, then
   2. delete the local and remote tag using the following (replace "v0.1" in all instances just like
      in step 5):

      ```bash
      git tag -d v0.1
      git push --delete origin v0.1
      ```

   3. Start back at step 1.
7. When the Test PyPI Action has successfully run,
   [create a new release](https://github.com/NatLabRockies/H2Integrate/releases/new) using the tag created in
   step 5.

### Patches

Any pull requests directly into the main branch that alter the H2Integrate model (excludes anything
in `docs/`, or outside of `h2integrate/` and `tests/`), should be sure to follow the instructions
below:

1. All CI tests pass and the patch version has been bumped according to the
   [semantic versioning guidelines](https://semver.org/).
2. Follow steps 4 through 7 above.
3. Merge the NLR main branch back into the develop branch and push the changes.
