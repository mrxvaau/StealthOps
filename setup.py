from setuptools import setup, find_packages

setup(
    name="stealthops",
    version="0.1.0",
    description="StealthOps — An Externalized AI Operations Agent",
    author="StealthOps Team",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "httpx>=0.24.0",
        "typer[all]>=0.9.0",
        "pydantic>=2.0.0",
        "pydantic-settings>=2.0.0",
        "rich>=13.0.0",
    ],
    extras_require={
        "tui": ["textual>=0.40.0"],
    },
    entry_points={
        "console_scripts": [
            "stealthops=stealthops.cli:app",
            "aiops=stealthops.cli:app",  # Backward compatibility alias
        ],
    },
)
