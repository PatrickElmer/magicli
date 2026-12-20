# magiᴄʟɪ✨

```bash
magicli
```

automatically turns a file into a CLI by introspecting its functions.

- no boilerplate
- automatic help message
- type casting included
- supports sub-commands
- complete `pyproject.toml` setup
- ready for upload to `pypi`

Create a full CLI in only 2 lines of code:

```python
# hello.py
def hello(name, greeting="hello"):
    print(greeting, name)
```

calling `magicli` creates this CLI:

![hello world example](https://raw.githubusercontent.com/PatrickElmer/magicli/refs/heads/assets/img/hello.svg)

(animated terminal created with [clivio](https://patrickelmer.github.io/clivio))

Run `hello Ada` to use the default greeting or `hello Ada --greeting Hi` to
override it. Defaulted parameters that accept keywords must be supplied as
options. Positional-only parameters (before `/`) and `*args` stay positional.

## Quick start

### Install magicli

```
pip install magicli
```

### Setup your repository

Initialize repo

```bash
git init
```

Add version info (optional)

```bash
git tag 1.0.0
```

### Automatically create CLI

```bash
magicli
```

_Make sure the name of your CLI, the module name and the name of the function have the same name._

### Install your Python package

```bash
pip install .
```

or after uploading to `pypi`:

```bash
pip install <package_name>
```

## Advanced use

For unions, magicli tries each non-`None` type in order and keeps the original string if all conversions fail.

For values starting with `-`, use `--number=-1` when an option value starts with a hyphen.

### Short options

Use `typing.Annotated` to add short options alongside the usual long names.

```python
# hello.py
from typing import Annotated

def hello(name, times: Annotated[int, "-t"] = 1, loud: Annotated[bool, "-l"] = False):
    for _ in range(times):
        print(name.upper() if loud else name)
```

`hello Ada -t 2 -l` is equivalent to `hello Ada --times 2 --loud`.
You can specify multiple aliases, such as `Annotated[int, "-t", "-T"]`, and
combine them with docstring aliases like `-n, --times`. Positional arguments
stay positional.

### Using subcommands

```python
# hello.py
def hello(): ...

def world(times=1):
    for _ in range(times):
        print("hello world")
```

```bash
$ hello world --times 2
hello world
hello world
```

### Help message

By default, the docstring of the function will be displayed.

If no docstring is specified, a usage message is printed.

## Development

Run pytest with coverage report:

```bash
python3 -m pytest -s --cov=magicli --cov-branch --cov-report=term-missing
```
