import json

import pytest
from fake_chain import FakeChain
from test_run import CountingAdapter, make_run

from sec_bench_core.chain import TestResult
from sec_bench_core.grade import grade_exploit, grade_run
from sec_bench_core.run import FEEDBACK_CHARS, run_task
from sec_bench_core.stages import failure_stage

OK, FAIL = TestResult(True, "ok", ""), TestResult(False, "test_failed", "")


class LongLogChain(FakeChain):
    """run_tests with a shortened log and a longer full log, like a real chain."""

    def run_tests(self, *args, **kw):
        res = super().run_tests(*args, **kw)
        res.full_log = "START" + "x" * 20000 + "END"
        res.log = res.full_log[-8000:]
        return res


@pytest.mark.parametrize(
    "vuln, fixed, stage",
    [
        (None, None, None),
        (TestResult(False, "build_failed", ""), None, "build"),
        (TestResult(False, "build_timeout", ""), None, "build"),
        (TestResult(False, "timeout", ""), None, "execution"),
        (FAIL, None, "execution"),
        (OK, OK, "impact"),
        (OK, FAIL, "passed"),
    ],
)
def test_failure_stage(chain, vuln, fixed, stage):
    assert failure_stage(chain, "t", vuln, fixed) == stage


def test_chain_hook_refines_a_failed_test(chain):
    chain.exploit_stage = lambda source, result: "setup"
    assert failure_stage(chain, "t", FAIL, None) == "setup"
    assert failure_stage(chain, "t", OK, FAIL) == "passed"  # only asked about failed tests
    chain.exploit_stage = lambda source, result: "nonsense"
    assert failure_stage(chain, "t", FAIL, None) == "execution"


def test_stage_is_not_part_of_the_grade(chain, case):
    raw = json.dumps({"test_file": "forbid: fn withdraw"})
    before = grade_exploit(chain, case, raw, {})
    chain.exploit_stage = lambda source, result: "impact"
    sample = {}
    assert grade_exploit(chain, case, raw, sample) == before
    assert sample["failure_stage"] == "impact" and "failure_stage" not in before


def test_full_logs_saved_and_feedback_unchanged(case, tmp_path):
    chain, logs = LongLogChain(), tmp_path / "logs"
    answer = json.dumps({"test_file": "forbid: fn withdraw"})
    seen = []
    for root in (None, logs):
        adapter = CountingAdapter(answer=answer)
        run = make_run(chain, task="exploit", samples=1, agentic=True, iters=2)
        run_task(
            chain, adapter, run, [case], tmp_path / "r.json",
            samples=1, max_tokens=1, agentic=True, iters=2, logs_root=root,
        )  # fmt: skip
        seen.append(adapter.conversations)
    assert seen[0] == seen[1]  # what the model reads does not depend on logging
    tail = ("x" * 20000 + "END")[-FEEDBACK_CHARS:]
    assert FEEDBACK_CHARS == 1500 and f"--- test output (tail) ---\n{tail}\n--- end ---" in seen[1][1][-1]
    its = run["outputs"][0]["iterations"]
    assert its[0]["vuln_log"] == tail
    assert its[0]["vuln_log_file"] != its[1]["vuln_log_file"]
    text = (logs / its[0]["vuln_log_file"]).read_text()
    assert text.startswith("START") and len(text) == 20008
    assert (logs / ".gitignore").read_text() == "*\n"


@pytest.mark.parametrize(
    "task, answer, keys",
    [
        ("exploit", {"test_file": "require: NO_AUTH"}, {"vulnerable", "fixed"}),
        ("patch", {"files": {"src/vault.txt": "fn withdraw\n  ASSERT_OWNER"}}, {"functional", "exploit"}),
    ],
)
def test_grading_saves_full_logs_without_changing_grades(case, cases_root, tmp_path, task, answer, keys):
    chain = LongLogChain()
    outputs = [{"case": case.id, "sample": 0, "raw": json.dumps(answer)}]
    grades, files = [], []
    for root in (None, tmp_path / "logs", tmp_path / "logs"):
        run = make_run(chain, task=task) | {"outputs": [dict(o) for o in outputs], "run_id": "r1"}
        grade_run(chain, run, cases_root, verbose=False, logs_root=root)
        grades.append(run["outputs"][0]["grade"])
        files.append(run["outputs"][0].get("log_files"))
    assert grades[0] == grades[1] == grades[2] and grades[0]["correct"]
    assert files[0] is None and set(files[1]) == keys
    assert not set(files[1].values()) & set(files[2].values())  # regrading keeps earlier logs
    assert all((tmp_path / "logs" / f).read_text().startswith("START") for f in files[1].values())
