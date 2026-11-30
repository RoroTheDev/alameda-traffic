"""The parts of statsmodels.api this project uses, imported directly.

`import statsmodels.api` also loads the time-series (Kalman filter) extensions, which Windows Smart App Control blocks on
this machine since 2026-11-30. These are the same classes, so results are unchanged.
"""
from statsmodels.genmod import families  # noqa: F401
from statsmodels.genmod.generalized_linear_model import GLM  # noqa: F401
from statsmodels.tools.tools import add_constant  # noqa: F401
