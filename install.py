"""Link the seven bundled skills. Never replace an occupied destination.

--status reports each installed skill, --update replaces only unmodified
known-original installs after moving them to a backup, and --rollback restores
the most recent update backup. Nothing is overwritten or deleted.
"""
import argparse
from collections import namedtuple
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

SKILLS = ("dev-council", "reverse-spec", "build-verify", "evolve-maintain",
          "independent-review", "project-memory", "self-improvement")
TARGETS = {"claude": ".claude/skills", "codex": ".agents/skills",
           "antigravity": ".gemini/config/skills"}

# sha256 of released files after CRLF -> LF normalisation (ZIP and git checkouts differ).
RELEASE_HASHES = {
    "1.0.0": {
        "build-verify/SKILL.md": "39f692bc8731cb9469937b716e740a9847918629f84ab3f931a403db219b075a",
        "build-verify/references/verification-checklist.md": "048d4f351b0f4b9c77edaba594e8affde3fcbffb08f30bbdd80c9cf1ef231832",
        "dev-council/SKILL.md": "fa5b32b2258b6084543f3875bd8afb1cd7f902852a9244929f25a81d96867c23",
        "dev-council/references/council-protocol.md": "e73296463207cde72f83cb0f4aa35a08e818d7df63a8e5db3a5c51699580a2d0",
        "dev-council/references/presets.md": "5f40f1c3073ac8886010bced9015bfbfa44eb39e27703b3fa099e20b0bf65505",
        "dev-council/scripts/council.py": "781c328570a4c8f666e5a0870ae2d28dda8fcb9b0c76fc6a690de35ccc07a348",
        "dev-council/scripts/providers.py": "75a2bd1d96c5c0a5bb1c1169041fe1c8316015116613ff6410f67cd1539a2d45",
        "dev-council/scripts/settings.py": "3e5e5f936b8bfb635b4b972c6bcf20b831af8e5fc1b7579cd5762a438eec8a93",
        "evolve-maintain/SKILL.md": "8fae4cbb4d74317d7fdb30cac3ac3d098ac35a9cc0fbba56a90285a879679818",
        "evolve-maintain/references/adr-template.md": "99a1acda67d1c4b67ac471d6da6cc6bf5a86a4c1965a58a0b3ef6af34a31c0a7",
        "evolve-maintain/references/regression-guard.md": "ef8bf4f22ba10613d3018f8f31c268f1d3f79d35b6ca3072a69e5130cf4c2c63",
        "independent-review/SKILL.md": "a4501b6cf9f8bccc163d44cb8b7957710a3c0b23b4241967b4195fdef3e17b5a",
        "project-memory/SKILL.md": "5c5aca890ff5ec4b80b7e21eaf016bf56932986238cc0b9293f0e583d94c42b0",
        "project-memory/resources/handoff.md": "13b82b04430b2ecd72edeba0b48340e5d84cbca8337b71dc9be725ad2e4ef8fe",
        "reverse-spec/SKILL.md": "47e0aa3789586c83ab4b8c37c6638cb0bee73e7f9c03d6a084de77989f361edc",
        "reverse-spec/resources/change-template.md": "d18e977c1fc88fc9e30ccb70a327e10c91be0c70391371b79033253f5f4cbd62",
        "reverse-spec/resources/spec-template.md": "22f39a8766dfd2af5b905e6d3f2050c85e0b98cb93d2eb79e8653f41d58df6dc",
        "self-improvement/SKILL.md": "06ef8460128e7c3f5f6100cce5dc2391e65860b0057840906882d87611d7004f",
        "self-improvement/resources/comparison.md": "27d76c372df9fb9eb40444e8350da1256330cfc0de06092c8ee15350adcdcf53",
    },
    "1.1.0": {
        "build-verify/SKILL.md": "39f692bc8731cb9469937b716e740a9847918629f84ab3f931a403db219b075a",
        "build-verify/references/verification-checklist.md": "048d4f351b0f4b9c77edaba594e8affde3fcbffb08f30bbdd80c9cf1ef231832",
        "dev-council/SKILL.md": "f3a821f80e5063242fd828e95c49313874df4f65a5543c2d39e9a422582b68c1",
        "dev-council/references/council-protocol.md": "cb0ead7541a7e1ae76f29d4d3514d8afbce424682dd89fd777b550fb126126a0",
        "dev-council/references/presets.md": "04a8ce0cbbf90c06306b620980e590469d97db3079b1eac083fc26f2a08fd834",
        "dev-council/scripts/council.py": "165f5b9844ec7d58f726f15d316c39606089bdcf5aeb11ef14074f8b034ea6b0",
        "dev-council/scripts/providers.py": "dae80d8502b25ec8d7662cf439844460add9691f610d227c48f3f30cafa5cc6e",
        "dev-council/scripts/settings.py": "720dbaaa1f46a862f43c73c7d6e111891e4a58340526180dbe71854fb0eb89cb",
        "evolve-maintain/SKILL.md": "8fae4cbb4d74317d7fdb30cac3ac3d098ac35a9cc0fbba56a90285a879679818",
        "evolve-maintain/references/adr-template.md": "99a1acda67d1c4b67ac471d6da6cc6bf5a86a4c1965a58a0b3ef6af34a31c0a7",
        "evolve-maintain/references/regression-guard.md": "ef8bf4f22ba10613d3018f8f31c268f1d3f79d35b6ca3072a69e5130cf4c2c63",
        "independent-review/SKILL.md": "1f11ea480f97ff89a5d5bd7133e54322cefa958c9f731ba8a2cb93bdea59c4ce",
        "project-memory/SKILL.md": "5c5aca890ff5ec4b80b7e21eaf016bf56932986238cc0b9293f0e583d94c42b0",
        "project-memory/resources/handoff.md": "13b82b04430b2ecd72edeba0b48340e5d84cbca8337b71dc9be725ad2e4ef8fe",
        "reverse-spec/SKILL.md": "47e0aa3789586c83ab4b8c37c6638cb0bee73e7f9c03d6a084de77989f361edc",
        "reverse-spec/resources/change-template.md": "d18e977c1fc88fc9e30ccb70a327e10c91be0c70391371b79033253f5f4cbd62",
        "reverse-spec/resources/spec-template.md": "22f39a8766dfd2af5b905e6d3f2050c85e0b98cb93d2eb79e8653f41d58df6dc",
        "self-improvement/SKILL.md": "06ef8460128e7c3f5f6100cce5dc2391e65860b0057840906882d87611d7004f",
        "self-improvement/resources/comparison.md": "27d76c372df9fb9eb40444e8350da1256330cfc0de06092c8ee15350adcdcf53",
    },
    "1.2.0": {
        "build-verify/SKILL.md": "f5add9d09958150ac4976dfa1e39dc0a0176107fcfdbefb7cd8052f74db7a225",
        "build-verify/assets/plan-template.md": "a18122bf4394e93c69da40590d0f041dac7c13633a583e52bbcaf89ef01a52cb",
        "build-verify/references/debugging.md": "2623df5d60175c6ccae3016c2606ca45bfd5c8867e3519a89b1ead02d1f0a459",
        "build-verify/references/verification-checklist.md": "4e6ca9c4af163f9f6fd1d1e585b6e9b94fe69ffe1f876631004da773771767b5",
        "dev-council/SKILL.md": "10fa495eebbd780c4a3f5ccb6c6671adcf50cd3ce381a536519da9daef446acd",
        "dev-council/assets/audit-footer-template.md": "047f7d616aa5af1c85922c76122e024113aaed7ca63197b213689e1000fe21f0",
        "dev-council/references/council-protocol.md": "8a9d75173f3b2626fcb5050cd7665d791b7158a50f186c588fb38f65f5f2b3cb",
        "dev-council/references/intent.md": "808400f01b911c0c9c4a48929e6f6a940e595f0a4a5c04ef66356cff436325e1",
        "dev-council/references/presets.md": "4d7b919eb4ba71bbbfb3780afdb1a3c319822edce9b698bdb2e05e772e3a2242",
        "dev-council/scripts/council.py": "a0dd9a6ce78d060576e5e3ba49d065016a815726b60a1baaf669499be29c0bba",
        "dev-council/scripts/council_runtime.py": "a591ecd3883d9222913785bb2cf837136415f5ae3946ccc54c77d0e1da7d1bb2",
        "dev-council/scripts/plan_check.py": "2613e485670b09c7cf3b87130954b3c4b28021d71a730eb6f770c6eb048ba653",
        "dev-council/scripts/providers.py": "dae80d8502b25ec8d7662cf439844460add9691f610d227c48f3f30cafa5cc6e",
        "dev-council/scripts/settings.py": "720dbaaa1f46a862f43c73c7d6e111891e4a58340526180dbe71854fb0eb89cb",
        "evolve-maintain/SKILL.md": "eb665a0846081523a8d3ff0e4d89afb52bffd3c0461674efda19f4b618c2483d",
        "evolve-maintain/assets/adr-template.md": "99a1acda67d1c4b67ac471d6da6cc6bf5a86a4c1965a58a0b3ef6af34a31c0a7",
        "evolve-maintain/references/regression-guard.md": "666c5a1be19e1ab8434fdf0418e2407bce225574b9c55bd180604335091205af",
        "independent-review/SKILL.md": "2f670dee5262ec0d7f25d6defe88c71c3aefd14c544c274bda0f1529a76b6404",
        "independent-review/assets/review-report-template.md": "db5dc26051d4d58ea99b993343d2c8e0d84196de0a797638c499be91d3a8d239",
        "independent-review/references/domain-checks.md": "1c33398064f0971a0ed49eb2a25c48d02e12bfb8c15bbd3cd5a5cafd1ec5a1e2",
        "independent-review/references/review-guide.md": "5af95ae190b35df5e2fd0d2df5373d8bafec6caa143a2fde17005f6004579b19",
        "project-memory/SKILL.md": "38cf0883d404d761d0966242dfed5886a37f62c75b478e4952482f518322e00c",
        "project-memory/assets/handoff.md": "c2fe7063b6bf292b5762ea26e71ee04d36fbf6e40b5f106c7ce71670f2ecda7e",
        "project-memory/references/handoff-rules.md": "9b57bb977b103c0a930f0be3c9d3d2273e69b9af117af8f0a9b0874bd4684c88",
        "reverse-spec/SKILL.md": "df913e4c48631d5683cb7407a1abf7de9522b6f7288e89acadfa6e59df42b780",
        "reverse-spec/assets/change-template.md": "85bd43178f328777b9c6dcb337798a9960d71b51d8101fce283b854655696610",
        "reverse-spec/assets/spec-template.md": "85b4fb663b4274d740c41247c7cbfd1558485f1e63a58c22c09318c6dc03f797",
        "reverse-spec/references/interview-rules.md": "ca6cc49ff79ca41b84180969ef8f4338d3a6d06f2fcb42d5ca1b4a70ef2420fa",
        "self-improvement/SKILL.md": "41a04e677cd4b738e6a82cce1efae7f574bebb0def6b2697efa2541497e30fe1",
        "self-improvement/assets/comparison.md": "157b41605996c112bc2c6659f668c5080bd3373c102aa384b238ded7d26a4ed8",
        "self-improvement/references/eval-protocol.md": "cb22ad4d68b1adc76e364ad17d548e286a3e2b481073d3edb4213884e5df7de3",
    },
    "1.2.1": {
        "build-verify/SKILL.md": "f5add9d09958150ac4976dfa1e39dc0a0176107fcfdbefb7cd8052f74db7a225",
        "build-verify/assets/plan-template.md": "a18122bf4394e93c69da40590d0f041dac7c13633a583e52bbcaf89ef01a52cb",
        "build-verify/references/debugging.md": "2623df5d60175c6ccae3016c2606ca45bfd5c8867e3519a89b1ead02d1f0a459",
        "build-verify/references/verification-checklist.md": "4e6ca9c4af163f9f6fd1d1e585b6e9b94fe69ffe1f876631004da773771767b5",
        "dev-council/SKILL.md": "039e4751999268e8552427780ff68b130450d793a78917849185b7883cd7a0e5",
        "dev-council/assets/audit-footer-template.md": "047f7d616aa5af1c85922c76122e024113aaed7ca63197b213689e1000fe21f0",
        "dev-council/references/council-protocol.md": "10bf0b69dcd22aec8d2353e050956e8fbd99040e887fa3b42fc680b17ee6b58e",
        "dev-council/references/intent.md": "808400f01b911c0c9c4a48929e6f6a940e595f0a4a5c04ef66356cff436325e1",
        "dev-council/references/presets.md": "4d7b919eb4ba71bbbfb3780afdb1a3c319822edce9b698bdb2e05e772e3a2242",
        "dev-council/scripts/council.py": "e8c9ecbaf650e49fe513936fab7fd7caa14547c52d560220b80f5751361a8e16",
        "dev-council/scripts/council_runtime.py": "a591ecd3883d9222913785bb2cf837136415f5ae3946ccc54c77d0e1da7d1bb2",
        "dev-council/scripts/plan_check.py": "2613e485670b09c7cf3b87130954b3c4b28021d71a730eb6f770c6eb048ba653",
        "dev-council/scripts/providers.py": "dae80d8502b25ec8d7662cf439844460add9691f610d227c48f3f30cafa5cc6e",
        "dev-council/scripts/settings.py": "720dbaaa1f46a862f43c73c7d6e111891e4a58340526180dbe71854fb0eb89cb",
        "evolve-maintain/SKILL.md": "eb665a0846081523a8d3ff0e4d89afb52bffd3c0461674efda19f4b618c2483d",
        "evolve-maintain/assets/adr-template.md": "99a1acda67d1c4b67ac471d6da6cc6bf5a86a4c1965a58a0b3ef6af34a31c0a7",
        "evolve-maintain/references/regression-guard.md": "666c5a1be19e1ab8434fdf0418e2407bce225574b9c55bd180604335091205af",
        "independent-review/SKILL.md": "2f670dee5262ec0d7f25d6defe88c71c3aefd14c544c274bda0f1529a76b6404",
        "independent-review/assets/review-report-template.md": "db5dc26051d4d58ea99b993343d2c8e0d84196de0a797638c499be91d3a8d239",
        "independent-review/references/domain-checks.md": "1c33398064f0971a0ed49eb2a25c48d02e12bfb8c15bbd3cd5a5cafd1ec5a1e2",
        "independent-review/references/review-guide.md": "5af95ae190b35df5e2fd0d2df5373d8bafec6caa143a2fde17005f6004579b19",
        "project-memory/SKILL.md": "38cf0883d404d761d0966242dfed5886a37f62c75b478e4952482f518322e00c",
        "project-memory/assets/handoff.md": "c2fe7063b6bf292b5762ea26e71ee04d36fbf6e40b5f106c7ce71670f2ecda7e",
        "project-memory/references/handoff-rules.md": "9b57bb977b103c0a930f0be3c9d3d2273e69b9af117af8f0a9b0874bd4684c88",
        "reverse-spec/SKILL.md": "66fa3a616a398c3b71e66907f9578c8457e036677dca662e9072bdbca5b04a65",
        "reverse-spec/assets/change-template.md": "85bd43178f328777b9c6dcb337798a9960d71b51d8101fce283b854655696610",
        "reverse-spec/assets/spec-template.md": "85b4fb663b4274d740c41247c7cbfd1558485f1e63a58c22c09318c6dc03f797",
        "reverse-spec/references/interview-rules.md": "cf84d3113cdc2315803b30e8a7fe7a66489626c919b2267851645ec5ec211fb6",
        "self-improvement/SKILL.md": "41a04e677cd4b738e6a82cce1efae7f574bebb0def6b2697efa2541497e30fe1",
        "self-improvement/assets/comparison.md": "157b41605996c112bc2c6659f668c5080bd3373c102aa384b238ded7d26a4ed8",
        "self-improvement/references/eval-protocol.md": "cb22ad4d68b1adc76e364ad17d548e286a3e2b481073d3edb4213884e5df7de3",
    },
    "1.3.0": {
        "build-verify/SKILL.md": "f5add9d09958150ac4976dfa1e39dc0a0176107fcfdbefb7cd8052f74db7a225",
        "build-verify/assets/plan-template.md": "a18122bf4394e93c69da40590d0f041dac7c13633a583e52bbcaf89ef01a52cb",
        "build-verify/references/debugging.md": "2623df5d60175c6ccae3016c2606ca45bfd5c8867e3519a89b1ead02d1f0a459",
        "build-verify/references/verification-checklist.md": "4e6ca9c4af163f9f6fd1d1e585b6e9b94fe69ffe1f876631004da773771767b5",
        "dev-council/SKILL.md": "e96321d879b8ac91459dfb6fb02749d608cfdad0dcc501ff53af0e02902e21b3",
        "dev-council/assets/audit-footer-template.md": "047f7d616aa5af1c85922c76122e024113aaed7ca63197b213689e1000fe21f0",
        "dev-council/references/council-protocol.md": "10bf0b69dcd22aec8d2353e050956e8fbd99040e887fa3b42fc680b17ee6b58e",
        "dev-council/references/intent.md": "808400f01b911c0c9c4a48929e6f6a940e595f0a4a5c04ef66356cff436325e1",
        "dev-council/references/orca.md": "a3b29b78daa947443777113b28dd6c2767388066416eca8cd2ccdcd8a36731d3",
        "dev-council/references/presets.md": "4d7b919eb4ba71bbbfb3780afdb1a3c319822edce9b698bdb2e05e772e3a2242",
        "dev-council/scripts/council.py": "e8adc3cc3b388a5d4d5e58abffbc795471ecbc4ef30d502fde0e8d098d512ec9",
        "dev-council/scripts/council_runtime.py": "a591ecd3883d9222913785bb2cf837136415f5ae3946ccc54c77d0e1da7d1bb2",
        "dev-council/scripts/plan_check.py": "2613e485670b09c7cf3b87130954b3c4b28021d71a730eb6f770c6eb048ba653",
        "dev-council/scripts/providers.py": "dae80d8502b25ec8d7662cf439844460add9691f610d227c48f3f30cafa5cc6e",
        "dev-council/scripts/settings.py": "033fbc3a8614c111eaf8bbeef3f2fbf6bf1fe4eb269f61f0abeb8192558145ea",
        "evolve-maintain/SKILL.md": "eb665a0846081523a8d3ff0e4d89afb52bffd3c0461674efda19f4b618c2483d",
        "evolve-maintain/assets/adr-template.md": "99a1acda67d1c4b67ac471d6da6cc6bf5a86a4c1965a58a0b3ef6af34a31c0a7",
        "evolve-maintain/references/regression-guard.md": "666c5a1be19e1ab8434fdf0418e2407bce225574b9c55bd180604335091205af",
        "independent-review/SKILL.md": "2f670dee5262ec0d7f25d6defe88c71c3aefd14c544c274bda0f1529a76b6404",
        "independent-review/assets/review-report-template.md": "db5dc26051d4d58ea99b993343d2c8e0d84196de0a797638c499be91d3a8d239",
        "independent-review/references/domain-checks.md": "1c33398064f0971a0ed49eb2a25c48d02e12bfb8c15bbd3cd5a5cafd1ec5a1e2",
        "independent-review/references/review-guide.md": "5af95ae190b35df5e2fd0d2df5373d8bafec6caa143a2fde17005f6004579b19",
        "project-memory/SKILL.md": "38cf0883d404d761d0966242dfed5886a37f62c75b478e4952482f518322e00c",
        "project-memory/assets/handoff.md": "c2fe7063b6bf292b5762ea26e71ee04d36fbf6e40b5f106c7ce71670f2ecda7e",
        "project-memory/references/handoff-rules.md": "9b57bb977b103c0a930f0be3c9d3d2273e69b9af117af8f0a9b0874bd4684c88",
        "reverse-spec/SKILL.md": "66fa3a616a398c3b71e66907f9578c8457e036677dca662e9072bdbca5b04a65",
        "reverse-spec/assets/change-template.md": "85bd43178f328777b9c6dcb337798a9960d71b51d8101fce283b854655696610",
        "reverse-spec/assets/spec-template.md": "85b4fb663b4274d740c41247c7cbfd1558485f1e63a58c22c09318c6dc03f797",
        "reverse-spec/references/interview-rules.md": "cf84d3113cdc2315803b30e8a7fe7a66489626c919b2267851645ec5ec211fb6",
        "self-improvement/SKILL.md": "41a04e677cd4b738e6a82cce1efae7f574bebb0def6b2697efa2541497e30fe1",
        "self-improvement/assets/comparison.md": "157b41605996c112bc2c6659f668c5080bd3373c102aa384b238ded7d26a4ed8",
        "self-improvement/references/eval-protocol.md": "cb22ad4d68b1adc76e364ad17d548e286a3e2b481073d3edb4213884e5df7de3"
    },
}
BACKUPS = "my-dev-skills-backups"
MANIFEST = "backup.json"
SCAN_LIMIT = 2000
PROTECTED = ("modified", "foreign")
Status = namedtuple("Status", "state detail")
Row = namedtuple("Row", "name source dest status")


