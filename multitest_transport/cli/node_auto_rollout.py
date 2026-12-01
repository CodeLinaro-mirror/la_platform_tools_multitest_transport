# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Install of rollout-agent on a host: `mtt node auto-rollout`.

rollout-agent is the agent of MTT node auto-rollout: a binary that a systemd
timer runs every 5 minutes as the user `mtt-rollout`, and that upgrades the
node when the rollout group of the host has a rollout. This module puts it on
a host and takes it off:

  * `Enable` creates the user, downloads the agent, enrolls the host in its
    group and starts the timer.
  * `Upgrade` downloads another version of the agent.
  * `Disable` stops the timer and opts the host out of its group.

A host is enabled while the timer unit file exists; nothing else records it.
The options of a host are kept only in the service unit file, as the flags of
the agent, so `Enable` run again writes them again from what it is given.

The agent calls `mtt node` without directory flags, so auto-rollout works only
on a node in the default directories.
"""

import dataclasses
import os
import pwd
import re
import shlex
import shutil
import subprocess
from typing import Callable, Optional, Sequence
import urllib.parse

import google.auth.transport.requests

from multitest_transport.cli import google_auth_util
from multitest_transport.cli import node_permissions

# The user the agent runs as, and its home directory. The home is a real
# directory because `mtt` writes to it during an upgrade (the Docker login,
# for one).
USER = "mtt-rollout"
HOME = "/var/lib/mtt-rollout"

AGENT_PATH = "/usr/local/bin/rollout_agent"
SYSTEMD_DIR = "/etc/systemd/system"
SERVICE_UNIT = "mtt-auto-rollout.service"
TIMER_UNIT = "mtt-auto-rollout.timer"
# A host is enabled while this file exists.
TIMER_PATH = os.path.join(SYSTEMD_DIR, TIMER_UNIT)
DOCKER_SOCKET = "/var/run/docker.sock"

# The generic Artifact Registry repository that the agent is downloaded from,
# unless another one is named.
DEFAULT_AGENT_REPOSITORY = (
    "projects/omnilab-ats-repo/locations/asia/repositories/rollout"
)
_AGENT_PACKAGE = "rollout-agent"
_AGENT_FILE = "rollout_agent"
_REPOSITORY_RE = re.compile(
    r"projects/[^/]+/locations/[^/]+/repositories/[^/]+"
)
_DOWNLOAD_TIMEOUT_SEC = 60

ROLE_WORKER = "worker"
ROLE_CONTROLLER = "controller"
# The rollout group of every controller.
_CONTROLLER_GROUP = "controller"

# The join record of a worker, `manifest.yaml`, as `mtt node worker join`
# writes it: the acceptor it joined and a reference to the config of its pool.
_MANIFEST_ACCEPTOR_RE = re.compile(
    r"^\s*acceptor_target:\s*['\"]?(.*?)['\"]?\s*$", re.MULTILINE
)
_MANIFEST_POOL_RE = re.compile(
    r"/parameters/([a-zA-Z0-9_-]+)_pool_config(?:/versions/|['\"])"
)

# The poll interval is part of the rollout protocol (the heartbeat timeout and
# the task lease are three times it), so it is not an option. The timer counts
# from the moment it is started, at `enable` and at boot, so that the hosts of
# a lab do not all poll in the same second.
_TIMER_UNIT_TEXT = f"""\
[Unit]
Description=MTT auto-rollout poll every 5 minutes

[Timer]
OnActiveSec=0
OnUnitActiveSec=5min
AccuracySec=1s
Unit={SERVICE_UNIT}

