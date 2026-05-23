from setuptools import setup, find_packages

setup(
    name="pdf2md",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "typer>=0.12.0",
        "rich>=13.0.0",
        "pydantic-settings>=2.0.0",
        "pydantic>=2.0.0",
        "python-dotenv>=1.0.0",
        "pyyaml>=6.0",
        "marker-pdf>=1.0.0,<2.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=8.0.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "pdf2md=pdf2md.cli:app",
        ],
    },
    python_requires=">=3.10",
)