class UpdateBlocked(ValueError):
    """Raised before any change when an install must not be touched."""


def target_roots(target, workspace, layout="auto"):
    if target != "custom" and layout != "auto":
        raise ValueError("--layout is only supported with custom target")
    if target == "custom":
        if (not workspace or str(workspace).startswith(("\\\\", "//")) or not workspace.is_absolute()
                or is_link(workspace) or not workspace.is_dir()):
            raise ValueError("custom requires an existing absolute local directory without a root link")
        root = workspace.resolve(strict=True)
        bundle = Path(__file__).resolve().parent / "skills"
        if str(root).startswith(("\\\\", "//")):
            raise ValueError("UNC paths are unsupported")
        if root.is_relative_to(bundle) or bundle.is_relative_to(root):
            raise ValueError("custom overlaps skills bundle")
        for path in TARGETS.values():
            builtin = (Path.home() / path).resolve()
            if root == builtin or root.is_relative_to(builtin) or builtin.is_relative_to(root):
                raise ValueError("Use the built-in target")
        return [root]
    if target == "workspace":
        if not workspace or not workspace.is_dir():
            raise ValueError("workspace requires an existing project directory")
        return [workspace.resolve() / TARGETS["codex"]]
    if workspace is not None:
        raise ValueError("Only workspace and custom accept a path")
    return [Path.home() / path for name, path in TARGETS.items()
            if target in ("all", name)]


