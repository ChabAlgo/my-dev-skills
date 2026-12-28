import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1] / "skills"

class Rules(unittest.TestCase):
    def test_review_limits(self):
        protocol = (ROOT / "dev-council/references/council-protocol.md").read_text("utf8")
        for clause in ("새 시험 근거", "추가 검토 1회", "전체 필수 좌석", "초기화하지 않는다",
                       "자동 재검토를 멈춘다", "사용자 중단·예산 한도"):
            self.assertIn(clause, protocol)
        discovery = (ROOT / "reverse-spec/references/discovery.md").read_text("utf8")
        for clause in ("합성 입력", "외부 상태는 변경하지 않는다", "실행 금지", "실험은 구현 승인으로 보지 않는다"):
            self.assertIn(clause, discovery)

    def test_discretion(self):
        entry = (ROOT / "dev-council/SKILL.md").read_text("utf8")
        self.assertIn("가역적인", entry)
        self.assertIn("권장 분량", entry)
        self.assertIn("대체 검증", (ROOT / "build-verify/references/execution.md").read_text("utf8"))

    def test_behavior(self):
        text = (ROOT / "build-verify/SKILL.md").read_text("utf8")
        for marker in ("오답별", "정상안 오탐, 실행 오류, 미확인은 탐지로 세지 않는다", "임계값은 직전·동일·직후", "계약에 없는 형식"):
            self.assertIn(marker, text)

    def test_routing(self):
        text = (ROOT / "dev-council/SKILL.md").read_text("utf8")
        for marker in ("필수 자료", "구별 입력", "지문", "검토 강도는 유지한다"):
            self.assertIn(marker, text)

    def test_metrics(self):
        import runpy
        import sys
        sys.path.insert(0, str(ROOT / "dev-council/scripts"))
        self.addCleanup(sys.path.pop, 0)
        budget = runpy.run_path(str(ROOT / "dev-council/scripts/plan_check.py"))["budget"]
        entries = [dict(tokens=20, questions=1, retry=0, seconds=2),
                   dict(tokens=10, questions=0, retry=1, seconds=3)]
        plan = dict(track_retries=True, history=entries, limits={"tokens":30})
        totals, pause = budget(plan)
        self.assertEqual([totals[k] for k in ("tokens","questions","retry","seconds")], [30,1,1,5])
        self.assertEqual(pause, ["tokens"])
        for extra in ({}, {"retry":None}):
            self.assertIsNone(budget(dict(plan, history=entries+[extra]))[0]["retry"])
        for v in (True, -1, 1.5, "1"):
            self.assertNotIn("retry", budget({"history":[{"retry":v}]})[0])
            with self.assertRaises(ValueError):
                budget(dict(plan, history=[{"retry":v}]))
        with self.assertRaises(ValueError):
            budget(dict(plan, limits={"retry":2}))

    def test_cli(self):
        import sys, subprocess, tempfile, json
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "plan.json"
            plan = dict(required=["R"], tasks=[], track_retries=True,
                        history=[dict(retry=2, tokens=30)], limits={"tokens":30})
            f.write_text(json.dumps(plan), "utf8")
            result = json.loads(subprocess.check_output([
                sys.executable, "-B", str(ROOT / "dev-council/scripts/plan_check.py"), str(f)]))
            self.assertEqual(result["usage"]["retry"], 2)
            self.assertEqual(result["pause"], ["tokens"])

    def test_execution_split(self):
        import re
        root = ROOT / "build-verify"
        core = (root / "SKILL.md").read_text("utf8")
        self.assertIn("(references/execution.md)", core)
        self.assertIn("실패 시험", core)
        self.assertIn("최종 수정", core)
        detail = (root / "references/execution.md").read_text("utf8")
        for marker in ("종료 코드", "3회 실패", "실패하는 시험", "통합본"):
            self.assertIn(marker, detail)
        for target in re.findall(r"\]\(([^)]+)\)", detail):
            self.assertTrue((root / "references" / target).is_file(), target)

    def test_call_scope(self):
        core = (ROOT / "dev-council/SKILL.md").read_text("utf8")
        routing = (ROOT / "dev-council/references/workflow.md").read_text("utf8")
        for clause in ("모듈마다 새 에이전트를 호출하지 않는다", "한 번에 읽는다",
                       "독립 검토 좌석은 합치지 않는다", "새 `delegate_task`"):
            self.assertIn(clause, core)
        for clause in ("필수 증거", "원문", "지문", "재전송하지 않는다"):
            self.assertIn(clause, routing)
