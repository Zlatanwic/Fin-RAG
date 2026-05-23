import argparse
import unittest
from unittest.mock import patch

import cli


class CliParserTests(unittest.TestCase):
    def test_known_commands_parse(self):
        parser = cli.build_parser()
        for command in ("parse", "index", "batch", "check", "chat"):
            self.assertEqual(parser.parse_args([command]).command, command)

    def test_query_captures_question(self):
        parser = cli.build_parser()
        args = parser.parse_args(["query", "什么是净资产收益率"])
        self.assertEqual(args.command, "query")
        self.assertEqual(args.question, "什么是净资产收益率")

    def test_query_requires_question(self):
        parser = cli.build_parser()
        with self.assertRaises(SystemExit):
            parser.parse_args(["query"])

    def test_missing_command_exits(self):
        parser = cli.build_parser()
        with self.assertRaises(SystemExit):
            parser.parse_args([])


class CliDispatchTests(unittest.TestCase):
    def test_main_dispatches_to_handler_and_returns_code(self):
        captured: dict[str, argparse.Namespace] = {}

        def fake_handler(args: argparse.Namespace) -> int:
            captured["args"] = args
            return 7

        with patch.dict(cli._COMMANDS, {"check": fake_handler}):
            exit_code = cli.main(["check"])

        self.assertEqual(exit_code, 7)
        self.assertEqual(captured["args"].command, "check")


if __name__ == "__main__":
    unittest.main()
