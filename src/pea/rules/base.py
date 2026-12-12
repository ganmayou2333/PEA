"""判定层：Rule 与 Verdict（ADR-0003）。

一条 Rule 声明它需要哪些 Evidence 种类；缺了就报「证据不足」，绝不猜。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pea.evidence import Evidence


@dataclass(frozen=True)
class Verdict:
    rule_id: str
    conclusion: str
    evidence_ids: tuple[str, ...] = ()
    confidence: str = "observed"  # observed | derived | inferred

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "conclusion": self.conclusion,
            "evidence_ids": list(self.evidence_ids),
            "confidence": self.confidence,
        }


@dataclass(frozen=True)
class Rule:
    """声明式元数据 + 纯函数判定。"""

    id: str
    title: str
    requires: tuple[str, ...]
    fn: Callable[[dict[str, Evidence]], Verdict | None]
    description: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)


REGISTRY: dict[str, Rule] = {}


def register(rule: Rule) -> Rule:
    REGISTRY[rule.id] = rule
    return rule


def list_rules() -> list[Rule]:
    return sorted(REGISTRY.values(), key=lambda r: r.id)


def run(evidence_by_kind: dict[str, Evidence]) -> dict[str, Any]:
    """跑全部规则。

    三类结果分开报，不混为一谈：
    - verdicts：有结论，且引用了证据
    - skipped：缺证据，根本没跑（告诉你要补什么）
    - inconclusive：跑了但没下结论（例如时间窗不重叠，不能硬说因果）
    """
    verdicts: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    inconclusive: list[dict[str, Any]] = []

    for rule in list_rules():
        missing = [kind for kind in rule.requires if kind not in evidence_by_kind]
        if missing:
            skipped.append(
                {
                    "rule_id": rule.id,
                    "title": rule.title,
                    "missing_evidence": missing,
                }
            )
            continue
        selected = {kind: evidence_by_kind[kind] for kind in rule.requires}
        verdict = rule.fn(selected)
        if verdict is None:
            inconclusive.append({"rule_id": rule.id, "title": rule.title})
        else:
            verdicts.append(verdict.to_dict())

    return {"verdicts": verdicts, "skipped": skipped, "inconclusive": inconclusive}
