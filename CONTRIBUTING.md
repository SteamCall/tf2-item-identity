# Contributing

Create a clean Python 3.12+ environment and install `python -m pip install -e ".[dev]"`.
Use synthetic examples. Reproduce the problem with a failing test and document user-visible changes.

```sh
python -m pytest
ruff check .
ruff format --check .
python -m mypy src
python examples/quickstart.py
python benchmarks/codec.py
python -m build
python tools/check_dist.py
```

Run benchmarks on the same interpreter and machine. Report both unique and repeated inputs.
For a release, build from a clean checkout, install the resulting wheel in a fresh environment
and run the tests outside the source import path. Review the sdist and wheel contents, metadata
and hashes. A preview must keep its own version. Never replace an existing release.
Publishing requires separate maintainer approval and a protected Trusted Publisher environment.
The included CI workflow only tests and builds.