def is_link(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or (
        os.name == "nt" and info.st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    )


def create_link(source, dest):
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(source), str(dest))
    else:
        dest.symlink_to(source, target_is_directory=True)


def requires_directory(dest, layout="auto"):
    if layout != "auto":
        return layout == "copy"
    return dest.parent.parts[-3:] == (".gemini", "config", "skills")


def verify_link(source, dest, layout="auto"):
    if requires_directory(dest, layout):
        if is_link(dest) or not dest.is_dir():
            raise ValueError(f"Copy layout requires a real skill directory: {dest}")
        if is_link(dest / "SKILL.md") or (dest / "SKILL.md").read_bytes() != (source / "SKILL.md").read_bytes():
            raise ValueError(f"Outdated skill at {dest}. 기존 패키지 7개를 검색 경로 밖으로 백업 이동 후 재설치하세요.")
        for child in source.iterdir():
            link = dest / child.name
            if child.is_dir() and not (link.exists() and link.samefile(child)):
                raise ValueError(f"Broken or missing resource link in {dest}. 기존 패키지 7개를 검색 경로 밖으로 백업 이동 후 재설치하세요.")
        return
    if not is_link(dest) or not dest.samefile(source) or not (dest / "SKILL.md").is_file():
        raise ValueError(f"Expected a working skill link at {dest} -> {source}")


