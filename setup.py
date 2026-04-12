from setuptools import setup, find_packages

setup(
    name="fb-marketplace-analyzer",
    version="1.0.0",
    description="Analyze Facebook Marketplace listings — scam detection, price comparison, image extraction. Zero dependencies.",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    author="Your Name",
    license="MIT",
    packages=find_packages(),
    python_requires=">=3.8",
    entry_points={
        "console_scripts": [
            "fb-analyze=fb_analyzer.cli:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
)
