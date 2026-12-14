#!/usr/bin/python

from ansible.errors import AnsibleFilterError


class FilterModule(object):
    def filters(self):
        return {
            'kasa_host': self.get_kasa_host,
            'kasa_devices_to_targets': self.kasa_devices_to_targets,
        }

    def get_kasa_host(self, smart_devices, alias):
        for dev in smart_devices:
            if dev['alias'] == alias:
                return dev['host']
        return None

    def kasa_devices_to_targets(self, kasa_devices, smart_devices):
        """Convert [{name: <alias>, ...}] into [{target: <host>, ...}] for the devices option.

        smart_devices is the discover module's smart_devices result. Keys other
        than name (state, brightness, transition, ...) are passed through.
        """
        devices = []
        unresolved = []
        for device in kasa_devices:
            entry = {k: v for k, v in device.items() if k != 'name'}
            if 'target' not in entry:
                host = self.get_kasa_host(smart_devices, device.get('name'))
                if host is None:
                    unresolved.append(str(device.get('name')))
                    continue
                entry['target'] = host
            devices.append(entry)
        if unresolved:
            raise AnsibleFilterError('Could not resolve Kasa device(s) by alias: %s' % ', '.join(unresolved))
        return devices
