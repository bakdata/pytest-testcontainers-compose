import subprocess
import sys
import textwrap
import time
from pathlib import Path

from pytest_testcontainers_compose.utils import DockerComposeBuilder
from testcontainers.core.docker_client import DockerClient

BASE_CONFIG = """\
services:
  app:
    image: alpine:3.20
    command: sleep infinity
    volumes:
      - data:/data
  worker:
    image: alpine:3.20
    labels:
      - existing=label
    networks: [backend]
networks:
  backend:
  shared:
    external:
      name: shared
volumes:
  data:
"""


def test_add_labels(tmp_path: Path):
    base = tmp_path / "compose.yaml"
    base.write_text(BASE_CONFIG)
    config = (
        DockerComposeBuilder()
        .from_base(base)
        .add_labels({"session": "1"})
        .build_config(exclude_none=True)
    )
    assert config == textwrap.dedent("""\
        networks:
          backend:
            labels:
              session: '1'
          default:
            labels:
              session: '1'
          shared:
            external:
              name: shared
        services:
          app:
            command: sleep infinity
            image: alpine:3.20
            labels:
              session: '1'
            volumes:
            - data:/data
          worker:
            image: alpine:3.20
            labels:
              existing: label
              session: '1'
            networks:
            - backend
        volumes:
          data:
            labels:
              session: '1'
        """)


KILLED_SESSION = """\
import os
import signal
import sys
from pathlib import Path

from pytest_testcontainers_compose.utils import (
    DockerComposeBuilder,
    DockerComposeManager,
    reaper_labels,
)

directory = Path(sys.argv[1])
config = DockerComposeBuilder().from_base(directory / "base.yaml").add_labels(reaper_labels())
(directory / "compose.yaml").write_text(config.build_config(exclude_none=True))
compose = DockerComposeManager(context=directory, compose_file_name="compose.yaml")
compose.start()
print(compose.compose_command_property[-1], flush=True)
os.kill(os.getpid(), signal.SIGKILL)
"""


def test_ryuk_removes_project_of_killed_session(tmp_path: Path):
    (tmp_path / "base.yaml").write_text(
        textwrap.dedent("""\
            services:
              app:
                image: alpine:3.20
                command: sleep infinity
                volumes:
                  - data:/data
              worker:
                image: alpine:3.20
                command: sleep infinity
                networks: [backend]
            networks:
              backend:
            volumes:
              data:
            """)
    )
    script = tmp_path / "session.py"
    script.write_text(KILLED_SESSION)
    result = subprocess.run(
        [sys.executable, script, tmp_path], capture_output=True, text=True, timeout=300
    )
    assert result.returncode == -9, result.stderr
    project = result.stdout.strip()
    label = f"com.docker.compose.project={project}"

    client = DockerClient().client

    def remaining() -> list[str | None]:
        filters = {"label": label}
        return [
            *(c.name for c in client.containers.list(all=True, filters=filters)),
            *(n.name for n in client.networks.list(filters=filters)),
            *(v.name for v in client.volumes.list(filters=filters)),
        ]

    assert remaining(), "the killed session started no resources"
    deadline = time.monotonic() + 60
    while (resources := remaining()) and time.monotonic() < deadline:
        time.sleep(1)
    assert not resources
