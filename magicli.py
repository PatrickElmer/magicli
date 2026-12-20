"""
`magicli` generates command-line interfaces from Python modules
by introspecting its functions and automatically parsing command-
line arguments based on function signatures.
"""

import argparse
import ast
import importlib
import inspect
import re
import subprocess
import sys
import types
import typing
from functools import partial
from importlib import metadata
from pathlib import Path


def magicli():
    """Parses command-line arguments and calls the appropriate function."""
    name = Path(sys.argv[0]).name
    argv = sys.argv[1:]

    if name == "magicli":
        call(cli, argv, sys.modules[__name__])
        return

    module = load_module(name)

    if function := get_command(argv, module):
        call(function, argv[1:], module, name)
    elif inspect.isfunction(function := getattr(module, module.__name__, None)):
        call(function, argv, module)
    else:
        sys.exit(inspect.getdoc(module) or help_from_module(module) or 1)


def is_public_function(module, name):
    """
    Checks if `name` is a public function of the module. With `__all__`, only listed
    names are public. Without it, imported functions are excluded.
    """
    function = getattr(module, name, None)
    if not inspect.isfunction(function) or name.startswith("_"):
        return False
    if hasattr(module, "__all__"):
        return name in module.__all__
    return function.__module__ == module.__name__


def get_command(argv, module):
    """Returns the function named by `argv[0]` if it is a public command."""
    if argv and is_public_function(module, command := argv[0].replace("-", "_")):
        return getattr(module, command)
    return None


def call(function, argv, module=None, name=None):
    """
    Converts arguments to function parameters and calls the function.
    Exits with a help message if the arguments cannot be parsed.
    """
    docstring = inspect.getdoc(function) or ""
    parameters = inspect.signature(function, eval_str=True).parameters

    try:
        parser, options = build_parser(parameters, docstring)
    except argparse.ArgumentError as exc:
        sys.exit(str(exc))

    parser.prog = f"{name} {function.__name__}" if name else function.__name__
    if check_for_help_and_version(argv, parameters, docstring, module, options):
        print(help_from_parser(parser, module))
        sys.exit()

    parser.error = lambda message: sys.exit(
        f"{message}\n\n{docstring or help_from_parser(parser, module)}"
    )
    kwargs = vars(parser.parse_intermixed_args(argv))

    args = pop_positional_args(parameters, kwargs)
    function(*args, **kwargs)


def pop_positional_args(parameters, kwargs):
    """
    Removes the values of positional-only and `*args` parameters from `kwargs`
    and returns them as a list, since these cannot be passed by keyword.
    With `*args`, the parameters before it must be passed positionally too.
    """
    has_var_positional = any(p.kind is p.VAR_POSITIONAL for p in parameters.values())
    args = []
    for parameter in parameters.values():
        if parameter.kind is parameter.POSITIONAL_ONLY or (
            has_var_positional and parameter.kind is parameter.POSITIONAL_OR_KEYWORD
        ):
            args.append(kwargs.pop(parameter.name, parameter.default))
        elif parameter.kind is parameter.VAR_POSITIONAL:
            args.extend(kwargs.pop(parameter.name, []))
    return args


def build_parser(parameters, docstring):
    """Build a CLI parser with aliases from the docstring and Annotated metadata."""
    parser = argparse.ArgumentParser(
        add_help=False, allow_abbrev=False, argument_default=argparse.SUPPRESS
    )
    shorts = {}
    for short, long in re.findall(r"(?<![\w-])(-[^\s-]), --([\w-]+)", docstring):
        shorts.setdefault(long.replace("-", "_"), []).append(short)

    options = set()
    for p in parameters.values():
        if p.kind is not p.VAR_KEYWORD:
            action = add_argument(parser, p, shorts.get(p.name, ()))
            options.update(action.option_strings)
    return parser, options


def add_argument(parser, param, shorts):
    """Register one positional argument, option or flag."""
    if typing.get_origin(param.annotation) is typing.Annotated:
        annotation, *extras = typing.get_args(param.annotation)
        param = param.replace(annotation=annotation)
        aliases = [
            short
            for short in extras
            if isinstance(short, str) and len(short) == 2 and short.startswith("-")
        ]
        shorts = dict.fromkeys([*shorts, *aliases])

    name, kind = param.name, param.kind
    cast = get_type(param)
    required = param.default is param.empty
    flag = cast in (bool, type(None))
    if kind in (param.POSITIONAL_ONLY, param.VAR_POSITIONAL) or (
        kind is param.POSITIONAL_OR_KEYWORD and required and not flag
    ):
        nargs = None if required else "?"
        if kind is param.VAR_POSITIONAL:
            nargs = "*"
        return parser.add_argument(
            name, nargs=nargs, type=to_bool if cast is bool else cast
        )

    flags = [*shorts, "--" + name.replace("_", "-")]
    if "_" in name:
        flags.append("--" + name)
    opts = {"dest": name, "required": required}
    if flag:
        value = required or not param.default
        return parser.add_argument(*flags, action="store_const", const=value, **opts)
    return parser.add_argument(*flags, type=cast, **opts)