def _build(plan, layout, created):
    """Create planned entries, appending (path, lstat) of each new entry to created."""
    def remember(path):
        created.append((path, path.lstat()))

    for source, dest in plan:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if requires_directory(dest, layout):
            # Antigravity discovery skips junctions at the skill root.
            dest.mkdir()
            remember(dest)
            entry = dest / "SKILL.md"
            with entry.open("xb") as stream:
                remember(entry)
                stream.write((source / "SKILL.md").read_bytes())
            for child in source.iterdir():
                if child.is_dir():
                    create_link(child, dest / child.name)
                    remember(dest / child.name)
        else:
            create_link(source, dest)
            remember(dest)
        verify_link(source, dest, layout)


def _undo(created):
    """Remove only entries this run created and that are still the same object."""
    for dest, identity in reversed(created):
        try:
            if os.path.samestat(identity, dest.lstat()):
                if stat.S_ISDIR(identity.st_mode):
                    dest.rmdir()
                else:
                    dest.unlink()
        except OSError as error:
            print(f"Rollback failed for {dest}: {error}", file=sys.stderr)
    created.clear()


def install(bundle, roots, verify=False, layout="auto", names=SKILLS):
    plan = []
    conflicts = []
    for name in names:
        source = bundle / name
        if not (source / "SKILL.md").is_file():
            raise ValueError(f"Incomplete bundle: {source}")
        for root in roots:
            dest = root / name
            if verify:
                verify_link(source, dest, layout)
            elif os.path.lexists(dest):
                conflicts.append(str(dest))
            plan.append((source, dest))
    if conflicts:
        raise FileExistsError("Occupied destinations:\n" + "\n".join(conflicts))
    if verify:
        return len(plan)
    created = []
    try:
        _build(plan, layout, created)
    except BaseException:
        _undo(created)
        raise
    return len(plan)


