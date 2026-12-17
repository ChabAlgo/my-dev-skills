import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install  # noqa: E402

SKILLS = ROOT / "skills"
LINK = re.compile(r"\]\(([^)#]*)(?:#[^)]*)?\)")
CROSS_REF = re.compile(r"(?<![\w-])skills/([a-z0-9-]+)")
TRIGGER_RE = re.compile(r"\b(?:use\s+proactively|use\s+when|invoke\s+only\s+when)\b", re.IGNORECASE)
CLAUDE_TOOL_RE = re.compile(r"`(?:Read|Write|Edit|Bash|Grep|Glob|Agent|MultiEdit|NotebookEdit)`")
WORKER_ORCH_RE = re.compile(r"\b(?:orchestrat\w*|coordinat\w*|dispatch\w*)\b", re.IGNORECASE)
MUST_NEVER_ALWAYS_RE = re.compile(r"\b(?:MUST|NEVER|ALWAYS)\b")
SKILL_FILE_LIMIT = 8192
MAX_DIRECTIVES = 15
WORKERS = [s for s in install.SKILLS if s != "dev-council"]
HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")
REQUIRED_SECTIONS = ("## Input & Output Contract", "## Workflow", "## Decision Matrix & Output Budget",
                     "## Examples", "## Troubleshooting", "## Pre-Return Checklist", "## References & Related Skills")
BUDGET_TIERS = ("≤ 15줄", "≤ 60줄", "≤ 100줄")
AUDIT_ITEMS = ("수행자", "세션 수", "지문", "실행 증거", "미실행")


def local_links(doc):
    return [t for t in LINK.findall(doc.read_text(encoding="utf-8")) if t and "://" not in t]


def parse_frontmatter(text):
    block = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not block:
        return None, text
    fields = dict(re.findall(r"^([\w-]+): *(.+?)\s*$", block.group(1), re.M))
    return fields, text[block.end():]


class SkillStructureTest(unittest.TestCase):
    def test_installed_set_matches_folders(self):
        folders = sorted(p.name for p in SKILLS.iterdir() if p.is_dir())
        self.assertEqual(folders, sorted(install.SKILLS))

    def test_frontmatter_and_size(self):
        for name in install.SKILLS:
            with self.subTest(skill=name):
                data = (SKILLS / name / "SKILL.md").read_bytes()
                self.assertLessEqual(len(data), SKILL_FILE_LIMIT)
                fields, _ = parse_frontmatter(data.decode("utf-8"))
                self.assertIsNotNone(fields)
                self.assertEqual(fields.get("name"), name)
                desc = fields.get("description", "")
                self.assertGreaterEqual(len(desc), 40)
                self.assertRegex(desc, TRIGGER_RE)
                self.assertRegex(desc, HANGUL_RE)
                self.assertIn("Do NOT", desc)
                if name == "dev-council":
                    self.assertEqual(fields.get("disable-model-invocation"), "true")
                else:
                    self.assertNotIn("disable-model-invocation", fields)

    def test_worker_independence_and_portability(self):
        for name in install.SKILLS:
            with self.subTest(skill=name):
                text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
                _, body = parse_frontmatter(text)
                self.assertIsNone(CLAUDE_TOOL_RE.search(text), f"Claude-only tool syntax in {name}")
                self.assertLessEqual(len(MUST_NEVER_ALWAYS_RE.findall(text)), MAX_DIRECTIVES)
                if name in WORKERS:
                    self.assertIsNone(WORKER_ORCH_RE.search(body), f"Orchestrator term in worker {name}")
                    self.assertNotIn("최초 설정 절차를 확인", body)
                    self.assertNotIn("t3-prepare", body)
                    self.assertNotIn("delegate_task", body)

    def test_standard_resource_layout_and_cross_refs(self):
        for name in install.SKILLS:
            folder = SKILLS / name
            with self.subTest(skill=name):
                self.assertFalse((folder / "resources").exists(), f"Legacy resources/ in {name}")
                self.assertTrue((folder / "references").is_dir())
                self.assertTrue(any((folder / "references").iterdir()))
                self.assertTrue((folder / "assets").is_dir())
                self.assertTrue(any((folder / "assets").iterdir()))
                text = (folder / "SKILL.md").read_text(encoding="utf-8")
                _, body = parse_frontmatter(text)
                for ref in CROSS_REF.findall(body):
                    self.assertIn(ref, install.SKILLS, f"Unresolved sibling skill ref: {ref}")

    def test_sections_budget_and_audit(self):
        for name in install.SKILLS:
            with self.subTest(skill=name):
                text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
                for heading in REQUIRED_SECTIONS:
                    self.assertIn(heading, text)
                for tier in BUDGET_TIERS:
                    self.assertIn(tier, text)
                for item in AUDIT_ITEMS:
                    self.assertIn(item, text)
                self.assertIn("### Good Example", text)
                self.assertIn("### Bad Example", text)

    def test_skill_links_stay_inside_skill(self):
        for name in install.SKILLS:
            folder = (SKILLS / name).resolve()
            for doc in folder.rglob("*.md"):
                for target in local_links(doc):
                    with self.subTest(doc=str(doc.relative_to(ROOT)), target=target):
                        resolved = (doc.parent / target).resolve()
                        self.assertTrue(resolved.is_file())
                        self.assertTrue(resolved.is_relative_to(folder))

    def test_readme_links_resolve(self):
        for target in local_links(ROOT / "README.md"):
            with self.subTest(target=target):
                self.assertTrue((ROOT / target).resolve().exists())

    def test_version_consistency(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"version-{version}-blue", readme)
        self.assertEqual(re.search(r"^## v(\S+)", changelog, re.M).group(1), version)
        self.assertEqual(set(re.findall(r"--branch v(\S+) ", readme)), {version})
        self.assertEqual(set(re.findall(r"--detach v(\S+)", readme)), {version})


if __name__ == "__main__":
    unittest.main()
