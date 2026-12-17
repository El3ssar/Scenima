"""Stand-in reader for the negative controls. FAKE_MODE: good, flip (one wrong tier), construct (one wrong locked
construct), badsum (locked != tier3)."""
import json
import os
import re
import sys

mode = os.environ.get("FAKE_MODE", "good")
args = sys.argv[1:]
lang = args[args.index("--lang") + 1]
rest, paths = args[1:], []
while rest:
    if rest[0] in ("--lang", "--vocab"):
        rest = rest[2:]
    else:
        paths.append(rest.pop(0))
if args[0] == "statements":
    flipped = renamed = False
    for path in paths:
        for n, line in enumerate(open(path, encoding="utf-8"), 1):
            if m := re.search(r"# expect: ([123])(?: (\S+))?\s*$", line):
                tier, construct = int(m.group(1)), m.group(2) or "call"
                if mode == "construct" and tier == 3 and not renamed:
                    construct, renamed = "other", True
                if mode == "flip" and not flipped:
                    tier, flipped = tier % 3 + 1, True
                print(json.dumps({"file": path, "line": n, "tier": tier, "construct": construct}))
else:
    n = 1600 if lang == "deck" else 400
    locked = {"call:other": n // 4 + (1 if mode == "badsum" else 0)}
    print(json.dumps({"language": lang, "files": 10, "statements": n, "tier1": n // 2, "tier2": n - n // 2 - n // 4,
                      "tier3": n // 4, "locked": locked}))
