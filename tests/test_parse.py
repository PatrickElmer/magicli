from inspect import Parameter
from typing import Optional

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
