from setuptools import find_packages, setup

setup(
    name="sic_applications",
    version="2.0.0",
    packages=find_packages(),
    install_requires=[
        "social-interaction-cloud>=2.5.0",
    ],
    extras_require={
        "dev": [
            "pre-commit==4.0.1",
            "isort==5.13.2",
            "black==26.10.1",
            "yamllint==1.35.1",
        ],
    },
)