def get_type(parameter):
    """Infer the argument type from the annotation or default value."""
    annotation = parameter.annotation
    if annotation is parameter.empty:
        return str if parameter.default is parameter.empty else type(parameter.default)
    if typing.get_origin(annotation) not in (typing.Union, types.UnionType):
        return annotation

    casts = [t for t in typing.get_args(annotation) if t is not type(None)]
    if casts[0] is str or casts == [bool]:
        return casts[0]
    return partial(convert_union, casts)


def convert_union(casts, value):
    """Return the first successful conversion or the original string."""
    for cast in casts:
        try:
            return to_bool(value) if cast is bool else cast(value)
        except (ValueError, TypeError, argparse.ArgumentTypeError):
            continue
    return value


def to_bool(value):
    """Converts a command-line value like `true` or `0` to bool."""
    lowered = value.lower()
    if lowered in ("true", "1"):
        return True
    if lowered in ("false", "0"):
        return False
    raise argparse.ArgumentTypeError(f"invalid bool value: {value!r}")


def check_for_help_and_version(argv, parameters, docstring, module, options):
    """Handle custom help and version requests, returning True for generated help."""
    if not module or len(argv) != 1:
        return False
    arg = argv[0]
    if arg == "-h" and arg in options:
        return False
    if arg in ("--help", "-h") and "help" not in parameters:
        if not docstring:
            return True
        print(docstring)
        sys.exit()
    if "version" not in parameters and is_version_option(arg, docstring):
        print(get_version(module))
        sys.exit()
    return False


def is_version_option(arg, docstring):
    """Check whether the docstring declares the requested version option."""
    if arg == "--version":
        return arg in docstring
    return arg in ("-v", "-V") and f"{arg}, --version" in docstring


def help_from_parser(parser, module=None):
    """Format the parser's usage and any commands exposed by the module."""
    # Keep the usage heading on its own line.
    blocks = [parser.format_usage().rstrip().split(maxsplit=1)]
    if module and (commands := get_commands(module)):
        blocks[0].append(f"{module.__name__} <command>")
        blocks.append(["commands:", *commands])
    return format_blocks(blocks)


def help_from_module(module):
    """
    Generates a help message for a module and lists available commands.
    Lists all public functions that are not excluded in `__all__`.
    """
    version = get_version(module)
    blocks = [[f"{module.__name__} {version}"]] if version else []
    if commands := get_commands(module):
        blocks.append(["usage:", f"{module.__name__} command"])
        blocks.append(["commands:", *commands])
    return format_blocks(blocks)


def format_blocks(blocks, sep="\n  "):
    """Formats blocks of text with proper indentation."""
    return "\n\n".join(sep.join(block) for block in blocks)


def load_module(name):
    """Load module from name"""
    try:
        return importlib.import_module(name.replace("-", "_"))
    except ModuleNotFoundError:
        sys.exit(f"{name}: command not found")


def get_commands(module):
    """Returns list of public commands that are not excluded by `__all__`."""
    return [
        name
        for name in dir(module)
        if name != module.__name__ and is_public_function(module, name)
    ]


def get_version(module):
    """Returns the version of a module from its metadata or `__version__` attribute."""
    try:
        return metadata.version(module.__name__)
    except metadata.PackageNotFoundError:
        return getattr(module, "__version__", None)


def get_project_name():
    """Detect project name from project structure."""
    single_file_layout = [path.stem for path in Path().glob("*.py")]
    flat_layout = [
        path.parent.name
        for path in Path().glob("*/__init__.py")
        if path.parent.name != "tests"
    ]
    src_layout = [path.parent.name for path in Path().glob("src/*/__init__.py")]

    if len(names := single_file_layout + flat_layout + src_layout) == 1:
        return names[0]

    if name := input("CLI name: "):
        return name

    sys.exit(1)


def get_output(command):
    """Return the stdout of a command (list of arguments) or None on failure."""
    try:
        output = subprocess.run(
            command, capture_output=True, text=True, check=False
        ).stdout
    except OSError:
        return None
    return output.removesuffix("\n") or None


