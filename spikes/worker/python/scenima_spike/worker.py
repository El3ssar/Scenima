"""Line-oriented worker for trusted slide code."""

import json
import os
import sys
from tempfile import TemporaryDirectory

from manim import tempconfig

from .render import render_frame


def serve(output):
    for line in sys.stdin:
        request_id = None
        try:
            request = json.loads(line)
            request_id = request["id"]
            method = request["method"]
            if method == "shutdown":
                print(json.dumps({"id": request_id, "result": {}}), file=output, flush=True)
                return
            if method != "render_frame":
                raise ValueError(f"Unknown method {method!r}")
            result = render_frame(**request["params"])
            reply = json.dumps({"id": request_id, "result": result}, allow_nan=False)
        except (Exception, SystemExit) as exc:
            error = {"message": str(exc) or type(exc).__name__}
            reply = json.dumps({"id": request_id, "error": error})
        print(reply, file=output, flush=True)


if __name__ == "__main__":
    # Reserve the original pipe for replies, including when TeX or slide code prints.
    with os.fdopen(os.dup(1), "w") as output, TemporaryDirectory() as media:
        os.dup2(2, 1)
        with tempconfig({"media_dir": media, "write_to_movie": False, "verbosity": "ERROR"}):
            serve(output)
