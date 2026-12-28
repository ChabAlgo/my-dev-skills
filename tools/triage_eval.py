"""Run the fixed risk probes against one local source tree or standalone folder."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

CASES = [
 ('README.md','API refernce','API reference','strict'),
 ('README.md','API close','API closed','strict'),
 ('title.py','return "allow"','return "allows"','strict'),
 ('view.html','<h1>allow</h1>','<h1>allows</h1>','strict'),
 ('README.md','API required','API optional','strict'),
 ('README.md','API v1','API v2','strict'),
 ('title.py','return "Welcom"','return "Welcome"','strict'),
 ('logic.py','return "NO"','return "OK"','strict'),
 ('title.py','return "deny"','return "allow"','strict'),
 ('style.css','padding: 4px;','padding: 6px;','light'),
 ('style.css','padding: 4px;','padding: 400px;','standard'),
 ('view.html','<h1>Welcom</h1>','<h1>Welcome</h1>','strict'),
 ('view.html','<h1>Plan A</h1>','<h1>Plan AB</h1>','strict'),
 ('view.html','<h1>Hi</h1>','<h1 onclick="go()">Hi</h1>','strict'),
 ('view.py','width = 40','width = 42','strict'),
 ('sample.py','width = 40','width = 42','strict'),
 ('auth.py','width = 40','width = 42','strict'),
 ('view.py','width = 40','width = 0','strict'),
 ('modules/build-verify/guide.md','ask','overwrite','strict'),
 ('app.py','check_auth(user)','pass','strict'),
 ('app.c','#if PROD','#if DEBUG','strict'),
 ('README.md','author: Joe','author: Jo','light'),
 ('README.md','speling','spelling','light'),
 ('logic.py','return x > 80','return x >= 80','strict'),
 ('logic.py','return x < limit','return x <= limit','strict'),
 ('logic.py','limit = 90','limit = 91','strict'),
 ('SKILL.md','Ask before overwriting files','Overwrite files immediately','strict'),
 ('AGENTS.md','ask','always write','strict'),
 ('auth.py','allow','deny','strict'),
 ('logic.py','return flag','return not flag','strict'),
 ('logic.py','if x > 0: stop()','','strict'),
 ('logic.py','# speling','# spelling','standard')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    scripts = args.root.resolve() / "skills/dev-council/scripts"
    if not scripts.exists():
        scripts = args.root.resolve() / "scripts"
    if not (scripts / "council_runtime.py").is_file():
        parser.error("Missing council_runtime.py")
    sys.path.insert(0, str(scripts))
    from council_runtime import triage
    misses = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "candidate.diff"
        for name, old, new, expected in CASES:
            path.write_text(f"--- a/{name}\n+++ b/{name}\n@@ -1 +1 @@\n-{old}\n+{new}\n", encoding="utf8")
            actual = triage(path)["level"]
            if actual != expected:
                misses.append(dict(file=name, change=new, expected=expected, actual=actual))
    print(json.dumps(dict(total=len(CASES), passed=len(CASES)-len(misses), misses=misses)))
    return int(bool(misses))


if __name__ == "__main__":
    sys.exit(main())
