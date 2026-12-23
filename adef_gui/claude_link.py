"""Hands a kept result to Claude: writes the question and opens a new chat in Claude Desktop with it. Standard library only.

Claude reads the result itself, through the accepted MCP server. The question holds the resultId and nothing of the file, not
even its name, because a name or path can hold a VIN or a person's name. Nothing is sent: the user presses Enter in Claude.
The link is documented at https://support.claude.com/en/articles/14729294-open-claude-desktop-with-a-link
"""
from __future__ import annotations

import json
import os
import pathlib
import urllib.parse

LINK = "claude://claude.ai/new"
LONGEST_LINK = 2000                                              # Windows may cut a longer one

TOPICS = {
    "Overview": "Explain what this file is, what was extracted, and the settings and tables that matter most to a tuner.",
    "What is missing or uncertain": "Explain what was not extracted, which identities are not proven, which values were not checked, and what each warning and limitation means in practice.",
    "Limits and protections": "Find the engine speed, vehicle speed, boost, temperature and torque limits and the engine protection settings, as far as this file has them. Show their values and units.",
    "Fuel and ignition": "Find the main fuel, lambda and ignition tables, as far as this file has them. Show the most important ones with their axes and units and describe what they do.",
}
COMPARE = "Compare these results: what they have in common and which settings and tables differ. Say where a comparison is not possible because the formats or item ids differ."


def prompt(summaries, topic) -> str:
    """`topic` is a key of TOPICS, or the user's own question."""
    lines = ["Use the ADEF tools to analyze %s that ADEF has already extracted on this computer." % ("this calibration" if len(summaries) == 1 else "these %d calibrations" % len(summaries)), ""]
    lines += ["- resultId %s (%s %s, %d items)" % (s["resultId"], s["adapter"], s["adapterVersion"], s["itemCount"]) for s in summaries]
    lines += ["", "Do not extract the file again. Start with get_result_summary, then use list_items and get_item.", ""]
    if len(summaries) > 1:
        lines.append(COMPARE)
    if len(summaries) == 1 or topic != "Overview":
        lines.append(TOPICS.get(topic, topic.strip()).replace("this file", "each file" if len(summaries) > 1 else "this file"))
    lines += ["", "Give the item ids you use. Keep the identity of a setting apart from the check of its value, and do not call a value confirmed unless ADEF says so."]
    if any("identity_class" in s["notStatedByThisAdapter"] or "value_verification" in s["notStatedByThisAdapter"] for s in summaries):
        lines.append("Where ADEF does not state an identity or verification class, say so.")
    return "\n".join(lines)


def link(text):
    """The link that opens a new chat with the text in it, or None if it would be too long."""
    whole = LINK + "?" + urllib.parse.urlencode({"q": text}, quote_via=urllib.parse.quote)
    return whole if len(whole) <= LONGEST_LINK else None


def config_files():
    """Where Claude Desktop keeps its settings: installed by its own installer, or as a Windows app package."""
    yield pathlib.Path(os.environ.get("APPDATA", ""), "Claude", "claude_desktop_config.json")
    yield from pathlib.Path(os.environ.get("LOCALAPPDATA", ""), "Packages").glob("Claude_*/LocalCache/Roaming/Claude/claude_desktop_config.json")


def connection(config, files=None) -> str:
    """Whether Claude Desktop is set up with the ADEF server and these very settings: connected, other-settings or not-set-up.
    Only read. It does not tell whether Claude is running."""
    state = "not-set-up"
    for file in config_files() if files is None else files:
        try:
            servers = json.loads(pathlib.Path(file).read_text(encoding="utf-8-sig")).get("mcpServers", {}).values()
        except (OSError, ValueError, AttributeError):
            continue
        for s in servers:
            args = s.get("args") if isinstance(s, dict) else None
            if not isinstance(args, list) or not any(str(a).replace("\\", "/").endswith("adef_mcp/server.py") for a in args):
                continue
            state = "other-settings"
            used = args[args.index("--config") + 1] if "--config" in args[:-1] else ""
            if used and os.path.normcase(os.path.realpath(used)) == os.path.normcase(os.path.realpath(config)):
                return "connected"
    return state
