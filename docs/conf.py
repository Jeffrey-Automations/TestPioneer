# Configuration file for the Sphinx documentation builder.

project = "TestPioneer"
copyright = "2024, JE-Chen"  # pylint: disable=redefined-builtin  # Sphinx-required name
author = "JE-Chen"

# Notes for the people who work on TestPioneer, not pages of the documentation.
exclude_patterns = ["_build", "updates", "*.md"]

html_theme = "sphinx_rtd_theme"
html_theme_options = {"navigation_depth": 3}
html_static_path = ["_static"]
html_css_files = ["tables.css"]

language = "en"
