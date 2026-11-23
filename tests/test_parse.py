from inspect import Parameter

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
