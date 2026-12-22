"""Inspect release payloads without installing them."""

import hashlib
import re
import tarfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path, PurePosixPath


def check(name: str, data: bytes) -> None:
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name:
        raise ValueError(f"Unsafe archive path {name}")
    if re.search(
        rb"(?i)(?:\b[a-z]:[\\/]|[/]home[/]|[/]users[/]|-----BEGIN [A-Z ]*PRIVATE KEY|7656119[0-9]{10}|(?:gh[pousr]_|github_pat_)[A-Za-z0-9]{20,})",
        data,
    ):
        raise ValueError(f"Review private path or credential in {name}")
    data.decode("utf8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def main() -> None:
    project = tomllib.loads(Path("pyproject.toml").read_text("utf8"))["project"]
    version = project["version"]
    package = "steamcall_tf2_identity"
    base = f"{package}-{version}"
    wheel = Path("dist") / f"{base}-py3-none-any.whl"
    sdist = Path("dist") / f"{base}.tar.gz"
    info = f"{base}.dist-info"
    sources = {
        file.relative_to("src").as_posix(): file.read_bytes()
        for file in (Path("src") / package).rglob("*.py")
    }
    sources[f"{package}/py.typed"] = (Path("src") / package / "py.typed").read_bytes()
    with zipfile.ZipFile(wheel) as z:
        names = z.namelist()
        metadata = {
            f"{info}/{field}" for field in ("METADATA", "WHEEL", "RECORD", "licenses/LICENSE")
        }
        expected = set(sources) | metadata
        require(len(names) == len(set(names)), "Duplicate wheel member")
        require(set(names) - {f"{info}/top_level.txt"} == expected, "Unexpected wheel inventory")
        for name in names:
            data = z.read(name)
            check(name, data)
            if name in sources:
                require(sources[name] == data, f"Source mismatch in {name}")
        require(
            z.read(f"{info}/licenses/LICENSE") == Path("LICENSE").read_bytes(), "License mismatch"
        )
        msg = BytesParser().parsebytes(z.read(f"{info}/METADATA"))
        require(
            msg["Name"] == project["name"] and msg["Version"] == version, "Invalid release identity"
        )
        require(msg["License-Expression"] == "MIT", "Invalid license")
        require(msg["Author"] == "SteamCall" and not msg["Author-email"], "Check author")
        require(
            all("extra ==" in dep for dep in msg.get_all("Requires-Dist", [])), "Runtime dependency"
        )

    files = {
        "LICENSE",
        "MANIFEST.in",
        "README.md",
        "CONTRIBUTING.md",
        "CHANGELOG.md",
        "SECURITY.md",
        "pyproject.toml",
        "tools/check_dist.py",
        "spec/vectors.json",
    }
    for pattern in ("docs/*.md", "examples/*.py", "benchmarks/*.py", "tests/**/*.py"):
        files.update(p.as_posix() for p in Path().glob(pattern))
    files.update(f"src/{name}" for name in sources)
    generated = {"PKG-INFO", "setup.cfg"} | {
        f"src/{package}.egg-info/{name}"
        for name in (
            "PKG-INFO",
            "SOURCES.txt",
            "dependency_links.txt",
            "requires.txt",
            "top_level.txt",
        )
    }
    seen: set[str] = set()
    with tarfile.open(sdist) as t:
        for member in t:
            check(member.name, b"")
            if member.isdir():
                continue
            require(member.isfile() and member.name.startswith(base + "/"), "Unsafe sdist member")
            relative = member.name[len(base) + 1 :]
            require(
                relative not in seen and relative in files | generated,
                f"Unexpected member {relative}",
            )
            seen.add(relative)
            stream = t.extractfile(member)
            if stream is None:
                raise ValueError("Missing member data")
            data = stream.read()
            check(member.name, data)
            if relative in files:
                require(Path(relative).read_bytes() == data, f"Source mismatch in {relative}")
    require(files <= seen, f"Missing from source distribution: {sorted(files - seen)}")
    for path in (wheel, sdist):
        print(path.name, hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
