import os
import subprocess

from configuration.paths import Paths


_SILENT_INSTALLER_ARGUMENTS = (
    "/VERYSILENT",
    "/SUPPRESSMSGBOXES",
    "/NORESTART",
    "/SP-",
    "/CLOSEAPPLICATIONS"
)


def releaseInstaller(tag):
    """Launch the downloaded release installer with Inno Setup's quiet options."""
    if not isinstance(tag, str) or not tag:
        raise ValueError("A release tag is required")

    installer_path = os.path.abspath(os.fspath(Paths.paths["installation_file"]))
    if not os.path.isfile(installer_path):
        raise FileNotFoundError(f"Installer for release {tag} was not found: {installer_path}")

    creation_flags = 0
    if os.name == "nt":
        creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS

    return subprocess.Popen(
        [installer_path, *_SILENT_INSTALLER_ARGUMENTS],
        cwd=os.path.dirname(installer_path),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        creationflags=creation_flags
    )




