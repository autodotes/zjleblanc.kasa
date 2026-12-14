#!/usr/bin/python

# Copyright: (c) 2022, Zach LeBlanc <zjleblanc3@gmail.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

DOCUMENTATION = r'''
---
module: smart_device

short_description: Automate kasa smart devices

# If this is part of a collection, you need to use semantic versioning,
# i.e. the version is of the form "2.5.0" and not "2.4".
version_added: "1.0.0"

description: Use this module to automate Kasa smart devices in your home or business.

options:
    target:
        description:
            - The target ip address(es) for the smart device(s).
            - Exactly one of O(target) or O(devices) is required.
        required: false
        type: list
        elements: str
    devices:
        description:
            - A list of devices to manage in a single task, each with its own desired settings.
            - Devices are connected to and updated concurrently.
            - Top-level O(state) is used as the default for entries that do not set it.
            - Mutually exclusive with O(target), O(alias), and O(mac).
        required: false
        type: list
        elements: dict
        suboptions:
            target:
                description: The ip address of the smart device.
                required: true
                type: str
            state:
                description: The desired state of the smart device.
                required: false
                type: str
                choices:
                    - enabled
                    - disabled
                    - updated
            alias:
                description: The smart device alias (as shown in Kasa app).
                required: false
                type: str
            mac:
                description:
                    - The smart device mac address.
                    - Only supported by devices using the legacy IOT protocol.
                required: false
                type: str
    state:
        description:
            - The desired state of the smart device(s).
            - When used with O(devices), the default for entries that do not set O(devices[].state).
        required: false
        type: str
        choices:
            - enabled
            - disabled
            - updated
    alias:
        description: The smart device alias (as shown in Kasa app).
        required: false
        type: str
    mac:
        description:
            - The smart device mac address.
            - Only supported by devices using the legacy IOT protocol.
        required: false
        type: str

extends_documentation_fragment:
    - zjleblanc.kasa.auth

author:
    - Zach LeBlanc (@zjleblanc)
'''

EXAMPLES = r'''
- name: Get smart device info
  zjleblanc.kasa.smart_device:
    target: 192.168.0.100

- name: Get smart devices info
  zjleblanc.kasa.smart_device:
    target:
      - 192.168.0.100
      - 192.168.0.101
      - 192.168.0.102

- name: Set smart device alias
  zjleblanc.kasa.smart_device:
    target: 192.168.0.100
    alias: "Backyard Lights"

- name: Turn smart device on
  zjleblanc.kasa.smart_device:
    target: 192.168.0.100
    state: enabled

- name: Turn smart devices off
  zjleblanc.kasa.smart_device:
    target:
      - 192.168.0.100
      - 192.168.0.101
      - 192.168.0.102
    state: disabled

- name: Turn on a device that requires authentication
  zjleblanc.kasa.smart_device:
    target: 192.168.0.110
    state: enabled
    username: "{{ kasa_username }}"
    password: "{{ kasa_password }}"

- name: Manage several devices with different settings in one task
  zjleblanc.kasa.smart_device:
    devices:
      - target: 192.168.0.100
        state: enabled
      - target: 192.168.0.101
        state: disabled
      - target: 192.168.0.102
        alias: "Porch Light"
'''

RETURN = r'''
smart_devices:
    description: The target smart device info, keyed by host
    type: dict
    returned: success
not_found:
    description: Targets that could not be reached
    type: list
    elements: str
    returned: failure
'''

import asyncio

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.zjleblanc.kasa.plugins.module_utils.common import (
    KasaException,
    check_kasa_lib,
    connect_device,
    disconnect_all,
    get_device_info,
    get_on_since,
    kasa_auth_argument_spec,
    kasa_auth_required_together,
    set_power,
)


async def apply_device(smart_device, spec):
    """Apply the desired settings in spec to a connected device.

    Returns (current_state, changed).
    """
    alias = spec.get('alias')
    mac = spec.get('mac')
    state = spec.get('state')

    if mac and not hasattr(smart_device, 'set_mac'):
        raise ValueError('Device does not support setting the mac address')

    original_state = get_device_info(smart_device)

    if alias:
        await smart_device.set_alias(alias)
    if mac:
        await smart_device.set_mac(mac)

    if state == 'enabled':
        await set_power(smart_device, True)
    elif state == 'disabled':
        await set_power(smart_device, False)

    await smart_device.update()
    current_state = get_device_info(smart_device)
    changed = original_state != current_state
    # Do not evaluate on_since as part of changed
    current_state['on_since'] = get_on_since(smart_device)
    return current_state, changed


