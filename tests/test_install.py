import os
from pathlib import Path
import platform
import shlex
import subprocess
import tempfile
import unittest

from dictate.config import ROOT


class InstallerTests(unittest.TestCase):
    def run_installer(self, bindir, *args, **env):
        # Any attempt to compile during platform selection is a failure.
        make = bindir / 'make'
        make.write_text('#!/bin/sh\nexit 73\n')
        make.chmod(0o755)
        isolated = dict(os.environ, PATH=f'{bindir}:/usr/bin:/bin', HOME=str(bindir),
                        XDG_CONFIG_HOME=str(bindir / 'config'), XDG_DATA_HOME=str(bindir / 'data'),
                        WSL_INTEROP='', WSL_DISTRO_NAME='')
        isolated.update(env)
        return subprocess.run([ROOT / 'install.sh', *args], capture_output=True, text=True, env=isolated)

    def test_other_desktops_are_directed_to_their_own_installer_before_build(self):
        for system, wsl, repo in [('Darwin', '', 'maximcdq/claude-dictate-mac'),
                                  ('MINGW64_NT-10.0', '', 'android6/claude-dictate'),
                                  ('Linux', 'Ubuntu', 'android6/claude-dictate')]:
            with self.subTest(system=system), tempfile.TemporaryDirectory() as tmp:
                bindir = Path(tmp)
                uname = bindir / 'uname'
                uname.write_text(f'#!/bin/sh\necho {system}\n')
                uname.chmod(0o755)
                result = self.run_installer(bindir, WSL_DISTRO_NAME=wsl)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f'https://github.com/{repo}', result.stderr)

    def test_can_preview_native_dependency_command_without_installing(self):
        release = platform.freedesktop_os_release()
        managers = {'debian': 'apt', 'ubuntu': 'apt', 'fedora': 'dnf', 'arch': 'pacman'}
        family = next((d for d in [release['ID'], *release.get('ID_LIKE', '').split()] if d in managers), None)
        if not family:
            self.skipTest('No packaged recipe for this distribution')
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_installer(Path(tmp), '--print-deps')
        self.assertEqual(result.returncode, 0, result.stderr)
        command = shlex.split(result.stdout)
        self.assertEqual(command[:2], ['sudo', managers[family]])
        self.assertIn('tmux', command)
