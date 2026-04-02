"""Utility functions for working with podman images."""

from __future__ import annotations

from contextlib import contextmanager

from ansible.module_utils.basic import AnsibleModule

from .command import CommandWrapper


class ImageEnt:
    """Retrieve entries from group/passwd ."""

    def __init__(self, module: AnsibleModule, image: str, executable="podman"):
        self.module = module
        self.image = image
        self.executable = executable

    def getent(self, database, key=None, split=None, service=None, fail_key=None):
        """Mount the image and extract UID/GID for a given user from /etc/passwd.

        Args:
            user: The username to look up in /etc/passwd.

        Returns:
            A dict with keys: uid and gid.

        """
        colon = ["passwd", "shadow", "group", "gshadow"]
        getent_bin = self.module.get_bin_path("getent", True)
        error_msg = None

        with self.mount() as (session, local_dir):  # noqa: SIM117
            with session.wrap(["chroot", local_dir]) as session:  # noqa: PLW2901
                if key is not None:
                    cmd = [getent_bin, database, key]
                else:
                    cmd = [getent_bin, database]

                if service is not None:
                    cmd.extend(["-s", service])

                if not split and split is not None:
                    raise RuntimeError(
                        "Invalid split value. The value must be a non-empty string"
                    )

                if split is None and database in colon:
                    split = ":"

                rc, out, err = session.run_command(cmd)

                dbtree = f"getent_{database}"
                results = {dbtree: {}}

                if rc == 0:
                    seen = {}
                    for line in out.splitlines():
                        record = line.split(split)

                        if record[0] in seen:
                            # more than one result for same key, ensure we store in a list
                            if seen[record[0]] == 1:
                                results[dbtree][record[0]] = [
                                    results[dbtree][record[0]]
                                ]

                            results[dbtree][record[0]].append(record[1:])
                            seen[record[0]] += 1
                        else:
                            # new key/value, just assign
                            results[dbtree][record[0]] = record[1:]
                            seen[record[0]] = 1
                elif rc == 1:
                    error_msg = "Missing arguments, or database unknown."
                elif rc == 2:
                    error_msg = (
                        "One or more supplied key could not be found in the database."
                    )
                    results[dbtree][key] = None
                elif rc == 3:
                    error_msg = "Enumeration not supported on this database."
                else:
                    error_msg = "Unexpected failure!"

                if not fail_key:
                    return results, error_msg

                raise RuntimeError(error_msg)

    @contextmanager
    def mount(self):
        """Mount the image and return the mount point path."""
        with CommandWrapper(self.module, ["podman", "unshare"]) as session:
            _, out, _ = session.run_command(
                ["image", "mount", self.image],
                executable=self.executable,
            )
            mount_path = out.strip()
            if not mount_path:
                self.module.fail_json(
                    msg=f"podman image mount returned empty path for image '{self.image}'"
                )
            yield session, mount_path

            session.run_command(
                ["image", "unmount", self.image],
                executable=self.executable,
                ignore_errors=True,
            )
