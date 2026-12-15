#!/usr/bin/python

from ansible.errors import AnsibleFilterError


class FilterModule(object):
    def filters(self):
        return {
            'kasa_host': self.get_kasa_host,
            'kasa_devices_to_targets': self.kasa_devices_to_targets,
        }

    def get_kasa_host(self, smart_devices, alias):
        """Return the host for a device alias, or for a socket alias on a multi-socket device."""
        host, _socket = self.resolve_alias(smart_devices, alias)
        return host

    @staticmethod
    def resolve_alias(smart_devices, alias):
        """Return (host, socket alias) for an alias; socket is None for a whole device.

        Device aliases take precedence over socket aliases.
        """
        for dev in smart_devices:
            if dev.get('alias') == alias:
                return dev['host'], None
        for dev in smart_devices:
            for child in dev.get('children') or []:
                if child.get('alias') == alias:
                    return dev['host'], child['alias']
        return None, None

    def kasa_devices_to_targets(self, kasa_devices, smart_devices):
        """Convert [{name: <alias>, ...}] into [{target: <host>, ...}] for the devices option.

        smart_devices is the discover module's smart_devices result. Keys other
        than name (state, brightness, transition, ...) are passed through. A name
        matching a socket of a multi-socket device (e.g. EP40) resolves to
        {target: <host>, socket: <socket alias>}.
        """
        devices = []
        unresolved = []
        for device in kasa_devices:
            entry = {k: v for k, v in device.items() if k != 'name'}
            if 'target' not in entry:
                host, socket = self.resolve_alias(smart_devices, device.get('name'))
                if host is None:
                    unresolved.append(str(device.get('name')))
                    continue
                entry['target'] = host
                if socket is not None and 'socket' not in entry:
                    entry['socket'] = socket
            devices.append(entry)
        if unresolved:
            raise AnsibleFilterError('Could not resolve Kasa device(s) by alias: %s' % ', '.join(unresolved))
        return devices
