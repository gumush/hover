"""Only control a dedicated Safari tab on the public reaction test."""

import json
import os
import re
import select
import subprocess
import sys
from pathlib import Path

for mode in sys.argv[1:]:
    if mode not in ("d1", "omni", "hybrid", "gemini"):
        raise ValueError("Unexpected mode")
    env = {"HOVER_DECISION_MODE": mode, "HOME": os.environ["HOME"]}
    if mode not in ("d1", "omni"):
        env["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]
    subprocess.run(
        [
            "osascript",
            "-e",
            """tell application "Safari"
activate
tell front window to set current tab to (make new tab with properties {URL:"https://humanbenchmark.com/tests/reactiontime"})
delay 2
end tell""",
        ],
        check=True,
    )
    rows = []

    def start(cmd, env=None):
        return subprocess.Popen(
            [cmd], text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env
        )

    with (
        start("src-rust/target/debug/reaction_decision", env) as model,
        start("evidence/rt") as ui,
    ):
        try:
            while True:
                if not select.select([ui.stdout], [], [], 12)[0]:
                    raise RuntimeError("AX timeout")
                cue = ui.stdout.readline().strip()
                print(mode, cue, flush=True)
                cmd = "click"
                if cue.startswith("Wait for green") or cue == "Click!":
                    print(
                        "Click!" if cue == "Click!" else "Wait for green",
                        file=model.stdin,
                        flush=True,
                    )
                    action, provider, ms = model.stdout.readline().split()
                    if cue == "Click!":
                        if action != "click":
                            raise RuntimeError("abstained")
                        rows.append(dict(provider=provider, ms=float(ms)))
                    else:
                        if action != "wait":
                            raise RuntimeError("premature")
                        cmd = "next"
                elif re.fullmatch("[0-9]+ ms", cue) and rows:
                    rows[-1]["display"] = int(cue.split()[0])
                    Path("evidence/rt-" + mode + ".json").write_text(json.dumps(rows))
                    if len(rows) == 4:
                        break
                elif cue in ("Statistics", "About the test", "") and ui.poll() is None:
                    cmd = "next"
                elif cue != "Reaction Time Test":
                    raise RuntimeError("Unexpected cue")
                print(cmd, file=ui.stdin, flush=True)
        finally:
            ui.terminate()
            model.terminate()
