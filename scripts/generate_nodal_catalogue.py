"""Turn the plugin's own tool list into civil3d/nodal_tools.json (run by plugin-build/catalogue.ps1).

Adds the source module of each tool (it decides the tool's prefix) and leaves out the tools the plugin keeps off.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
#: NodalHost.Unguarded: they run unchecked code, and c3d_code_execute / c3d_lisp_run / c3d_doc_run_command do the same.
LEFT_OUT = {"run_csharp", "run_lisp", "send_command"}


def main() -> int:
    listed = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))["result"]
    if listed["load_failures"]:
        print("Modules that did not load:", listed["load_failures"])
        return 1
    module_of: dict[str, str] = {}
    for source in sorted((ROOT / "civil3d-plugin" / "Nodal" / "Addin" / "Tools").rglob("*.cs")):
        text = source.read_text(encoding="utf-8-sig")
        for name in re.findall(r'"([a-z0-9_]+)"', text) if "static void Register()" in text else ():
            module_of.setdefault(name, source.stem)
    tools = []
    for tool in sorted(listed["tools"], key=lambda t: t["name"]):
        if tool["name"] in LEFT_OUT:
            continue
        if tool["name"] not in module_of:
            print("No source module found for", tool["name"])
            return 1
        row = {
            "name": tool["name"],
            "module": module_of[tool["name"]],
            "mutating": tool["mutating"],
        }
        row |= {"undo": tool["undo"], "description": tool["description"]}
        if tool["schema"]:
            row["schema"] = tool["schema"]
        tools.append(row)
    out = ROOT / "civil3d" / "nodal_tools.json"
    out.write_text(
        json.dumps(tools, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"{out.name}: {len(tools)} tools")
    return 0


if __name__ == "__main__":
    sys.exit(main())
