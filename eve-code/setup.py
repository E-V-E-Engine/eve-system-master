from setuptools import setup

setup(
    name="eve-code",
    version="0.1.0",
    py_modules=["main", "agent", "tools"],
    install_requires=[
        "typer>=0.12.0",
        "rich>=13.7.0",
        "ollama>=0.4.0"
    ],
    entry_points={
        "console_scripts": [
            "eve-code=main:app",
        ],
    },
)
