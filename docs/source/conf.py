"""Sphinx configuration for FangBridge (docs/source, canonica da Fase 40).

Solo build-check anti-rottura link/toctree/autodoc (ADR 0011):
niente tema/pubblicazione finche' non c'e' un lettore esterno.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "src"))

project = 'FangBridge'
copyright = '2026, FangBridge Team'
author = 'FangBridge Team'
version = '8.0.0'
release = '8.0.0'

extensions = [
    'myst_parser',
    'sphinx.ext.autodoc',
    'sphinx.ext.doctest',
    'sphinx.ext.viewcode',
    'sphinx.ext.napoleon',
]

master_doc = 'index'
source_suffix = {'.md': 'markdown', '.rst': 'restructuredtext'}
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']
html_theme = 'alabaster'
html_static_path = []
