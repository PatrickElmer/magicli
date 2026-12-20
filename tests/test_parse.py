from typing import Annotated, Optional, Union

import pytest

from magicli import call


@pytest.mark.parametrize("option", ["-n", "-N", "-c", "--count"])
def test_annotated_aliases_combine_with_docstring(option):
    received = []

    def command(count: Annotated[int | None, "-n", "-N"] = None):
        """
        -n, --count
        -c, --count
        """
        received.append(count)

    call(command, [option, "3"])
    assert received == [3]


def test_annotated_parameters_keep_their_kind_and_type():
    received = []

    def command(
        number: Annotated[int, "description", 42],
        *,
        output: Annotated[str, "-o"],
        verbose: Annotated[bool, "-v"] = False,
    ):
        received.append((number, output, verbose))

    call(command, ["2", "-o", "file", "-v"])
    call(command, ["3", "--output", "other"])
    assert received == [(2, "file", True), (3, "other", False)]


def test_call_with_every_parameter_kind():
    received = []

    def command(
        pos,
        opt_pos=2,
        /,
        *rest: int,
        name,
        count=1,
        verbose=False,
        maybe=None,
        times: int = 3,
        **extra,
    ):
        """-t, --times"""
        received.append((pos, opt_pos, rest, name, count, verbose, maybe, times, extra))

    args = ["a", "5", "7", "8"]
    options = ["--name", "bob", "--count", "4", "--verbose", "--maybe", "-t", "9"]
    call(command, args + options)
    assert received == [("a", 5, (7, 8), "bob", 4, True, True, 9, {})]


def test_positional_or_keyword_before_var_positional():
    received = []

    def f(x, *rest):
        received.append((x, rest))

    call(f, ["1", "2", "3"])
    assert received == [("1", ("2", "3"))]


@pytest.mark.parametrize(
    ("annotation", "value", "expected"),
    [
        # Exercise both union implementations on Python < 3.14.
        (Optional[int], "3", 3),  # noqa: UP045
        (int | None, "3", 3),
        (int | float, "3", 3),
        (int | float, "3.5", 3.5),
        (int | float, "auto", "auto"),
        (int | None | bool | float, "3.5", 3.5),
        (int | bool, "false", False),
        (Union[int, float], "2.5", 2.5),  # noqa: UP007 - exercise typing.Union
        (float | int, "3", 3.0),
        (str | int, "3", "3"),
        (Union[int, str], "42", 42),  # noqa: UP007 - exercise typing.Union
        (int | str, "auto", "auto"),
        (int | None, "auto", "auto"),
        (None | int, "3", 3),
        (bool | str, "false", False),
        (bool | str, "auto", "auto"),
    ],
)
def test_union_tries_non_none_types_in_order(annotation, value, expected):
    received = []

    def command(arg, option=None):
        received.extend((arg, option))

    command.__annotations__ = {"arg": annotation, "option": annotation}
    call(command, [value, "--option", value])
    assert received == [expected, expected]
    assert all(type(item) is type(expected) for item in received)


def test_optional_bool_remains_a_flag():
    received = []

    def command(verbose: bool | None = None):
        received.append(verbose)

    call(command, [])
    call(command, ["--verbose"])
    assert received == [None, True]


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["--count=3"], (3, "out", False, False, True)),
        (["--dest="], (1, "", False, False, True)),
        (["--dest=-draft"], (1, "-draft", False, False, True)),
        (["--dry-run"], (1, "out", True, False, True)),
        (["--dry_run"], (1, "out", True, False, True)),
        (["-dfv"], (1, "out", True, True, False)),
        (["--verbose"], (1, "out", False, False, False)),
    ],
)
def test_option_syntax(argv, expected):
    received = []

    def command(count=1, dest="out", dry_run=False, force=False, verbose=True):
        """
        -d, --dry-run
        -f, --force
        -v, --verbose
        """
        received.append((count, dest, dry_run, force, verbose))

    call(command, argv)
    assert received == [expected]


@pytest.mark.parametrize("argv", [["--unknown"], ["--count"], ["--count=bad"]])
def test_invalid_options_exit_before_calling_command(argv):
    def command(count=1):
        pytest.fail(f"Unexpected call with {count=}")

    with pytest.raises(SystemExit) as error:
        call(command, argv)
    assert "usage:" in str(error.value)


@pytest.mark.parametrize(
    ("function", "argv"),
    [
        (lambda dry_run=False, target="default": None, ["True"]),
        (lambda name, greeting="hello": None, ["Ada", "Hi"]),
        (lambda x, *, k="d": None, ["1", "2"]),
        (lambda x="p", y="q": None, ["--x", "1", "2"]),
    ],
    ids=[
        "boolean_option",
        "defaulted_parameter",
        "keyword_only",
        "option_and_positional",
    ],
)
def test_unexpected_positional_argument(function, argv):
    with pytest.raises(SystemExit, match="unrecognized arguments"):
        call(function, argv)


def test_defaulted_options_before_varargs():
    received = []

    def job(dry_run=False, target="default", *files):
        received.append((dry_run, target, files))

    call(job, ["a", "b"])
    call(job, ["--dry-run", "--target", "production", "a"])
    assert received == [(False, "default", ("a", "b")), (True, "production", ("a",))]


def test_required_bool_flag():
    received = []

    def command(flag: bool):
        received.append(flag)

    with pytest.raises(SystemExit, match="required"):
        call(command, [])

    call(command, ["--flag"])
    assert received == [True]


@pytest.mark.parametrize(
    ("value", "expected"), [("true", True), ("False", False), ("1", True), ("0", False)]
)
def test_positional_only_bool(value, expected):
    received = []

    def command(flag: bool = False, /):
        received.append(flag)

    call(command, [value])
    assert received == [expected]
