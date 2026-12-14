#!/usr/bin/python

# Copyright: (c) 2022, Zach LeBlanc <zjleblanc3@gmail.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

DOCUMENTATION = r'''
---
module: smart_dimmer

short_description: Automate kasa smart devices with dimming capabilities

# If this is part of a collection, you need to use semantic versioning,
# i.e. the version is of the form "2.5.0" and not "2.4".
version_added: "1.0.0"

description:
    - Use this module to automate Kasa smart devices with dimming capabilities in your home or business.
    - Any device exposing a light interface with brightness control (dimmer switches, dimmable bulbs, light strips) is supported.

options:
    target:
        description:
            - The target ip address(es) for the smart dimmer(s).
            - Exactly one of O(target) or O(devices) is required.
        required: false
        type: list
        elements: str
    devices:
        description:
            - A list of dimmers to manage in a single task, each with its own desired settings.
            - Devices are connected to and updated concurrently.
            - Top-level O(state), O(brightness), and O(transition) are used as defaults for entries that do not set them.
            - Mutually exclusive with O(target), O(alias), and O(mac).
        required: false
        type: list
        elements: dict
        suboptions:
            target:
                description: The ip address of the smart dimmer.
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
            brightness:
                description: The desired brightness of the smart device.
                required: false
                type: int
            transition:
                description: Transition time to desired brightness/state (ms).
                required: false
                type: int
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
    brightness:
        description:
            - The desired brightness of the smart device(s).
            - When used with O(devices), the default for entries that do not set O(devices[].brightness).
        required: false
        type: int
    transition:
        description:
            - Transition time to desired brightness/state (ms).
            - When used with O(devices), the default for entries that do not set O(devices[].transition).
        required: false
        type: int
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
- name: Get smart dimmer info
  zjleblanc.kasa.smart_dimmer:
    target: 192.168.0.100

- name: Set smart dimmer alias
  zjleblanc.kasa.smart_dimmer:
    target: 192.168.0.100
    alias: "Backyard Lights"

- name: Turn smart dimmer on
  zjleblanc.kasa.smart_dimmer:
    target: 192.168.0.100
    state: enabled
    brightness: 50
    transition: 100

- name: Turn smart dimmers off
  zjleblanc.kasa.smart_dimmer:
    target:
      - 192.168.0.100
      - 192.168.0.101
      - 192.168.0.102
    state: disabled
    transition: 100

- name: Set different brightness levels in one task
  zjleblanc.kasa.smart_dimmer:
    transition: 500
    devices:
      - target: 192.168.0.100
        state: enabled
        brightness: 80
      - target: 192.168.0.101
        state: enabled
        brightness: 20
      - target: 192.168.0.102
        state: disabled
'''

RETURN = r'''
smart_dimmers:
    description: The target smart dimmer info, keyed by host
    type: dict
    returned: success
not_found:
    description: Targets that could not be reached or are not dimmable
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
    get_dimmer_info,
    get_light,
    get_on_since,
    is_dimmable,
    kasa_auth_argument_spec,
    kasa_auth_required_together,
    set_power,
)


async def apply_dimmer(smart_dimmer, spec):
    """Apply the desired settings in spec to a connected dimmable device.

    Returns (current_state, changed).
    """
    alias = spec.get('alias')
    mac = spec.get('mac')
    state = spec.get('state')
    brightness = spec.get('brightness')
    transition = spec.get('transition')

    if mac and not hasattr(smart_dimmer, 'set_mac'):
        raise ValueError('Device does not support setting the mac address')

    original_state = get_dimmer_info(smart_dimmer)

    if alias:
        await smart_dimmer.set_alias(alias)
    if mac:
        await smart_dimmer.set_mac(mac)
    if brightness is not None:
        await get_light(smart_dimmer).set_brightness(brightness, transition=transition)
    if state == 'enabled':
        await set_power(smart_dimmer, True, transition=transition)
    elif state == 'disabled':
        await set_power(smart_dimmer, False, transition=transition)

    await smart_dimmer.update()
    current_state = get_dimmer_info(smart_dimmer)
    changed = original_state != current_state
    # Do not evaluate on_since as part of changed
    current_state['on_since'] = get_on_since(smart_dimmer)
    return current_state, changed


async def manage_dimmers(module, specs, result):
    targets = [spec['target'] for spec in specs]

    not_found = {}
    connected = []
    smart_dimmers = {}
    try:
        connections = await asyncio.gather(
            *(connect_device(module, target) for target in targets),
            return_exceptions=True,
        )
        # Track every live connection first so all of them get closed
        connected.extend(d for d in connections if d is not None and not isinstance(d, BaseException))
        for target, dimmer in zip(targets, connections):
            if isinstance(dimmer, KasaException):
                not_found[target] = str(dimmer)
            elif isinstance(dimmer, BaseException):
                raise dimmer
            elif dimmer is None:
                not_found[target] = 'No device responded'
            elif not is_dimmable(dimmer):
                not_found[target] = 'Device is not dimmable (%s)' % dimmer.device_type
            else:
                smart_dimmers[target] = dimmer

        if not_found:
            result['not_found'] = list(not_found)
            return 'Failed to find at least one target dimmer: %s' % '; '.join('%s: %s' % kv for kv in not_found.items())

        outcomes = await asyncio.gather(
            *(apply_dimmer(smart_dimmers[spec['target']], spec) for spec in specs),
            return_exceptions=True,
        )

        result['smart_dimmers'] = {}
        errors = []
        for spec, outcome in zip(specs, outcomes):
            smart_dimmer = smart_dimmers[spec['target']]
            if isinstance(outcome, (KasaException, ValueError)):
                errors.append('%s: %s' % (smart_dimmer.host, outcome))
                continue
            if isinstance(outcome, BaseException):
                raise outcome
            current_state, changed = outcome
            result['smart_dimmers'][smart_dimmer.host] = current_state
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
        defaults = dict(state=params['state'], brightness=params['brightness'], transition=params['transition'])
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
    else:
        targets = params['target']
        if not targets:
            module.fail_json(msg='Must specify at least one target', **result)
        if len(targets) > 1 and (params['alias'] or params['mac']):
            module.fail_json(msg='Cannot set alias/mac for more than one device', **result)
        specs = [
            dict(
                target=target,
                state=params['state'],
                brightness=params['brightness'],
                transition=params['transition'],
                alias=params['alias'],
                mac=params['mac'],
            )
            for target in targets
        ]

    for spec in specs:
        brightness = spec.get('brightness')
        if brightness is not None and (brightness < 0 or brightness > 100):
            module.fail_json(msg='Invalid brightness for %s: must be [0-100]' % spec['target'], **result)
    return specs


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
                brightness=dict(type='int', required=False),
                transition=dict(type='int', required=False),
                alias=dict(type='str', required=False),
                mac=dict(type='str', required=False),
            ),
        ),
        state=dict(type='str', required=False, default=None, choices=['enabled', 'disabled', 'updated']),
        brightness=dict(type='int'),
        transition=dict(type='int'),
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

    error = asyncio.run(manage_dimmers(module, specs, result))
    if error:
        module.fail_json(msg=error, **result)
    module.exit_json(**result)


if __name__ == '__main__':
    main()
