from contextlib import contextmanager

from ansible.module_utils.basic import AnsibleModule


class CommandWrapper:
    """Wrapper that prepends a command prefix to all run_command calls.

    This allows you to run commands through wrappers like 'podman unshare',
    'sudo', 'chroot', etc. while maintaining the same interface as
    AnsibleModule.run_command().

    Supports nesting via the wrap() method to chain multiple wrappers.
    """

    def __init__(self, module: AnsibleModule, wrapper_cmd: list[str]):
        """Initialize the command wrapper.

        Args:
            module: AnsibleModule instance
            wrapper_cmd: List of strings to prepend to all commands
                        e.g., ['podman', 'unshare'] or ['sudo', '-u', 'postgres']

        """
        self.module = module
        self.wrapper_cmd = wrapper_cmd

    def run_command(self, args: list[str] | str, **kwargs) -> tuple[int, str, str]:
        """Run a command with the wrapper prefix.

        This method matches the signature of AnsibleModule.run_command() and
        forwards all arguments to it, but prepends the wrapper command.

        Args:
            args: Command to run (string or list of strings)
            **kwargs: All other arguments supported by module.run_command()
                     (check_rc, close_fds, executable, data, binary,
                      path_prefix, cwd, use_unsafe_shell, prompt_regex,
                      environ_update, umask, encoding, errors, expand_user_and_vars)

        Returns:
            Tuple of (return_code, stdout, stderr)

        Examples:
            # String command
            rc, out, err = wrapper.run_command('ls -la /tmp')

            # List command
            rc, out, err = wrapper.run_command(['cat', '/etc/passwd'])

            # With additional arguments
            rc, out, err = wrapper.run_command('whoami', check_rc=False)
            rc, out, err = wrapper.run_command(['id'], cwd='/tmp', encoding='utf-8')

        """
        # If args is a string, we need to wrap it properly
        if isinstance(args, str):
            # Wrap the string command in a shell invocation
            wrapped_cmd = [*self.wrapper_cmd, "sh", "-c", args]
        else:
            # If it's a list, prepend the wrapper command
            wrapped_cmd = self.wrapper_cmd + list(args)

        # Call the original run_command with the wrapped command
        return self.module.run_command(wrapped_cmd, **kwargs)

    @contextmanager
    def wrap(self, wrapper_cmd: list[str]):
        """Create a nested wrapper that combines this wrapper's prefix with a new one.

        This allows for chaining multiple wrappers together. The new wrapper will
        prepend both this wrapper's command and the new wrapper command.

        Args:
            wrapper_cmd: Additional command prefix to add

        Yields:
            CommandWrapper: New wrapper with combined prefix

        Examples:
            # Single wrapper
            with command_wrapper(module, ['podman', 'unshare']) as session:
                rc, out, err = session.run_command('whoami')
                # Executes: podman unshare sh -c whoami

            # Nested wrappers
            with command_wrapper(module, ['podman', 'unshare']) as session:
                with session.wrap(['chroot', '/mnt/root']) as chroot_session:
                    rc, out, err = chroot_session.run_command('ls')
                    # Executes: podman unshare chroot /mnt/root ls

                    with chroot_session.wrap(['env', 'VAR=value']) as env_session:
                        rc, out, err = env_session.run_command('printenv')
                        # Executes: podman unshare chroot /mnt/root env VAR=value sh -c printenv

        """
        # Combine the current wrapper command with the new one
        combined_cmd = self.wrapper_cmd + wrapper_cmd
        nested_wrapper = CommandWrapper(self.module, combined_cmd)
        yield nested_wrapper

    def __enter__(self):
        """Support using CommandWrapper directly as a context manager."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - nothing to clean up."""
        return False
