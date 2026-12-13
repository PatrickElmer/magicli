from inspect import Parameter
from typing import Optional, Union

import pytest

from magicli import call, get_type

PK = Parameter.POSITIONAL_OR_KEYWORD


def test_get_type():
    assert get_type(Parameter("a", PK, annotation=int)) is int
    assert get_type(Parameter("b", PK, default=1)) is int
    assert get_type(Parameter("c", PK)) is str


def test_call_with_every_parameter_kind():
    """Covers every parameter kind, so `parser`, `parsed`, `kwargs` and `args` in `call` are all populated."""
    received = {}

    def everything(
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
        received.update(
            pos=pos,
            opt_pos=opt_pos,
            rest=rest,
            name=name,
            count=count,
            verbose=verbose,
            maybe=maybe,
            times=times,
            extra=extra,
        )

    argv = [
        "a",
        "5",
        "7",
        "8",
        "--name",
        "bob",
        "--count",
        "4",
        "--verbose",
        "--maybe",
        "-t",
        "9",
    ]
    call(everything, argv)

    assert received == {
        "pos": "a",
        "opt_pos": 5,
        "rest": (7, 8),
        "name": "bob",
        "count": 4,
        "verbose": True,
        "maybe": True,
        "times": 9,
        "extra": {},
    }


def test_positional_or_keyword_before_var_positional():
    received = []

    def f(x, *rest):
        received.append((x, rest))

    call(f, ["1", "2", "3"])
    assert received == [("1", ("2", "3"))]


# Optional[int] and int | None are different types before Python 3.14
@pytest.mark.parametrize(
    "annotation",
    [Optional[int], int | None],  # noqa: UP045
    ids=["Optional", "union"],
)
def test_optional_annotation(annotation):
    received = []

    def f(n=None):
        received.append(n)

    f.__annotations__["n"] = annotation
    call(f, ["--n", "3"])
    assert received == [3]


@pytest.mark.parametrize(
    ("annotation", "value", "expected"),
    [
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


def test_positional_bool_does_not_shift_into_target():
    def job(dry_run=False, target="default"):
        pytest.fail(f"Unexpected call with {dry_run=}, {target=}")

    with pytest.raises(SystemExit):
        call(job, ["True"])


def test_defaulted_parameter_requires_an_option():
    def greet(name, greeting="hello"):
        pytest.fail(f"Unexpected call with {name=}, {greeting=}")

    with pytest.raises(SystemExit):
        call(greet, ["Ada", "Hi"])


def test_defaulted_options_before_varargs():
    received = []

    def job(dry_run=False, target="default", *files):
        received.append((dry_run, target, files))

    call(job, ["a", "b"])
    call(job, ["--dry-run", "--target", "production", "a"])
    assert received == [(False, "default", ("a", "b")), (True, "production", ("a",))]


def test_required_bool_missing_exits_with_help():
    def f(flag: bool): ...

    with pytest.raises(SystemExit):
        call(f, [])


def test_required_bool_flag_is_true():
    received = []

    def f(flag: bool):
        received.append(flag)

    call(f, ["--flag"])
    assert received == [True]


def test_keyword_only_rejects_positional_value():
    def f(x, *, k="d"): ...

    with pytest.raises(SystemExit, match="unrecognized arguments: 2"):
        call(f, ["1", "2"])


def test_option_and_positional_for_same_parameter_is_an_error():
    def f(x="p", y="q"): ...

    with pytest.raises(SystemExit):
        call(f, ["--x", "1", "2"])


def test_positional_only_bool_false():
    received = []

    def f(x: bool = False, /):
        received.append(x)

    call(f, ["False"])
    assert received == [False]