async def manage_devices(module, specs, result):
    targets = [spec['target'] for spec in specs]

    not_found = {}
    connected = []
    smart_devices = {}
    try:
        connections = await asyncio.gather(
            *(connect_device(module, target) for target in targets),
            return_exceptions=True,
        )
        # Track every live connection first so all of them get closed
        connected.extend(d for d in connections if d is not None and not isinstance(d, BaseException))
        for target, dev in zip(targets, connections):
            if isinstance(dev, KasaException):
                not_found[target] = str(dev)
            elif isinstance(dev, BaseException):
                raise dev
            elif dev is None:
                not_found[target] = 'No device responded'
            else:
                smart_devices[target] = dev

        if not_found:
            result['not_found'] = list(not_found)
            return 'Failed to find at least one target: %s' % '; '.join('%s: %s' % kv for kv in not_found.items())

        outcomes = await asyncio.gather(
            *(apply_device(smart_devices[spec['target']], spec) for spec in specs),
            return_exceptions=True,
        )

        result['smart_devices'] = {}
        errors = []
        for spec, outcome in zip(specs, outcomes):
            smart_device = smart_devices[spec['target']]
            if isinstance(outcome, (KasaException, ValueError)):
                errors.append('%s: %s' % (smart_device.host, outcome))
                continue
            if isinstance(outcome, BaseException):
                raise outcome
            current_state, changed = outcome
            result['smart_devices'][smart_device.host] = current_state
            result['changed'] = result['changed'] or changed

        if errors:
            return 'Kasa device error: %s' % '; '.join(errors)
    except KasaException as e:
        return 'Kasa device error: %s' % e
    finally:
        await disconnect_all(connected)

    return None


def build_specs(module, result):
    """Normalize the target/devices inputs into a list of per-device specs."""
    params = module.params
    if params['devices'] is not None:
        defaults = dict(state=params['state'])
        specs = []
        for device in params['devices']:
            spec = dict(defaults)
            spec.update((k, v) for k, v in device.items() if v is not None)
            specs.append(spec)
        if not specs:
            module.fail_json(msg='Must specify at least one device', **result)
        targets = [spec['target'] for spec in specs]
        duplicates = sorted(set(t for t in targets if targets.count(t) > 1))
        if duplicates:
            module.fail_json(msg='Duplicate targets in devices: %s' % ', '.join(duplicates), **result)
        return specs

    targets = params['target']
    if not targets:
        module.fail_json(msg='Must specify at least one target', **result)
    if len(targets) > 1 and (params['alias'] or params['mac']):
        module.fail_json(msg='Cannot set alias/mac for more than one device', **result)
    return [
        dict(target=target, state=params['state'], alias=params['alias'], mac=params['mac'])
        for target in targets
    ]


def main():
    module_args = dict(
        target=dict(type='list', elements='str', required=False),
        devices=dict(
            type='list',
            elements='dict',
            required=False,
            options=dict(
                target=dict(type='str', required=True),
                state=dict(type='str', required=False, choices=['enabled', 'disabled', 'updated']),
                alias=dict(type='str', required=False),
                mac=dict(type='str', required=False),
            ),
        ),
        state=dict(type='str', required=False, default=None, choices=['enabled', 'disabled', 'updated']),
        alias=dict(type='str', required=False, default=None),
        mac=dict(type='str', required=False, default=None),
    )
    module_args.update(kasa_auth_argument_spec())

    result = dict(
        changed=False,
    )

    module = AnsibleModule(
        argument_spec=module_args,
        required_together=kasa_auth_required_together(),
        required_one_of=[['target', 'devices']],
        mutually_exclusive=[['target', 'devices'], ['devices', 'alias'], ['devices', 'mac']],
        supports_check_mode=True
    )
    check_kasa_lib(module)

    if module.check_mode:
        module.exit_json(**result)

    specs = build_specs(module, result)

    error = asyncio.run(manage_devices(module, specs, result))
    if error:
        module.fail_json(msg=error, **result)
    module.exit_json(**result)


if __name__ == '__main__':
    main()
