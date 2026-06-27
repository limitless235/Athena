from athena import __spec_version__, __version__


def test_version_constants() -> None:
    assert __version__ == "0.1.0"
    assert __spec_version__ == "1.0.0"