[Install]
WantedBy=timers.target
"""


class Error(Exception):
  """Raised when an auto-rollout command cannot do its work."""


@dataclasses.dataclass(frozen=True)
class Membership:
  """Where a host belongs in auto-rollout, derived from its provisioning."""

  role: str
  domain: str
  group: str


def _ReadEnv(path: str) -> dict[str, str]:
  """Reads a docker-compose.env file; a missing file defines nothing."""
  env: dict[str, str] = {}
  try:
    with open(path, "r", encoding="utf-8") as f:
      for line in f:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
          continue
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip().strip("\"'")
  except FileNotFoundError:
    pass
  return env


def _DomainId(address: str) -> str:
  """Returns the domain ID that an acceptor address gives.

  The rule is that of `record.DomainID` of the rollout system, which the
  agent and the job use: the host name alone, without surrounding
  whitespace or a trailing dot, in lower case.

  Args:
    address: A worker's acceptor target (a `wss://` URL) or a controller's
      acceptor address (a bare name).

  Returns:
    The domain ID, or the empty string if the address has no usable host.
  """
  address = address.strip()
  if "://" not in address:
    address = "//" + address
  try:
    hostname = urllib.parse.urlsplit(address).hostname
  except ValueError:
    return ""
  return (hostname or "").removesuffix(".")


def DeriveMembership(static_dir: str, base_dir: str) -> Membership:
  """Derives the role, rollout domain and rollout group of a host.

  A worker is a host with an acceptor target: in its join record, or, for a
  worker joined before the record had it, in the env file its tunnel was
  started with. Its domain is the host name of that target, and its group is
  the usage of the pool it joined. A controller is a host with an acceptor
  address in its static config; its domain is the host name of that address.
  Deriving the role spares the operator from naming it, and from naming the
  wrong one.

  Args:
    static_dir: Root static configuration directory.
    base_dir: Node runtime directory.

  Returns:
    The membership of the host.

  Raises:
    Error: If the node is not provisioned, is both a worker and a controller
      or neither, or is a worker with no pool.
  """
  if not os.path.isdir(static_dir) or not os.path.isdir(base_dir):
    raise Error(
        f"No node found in {static_dir} and {base_dir}. Set the node up with"
        " 'mtt node worker join' or 'mtt node controller init' first."
    )
  manifest = ""
  try:
    with open(
        os.path.join(static_dir, "manifest.yaml"), "r", encoding="utf-8"
    ) as f:
      manifest = f.read()
  except FileNotFoundError:
    pass
  acceptor = _MANIFEST_ACCEPTOR_RE.search(manifest)
  if acceptor:
    worker_target = acceptor.group(1)
  else:
    worker_target = _ReadEnv(
        os.path.join(base_dir, "tunnel", "docker-compose.env")
    ).get("ACCEPTOR_TARGET", "")
  controller_addr = _ReadEnv(
      os.path.join(static_dir, "config", "docker-compose.env")
  ).get("DCON_ACCEPTOR_ADDR", "")
  if worker_target and controller_addr:
    raise Error(
        f"The node in {static_dir} has both a worker's acceptor target"
        f" ({worker_target}) and a controller's acceptor address"
        f" ({controller_addr}); cannot tell its role."
    )
  if not worker_target and not controller_addr:
    raise Error(
        f"The node in {static_dir} has neither a worker's acceptor target nor"
        " a controller's acceptor address; cannot tell its role."
    )
  domain = _DomainId(worker_target or controller_addr)
  if not domain:
    raise Error(
        f"Cannot read a host name from {worker_target or controller_addr!r}."
    )
  if controller_addr:
    return Membership(ROLE_CONTROLLER, domain, _CONTROLLER_GROUP)
  pool = _MANIFEST_POOL_RE.search(manifest)
  if not pool:
    raise Error(
        f"The worker in {static_dir} has no pool: auto-rollout needs a worker"
        " that was set up with 'mtt node worker join'."
    )
  return Membership(ROLE_WORKER, domain, pool.group(1))


def DownloadUrl(repository: str, version: str) -> str:
  """Returns the URL of one version of the agent in a generic repository.

  Args:
    repository: Resource name of the repository,
      `projects/P/locations/L/repositories/R`.
    version: Name of the version, for example `prod1`.

  Raises:
    Error: If repository is not such a resource name.
  """
  if not _REPOSITORY_RE.fullmatch(repository):
    raise Error(
        f"--agent_repository is {repository!r}, want"
        " projects/<project>/locations/<location>/repositories/<repository>."
    )
  name = urllib.parse.quote(
      f"{_AGENT_PACKAGE}:{version}:{_AGENT_FILE}", safe=""
  )
  return (
      "https://artifactregistry.googleapis.com/download/v1/"
      f"{repository}/files/{name}:download?alt=media"
  )


def _Download(
    repository: str, version: str, key_path: str, dest: str
) -> None:
  """Downloads one version of the agent to dest, as the account of the key.

  The file is written next to dest and renamed, so a download that fails
  leaves the agent that was there, and a poll that is running keeps the file
  it started from.

  Args:
    repository: Resource name of the repository.
    version: Name of the version.
    key_path: Service account key file of the node.
    dest: Path the agent is installed at.

  Raises:
    Error: If the repository does not return the file.
  """
  url = DownloadUrl(repository, version)
  credentials = google_auth_util.CreateCredentialFromServiceAccount(
      key_path, [google_auth_util.AUTH_SCOPE]
  )
  session = google.auth.transport.requests.AuthorizedSession(credentials)
  tmp = dest + ".tmp"
  try:
    with session.get(
        url, stream=True, timeout=_DOWNLOAD_TIMEOUT_SEC
    ) as response:
      if response.status_code != 200:
        raise Error(
            f"Downloading version {version!r} of the agent from {repository}"
            f" failed with HTTP status {response.status_code}:"
            f" {response.text[:300]}"
        )
      with open(tmp, "wb") as f:
        for chunk in response.iter_content(chunk_size=1 << 20):
          f.write(chunk)
    os.chmod(tmp, 0o755)
    os.replace(tmp, dest)
  finally:
    if os.path.lexists(tmp):
      os.remove(tmp)


def _Run(argv: Sequence[str]) -> None:
  """Runs a command of the host.

  Args:
    argv: The command and its arguments.

  Raises:
    Error: If the command exits with a status other than 0.
  """
  result = subprocess.run(argv, capture_output=True, text=True, check=False)
  if result.returncode != 0:
    raise Error(
        f"'{shlex.join(argv)}' failed with exit status {result.returncode}:"
        f" {(result.stderr or result.stdout).strip()}"
    )


def _AsUser(argv: Sequence[str]) -> list[str]:
  """Returns the command that runs argv as the agent's user."""
  return ["runuser", "-u", USER, "--", "env", f"HOME={HOME}", *argv]


