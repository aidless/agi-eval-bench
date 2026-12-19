"""CLI/README flag consistency test (offline, no network).

Every long flag shown in the CLI command examples must be accepted by the
argparse parser, and every parser long flag must have a README example. The
test parses the real parser rather than hard-coding an expected flag set;
documentation gaps are fixed in README only, CLI behavior does not change.
Non-CLI flags used by pytest, ruff or docker in other README blocks are not
considered.
"""

from __future__ import annotations

import re
from pathlib import Path

from evaluators.cli import build_parser

ROOT = Path(__file__).resolve().parent.parent
README_PATH = ROOT / "README.md"
FLAG_RE = re.compile(r"--[a-z][a-z0-9-]*")
FENCE_RE = re.compile(r"```(?:bash)?\n(.*?)```", re.DOTALL)


def _parser_long_flags() -> set[str]:
    parser = build_parser()
    return {
        option
        for option in parser._option_string_actions
        if option.startswith("--") and option != "--help"
    }


def _readme_cli_flags() -> set[str]:
    text = README_PATH.read_text(encoding="utf-8")
    cli_blocks = [block for block in FENCE_RE.findall(text) if "evaluators.cli" in block]
    flags: set[str] = set()
    for block in cli_blocks:
        # Ignore comment lines: they mention pytest/ruff/docker flags, not CLI args.
        code_lines = [line for line in block.splitlines() if not line.lstrip().startswith("#")]
        flags.update(FLAG_RE.findall("\n".join(code_lines)))
    return flags


def test_readme_flags_match_cli_parser() -> None:
    readme_flags = _readme_cli_flags()
    parser_flags = _parser_long_flags()

    # README CLI flags must all be defined by the parser.
    assert readme_flags <= parser_flags
    # Parser flags must all have a README CLI example (documentation parity).
    assert parser_flags <= readme_flags
