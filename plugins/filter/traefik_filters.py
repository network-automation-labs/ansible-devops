"""Filter plugins for the postfix role."""


def traefik_hosts(hostnames: list[str]):
    """Produce a hostname match for traefik for one or more hostnames."""
    hosts = [f"Host(`{hostname}`)" for hostname in hostnames]
    return " || ".join(hosts)


class FilterModule:
    """Jinja2 filters for traefik."""

    def filters(self):
        """Return the dictionary of filters."""
        return {"traefik_hosts": traefik_hosts}