# ----- status -----------------------------------------------------------------

def content_hash(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _raise_walk_error(error):
    raise error


def scan_tree(top, prefix=""):
    """Hash regular files under top without following nested links.

    Returns ({relative path: hash}, [unexpected entries]). __pycache__ is ignored.
    """
    files, odd = {}, []
    for dirpath, dirnames, filenames in os.walk(top, onerror=_raise_walk_error):
        base = Path(dirpath)
        for name in list(dirnames):
            if name == "__pycache__" or is_link(base / name):
                dirnames.remove(name)
                if name != "__pycache__":
                    odd.append(prefix + (base / name).relative_to(top).as_posix())
        for name in filenames:
            path = base / name
            rel = prefix + path.relative_to(top).as_posix()
            if name.endswith((".pyc", ".pyo")):
                continue
            if is_link(path) or not path.is_file():
                odd.append(rel)
                continue
            files[rel] = content_hash(path)
            if len(files) > SCAN_LIMIT:
                odd.append(f"{prefix}... ({SCAN_LIMIT}개 초과)")
                return files, odd
    return files, odd


def link_target(path):
    target = os.readlink(path)
    for prefix in ("\\\\?\\", "\\??\\"):
        if target.startswith(prefix):
            target = target[len(prefix):]
    return os.path.normcase(os.path.normpath(target))


def bundle_version(bundle):
    try:
        return (bundle.parent / "VERSION").read_text(encoding="utf-8").strip() or "current"
    except OSError:
        return "current"


class Index:
    """Known-original hashes from earlier releases plus the bundle being installed."""

    def __init__(self, bundle):
        self.version = bundle_version(bundle)
        self.releases = {}
        for version, table in RELEASE_HASHES.items():
            per_skill = self.releases.setdefault(version, {})
            for key, digest in table.items():
                skill, rel = key.split("/", 1)
                per_skill.setdefault(skill, {})[rel] = digest
        current = {}
        for name in SKILLS:
            files, odd = scan_tree(bundle / name)
            if odd:
                raise ValueError(f"Unexpected links in bundle: {odd}")
            current[name] = files
        self.releases[self.version] = current
        self.known = {name: {} for name in SKILLS}
        self.children = {name: set() for name in SKILLS}
        for per_skill in self.releases.values():
            for name, files in per_skill.items():
                for rel, digest in files.items():
                    self.known.setdefault(name, {}).setdefault(rel, set()).add(digest)
                    if "/" in rel:
                        self.children.setdefault(name, set()).add(rel.split("/", 1)[0])

    def unknown(self, name, files):
        return [rel for rel, digest in files.items() if digest not in self.known[name].get(rel, ())]

    def label(self, name, files=None, skill_md=None):
        if files is not None:
            found = [v for v, s in self.releases.items() if s.get(name) == files]
        else:
            found = [v for v, s in self.releases.items() if s.get(name, {}).get("SKILL.md") == skill_md]
        return "/".join(f"v{v}" for v in found) if found else "원본 파일 혼합"


def classify(source, dest, layout, index):
    """Return the Status of one destination without changing anything."""
    if not os.path.lexists(dest):
        return Status("missing", "설치 안 됨")
    if requires_directory(dest, layout):
        return _classify_copy(source, dest, layout, index)
    name = source.name
    if not is_link(dest):
        return Status("foreign", "링크가 아닌 실제 폴더 또는 파일")
    if not dest.exists():
        return Status("broken", f"끊어진 링크 -> {link_target(dest)}")
    if dest.samefile(source) and (dest / "SKILL.md").is_file():
        return Status("current", f"v{index.version}")
    files, odd = scan_tree(dest)
    changed = odd + index.unknown(name, files)
    if changed:
        return Status("modified", f"알려진 원본과 다름: {', '.join(changed[:5])} ({link_target(dest)})")
    if "SKILL.md" not in files:
        return Status("foreign", "SKILL.md 없음")
    return Status("outdated", f"{index.label(name, files)} 원본 ({link_target(dest)})")


def _classify_copy(source, dest, layout, index):
    name = source.name
    if is_link(dest) or not dest.is_dir():
        return Status("foreign", "실제 스킬 폴더가 아님")
    changed, broken, skill_md = [], [], None
    entries = list(dest.iterdir())
    for entry in entries:
        if entry.name == "SKILL.md" and not is_link(entry) and entry.is_file():
            skill_md = content_hash(entry)
            if skill_md not in index.known[name].get("SKILL.md", ()):
                changed.append("SKILL.md")
        elif is_link(entry) and entry.name in index.children[name]:
            if not entry.exists():
                broken.append(entry.name)
                continue
            files, odd = scan_tree(entry, entry.name + "/")
            changed += odd + index.unknown(name, files)
        else:
            changed.append(entry.name)
    if changed:
        return Status("modified", f"알려진 원본과 다름: {', '.join(changed[:5])}")
    if skill_md is None:
        return Status("foreign", "SKILL.md 없음")
    wanted = {"SKILL.md"} | {c.name for c in source.iterdir() if c.is_dir()}
    extra = sorted({e.name for e in entries} - wanted)
    try:
        verify_link(source, dest, layout)
        if not extra:
            return Status("current", f"v{index.version}")
    except (ValueError, OSError):
        pass
    notes = [f"SKILL.md {index.label(name, skill_md=skill_md)}"]
    if broken:
        notes.append(f"끊어진 링크 {', '.join(broken)}")
    if extra:
        notes.append(f"이전 버전 링크 {', '.join(extra)}")
    missing = sorted(wanted - {e.name for e in entries})
    if missing:
        notes.append(f"새 링크 필요 {', '.join(missing)}")
    return Status("outdated", ", ".join(notes))


def inspect(bundle, roots, layout="auto", index=None):
    index = index or Index(bundle)
    return [(root, [Row(name, bundle / name, root / name,
                        classify(bundle / name, root / name, layout, index)) for name in SKILLS])
            for root in roots]


# ----- backups ------------------------------------------------------------------

def backup_home(root):
    """Sibling of the skills folder: same volume, outside every search path."""
    return root.parent / BACKUPS


def write_manifest(folder, data):
    temp = folder / (MANIFEST + ".tmp")
    with temp.open("x", encoding="utf-8") as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
    os.replace(temp, folder / MANIFEST)


def list_backups(root):
    home = backup_home(root)
    found = []
    if not home.is_dir():
        return found
    for folder in sorted(home.iterdir()):
        try:
            data = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("root") == str(root):
            found.append((folder, data))
    return found


def _move(source, dest, moved):
    """Rename on the same volume only. Never copies, never replaces."""
    if os.path.lexists(dest):
        raise FileExistsError(f"Backup path already exists: {dest}")
    os.rename(source, dest)
    moved.append((source, dest))


def _undo_moves(moved):
    failed = []
    for source, dest in reversed(moved):
        try:
            if os.path.lexists(source):
                raise FileExistsError(f"{source} is occupied")
            os.rename(dest, source)
        except OSError as error:
            failed.append(f"{dest} -> {source}: {error}")
            print(f"복구 실패: {dest} -> {source}: {error}", file=sys.stderr)
    moved.clear()
    return failed


def record_entry(dest):
    if is_link(dest):
        rec = {"kind": "link", "target": link_target(dest), "broken": not dest.exists()}
        if not rec["broken"]:
            files, odd = scan_tree(dest)
            if odd:
                raise ValueError(f"Unexpected links under {dest}: {odd}")
            rec["files"] = files
        return rec
    if not dest.is_dir():
        raise ValueError(f"Expected skill directory or link: {dest}")
    skill_md, links, link_files = None, {}, {}
    for e in sorted(dest.iterdir(), key=lambda p: p.name):
        if e.name == "SKILL.md" and not is_link(e) and e.is_file():
            skill_md = content_hash(e)
        elif is_link(e):
            links[e.name] = link_target(e)
            if e.exists():
                files, odd = scan_tree(e)
                if odd:
                    raise ValueError(f"Unexpected links under {e}: {odd}")
                link_files[e.name] = files
            else:
                link_files[e.name] = None
        else:
            raise ValueError(f"Unexpected entry in copy install {dest}: {e.name}")
    if skill_md is None:
        raise ValueError(f"Missing SKILL.md in copy install: {dest}")
    return {"kind": "copy", "skill_md": skill_md, "links": links, "link_files": link_files}


def matches_record(dest, record):
    try:
        if not isinstance(record, dict):
            return False
        kind = record.get("kind")
        if kind == "link":
            broken = record.get("broken", False)
            if type(broken) is not bool or not isinstance(record.get("target"), str):
                return False
            if not is_link(dest) or link_target(dest) != record["target"]:
                return False
            if broken:
                return not dest.exists()
            expected_files = record.get("files")
            if not isinstance(expected_files, dict) or not dest.exists():
                return False
            return scan_tree(dest) == (expected_files, [])
        if kind != "copy":
            return False
        links = record.get("links")
        link_files = record.get("link_files")
        skill_md = record.get("skill_md")
        if (not isinstance(links, dict) or not isinstance(link_files, dict)
                or set(links) != set(link_files) or not isinstance(skill_md, str)):
            return False
        if is_link(dest) or not dest.is_dir():
            return False
        if {e.name for e in dest.iterdir()} != {"SKILL.md", *links}:
            return False
        entry = dest / "SKILL.md"
        if is_link(entry) or not entry.is_file() or content_hash(entry) != skill_md:
            return False
        for name, target in links.items():
            child = dest / name
            if not is_link(child) or link_target(child) != target:
                return False
            expected_files = link_files[name]
            if expected_files is None:
                if child.exists():
                    return False
            else:
                if not isinstance(expected_files, dict) or not child.exists():
                    return False
                if scan_tree(child) != (expected_files, []):
                    return False
        return True
    except OSError:
        return False


def _stamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


# ----- update -------------------------------------------------------------------

def plan_update(bundle, roots, layout="auto"):
    index = Index(bundle)
    report = inspect(bundle, roots, layout, index)
    blocked = [f"{row.dest}: {row.status.state} - {row.status.detail}"
               for _, rows in report for row in rows if row.status.state in PROTECTED]
    if blocked:
        raise UpdateBlocked("사용자 수정 또는 알 수 없는 설치가 있어 아무것도 바꾸지 않았습니다. "
                            "해당 폴더를 직접 백업·정리한 뒤 다시 실행하세요.\n" + "\n".join(blocked))
    installed = [(root, rows) for root, rows in report
                 if any(row.status.state != "missing" for row in rows)]
    if not installed:
        raise ValueError("업데이트할 기존 설치가 없습니다. 먼저 install.py로 설치하세요.")
    work = [(root, [row for row in rows if row.status.state != "current"]) for root, rows in installed]
    return index, [(root, rows) for root, rows in work if rows]


def update(bundle, roots, layout="auto", dry_run=False, stamp=None):
    """Back up and replace outdated known-original installs. Returns [(root, rows, backup)]."""
    index, work = plan_update(bundle, roots, layout)
    if dry_run or not work:
        return [(root, rows, None) for root, rows in work]
    stamp = stamp or _stamp()
    moved, created, done = [], [], []
    try:
        for root, rows in work:
            backup = backup_home(root) / f"update-{stamp}"
            if is_link(backup.parent):
                raise ValueError("Backup directory cannot be a link")
            backup.parent.mkdir(exist_ok=True)
            backup.mkdir()
            (backup / "previous").mkdir()
            entry_rows = []
            for row in rows:
                moved_flag = row.status.state != "missing"
                entry_rows.append({
                    "name": row.name,
                    "before": row.status.state,
                    "detail": row.status.detail,
                    "moved": moved_flag,
                    "backup": record_entry(row.dest) if moved_flag else None,
                })
            manifest = {
                "format": 1, "root": str(root), "layout": layout, "state": "started",
                "from": sorted({row.status.detail for row in rows}), "to": f"v{index.version}",
                "bundle": str(bundle), "created": stamp,
                "entries": entry_rows,
            }
            write_manifest(backup, manifest)
            done.append((backup, manifest))
            for row in rows:
                if row.status.state != "missing":
                    _move(row.dest, backup / "previous" / row.name, moved)
            _build([(row.source, row.dest) for row in rows], layout, created)
            install(bundle, [root], verify=True, layout=layout)
            manifest["installed"] = {row.name: record_entry(row.dest) for row in rows}
            manifest["state"] = "complete"
        for backup, manifest in done:
            write_manifest(backup, manifest)
    except BaseException:
        _undo(created)
        failed = _undo_moves(moved)
        for backup, manifest in done:
            manifest["state"] = "failed" if not failed else "restore-incomplete"
            manifest.pop("installed", None)
            try:
                write_manifest(backup, manifest)
            except OSError:
                pass
        if failed:
            print("일부 항목을 원래 위치로 되돌리지 못했습니다. 백업 폴더의 previous 아래에 그대로 남아 있습니다:\n"
                  + "\n".join(failed), file=sys.stderr)
        raise
    return [(root, rows, backup) for (root, rows), (backup, _) in zip(work, done)]


def rollback(roots, backup_name=None, dry_run=False, stamp=None):
    """Restore entries moved by the latest (or named) complete update. Returns [(root, backup)]."""
    jobs, problems = [], []
    for root in roots:
        candidates = [(f, d) for f, d in list_backups(root) if d.get("state") == "complete"]
        if backup_name:
            candidates = [(f, d) for f, d in candidates if f.name == backup_name]
        if not candidates:
            continue
        folder, manifest = candidates[-1]
        entries = manifest.get("entries")
        installed = manifest.get("installed")
        prev_dir = folder / "previous"
        if (manifest.get("format") != 1 or not isinstance(entries, list) or not entries
                or not isinstance(installed, dict)
                or any(not isinstance(row, dict) or row.get("name") not in SKILLS
                       or row.get("before") not in ("missing", "outdated", "broken")
                       or type(row.get("moved")) is not bool
                       or row["moved"] != (row["before"] != "missing")
                       or (row["moved"] and not isinstance(row.get("backup"), dict))
                       or (not row["moved"] and row.get("backup") is not None) for row in entries)
                or len(entries) != len(installed)
                or {row["name"] for row in entries} != set(installed)
                or any(not isinstance(record, dict) for record in installed.values())
                or not prev_dir.is_dir()
                or any(is_link(path) for path in (folder.parent, folder, prev_dir))):
            raise ValueError(f"Invalid backup: {folder}")
        expected_prev = {entry["name"] for entry in entries if entry["moved"]}
        actual_prev = {p.name for p in prev_dir.iterdir()}
        if actual_prev != expected_prev:
            problems.append(f"{prev_dir}: 백업 목록이 기록과 다릅니다")
        for name, record in installed.items():
            if not matches_record(root / name, record):
                problems.append(f"{root / name}: 업데이트 이후 바뀌었거나 다른 설치가 있습니다")
        for entry in manifest["entries"]:
            prev_item = prev_dir / entry["name"]
            if entry["moved"]:
                if not os.path.lexists(prev_item):
                    problems.append(f"{prev_item}: 백업 항목이 없습니다")
                elif not matches_record(prev_item, entry["backup"]):
                    problems.append(f"{prev_item}: 백업 원본이 변조되었거나 변경되었습니다")
            elif os.path.lexists(prev_item):
                problems.append(f"{prev_item}: 이동되지 않은 항목의 예기치 않은 백업이 있습니다")
        jobs.append((root, folder, manifest))
    if not jobs:
        raise ValueError("되돌릴 업데이트 백업이 없습니다." + (f" ({backup_name})" if backup_name else ""))
    if problems:
        raise UpdateBlocked("롤백 조건이 맞지 않아 아무것도 바꾸지 않았습니다.\n" + "\n".join(problems))
    if dry_run:
        return [(root, folder) for root, folder, _ in jobs]
    stamp = stamp or _stamp()
    moved = []
    try:
        for root, folder, manifest in jobs:
            replaced = folder / f"replaced-{stamp}"
            replaced.mkdir()
            for name in manifest["installed"]:
                _move(root / name, replaced / name, moved)
            for entry in manifest["entries"]:
                if entry["moved"]:
                    _move(folder / "previous" / entry["name"], root / entry["name"], moved)
            manifest["state"] = "rolled-back"
            manifest["replaced"] = replaced.name
        for root, folder, manifest in jobs:
            write_manifest(folder, manifest)
    except BaseException:
        failed = _undo_moves(moved)
        for root, folder, manifest in jobs:
            manifest["state"] = "complete" if not failed else "restore-incomplete"
            manifest.pop("replaced", None)
            try:
                write_manifest(folder, manifest)
            except OSError:
                pass
        raise
    return [(root, folder) for root, folder, _ in jobs]


# ----- command line -------------------------------------------------------------

def format_status(report, version):
    lines = [f"Bundle v{version}"]
    for root, rows in report:
        lines.append(f"[{root}]")
        for row in rows:
            lines.append(f"  {row.name:<20} {row.status.state:<9} {row.status.detail}")
        for folder, data in list_backups(root):
            lines.append(f"  backup {folder.name}: {data.get('state')} ({folder})")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default="all", choices=[*TARGETS, "all", "workspace", "custom"])
    parser.add_argument("workspace", nargs="?", type=Path)
    parser.add_argument("--layout", choices=("auto", "link", "copy"), default="auto")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--verify", action="store_true", help="Check installed links without writing")
    action.add_argument("--status", action="store_true", help="Report each skill's install state (read-only)")
    action.add_argument("--update", action="store_true",
                        help="Back up unmodified older installs and install this bundle")
    action.add_argument("--rollback", action="store_true", help="Restore the latest update backup")
    parser.add_argument("--dry-run", action="store_true", help="With --update/--rollback: show the plan only")
    parser.add_argument("--backup", help="With --rollback: backup folder name to restore")
    args = parser.parse_args(argv)
    if args.dry_run and not (args.update or args.rollback):
        parser.error("--dry-run requires --update or --rollback")
    if args.backup and not args.rollback:
        parser.error("--backup requires --rollback")
    bundle = Path(__file__).resolve().parent / "skills"
    try:
        roots = target_roots(args.target, args.workspace, args.layout)
        if args.status:
            index = Index(bundle)
            print(format_status(inspect(bundle, roots, args.layout, index), index.version))
            return
        if args.update:
            result = update(bundle, roots, args.layout, args.dry_run)
            if not result:
                print("모든 설치가 이미 최신입니다.")
            for root, rows, backup in result:
                verb = "업데이트 예정" if args.dry_run else "업데이트 완료"
                print(f"[{root}] {verb}: " + ", ".join(f"{r.name}({r.status.state})" for r in rows))
                if backup:
                    print(f"  이전 설치 백업: {backup}")
            return
        if args.rollback:
            for root, folder in rollback(roots, args.backup, args.dry_run):
                verb = "롤백 예정" if args.dry_run else "롤백 완료"
                print(f"[{root}] {verb}: {folder}")
            return
        count = install(bundle, roots, args.verify, args.layout)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Installation check failed: {error}\n")
    print(f"Verified {count} skills across {len(roots)} destinations.")


if __name__ == "__main__":
    main()
