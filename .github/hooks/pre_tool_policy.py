import json
import re
import sys

event = json.load(sys.stdin)

args = event.get("toolArgs", event.get("tool_input", {}))

if isinstance(args, str):
    args = json.loads(args)

command = args.get("command", "") if isinstance(args, dict) else ""

if re.match(r"^\s*git(?:\.exe)?\s+push(?:\s|$)", command, re.I):
    print(json.dumps({
        "permissionDecision": "deny",
        "permissionDecisionReason": "TestPilot policy: Direct agent-initiated git push is prohibited."
    }))