import re

import three_ps_lcca_core


def test_get_version_is_a_version_string():
    version = three_ps_lcca_core.get_version()
    assert re.match(r"^\d+\.\d+", version), version
    assert three_ps_lcca_core.__version__ == version
