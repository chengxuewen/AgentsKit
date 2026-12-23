"""Setuptools build hook: embed packs/ and templates/ as package resources (ADR-0012).

Metadata mirrors pyproject.toml (PEP 621); keeping explicit setup() arguments also
supports older local setuptools versions used with --no-build-isolation.
"""

from __future__ import annotations

import os
import shutil
import sys

from setuptools import find_packages, setup
from setuptools.command.build_py import build_py as _build_py

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agents_kit import __version__, resources  # noqa: E402


def _read_readme():
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
        return handle.read()


class build_py(_build_py):
    def _copy_assets(self):
        dest_root = os.path.join(self.build_lib, "agents_kit", "_assets")
        if os.path.isdir(dest_root):
            shutil.rmtree(dest_root)
        for top in ("packs", "templates"):
            if not os.path.isdir(os.path.join(ROOT, top)):
                raise RuntimeError("missing asset directory: %s" % os.path.join(ROOT, top))
        for rel, full in resources.iter_asset_files(ROOT):
            out = os.path.join(dest_root, *rel.split("/"))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copy2(full, out)

    def run(self):
        super().run()
        self._copy_assets()

    def get_outputs(self, include_bytecode=1):
        outputs = list(super().get_outputs(include_bytecode))
        dest_root = os.path.join(self.build_lib, "agents_kit", "_assets")
        for dirpath, _, filenames in os.walk(dest_root):
            for name in sorted(filenames):
                outputs.append(os.path.join(dirpath, name))
        return outputs


setup(
    name="agents-kit",
    version=__version__,
    description="Repo-local agent governance single-source toolkit: render and validate .agents/ configs",
    long_description=_read_readme(),
    long_description_content_type="text/markdown",
    python_requires=">=3.8",
    license="MIT",
    license_files=["LICENSE"],
    author="chengxuewen",
    keywords=["agents", "opencode", "mcp", "skills", "rules", "governance"],
    classifiers=[
        "Environment :: Console",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.12",
    ],
    packages=find_packages(include=["agents_kit*"]),
    include_package_data=True,
    entry_points={"console_scripts": ["agents-kit=agents_kit.cli:main"]},
    cmdclass={"build_py": build_py},
)
