"""Setup script for Corn-Grand-Model."""

from setuptools import setup, find_packages

setup(
    name="corn-grand-model",
    version="0.3.1",
    description="Corn-Grand-Model - Cascading celestial influence analysis with Sun/Moon cycles",
    author="Sekacorn",
    author_email="sekacorn@example.com",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    python_requires=">=3.12",
    install_requires=[
        "fastapi>=0.108.0",
        "uvicorn[standard]>=0.25.0",
        "typer>=0.9.0",
        "httpx>=0.25.0",
        "pydantic>=2.5.0",
        "pydantic-settings>=2.1.0",
        "polars>=0.20.0",
        "duckdb>=0.9.0",
        "plotly>=5.18.0",
        "matplotlib>=3.8.0",
        "streamlit>=1.29.0",
        "prophet>=1.1.5",
        "scikit-learn>=1.3.0",
        "statsmodels>=0.14.0",
        "pyarrow>=14.0.0",
        "python-dotenv>=1.0.0",
        "rich>=13.7.0",
        "pyyaml>=6.0.0",
        "pandas>=2.0.0",
    ],
    entry_points={
        "console_scripts": [
            "corn-grand-model=sem_osc.cli:app",
            # Keep legacy command for backward compatibility.
            "sem-osc=sem_osc.cli:app",
        ],
    },
)
