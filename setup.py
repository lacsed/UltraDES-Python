"""Packaging configuration for UltraDES-Python."""
from __future__ import annotations

import setuptools

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setuptools.setup(
    name="ultrades-python",
    version="3.1.1",
    author="LACSED Developers",
    author_email="lacsed.ufmg@gmail.com",
    description="A library for analysis and control of Discrete Event Systems (Python binding of UltraDES 3.1.2)",
    license="MIT",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/lacsed/ultrades",
    packages=setuptools.find_packages(),
    classifiers=[
        "Programming Language :: Python :: 3",
        "Operating System :: OS Independent",
    ],
    install_requires=[
        "pycparser",
        "pythonnet>=3.0.0",
        "ipython",
    ],
    # Notebook tools (ultrades.notebook): simulator widget, MaxPlus charts and the
    # Python bindings of Graphviz. Diagrams and the interactive graph work without them.
    extras_require={
        "notebook": [
            "ipywidgets>=7.6",
            "matplotlib>=3.3",
            "graphviz>=0.17",
        ],
    },
    # The managed assembly is fetched on first use, not bundled into the wheel.
    package_data={},
    include_package_data=True,
    python_requires=">=3.8",
)
