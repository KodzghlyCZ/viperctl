import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viperctl.cli import build_parser  # noqa: E402


class CliTests(unittest.TestCase):
    def test_parser_has_settings_and_keymap_commands(self):
        parser = build_parser()
        commands = parser._subparsers._group_actions[0].choices
        for name in (
            "status",
            "set",
            "palm",
            "game",
            "winlock",
            "rate",
            "response",
            "keymap",
            "macro",
            "backup",
            "restore",
            "reset",
        ):
            self.assertIn(name, commands)


if __name__ == "__main__":
    unittest.main()
