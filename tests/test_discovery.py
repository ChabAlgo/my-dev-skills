import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "skills/dev-council"
sys.path.insert(0, str(D / "scripts"))
from decisions import advance


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((D / "references/decisions.md").read_text("utf8").split("```json")[1].split("```")[0])

    def test_branch_change(self):
        r = advance(self.data)
        self.assertEqual(r["ask"], ["full"])
        self.assertEqual(r["discarded"], ["offline"])
        self.assertEqual(r["answers"], {"storage": "local", "retention": "7d"})
        self.assertEqual(advance(dict(self.data, answers=r["answers"], changes={"storage":"server"}))["ask"], ["offline"])

    def test_independent_and_partial(self):
        nodes = self.data["nodes"]
        self.assertEqual(advance(dict(nodes=nodes))["ask"], ["storage", "retention"])
        self.assertEqual(advance(dict(nodes=nodes, changes={"storage":"local"}))["ask"], ["full", "retention"])
        nodes.extend(dict(id=str(i), choices=["a","b"]) for i in range(4))
        result = advance(dict(nodes=nodes))
        self.assertEqual(result["ask"], ["storage", "retention", "0"])
        self.assertEqual(result["remaining"], 3)

    def test_question_batch(self):
        nodes = [dict(id=str(i), choices=["a", "b"]) for i in range(5)]
        nodes.append(dict(id="child", choices=["a","b"], when={"0":"a"}))
        for size in (1, 4, 9):
            result = advance(dict(nodes=nodes, batch_size=size, conflicts=["4"]))
            self.assertEqual(result["ask"], ["4","0","1","2","3"][:size])
            self.assertEqual(result["remaining"], max(0, 5-size))
            self.assertIn("child", result["inactive"])
        for size in (True, False, 0, -1, "3", 1.5, None):
            with self.assertRaises(ValueError):
                advance(dict(nodes=nodes, batch_size=size))

    def test_nested(self):
        self.data["nodes"].append(dict(id="retry", choices=["yes","no"], when={"offline":"queue","retention":"7d"}))
        self.data["answers"]["retry"] = "yes"
        self.assertEqual(advance(self.data)["discarded"], ["offline", "retry"])
        done = advance(dict(self.data, changes={}))
        self.assertTrue(done["no_open_questions"])
        self.assertNotIn("approved", done)

    def test_invalid(self):
        for change in [{"full":"stop"}, {"offline":"unknown"}, {"storage":"local","offline":"stop"}]:
            with self.assertRaises(ValueError):
                advance(dict(self.data, changes=change))
        for parent in ("missing", "storage"):
            self.data["nodes"][0]["when"] = {parent:"local"}
            with self.assertRaises(ValueError):
                advance(self.data)

    def test_unanswered(self):
        data = dict(nodes=self.data["nodes"], asked=["storage"])
        result = advance(data)
        self.assertEqual(result["waiting"], ["storage"])
        self.assertEqual(result["ask"], ["retention"])
        self.assertEqual(result["remaining"], 1)
        waiting = advance(dict(data, changes={"retention": "7d"}))
        self.assertFalse(waiting["no_open_questions"])
        self.assertEqual(waiting["ask"], ["storage"])

    def test_conflict_reopens_descendants(self):
        data = dict(self.data, conflicts=["storage"], changes={}, asked=["storage"])
        result = advance(data)
        self.assertEqual(result["discarded"], ["offline", "storage"])
        self.assertEqual(result["answers"], {"retention": "7d"})
        self.assertEqual(result["ask"], ["storage"])
        self.assertEqual(result["inactive"], ["offline", "full"])
        with self.assertRaises(ValueError):
            advance(dict(data, changes={"storage":"local"}))
        with self.assertRaises(ValueError):
            advance(dict(data, asked=["missing"]))

    def test_standalone(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable,"-B",str(ROOT/"tools/build_single.py"),tmp],check=True,capture_output=True)
            base = Path(tmp)/"dev-council"
            refs = base / "modules/reverse-spec/references"
            guide = (refs / "discovery.md").read_text("utf8")
            source = ROOT / "skills"
            self.assertEqual(guide, (source / "reverse-spec/references/discovery.md").read_text("utf8"))
            self.assertLess(guide.index("충돌이 있으면 추천을 보류"), guide.index("추천 설계로 보여"))

            self.assertIn("충돌이 없을 때만 추천과 대가", guide)
            self.assertIn("충돌이 없을 때만 추천 사례", (base / "SKILL.md").read_text("utf8"))
            for doc in (base / "SKILL.md", refs.parent / "guide.md",
                        refs / "discovery.md", refs / "interview-rules.md"):
                content = doc.read_text("utf8")
                for clause in ("질문만 요청하면", "모든 추천 규칙보다", "추천·구현을 보류", "질문 금지 시 미결", "충돌이 해소되면"):
                    self.assertIn(clause, content, doc)
            build = (base / "modules/build-verify/guide.md").read_text("utf8")
            original = (source / "build-verify/SKILL.md").read_text("utf8")
            for line in original.splitlines():
                if "skills/" not in line:
                    self.assertIn(line, build.splitlines())
            detail = base / "modules/build-verify/references/execution.md"
            self.assertTrue(detail.is_file())
            self.assertIn("실패하는 시험", detail.read_text("utf8"))
            self.assertIn("(references/execution.md)", build)
            self.assertIn("계약에 없는 형식을 임의로 지원하지 않는다", build)
            self.assertIn("build-verify", (base/"SKILL.md").read_text("utf8"))
            for domain in ("vision", "service", "automation"):
                file = domain + ".md"
                self.assertIn("(" + file + ")", guide)
                self.assertTrue((refs / file).is_file())
            self.assertIn("../modules/reverse-spec/references/discovery.md", (base/"references/workflow.md").read_text("utf8"))
            out = subprocess.check_output([sys.executable,"-X","utf8","-B",str(base/"scripts/decisions.py")],
                                          input=json.dumps(self.data).encode(),cwd=tmp)
            self.assertEqual(json.loads(out),advance(self.data))
