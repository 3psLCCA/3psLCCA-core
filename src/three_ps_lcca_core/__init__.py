def get_version():
    """Version of this package. A release build writes it from the git tag (v1.4.0 -> "1.4.0")."""
    try:
        from ._version import __version__ as tag_version  # written by setuptools-scm at build time
    except ImportError:  # source checkout that was never built or installed
        return "0.0.0.dev0"
    return tag_version


__version__ = get_version()

# The engine's public functions, so callers can write:
#     from three_ps_lcca_core import run_full_lcc_analysis, get_IRC_standard_suggestions
from .core import run_full_lcc_analysis, get_IRC_standard_suggestions  # noqa: E402

__all__ = ["run_full_lcc_analysis", "get_IRC_standard_suggestions", "__version__"]
