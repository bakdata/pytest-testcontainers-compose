import os
import signal
import sys
from pathlib import Path

from pytest_testcontainers_compose.utils import (
    DockerComposeBuilder,
    DockerComposeManager,
)
from pytest_testcontainers_compose.utils.pytest_testcontainers_compose import (
    add_reaper_labels,
)

base, directory = Path(sys.argv[1]), Path(sys.argv[2])
config = DockerComposeBuilder().from_base(base)
add_reaper_labels(config.spec)
(directory / "compose.yaml").write_text(config.build_config(exclude_none=True))
compose = DockerComposeManager(context=directory, compose_file_name="compose.yaml")
compose.start()
assert compose.get_containers(), "the session started no containers"
print(compose.compose_command_property[-1], flush=True)
os.kill(os.getpid(), signal.SIGKILL)