def get_homepage(remote=None):
    """Return a homepage url from a git remote url."""
    remote = remote or get_output(["git", "remote", "get-url", "origin"])

    if not remote:
        return None

    start = max(remote.find("@") + 1, remote.find("://") + 3 if "://" in remote else 0)
    end = min({*map(remote.find, "?#"), len(remote)} - {-1})
    url = remote[start:end].rstrip("/").removesuffix(".git")

    if remote.startswith("http"):
        return "https://" + url

    host, _, path = url.partition("/" if "://" in remote else ":")
    return f"https://{host.partition(':')[0]}/{path.lstrip('/')}"


def get_description(name):
    """Return the first paragraph of a module's docstring if available."""
    for path in (
        Path(f"{name}.py"),
        Path(name, "__init__.py"),
        Path("src", name, "__init__.py"),
    ):
        if path.is_file():
            try:
                tree = ast.parse(path.read_bytes())
            except (SyntaxError, ValueError):
                return None
            doc = ast.get_docstring(tree) or ""
            return " ".join(doc.partition("\n\n")[0].split()) or None
    return None


def get_license_expression(content):
    """Returns the license expression used in pyproject.toml."""
    return {
        "Apache License": "Apache-2.0",
        "BSD 2-Clause License": "BSD-2-Clause",
        "BSD 3-Clause License": "BSD-3-Clause",
        "GNU AFFERO GENERAL PUBLIC LICENSE": "AGPL-3.0-or-later",
        "GNU GENERAL PUBLIC LICENSE": "GPL-3.0-or-later",
        "GNU LESSER GENERAL PUBLIC LICENSE": "LGPL-3.0-or-later",
        "MIT License": "MIT",
        "Mozilla Public License Version 2.0": "MPL-2.0",
        "Public domain statement": "Unlicense",
    }.get(content.partition("\n")[0].strip())


def detect_path(glob, extensions):
    """Returns only a single path of a glob if it ends with one of the provided extensions."""
    paths = [path for path in Path().glob(glob) if path.suffix in extensions]
    return paths[0] if len(paths) == 1 else None


def info(message):
    """Print a status message for the user to stderr."""
    print(message, file=sys.stderr)


def cli(name="", author="", email="", description="", homepage=""):
    """
    magiCLI✨

    Generates a "pyproject.toml" configuration file for a module and sets up the project script.
    The CLI name must be the same as the module name.

    usage:
      magicli [option]

    options:
      --name
      --author
      --email
      --description
      --homepage
      -v, --version
    """
    pyproject = Path("pyproject.toml")
    if (
        pyproject.exists()
        and input("Overwrite existing pyproject.toml? (yN) ").strip().lower() != "y"
    ):
        sys.exit(1)

    name = name or get_project_name()

    if Path(".git").exists():
        author = author or get_output(["git", "config", "--get", "user.name"])
        email = email or get_output(["git", "config", "--get", "user.email"])
        if not get_output(["git", "tag"]):
            info("Specify the version with `git tag`")
    else:
        info("Not a git repo. Run `git init`")

    authors = [f'{k}="{v}"' for k, v in {"name": author, "email": email}.items() if v]

    project = [
        "[project]",
        f'name = "{name}"',
        'dynamic = ["version"]',
        'dependencies = ["magicli<3"]',
    ]

    if authors:
        project.append(f"authors = [{{{', '.join(authors)}}}]")

    if readme := detect_path("README*", {".md", ".rst", ".txt"}):
        project.append(f'readme = "{readme.name}"')

    if license_file := detect_path("LICENSE*", {"", ".txt"}):
        license_content = license_file.read_text(encoding="utf-8")
        if license_expression := get_license_expression(license_content):
            project.append(f'license = "{license_expression}"')
        else:
            info(f"Unknown license: {license_file.name}")
        project.append(f'license-files = ["{license_file.name}"]')

    if description or (description := get_description(name)):
        project.append(f'description = "{description}"')

    blocks = [project, ["[project.scripts]", f'{name} = "magicli:magicli"']]

    if homepage or (homepage := get_homepage()):
        blocks.append(["[project.urls]", f'Home = "{homepage}"'])

    blocks.append(
        [
            "[build-system]",
            'requires = ["setuptools>=80", "setuptools-scm[simple]>=8"]',
            'build-backend = "setuptools.build_meta"',
        ]
    )

    pyproject.write_text(format_blocks(blocks, sep="\n") + "\n", encoding="utf-8")
    info("Created pyproject.toml ✨")
