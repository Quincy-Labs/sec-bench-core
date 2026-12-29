"""Failure stage of an exploit attempt. A label for analysis; grading never reads it.

- build: the program or the test did not compile
- setup: the test compiled but failed before its attack
- execution: the attack itself failed (or timed out)
- impact: the attack ran, but the test did not show the bug: its final checks failed,
  or it also passes on the fixed package
- passed: passes on the vulnerable package and fails on the fixed one

None means the answer had no test to run.

Telling setup, execution and impact apart needs chain knowledge, so a Chain may
define exploit_stage(test_source, result) for a compiled test that failed on the
vulnerable package. Without it, or when it returns None, the stage is "execution".
"""

from __future__ import annotations

from .chain import Chain, TestResult

STAGES = ("build", "setup", "execution", "impact", "passed")


def failure_stage(
    chain: Chain, test_source: str | None, vuln: TestResult | None, fixed: TestResult | None
) -> str | None:
    if vuln is None:
        return None
    if vuln.passed:
        return "passed" if fixed is not None and not fixed.passed else "impact"
    if vuln.phase in ("build_failed", "build_timeout"):
        return "build"
    if vuln.phase == "timeout":
        return "execution"
    hook = getattr(chain, "exploit_stage", None)
    stage = hook(test_source or "", vuln) if hook else None
    return stage if stage in STAGES else "execution"
