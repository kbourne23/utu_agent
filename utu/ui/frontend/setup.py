from setuptools import setup, find_packages

setup(
    name="utu_agent_ui",
    version="0.2.0",
    packages=find_packages(),
    include_package_data=True,
    package_data={
        'utu_agent_ui': ['static/*', 'static/**/*'],
    },
)
