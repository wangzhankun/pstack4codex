import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


BRANCH = "automation/sync-pstack"
REF = "refs/heads/" + BRANCH
BOT = "github-actions[bot]"
EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"
TITLE = "chore(pstack): sync upstream changes for Codex"


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def api(endpoint, method="GET", **fields):
    payload = json.dumps(fields) if fields else None
    command = ["gh", "api", endpoint, "--method", method]
    if payload:
        command.extend(["--input", "-"])
    return json.loads(subprocess.check_output(command, input=payload, text=True))


def marked(text):
    content = text.replace("\r\n", "\n").rstrip()
    digest = hashlib.sha256(content.encode()).hexdigest()
    return f"<!-- pstack-sync:{digest} -->\n{content}"


def publish(report):
    repo = os.environ["GITHUB_REPOSITORY"]
    base = os.environ["GITHUB_SHA"]
    tree = git("write-tree")
    if git("rev-parse", "HEAD") != base or tree == git("rev-parse", "HEAD^{tree}"):
        sys.exit("Expected a staged update on the verified main commit.")
    endpoint = f"repos/{repo}/pulls"
    pulls = api(f"{endpoint}?state=open&head={repo.split('/')[0]}:{BRANCH}")
    body = marked(report)
    if pulls:
        pr, = pulls
        previous = (pr["body"] or "").replace("\r\n", "\n").rstrip()
        if (pr["base"]["ref"] != "main" or pr["user"]["login"] != BOT or
                previous != marked(previous.partition("\n")[2])):
            sys.exit("The sync PR has manual changes or a different owner. Review it first.")

    remote = git("ls-remote", "--refs", "origin", "refs/heads/main", REF)
    refs = {name: oid for oid, name in map(str.split, remote.splitlines())}
    if refs.get("refs/heads/main") != base:
        sys.exit("main moved during validation. Run the sync again.")
    old = refs.get(REF, "")
    old_tree = None
    if old:
        git("fetch", "--quiet", "--no-tags", "--depth=1", "origin", REF)
        author, committer, old_tree, message = git(
            "show", "-s", "--format=%ae%n%ce%n%T%n%B", old).split("\n", 3)
        if author != EMAIL or committer != EMAIL or message != f"{TITLE}\n\nPstack-Sync: {old_tree}":
            sys.exit(f"Refusing to overwrite a manual commit on {BRANCH}.")
        if (pulls and old_tree != tree and git("cat-file", "-p", old).splitlines()[1] == f"parent {base}"
                and git("rev-parse", old_tree + ":plugins/pstack") == git("rev-parse", tree + ":plugins/pstack")):
            print("The open PR already contains the same pstack implementation.")
            return
    if old_tree != tree:
        for role in ("AUTHOR", "COMMITTER"):
            os.environ[f"GIT_{role}_NAME"] = BOT
            os.environ[f"GIT_{role}_EMAIL"] = EMAIL
        commit = git("commit-tree", tree, "-p", base, "-m", TITLE, "-m", f"Pstack-Sync: {tree}")
        git("push", f"--force-with-lease={REF}:{old}", "origin", f"{commit}:{REF}")

    if not pulls:
        print(api(endpoint, "POST", base="main", head=BRANCH, title=TITLE, body=body)["html_url"])
    elif previous != body:
        print(api(f"{endpoint}/{pr['number']}", "PATCH", body=body)["html_url"])


if __name__ == "__main__":
    publish(Path(sys.argv[1]).read_text())