def ServiceUnit(agent_path: str, flags: Sequence[str]) -> str:
  """Returns the text of the service unit, which runs one poll.

  The service is a one-shot that ends with the poll. `KillMode=process` is
  what lets an upgrade go on after the poll that started it: without it,
  systemd ends whatever a service leaves behind. The start timeout is above
  the 3 minutes the agent gives a poll.

  Args:
    agent_path: Path of the agent.
    flags: The flags of the agent on this host.
  """
  return f"""\
[Unit]
Description=MTT auto-rollout poll

[Service]
Type=oneshot
KillMode=process
User={USER}
TimeoutStartSec=240
ExecStart={shlex.join([agent_path, "poll", *flags])}
"""


def _WriteUnit(path: str, text: str) -> None:
  with open(path, "w", encoding="utf-8") as f:
    f.write(text)
  os.chmod(path, 0o644)


def _StoreFlags(
    membership: Membership, key_path: str, database: str
) -> list[str]:
  """Returns the flags that tell the agent which records are the host's."""
  return [
      f"--credentials={key_path}",
      f"--database={database}",
      f"--domain={membership.domain}",
      f"--group={membership.group}",
  ]


class Installer:
  """Enables, upgrades and disables auto-rollout on this host.

  Every command needs root: it writes unit files and the agent, and `Enable`
  creates a user.
  """

  def __init__(
      self,
      static_dir: str,
      base_dir: str,
      systemd_dir: str = SYSTEMD_DIR,
      agent_path: str = AGENT_PATH,
      docker_socket: str = DOCKER_SOCKET,
      run: Callable[[Sequence[str]], None] = _Run,
      download: Callable[[str, str, str, str], None] = _Download,
  ):
    """Initializes the installer.

    Args:
      static_dir: Root static configuration directory of the node.
      base_dir: Node runtime directory.
      systemd_dir: Directory of the unit files.
      agent_path: Path the agent is installed at.
      docker_socket: Path of the Docker socket.
      run: Runs a command of the host; raises if it fails.
      download: Downloads a version of the agent: repository, version, key
        file, destination.
    """
    self._static_dir = static_dir
    self._base_dir = base_dir
    self._service_path = os.path.join(systemd_dir, SERVICE_UNIT)
    self._timer_path = os.path.join(systemd_dir, TIMER_UNIT)
    self._agent_path = agent_path
    self._docker_socket = docker_socket
    self._run = run
    self._download = download

  def _KeyPath(self) -> str:
    """Returns the service account key file of the node.

    The agent reads and writes the rollout records as the account of this
    key, and the agent is downloaded as it.

    Raises:
      Error: If the node has no key file.
    """
    key_path = os.path.join(self._static_dir, "secrets", "sa-key.json")
    if not os.path.isfile(key_path):
      raise Error(
          f"The node has no service account key file ({key_path});"
          " auto-rollout needs one."
      )
    return key_path

  def _EnsureUser(self) -> None:
    """Creates the agent's user if it is missing, and sets its groups.

    The user is in the group that owns the node's directories, which lets it
    run `mtt node`, and in the group of the Docker socket.
    """
    try:
      pwd.getpwnam(USER)
    except KeyError:
      self._run([
          "useradd",
          "--system",
          "--create-home",
          "--home-dir",
          HOME,
          "--shell",
          "/usr/sbin/nologin",
          USER,
      ])
    groups = {node_permissions.GroupName(os.stat(self._static_dir).st_gid)}
    if os.path.exists(self._docker_socket):
      groups.add(
          node_permissions.GroupName(os.stat(self._docker_socket).st_gid)
      )
    self._run(
        ["usermod", "--append", "--groups", ",".join(sorted(groups)), USER]
    )

  def Enable(
      self,
      database: str,
      agent_repository: str,
      agent_version: str,
      drain: bool = False,
      drain_timeout: Optional[int] = None,
  ) -> None:
    """Enables auto-rollout on this host, or changes its options.

    Every step can be repeated, so a run that fails is fixed by running it
    again. The agent enrolls the host, and the timer is started last, so no
    poll runs on a host that is not enrolled. Run on a host that is enabled,
    it writes the units again from the options it is given now: an option
    that is left out is off.

    Args:
      database: ID of the Firestore database with the rollout records.
      agent_repository: Resource name of the repository of the agent.
      agent_version: Name of the version of the agent.
      drain: Whether an upgrade waits for the tests of the host to end.
      drain_timeout: The longest that an upgrade waits, in seconds; None
        leaves it to `mtt`.

    Raises:
      Error: If a step fails.
    """
    membership = DeriveMembership(self._static_dir, self._base_dir)
    key_path = self._KeyPath()
    mtt_path = shutil.which("mtt")
    if not mtt_path:
      raise Error(
          "'mtt' is not on the path of root. The agent needs an 'mtt' that"
          " every user can run, for example /usr/local/bin/mtt."
      )
    self._EnsureUser()
    self._download(agent_repository, agent_version, key_path, self._agent_path)
    # What the agent does on every poll, done once here, so that a host on
    # which the agent's user cannot run `mtt node` is refused now.
    self._run(_AsUser([mtt_path, "node", membership.role, "status"]))
    flags = _StoreFlags(membership, key_path, database)
    flags.append(f"--mtt={mtt_path}")
    if drain:
      flags.append("--drain")
    if drain_timeout is not None:
      flags.append(f"--drain_timeout={drain_timeout}s")
    self._run(_AsUser([self._agent_path, "enable", *flags]))
    _WriteUnit(self._service_path, ServiceUnit(self._agent_path, flags))
    _WriteUnit(self._timer_path, _TIMER_UNIT_TEXT)
    self._run(["systemctl", "daemon-reload"])
    self._run(["systemctl", "enable", "--now", TIMER_UNIT])

  def Upgrade(self, agent_repository: str, agent_version: str) -> None:
    """Replaces the agent with another version; the next poll runs it.

    Args:
      agent_repository: Resource name of the repository of the agent.
      agent_version: Name of the version of the agent.

    Raises:
      Error: If the download fails.
    """
    self._download(
        agent_repository, agent_version, self._KeyPath(), self._agent_path
    )

  def Disable(self, database: str) -> None:
    """Disables auto-rollout on this host.

    The timer and the service go first, and the agent opts the host out
    after: in the other order, a poll that writes its heartbeat in between
    makes the opt-out fail. An upgrade that a poll has started goes on.

    Args:
      database: ID of the Firestore database with the rollout records.

    Raises:
      Error: If a step fails. When the opt-out is what failed, the units are
        gone already; running the command again does the opt-out.
    """
    units = [
        (self._timer_path, ["systemctl", "disable", "--now", TIMER_UNIT]),
        (self._service_path, ["systemctl", "stop", SERVICE_UNIT]),
    ]
    present = [unit for unit in units if os.path.lexists(unit[0])]
    for _, stop in present:
      self._run(stop)
    for path, _ in present:
      os.remove(path)
    if present:
      self._run(["systemctl", "daemon-reload"])
    membership = DeriveMembership(self._static_dir, self._base_dir)
    flags = _StoreFlags(membership, self._KeyPath(), database)
    self._run(_AsUser([self._agent_path, "disable", *flags]))
