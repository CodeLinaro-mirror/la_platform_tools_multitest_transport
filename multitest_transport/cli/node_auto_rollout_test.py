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

"""Unit tests for node_auto_rollout."""

import os
import pwd
import shutil
import stat
from typing import Optional, Sequence
from unittest import mock

from absl.testing import absltest
import google.auth.transport.requests

from multitest_transport.cli import google_auth_util
from multitest_transport.cli import node_auto_rollout
from multitest_transport.cli import node_permissions

_DOMAIN = "lab.endpoints.project.cloud.goog"
_REPOSITORY = "projects/p/locations/asia/repositories/rollout"
_MANIFEST = (
    "service_account_key_path: /etc/mtt/secrets/sa-key.json\n"
    f"acceptor_target: wss://{_DOMAIN}\n"
    "{% set tenant = param_manager('projects/p/locations/global/parameters/"
    "tenant_config/versions/latest', 'tenant') %}\n"
    "{% set pool = param_manager('projects/p/locations/global/parameters/"
    "private_usage_pool_config/versions/latest', 'pool') %}\n"
)
_AS_USER = [
    "runuser",
    "-u",
    "mtt-rollout",
    "--",
    "env",
    "HOME=/var/lib/mtt-rollout",
]


class NodeAutoRolloutTest(absltest.TestCase):

  def setUp(self):
    super().setUp()
    self.static_dir = self.create_tempdir().full_path
    self.base_dir = self.create_tempdir().full_path
    self.systemd_dir = self.create_tempdir().full_path
    self.agent_path = os.path.join(
        self.create_tempdir().full_path, "rollout_agent"
    )
    self.service_path = os.path.join(
        self.systemd_dir, "mtt-auto-rollout.service"
    )
    self.timer_path = os.path.join(self.systemd_dir, "mtt-auto-rollout.timer")
    self.key_path = os.path.join(self.static_dir, "secrets", "sa-key.json")
    self._Write(self.key_path, "{}")
    self.group = node_permissions.GroupName(os.stat(self.static_dir).st_gid)

    # The commands the installer ran, and the one that fails, if any.
    self.commands: list[list[str]] = []
    self.failing: Optional[str] = None
    self.downloads: list[tuple[str, str, str, str]] = []
    self.installer = node_auto_rollout.Installer(
        static_dir=self.static_dir,
        base_dir=self.base_dir,
        systemd_dir=self.systemd_dir,
        agent_path=self.agent_path,
        docker_socket=os.path.join(self.base_dir, "no-docker.sock"),
        run=self._Run,
        download=lambda *args: self.downloads.append(args),
    )
    self.enterContext(
        mock.patch.object(shutil, "which", return_value="/usr/local/bin/mtt")
    )
    self.mock_getpwnam = self.enterContext(
        mock.patch.object(pwd, "getpwnam", side_effect=KeyError("mtt-rollout"))
    )

  def _Write(self, path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
      f.write(content)

  def _Read(self, path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
      return f.read()

  def _Run(self, argv: Sequence[str]) -> None:
    self.commands.append(list(argv))
    if self.failing and self.failing in argv:
      raise node_auto_rollout.Error(f"{self.failing} failed")

  def _MakeWorker(self) -> None:
    self._Write(os.path.join(self.static_dir, "manifest.yaml"), _MANIFEST)

  def _MakeController(self) -> None:
    self._Write(
        os.path.join(self.static_dir, "config", "docker-compose.env"),
        f"SA_KEY_FILE=/etc/secrets/sa-key.json\nDCON_ACCEPTOR_ADDR={_DOMAIN}\n",
    )

  def _StoreFlags(self, group: str) -> list[str]:
    return [
        f"--credentials={self.key_path}",
        "--database=rollout",
        f"--domain={_DOMAIN}",
        f"--group={group}",
    ]

  # ===========================================================================
  # DeriveMembership
  # ===========================================================================

  def testDeriveMembership_workerFromItsJoinRecord(self):
    self._MakeWorker()

    self.assertEqual(
        node_auto_rollout.DeriveMembership(self.static_dir, self.base_dir),
        node_auto_rollout.Membership("worker", _DOMAIN, "private_usage"),
    )

  def testDeriveMembership_workerJoinedBeforeTheRecordHadTheTarget(self):
    # The pool is in the join record; the target is only in the env file the
    # tunnel was started with. The domain is lower case whatever the target.
    self._Write(
        os.path.join(self.static_dir, "manifest.yaml"),
        _MANIFEST.replace(f"acceptor_target: wss://{_DOMAIN}\n", ""),
    )
    self._Write(
        os.path.join(self.base_dir, "tunnel", "docker-compose.env"),
        'ACCEPTOR_TARGET="wss://LAB.endpoints.project.cloud.goog:443"\n',
    )

    self.assertEqual(
        node_auto_rollout.DeriveMembership(self.static_dir, self.base_dir),
        node_auto_rollout.Membership("worker", _DOMAIN, "private_usage"),
    )

  def testDeriveMembership_controller(self):
    self._MakeController()

    self.assertEqual(
        node_auto_rollout.DeriveMembership(self.static_dir, self.base_dir),
        node_auto_rollout.Membership("controller", _DOMAIN, "controller"),
    )

  def testDeriveMembership_trailingDotIsNotPartOfTheDomain(self):
    # The same ID as record.DomainID of the rollout system gives.
    self._Write(
        os.path.join(self.static_dir, "config", "docker-compose.env"),
        f"DCON_ACCEPTOR_ADDR= {_DOMAIN}. \n",
    )

    self.assertEqual(
        node_auto_rollout.DeriveMembership(self.static_dir, self.base_dir),
        node_auto_rollout.Membership("controller", _DOMAIN, "controller"),
    )

  def testDeriveMembership_malformedAddressIsRefused(self):
    # An address that urlsplit itself rejects.
    self._Write(
        os.path.join(self.static_dir, "manifest.yaml"),
        _MANIFEST.replace(f"wss://{_DOMAIN}", "wss://[lab"),
    )

    with self.assertRaisesRegex(
        node_auto_rollout.Error, "Cannot read a host name"
    ):
      node_auto_rollout.DeriveMembership(self.static_dir, self.base_dir)

  def testDeriveMembership_bothRolesIsRefused(self):
    self._MakeWorker()
    self._MakeController()

    with self.assertRaisesRegex(node_auto_rollout.Error, "both"):
      node_auto_rollout.DeriveMembership(self.static_dir, self.base_dir)

  def testDeriveMembership_neitherRoleIsRefused(self):
    with self.assertRaisesRegex(node_auto_rollout.Error, "neither"):
      node_auto_rollout.DeriveMembership(self.static_dir, self.base_dir)

  def testDeriveMembership_workerWithoutAPoolIsRefused(self):
    # What `mtt node worker init` leaves: a target and no join record.
    self._Write(
        os.path.join(self.base_dir, "tunnel", "docker-compose.env"),
        f"ACCEPTOR_TARGET=wss://{_DOMAIN}\n",
    )

    with self.assertRaisesRegex(node_auto_rollout.Error, "has no pool"):
      node_auto_rollout.DeriveMembership(self.static_dir, self.base_dir)

  def testDeriveMembership_missingNodeIsRefused(self):
    with self.assertRaisesRegex(node_auto_rollout.Error, "No node found"):
      node_auto_rollout.DeriveMembership(
          self.static_dir, os.path.join(self.base_dir, "missing")
      )

  # ===========================================================================
  # Download
  # ===========================================================================

  def testDownloadUrl(self):
    self.assertEqual(
        node_auto_rollout.DownloadUrl(_REPOSITORY, "prod1"),
        "https://artifactregistry.googleapis.com/download/v1/"
        "projects/p/locations/asia/repositories/rollout/files/"
        "rollout-agent%3Aprod1%3Arollout_agent:download?alt=media",
    )

  def testDownloadUrl_badRepositoryIsRefused(self):
    with self.assertRaisesRegex(node_auto_rollout.Error, "--agent_repository"):
      node_auto_rollout.DownloadUrl("asia-generic.pkg.dev/p/rollout", "prod1")

  def _MockSession(self, status_code: int, content: bytes) -> mock.Mock:
    """Makes the download see one HTTP response; returns the session."""
    self.enterContext(
        mock.patch.object(
            google_auth_util, "CreateCredentialFromServiceAccount"
        )
    )
    response = mock.MagicMock()
    response.__enter__.return_value = response
    response.status_code = status_code
    response.text = content.decode()
    response.iter_content.return_value = [content]
    session = mock.Mock()
    session.get.return_value = response
    self.enterContext(
        mock.patch.object(
            google.auth.transport.requests,
            "AuthorizedSession",
            return_value=session,
        )
    )
    return session

  def testDownload_installsTheFileAsAnExecutable(self):
    session = self._MockSession(200, b"agent")

    node_auto_rollout._Download(  
        _REPOSITORY, "prod1", self.key_path, self.agent_path
    )

    self.assertEqual(self._Read(self.agent_path), "agent")
    self.assertEqual(stat.S_IMODE(os.stat(self.agent_path).st_mode), 0o755)
    self.assertEqual(
        session.get.call_args.args[0],
        node_auto_rollout.DownloadUrl(_REPOSITORY, "prod1"),
    )

  def testDownload_failureLeavesTheAgentThatWasThere(self):
    self._Write(self.agent_path, "old agent")
    self._MockSession(403, b"no access")

    with self.assertRaisesRegex(
        node_auto_rollout.Error, "HTTP status 403: no access"
    ):
      node_auto_rollout._Download(  
          _REPOSITORY, "prod1", self.key_path, self.agent_path
      )

    self.assertEqual(self._Read(self.agent_path), "old agent")
    self.assertEqual(
        os.listdir(os.path.dirname(self.agent_path)), ["rollout_agent"]
    )

  # ===========================================================================
  # Units
  # ===========================================================================

  def testServiceUnit(self):
    self.assertEqual(
        node_auto_rollout.ServiceUnit(
            "/usr/local/bin/rollout_agent", ["--group=controller", "--drain"]
        ),
        "[Unit]\n"
        "Description=MTT auto-rollout poll\n"
        "\n"
        "[Service]\n"
        "Type=oneshot\n"
        "KillMode=process\n"
        "User=mtt-rollout\n"
        "TimeoutStartSec=240\n"
        "ExecStart=/usr/local/bin/rollout_agent poll --group=controller"
        " --drain\n",
    )

  # ===========================================================================
  # Enable
  # ===========================================================================

  def testEnable_worker(self):
    self._MakeWorker()

    self.installer.Enable(
        database="rollout", agent_repository=_REPOSITORY, agent_version="prod1"
    )

    flags = self._StoreFlags("private_usage") + ["--mtt=/usr/local/bin/mtt"]
    self.assertEqual(
        self.commands,
        [
            [
                "useradd",
                "--system",
                "--create-home",
                "--home-dir",
                "/var/lib/mtt-rollout",
                "--shell",
                "/usr/sbin/nologin",
                "mtt-rollout",
            ],
            ["usermod", "--append", "--groups", self.group, "mtt-rollout"],
            _AS_USER + ["/usr/local/bin/mtt", "node", "worker", "status"],
            _AS_USER + [self.agent_path, "enable"] + flags,
            ["systemctl", "daemon-reload"],
            ["systemctl", "enable", "--now", "mtt-auto-rollout.timer"],
        ],
    )
    self.assertEqual(
        self.downloads,
        [(_REPOSITORY, "prod1", self.key_path, self.agent_path)],
    )
    self.assertEqual(
        self._Read(self.service_path),
        node_auto_rollout.ServiceUnit(self.agent_path, flags),
    )
    self.assertIn("OnUnitActiveSec=5min", self._Read(self.timer_path))
    for path in (self.service_path, self.timer_path):
      self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o644)

  def testEnable_controllerWithAnExistingUser(self):
    self._MakeController()
    self.mock_getpwnam.side_effect = None

    self.installer.Enable(
        database="rollout", agent_repository=_REPOSITORY, agent_version="prod1"
    )

    self.assertEqual(self.commands[0][0], "usermod")
    self.assertEqual(
        self.commands[1],
        _AS_USER + ["/usr/local/bin/mtt", "node", "controller", "status"],
    )
    self.assertIn("--group=controller", self.commands[2])

  def testEnable_userIsAlsoInTheGroupOfTheDockerSocket(self):
    self._MakeWorker()
    docker_socket = os.path.join(self.base_dir, "docker.sock")
    self._Write(docker_socket, "")
    with mock.patch.object(
        node_permissions, "GroupName", side_effect=["mtt", "docker"]
    ):
      node_auto_rollout.Installer(
          static_dir=self.static_dir,
          base_dir=self.base_dir,
          systemd_dir=self.systemd_dir,
          agent_path=self.agent_path,
          docker_socket=docker_socket,
          run=self._Run,
          download=lambda *args: None,
      ).Enable(
          database="rollout",
          agent_repository=_REPOSITORY,
          agent_version="prod1",
      )

    self.assertIn(
        ["usermod", "--append", "--groups", "docker,mtt", "mtt-rollout"],
        self.commands,
    )

  def testEnable_againWritesTheOptionsItIsGivenNow(self):
    self._MakeWorker()

    self.installer.Enable(
        database="rollout",
        agent_repository=_REPOSITORY,
        agent_version="prod1",
        drain=True,
        drain_timeout=7200,
    )
    self.assertIn(
        "--mtt=/usr/local/bin/mtt --drain --drain_timeout=7200s\n",
        self._Read(self.service_path),
    )

    # An option that is left out is off, not kept.
    self.installer.Enable(
        database="rollout", agent_repository=_REPOSITORY, agent_version="prod1"
    )
    self.assertNotIn("--drain", self._Read(self.service_path))

  def testEnable_stopsWhenTheUserCannotRunMtt(self):
    self._MakeWorker()
    self.failing = "status"

    with self.assertRaisesRegex(node_auto_rollout.Error, "status failed"):
      self.installer.Enable(
          database="rollout",
          agent_repository=_REPOSITORY,
          agent_version="prod1",
      )

    # The host is not enrolled, and no timer would poll for it.
    self.assertNotIn("enable", self.commands[-1])
    self.assertEqual(os.listdir(self.systemd_dir), [])

  def testEnable_stopsWhenTheAgentRefusesToEnroll(self):
    self._MakeWorker()
    self.failing = "enable"

    with self.assertRaisesRegex(node_auto_rollout.Error, "enable failed"):
      self.installer.Enable(
          database="rollout",
          agent_repository=_REPOSITORY,
          agent_version="prod1",
      )

    self.assertEqual(os.listdir(self.systemd_dir), [])

  def testEnable_withoutAKeyFileIsRefused(self):
    self._MakeWorker()
    os.remove(self.key_path)

    with self.assertRaisesRegex(node_auto_rollout.Error, "key file"):
      self.installer.Enable(
          database="rollout",
          agent_repository=_REPOSITORY,
          agent_version="prod1",
      )

    self.assertEqual(self.commands, [])

  def testEnable_withoutMttOnThePathIsRefused(self):
    self._MakeWorker()

    with mock.patch.object(shutil, "which", return_value=None):
      with self.assertRaisesRegex(node_auto_rollout.Error, "'mtt' is not on"):
        self.installer.Enable(
            database="rollout",
            agent_repository=_REPOSITORY,
            agent_version="prod1",
        )

    self.assertEqual(self.commands, [])

  # ===========================================================================
  # Upgrade
  # ===========================================================================

  def testUpgrade_onlyDownloads(self):
    self.installer.Upgrade(agent_repository=_REPOSITORY, agent_version="prod2")

    self.assertEqual(
        self.downloads,
        [(_REPOSITORY, "prod2", self.key_path, self.agent_path)],
    )
    self.assertEqual(self.commands, [])
    self.assertEqual(os.listdir(self.systemd_dir), [])

  # ===========================================================================
  # Disable
  # ===========================================================================

  def testDisable_removesTheUnitsBeforeTheAgentOptsOut(self):
    self._MakeWorker()
    self._Write(self.service_path, "service")
    self._Write(self.timer_path, "timer")
    units_at_opt_out = []

    def _Run(argv: Sequence[str]) -> None:
      self._Run(argv)
      if "disable" in argv and "systemctl" not in argv:
        units_at_opt_out.extend(os.listdir(self.systemd_dir))

    node_auto_rollout.Installer(
        static_dir=self.static_dir,
        base_dir=self.base_dir,
        systemd_dir=self.systemd_dir,
        agent_path=self.agent_path,
        run=_Run,
    ).Disable(database="rollout")

    self.assertEqual(
        self.commands,
        [
            ["systemctl", "disable", "--now", "mtt-auto-rollout.timer"],
            ["systemctl", "stop", "mtt-auto-rollout.service"],
            ["systemctl", "daemon-reload"],
            _AS_USER
            + [self.agent_path, "disable"]
            + self._StoreFlags("private_usage"),
        ],
    )
    self.assertEqual(units_at_opt_out, [])

  def testDisable_againOnlyOptsOut(self):
    # A disable whose opt-out failed has removed the units already.
    self._MakeController()

    self.installer.Disable(database="rollout")

    self.assertEqual(
        self.commands,
        [
            _AS_USER
            + [self.agent_path, "disable"]
            + self._StoreFlags("controller")
        ],
    )


if __name__ == "__main__":
  absltest.main()
