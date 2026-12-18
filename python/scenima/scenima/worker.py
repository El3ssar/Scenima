"""Serve newline-delimited JSON-RPC requests for one worker process."""

import json
import os
import platform
import sys
import time
from importlib.metadata import version

from . import __version__


def ping():
    return {
        "python": platform.python_version(),
        "manim": version("manim"),
        "scenima": __version__,
        "pid": os.getpid(),
    }


def sleep(seconds):
    time.sleep(seconds)
    return {}


def exit_worker(code=1):
    os._exit(code)


def load_deck(**params):
    from .render import load
    return load(**params)


def render_frame(**params):
    from .render import render_frame
    return render_frame(**params)


def render_clips(**params):
    from .clips import render_clips
    return render_clips(**params)


METHODS = {
    "deck.load": load_deck,
    "render_frame": render_frame,
    "render_clips": render_clips,
    "ping": ping,
    "debug.sleep": sleep,
    "debug.exit": exit_worker,
    "shutdown": lambda: {},
}


def serve(output):
    for line in sys.stdin:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
        except ValueError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
            print(json.dumps(reply), file=output, flush=True)
            continue

        if (not isinstance(request, dict) or request.get("jsonrpc") != "2.0"
                or not isinstance(request.get("method"), str)):
            reply["error"] = {"code": -32600, "message": "Invalid request"}
            print(json.dumps(reply), file=output, flush=True)
            continue

        reply["id"] = request.get("id")
        method = request["method"]
        params = request.get("params", {})
        if method == "debug.garbage":
            print("garbage", file=output, flush=True)
            continue
        if method not in METHODS:
            reply["error"] = {"code": -32601, "message": f"Unknown method: {method}"}
        else:
            try:
                handler = METHODS[method]
                if isinstance(params, list):
                    reply["result"] = handler(*params)
                else:
                    reply["result"] = handler(**params)
            except TypeError as exc:
                reply["error"] = {"code": -32602, "message": str(exc)}
            except (Exception, SystemExit) as exc:
                reply["error"] = {"code": -32000, "message": str(exc)}

        if "id" in request:
            try:
                encoded = json.dumps(reply, allow_nan=False)
            except (TypeError, ValueError) as exc:
                reply.pop("result", None)
                reply["error"] = {"code": -32603, "message": str(exc)}
                encoded = json.dumps(reply)
            print(encoded, file=output, flush=True)
        if method == "shutdown" and "result" in reply:
            return


if __name__ == "__main__":
    # Reserve a private descriptor for replies. Native libraries and Manim's
    # logging handlers can write directly to fd 1, bypassing sys.stdout.
    with os.fdopen(os.dup(1), "w", encoding="utf-8") as protocol:
        os.dup2(2, 1)
        sys.stdout = sys.stderr
        serve(protocol)
