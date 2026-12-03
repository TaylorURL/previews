"""Proves land() leaves the checkout holding the sites it just landed.

    python3 -m scripts.autobuild.__tests__.test_pipeline

Everything after landing reads the files that landed - the letter is written
from the brand file, and LetterService.py's register refuses a site whose brand file
no longer hashes to the one the review stamped - so a checkout left on the
commit the run started from has lost the very sites it is about to register.
On 4 November the morning run died there: FileNotFoundError on
src/brands/75degreeachouston.json, with the site landed, live and never
registered.

This builds a throwaway repository with its own bare origin, puts one new site
into the checkout the way a run's build does, and lands it with gh stood in
for. Four times, since the site has to survive all of them: the merge going
through, the merge never reaching main, the pull request behind main until main
is merged into it, and a merge GitHub refuses once.

The last two are 3 December, when main moved while the morning run built and
GitHub refused the merge as behind. The refusal raised out of land(), the run
ended on it, and five sites were built, reviewed and never registered or sent.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types

from .. import pipeline

BRAND = json.dumps({"name": "Test Co", "slug": "testco"}, indent=2)


def sh(*args, cwd):
    done = subprocess.run(args, cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise SystemExit(f"{' '.join(args)} failed in {cwd}: {done.stderr.strip()}")
    return done.stdout.strip()


def scratch():
    """A bare origin with main on it, and a checkout detached on it holding
    one site a run has just built."""
    work = tempfile.mkdtemp(prefix="selftest-land-")
    bare, tree = os.path.join(work, "origin.git"), os.path.join(work, "tree")
    sh("git", "init", "-q", "--bare", "-b", "main", bare, cwd=work)
    os.makedirs(tree)
    sh("git", "init", "-q", "-b", "main", ".", cwd=tree)
    sh("git", "config", "user.email", "selftest@example.com", cwd=tree)
    sh("git", "config", "user.name", "Selftest", cwd=tree)
    os.makedirs(os.path.join(tree, "src", "brands"))
    with open(os.path.join(tree, "src", "brands", "base.json"), "w") as handle:
        handle.write("{}\n")
    sh("git", "add", "-A", cwd=tree)
    sh("git", "commit", "-qm", "first", cwd=tree)
    sh("git", "remote", "add", "origin", bare, cwd=tree)
    sh("git", "push", "-q", "-u", "origin", "main", cwd=tree)
    sh("git", "checkout", "-q", "--detach", "origin/main", cwd=tree)
    with open(os.path.join(tree, "src", "brands", "testco.json"), "w") as handle:
        handle.write(BRAND)
    os.makedirs(os.path.join(tree, "public", "brands", "testco"))
    with open(os.path.join(tree, "public", "brands", "testco", "logo.webp"), "w") as handle:
        handle.write("x")
    return work, bare, tree


def land(mode, branch, seen):
    """Lands the one built site with gh standing in for GitHub, answering the
    way GitHub answers in `mode`. The sleeps go: the behind case waits on
    `check` the way a run does, and a selftest has no reason to."""
    work, bare, tree = scratch()
    pipeline.ROOT = tree
    pipeline.time = types.SimpleNamespace(time=time.time, sleep=lambda seconds: None)
    never = mode == "never"

    def squash():
        # What GitHub's squash merge comes to, as far as this test cares:
        # main holds the branch's files afterwards.
        sh("git", "update-ref", "refs/heads/main", seen["branch"], cwd=bare)
        seen["merged"] = True

    def gh(*args, check=True):
        if args[:2] == ("pr", "create"):
            seen["branch"] = sh("git", "rev-parse", branch, cwd=tree)
            return "https://example.invalid/pr/1"
        if args[:2] == ("pr", "update-branch"):
            seen["updated"] = seen.get("updated", 0) + 1
            return ""
        if args[:2] == ("pr", "merge") and not never:
            if mode == "refused" and not seen.get("refused"):
                # GitHub's refusal, which the run has to come through rather
                # than end on. Asking again cannot help, so the call that makes
                # it is the one that handles it.
                assert not check, "a merge that can be refused is asked with check=False"
                seen["refused"] = True
                return None
            squash()
        if args[:2] == ("pr", "view"):
            if never:
                return "CLOSED\t\t"
            if seen.get("merged"):
                return "MERGED\t\tSUCCESS"
            behind = mode == "behind" and not seen.get("updated")
            return "OPEN\t%s\tSUCCESS" % ("BEHIND" if behind else "CLEAN")
        return ""

    pipeline.gh = gh
    pipeline.land([{"row": {"name": "Test Co"}, "slug": "testco"}], branch, {"fixes": [], "changed": []})
    return work, bare, tree


def check(label, mode, branch, expect, updated=0):
    seen = {}
    work, bare, tree = land(mode, branch, seen)
    brand = os.path.join(tree, "src", "brands", "testco.json")
    assert os.path.exists(brand), f"{label}: the brand file is not in the checkout"
    assert open(brand).read() == BRAND, f"{label}: the brand file is not the one the run built"
    assert os.path.exists(os.path.join(tree, "public", "brands", "testco", "logo.webp")), \
        f"{label}: the site's pictures are not in the checkout"
    # The register's own check (LetterService.py reviewed): the brand file still
    # hashes to what the review stamped.
    assert hashlib.sha256(open(brand, "rb").read()).hexdigest() == \
        hashlib.sha256(BRAND.encode()).hexdigest(), f"{label}: the brand file would fail the review stamp"
    assert seen.get("updated", 0) == updated, \
        f"{label}: main was merged into the branch {seen.get('updated', 0)} times, not {updated}"
    head = sh("git", "rev-parse", "HEAD", cwd=tree)
    want = sh("git", "rev-parse", "main", cwd=bare) if expect == "main" else seen["branch"]
    assert head == want, f"{label}: HEAD is {head}, not {expect} ({want})"
    print(f"{label}: the site is in the checkout and HEAD is {expect}")
    shutil.rmtree(work, ignore_errors=True)


def main():
    check("the merge went through", "merge", "selftest-land-1", "main")
    check("the merge never reached main", "never", "selftest-land-2", "the branch it built")
    check("the pull request was behind main", "behind", "selftest-land-3", "main", updated=1)
    check("the merge was refused once", "refused", "selftest-land-4", "main")
    print("land: all four cases pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
