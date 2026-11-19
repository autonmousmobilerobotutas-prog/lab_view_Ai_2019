"""LabVIEW AI Copilot 2019 — cross-platform Python package.

Design/development scaffold only. Native VI creation requires validated
LabVIEW 2019 scripting on a separate Windows workstation.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("labview-ai-copilot-2019")
except PackageNotFoundError:
    __version__ = "0+source"
