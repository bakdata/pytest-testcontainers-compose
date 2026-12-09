from collections.abc import Iterator

import pytest


@pytest.fixture(scope="session", autouse=True)
def fast_ryuk() -> Iterator[None]:
    # testcontainers reads the variable at import, so this applies to the sessions that tests start as subprocesses
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("RYUK_RECONNECTION_TIMEOUT", "100ms")
        yield
