#!/usr/bin/env python3
"""v2.0.40: run the site's tests with one command.

    python3 tools/run_tests.py            every current test
    python3 tools/run_tests.py calendar   only tests with "calendar" in the name
    python3 tools/run_tests.py --all      the superseded ones too

SUPERSEDED holds tests written for one release that later releases changed on purpose. They are
kept for reference and skipped. Node tests need jsdom (NODE_PATH); without it they are skipped.
"""
import glob
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_LAYOUT = "checks a page layout or asset version that later releases replaced"
OLD_MUTATION = "edits exact code lines that later releases rewrote"
OLD_BARS = "expects the bar drawing used before v2.0.8"
OLD_TOTALS = "expects the figures or the 62 economies of its own release"
SUPERSEDED = {
    "test_v19104.js": OLD_LAYOUT, "test_v19105.js": OLD_LAYOUT, "test_v19108.js": OLD_BARS, "test_v19110.py": OLD_LAYOUT,
    "test_v19111.py": OLD_LAYOUT, "test_v19113.py": OLD_LAYOUT, "test_v19114.py": OLD_LAYOUT, "test_v19115.py": OLD_LAYOUT,
    "test_v19116.py": OLD_TOTALS, "test_v19118.js": OLD_TOTALS, "test_v19120.js": OLD_TOTALS, "test_v19122.js": OLD_TOTALS,
    "test_v19123.js": OLD_LAYOUT, "test_v19124.js": OLD_TOTALS, "test_v19125.py": OLD_TOTALS, "test_v19126.py": OLD_LAYOUT,
    "test_v19127.py": OLD_TOTALS, "test_v19128.js": OLD_LAYOUT, "test_v19128_mutations.py": OLD_MUTATION,
    "test_v19129.js": OLD_LAYOUT, "test_v19129_mutations.py": OLD_MUTATION, "test_v19130.js": OLD_LAYOUT,
    "test_v19130_mutations.py": OLD_MUTATION, "test_v202_chartmaker.js": OLD_BARS, "test_chartmaker_saved.js": OLD_BARS,
    "test_chartmaker_followups.js": OLD_LAYOUT, "test_chartmaker_toggles.js": "written before the PPP switch (v2.0.16)",
    "test_dollarise_parity.js": "written before real GDP was priced in its latest year; test_v216_* cover it",
    "test_views_dollarise.js": "written before real GDP was priced in its latest year; test_v216_* cover it",
    "test_generated_pages_gate.py": OLD_MUTATION, "test_methodology_gate.py": OLD_MUTATION,
    "test_uk_current_account_q_render.js": OLD_LAYOUT, "test_ez_ca.py": "the euro area source changed", "test_fetch_cn.py": "China's sources changed",
}

# v2.1.5: tests with a time limit inside them. Run one at a time after the others: beside a heavy
# test they were stopped by their own limit on 28 Dec 2026, with nothing wrong.
ALONE = {"test_chartmaker_stress.js", "test_invariants_gate_loud.js"}


def run(path):
    name = os.path.basename(path)
    cmd = ["node" if name.endswith(".js") else sys.executable, path]
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
        return name, r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return name, 124, "FAIL took longer than 5 minutes"


def main():
    args = sys.argv[1:]
    words = [a for a in args if not a.startswith("--")]
    tests = sorted(glob.glob(os.path.join(ROOT, "tools", "test_*.py")) + glob.glob(os.path.join(ROOT, "tools", "test_*.js")))
    if words:
        tests = [t for t in tests if any(w in os.path.basename(t) for w in words)]
    skipped = [] if "--all" in args else [t for t in tests if os.path.basename(t) in SUPERSEDED]
    tests = [t for t in tests if t not in skipped]
    try:
        node = subprocess.run(["node", "-e", "require(process.env.NODE_PATH ? process.env.NODE_PATH + '/jsdom' : 'jsdom')"],
                              capture_output=True).returncode == 0
    except FileNotFoundError:
        node = False
    if not node:
        n = len(tests)
        tests = [t for t in tests if not t.endswith(".js")]
        print(f"jsdom not found: {n - len(tests)} page tests not run")
    bad = 0
    alone = [t for t in tests if os.path.basename(t) in ALONE]
    with ThreadPoolExecutor(2) as pool, ThreadPoolExecutor(1) as single:
        results = list(pool.map(run, [t for t in tests if t not in alone])) + list(single.map(run, alone))
        for name, code, out in results:
            if code:
                bad += 1
                lines = [x.strip() for x in out.splitlines() if "FAIL" in x or "Error" in x][:3] or out.strip().splitlines()[-1:]
                print(f"FAIL {name}\n     " + "\n     ".join(x[:220] for x in lines))
    print(f"run_tests: {len(tests)} run, {bad} failed, {len(skipped)} superseded and skipped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
