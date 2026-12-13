from unittest.mock import patch

import pytest

import magicli
from magicli import help_from_module


def f1(arg, kwarg=1): ...


def test_main_usage(fake_module, run):
    def magicli_testmod(arg, kwarg=1): ...

    module = fake_module(magicli_testmod)
    expected = f"usage: {module.__name__} [--kwarg KWARG] arg"
    assert run("--help").out.split() == expected.split()


def test_subcommand_usage(fake_module, run):
    module = fake_module(f1)
    expected = f"usage: {module.__name__} f1 [--kwarg KWARG] arg"
    assert expected in " ".join(run("f1", "--help").out.split())


def test_usage_for_flags_and_positional_parameters(fake_module, run):
    def magicli_testmod(
        src, dest=".", /, *files, force: bool, dry_run=False, **extra
    ): ...

    module = fake_module(magicli_testmod)
    expected = f"usage: {module.__name__} --force [--dry-run] src [dest] [files ...]"
    assert run("--help").out.split() == expected.split()


def test_keyword_only_usage_matches_parse_error(fake_module, run):
    def command(*, count: int):
        print(count)

    module = fake_module(command)
    usage = f"usage: {module.__name__} command --count COUNT"
    assert usage in " ".join(run("command", "--help").out.split())
    assert usage in " ".join(run("command", "3").code.split())
    assert run("command", "--count", "3").out == "3\n"


def test_custom_help_takes_precedence(module, run):
    assert run("command", "--help").out == "-v, --version\n"


@pytest.mark.parametrize("argv", [("--help",), ("--count", "bad")])
def test_usage_reuses_signature_and_parser(fake_module, run, argv):
    def command(src, count=1): ...

    fake_module(command)
    with (
        patch("magicli.build_parser", wraps=magicli.build_parser) as build,
        patch(
            "magicli.inspect.signature", wraps=magicli.inspect.signature
        ) as signature,
    ):
        result = run("command", *argv)
    assert "command [--count COUNT] src" in " ".join(
        (result.out or result.code).split()
    )
    build.assert_called_once()
    signature.assert_called_once_with(command, eval_str=True)


USAGE = "usage:\n  {name} command\n\ncommands:\n  command"


@pytest.mark.parametrize(
    ("version", "commands", "expected"),
    [
        (None, {"command": f1}, USAGE),
        ("0.1.2", {"command": f1}, "{name} 0.1.2\n\n" + USAGE),
        ("0.1.2", {}, "{name} 0.1.2"),
        (None, {}, ""),
    ],
    ids=["commands", "commands_and_version", "version_only", "empty"],
)
def test_help_from_module(fake_module, version, commands, expected):
    module = fake_module(version=version, **commands)
    assert help_from_module(module) == expected.format(name=module.__name__)


def test_help_message_for_unknown_command(fake_module, run):
    def magicli_testmod(): ...
    def command(): ...
    def command_2(): ...

    module = fake_module(magicli_testmod, command, command_2)
    assert (
        run("unknown_command").code
        == f"""\
unrecognized arguments: unknown_command

usage:
  {module.__name__}
  {module.__name__} <command>

commands:
  command
  command_2\
"""
    )


def test_help_kwarg_displays_help_message(module, run, monkeypatch):
    monkeypatch.setattr(module.magicli_testmod, "__doc__", None)
    assert (
        run("--help").out
        == f"""\
usage:
  {module.__name__}
  {module.__name__} <command>

commands:
  command
"""
    )


@pytest.mark.parametrize("argv", [("--version",), ("-V",), ("command", "-v")])
def test_version(fake_module, module_functions, run, argv):
    fake_module(*module_functions, version="1.2.3")
    result = run(*argv)
    assert result.code is None
    assert result.out == "1.2.3\n"


def test_version_flag_not_in_docstring(fake_module, module_functions, run):
    fake_module(*module_functions, version="1.2.3")
    assert run("-v").code.startswith("unrecognized arguments: -v")


@pytest.mark.parametrize(
    ("option", "expected"),
    [("--help", "True False"), ("--version", "False True"), ("-v", "False True")],
)
def test_explicit_parameters_override_builtin_options(
    fake_module, run, option, expected
):
    def command(help=False, version=False):
        """-v, --version"""
        print(help, version)

    fake_module(command, version="1.2.3")
    assert run("command", option).out.strip() == expected
