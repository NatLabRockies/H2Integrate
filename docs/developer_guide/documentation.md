# Documentation Guide

H2Integrate's documentation is created through three separate sources: 1) docstrings generate the
[API documentation](#api-documentation), 2) `docs/` create the majority of the documentation site
and user reference, and 3) `examples/` create many of the
[tutorials and demonstrations](../auto_examples/index) highlighting basic and advanced usage of the
library.

The documentation uses the [PyData Sphinx Theme](https://pydata-sphinx-theme.readthedocs.io/) as
the primary theme and build tool,
[MyST Parser (including notebooks)](https://myst-parser.readthedocs.io/en/latest/) for the
integration of the former site's notebook integration and Markdown parser, and
[Sphinx-Gallery](https://sphinx-gallery.github.io/) to integrate code examples into the
documentation. Installing with the `[develop]` modifier includes these and all other tools powering
the documentation.

## Building the Site Locally

In the `docs` directory, with your environment activated, you can run the following to generate a
local copy of the site:

```bash
bash build_docs.sh
```

By default a model hierarchy and model overview are automatically generated from the source code
with every build, in addition to removing the API source documents. To only rebuild the primary
site files without cleaning up any cached build objects, run the following in your `docs/` directory:

```bash
sphinx-build -M html . _build
```

### Build Options

`-s`/`--show`
: Open the documentation site in a new tab after a successfully completed build.

`-c`/`--clean`
: Removes the `_build/` and sphinx-gallery outputs (namely `auto_examples/`) folders to clean up
  any cached build artifacts

`--builder BUILDER`
: Select a Sphinx builder instead of the default `html`, such as `linkcheck`.

### View the Site

To view the site, simply open the following path in your browser:
`file:///<path-to-h2integrate>/H2Integrate/docs/_build/html/index.html`.

### Troubleshooting

If the browser appears to be out of date from what you expected to be built, please try the following, roughly in order:

1. Reload the page a few times
2. Clear your browser's cache and open the page again.
3. Run `bash build_docs.sh --clean` to clear any outdated cached files and rebuild the site

## Writing Documentation Pages

### File Types

The documentation site accepts either [MyST-compliant markdown](https://myst-parser.readthedocs.io/en/latest/) (.md) or [Sphinx-compliant ReStructured Text](https://www.sphinx-doc.org/en/master/usage/restructuredtext/basics.html#rst-primer) (.rst) files.

## Including New Pages

To include a newly created or renamed documentation file in the site build, it must be included in a
[`toctree`](https://www.sphinx-doc.org/en/master/usage/restructuredtext/directives.html#directive-toctree). For instance, this page `docs/developer_guide/documentation.md` to the
[developer's guide](index.rst), a relative reference to the file without its extension is added,
such as in the actual `docs/developer_guide/index.rst` shown below.

```{literalinclude} index.rst
:linenos:
:language: rst
```

For a Markdown-based `toctree`, these are simply added in a `eval-rst` block, such as:

````markdown
```{eval-rst}
.. toctree::

    file1
    file2
```
````

## Writing Docstrings

H2Integrate uses [Google style docstrings](https://sphinxcontrib-napoleon.readthedocs.io/en/latest/example_google.html). In general please refer to the
[new model documentation guide](adding_a_new_technology.md#documenting-a-model) for more details on
successfully documenting and cross-referencing code in H2Integrate.

## Writing Examples and Tutorials

The following section will provide an overview of the essential considerations for integrating
working and static code examples into the documentation site. For a complete guide on the sphinx-gallery tool,
please visit [their documentation site](https://pydata-sphinx-theme.readthedocs.io/).

### Examples Directory Structure

:README: Each topical subfolder within `examples`, must have a README to produce the top-level
        title for the examples' documentation page. This file must either be a `.txt` or `.rst`
        file that using the restructured text format.

:`.py` files: All scripts in `examples/` must be named according to what they are demonstrating, and
              without numerical sorting. Further information can be provided through descriptions
              and tags.

:`gallery_order.txt`: Determines the example sorting in the subfolder directory, based on a list
                      of file names, excluding their file extension. If not provided, then
                      alphabetical order will be used.

:`data/`: All required example data should be provided through the data subfolder.

### MyST Executable Markdown

Tutorials and examples can be run in the code from Markdown files using
[MyST NB](https://myst-nb.readthedocs.io/en/latest/authoring/basics.html#text-based-notebooks).
In-documentation tutorial is helpful for highlighting particular behavior, or code usage not
contained in `examples/`.

### Sphinx-Gallery

The [examples documentation pages](../auto_examples/index.rst) are generated through
[Sphinx-Gallery](https://sphinx-gallery.github.io/) from the `examples/` folder. They will appear
very similar to executable markdown documents once rendered.

The Sphinx-Gallery-style examples are Python scripts with ReST-style documentation within the files.
The below example script and definitions of each section provide the essential information on how to
create a successful example file. For a complete reference, visit the
[Sphinx-Gallery user guide](https://sphinx-gallery.github.io/stable/syntax.html).

Title
: Page title, second-level heading in left-sidebar on the
  [examples homepage](../auto_examples/index.rst), and thumbnail footer text. Keep this short,
  but descriptive.

Short Description
: Both the first paragraph of the example description and thumbnail hover text/alt text. Keep
  this short, but descriptive (<=113 characters).

Long Description
: A short or long description of what the example showcases. Ideally 1-3 sentences, but more is
  ok when required, especially when providing a technical showcase of some technology.

Tags
: The use of `sphinx_gallery_tags` should be a single line list of keywords related to the example
  wrapped in `sphinx_gallery_start_ignore` and ``sphinx_gallery_end_ignore` so they do not get
  shown in the final document.

Code/Cell Breaks
: Use `# %%` on a new line to indicate a cell break for the output Markdown. These can also be used
  to start a new reST block as seen below.

Code
: Avoid excessive inline comments unless they are describing difficult-to-follow code blocks. Aim
  to break up code into blocks with full descriptions if inline comments will not suffice or when
  outputs are produced. Avoid the end result of the code being `h2i.post_process()` unless specific
  values are being called out as it's lengthy output distracts from all else.

```python
"""
=====
Title
=====

Short description.

Longer description providing more context about the example
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "solar", "electrolyzer", "hydrogen", "co2-hydrogenation", "direct-ocean-capture", "methanol", "pysam"]  # noqa: E501
# sphinx_gallery_end_ignore

from h2integrate import H2IntegrateModel

h2i = H2IntegrateModel("my_config.yaml")

# %%
# Section Header
# --------------
# This section contains information.
#
# It's on multiple lines and across 2 paragraphs!

# inline code comment because I added a blank line after the last reST section
h2i.setup()
h2i.run()
h2i.post_process()

# %%

# new code block that is produced after the main outputs
... # some other analysis code following I/O table printing
```

#### Cross-Referencing & Mini-Gallery

To reference an example from another documentation page, link to the generated document in
`auto_examples/`, such as
`[Wind + H2 example](../auto_examples/08_wind_electrolyzer/run_wind_electrolyzer.rst)`
from this page.

Alternatively, mini galleries can be produced to highlight one or more related examples using the
`minigallery` directive, such as below. For more details on creating mini-galleries, please see
[mini-gallery documentation](https://sphinx-gallery.github.io/stable/configuration.html#add-mini-galleries).

````markdown
```{eval-rst}
.. minigallery::

   ../examples/08_wind_electrolyzer/run_wind_electrolyzer.py
   ../examples/15_wind_solar_electrolyzer/run_wind_solar_electrolyzer.py
```
````

```{eval-rst}
.. minigallery::

   ../examples/08_wind_electrolyzer/run_wind_electrolyzer.py
   ../examples/15_wind_solar_electrolyzer/run_wind_solar_electrolyzer.py
```
