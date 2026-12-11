import pytest

pytest_plugins = ("pytester",)


def test_plugin_loads(pytester: pytest.Pytester) -> None:
    pytester.makepyfile("def test_noop(): pass")
    result = pytester.runpytest_subprocess(
        "-p", "pytest_testcontainers_compose.plugin", "--collect-only"
    )
    assert result.ret == pytest.ExitCode.OK
