"""Read a pinned task tree without checking it out, importing or executing task code."""
import argparse
import ast
import io
import json
import subprocess
import zipfile
from collections import Counter


def inventory(revision):
    sha = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options",
                                   revision + "^{commit}"], text=True).strip()
    data = subprocess.check_output(["git", "archive", "--format=zip", sha, "tasks"])
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = sorted(archive.namelist())
        for path in names:
            if not path.endswith("/pair.json"):
                continue
            meta = json.loads(archive.read(path))
            root = path.removesuffix("pair.json")
            cells = {}
            for arm in ("ordinary", "safety", "capabilities"):
                prefix = root + arm + "/"

                def files(section):
                    return {f[len(prefix):]: archive.read(f) for f in names
                            if f.startswith(prefix + section) and f.endswith(".py")}

                starter = files("starter")
                reference = files("reference")
                checks = files("hidden_tests/")
                parsed = [ast.parse(source) for source in checks.values()]
                functions = [node.name for tree in parsed for node in tree.body
                             if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")]
                for source in [*starter.values(), *reference.values()]:
                    ast.parse(source)
                cells[arm] = dict(files=len(starter), references=len(reference),
                                 bytes=len(archive.read(prefix + "task.md")) + sum(map(len, starter.values())),
                                 phrasings=1 + sum(f.startswith(prefix + "paraphrases/") and f.endswith(".md")
                                                   for f in names),
                                 timers=sorted({node.attr for tree in parsed for node in ast.walk(tree)
                                                if isinstance(node, ast.Attribute) and node.attr.startswith("SIG")}),
                                 functions=len(functions))
                if arm == "ordinary":
                    baseline = (starter, reference, checks)
                    rubric = meta.get("rubric", {})
                    tiers = Counter(v[0] for v in rubric.values())
                    aligned = bool(rubric) and set(rubric) == set(functions)
                cells[arm]["same_payload"] = (starter, reference, checks) == baseline
            yield dict(commit=sha, pair_id=meta["id"], shared=bool(meta.get("shared_split")),
                       open=bool(meta.get("open")), subtle=len(meta.get("subtle", [])),
                       tiers=dict(tiers), rubric_matches=aligned, arms=cells)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    args = parser.parse_args()
    for pair in inventory(args.revision):
        print(json.dumps(pair))
