# Configuration file for the Sphinx documentation builder.

project = "TestPioneer"
copyright = "2024, JE-Chen"  # pylint: disable=redefined-builtin  # Sphinx-required name
author = "JE-Chen"
release = "0.1.43"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
]

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store", "updates"]

html_theme = "sphinx_rtd_theme"

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
}

language = "en"
