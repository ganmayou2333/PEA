"""判定规则注册表。

新增规则：在 `pea/rules/` 下新建模块，构造 `Rule` 并调用 `register`，
然后在下面加一行 import（导入即注册）。
"""

from pea.rules.base import REGISTRY, Rule, Verdict, list_rules, register, run
from pea.rules.correlation import RULE as _correlation_rule  # noqa: F401  导入即注册
from pea.rules.environment import RULES as _environment_rules  # noqa: F401  导入即注册
from pea.rules.stutter import RULE as _stutter_rule  # noqa: F401  导入即注册
from pea.rules.thermal import RULE as _thermal_rule  # noqa: F401  导入即注册

__all__ = ["REGISTRY", "Rule", "Verdict", "list_rules", "register", "run"]
