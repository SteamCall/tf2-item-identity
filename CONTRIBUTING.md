# Contributing

Create a clean Python 3.12+ environment and install `python -m pip install -e ".[dev]"`.
Use synthetic examples. Reproduce the problem with a failing test and document user-visible changes.

```sh
python -m pytest --cov=steamcall_tf2_identity --cov-branch
ruff check .
ruff format --check .
python -m mypy src
python examples/quickstart.py
python benchmarks/codec.py
python -m build
python tools/check_dist.py
python -m twine check --strict dist/*
```

Run benchmarks on the same interpreter and machine. Report the workload composition, cache
size, memory sample, batch percentile and both unique and repeated inputs.

## Candidate checklist

1. Use a new candidate number for package changes. Review the changelog, public exports,
   wire vectors, compatibility notes and synthetic fixtures.
2. Verify SteamCall package ownership, review commit attribution and scan source and distributions. Review the
   archive contents, Python requirements, MIT license, dependency metadata and hashes.
3. Build from a clean source revision. Run `python -m build` to build the sdist and a wheel
   from that sdist. Install the wheel with `--no-deps` in a fresh environment and run the test
   suite using `python -I -m pytest`. Verify that the import resolves to the installed package.
4. Verify CI for the exact revision on stable Python 3.12, 3.13 and 3.14. Share the wheel with
   the source revision and SHA-256 digest.

A future publishing workflow requires separate approval. Use a protected release environment
with reviewed tags, validated distribution inputs and PyPI Trusted Publishing via OIDC.
Grant identity-token permissions only to the gated publish job. The included workflow builds
and tests candidates.
