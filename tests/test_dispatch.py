from typing import Annotated

import pytest


@pytest.mark.parametrize(
    ("argv", "out"),
    [((), "main\n"), (("command",), "command\n")],
    ids=["main_function", "command"],
)
def test_function_called(module, run, argv, out):
    assert run(*argv).out == out


def test_unknown_short_option(module, run):
    assert run("-ab").code.startswith("unrecognized arguments: -ab")


def test_module_without_functions(fake_module, run):
    fake_module(doc="docstring")
    assert run().code == "docstring"


@pytest.mark.parametrize(
    "name", ["magicli_nonexistent_module", "magicli-nonexistent-module"]
)
def test_module_not_found(run, name):
    assert run(prog=name).code == f"{name}: command not found"


def test_imported_function_is_not_a_command_without_all(fake_module, run):
    def own():
        print("own")

    def imported():
        print("imported")

    module = fake_module(own, imported, all_=False)
    own.__module__ = module.__name__
    assert run("own").out == "own\n"
    assert run("imported").code == (
        f"usage:\n  {module.__name__} command\n\ncommands:\n  own"
    )


def test_short_option_h_from_docstring(fake_module, run):
    def serve(host=False):
        """-h, --host"""
        print(host)

    fake_module(serve)
    assert run("serve", "-h").out == "True\n"


def test_short_option_h_from_annotated(fake_module, run):
    def serve(host: Annotated[bool, "-h"] = False):
        print(host)

    fake_module(serve)
    assert run("serve", "-h").out == "True\n"
    assert "-h" in run("serve", "--help").out


def test_conflicting_short_options_exit_with_error(fake_module, run):
    def command(one=False, two=False):
        """
        -a, --one
        -a, --two
        """
        pytest.fail("A command with conflicting options should not run")

    fake_module(command)
    error = run("command").code
    assert "conflicting option" in error
    assert "-a" in error


@pytest.mark.parametrize("doc", ["-h, --help", "-h, --target"])
def test_unregistered_h_shows_help(fake_module, run, doc):
    def command(target):
        pytest.fail("Help should exit before calling the command")

    command.__doc__ = doc
    fake_module(command)
    result = run("command", "-h")
    assert result.code is None
    assert result.out == doc + "\n"


@pytest.mark.parametrize("alias", ["-v", "-V", "-?"])
def test_multiple_short_aliases(fake_module, run, alias):
    def command(verbose=False):
        """
        -v, --verbose
        -V, --verbose
        -?, --verbose
        """
        print(verbose)

    fake_module(command)
    assert run("command", alias).out == "True\n"
