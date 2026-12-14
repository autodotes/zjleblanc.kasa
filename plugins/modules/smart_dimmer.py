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
        description: The target ip address(es) for the smart dimmer(s)
        required: true
        type: list
        elements: str
    state:
        description: The desired state of the smart device
        required: false
        type: str
        choices:
            - enabled
            - disabled
            - updated
    brightness:
        description: The desired brightness of the smart device
        required: false
        type: int
    transition:
        description: Transition time to desired brightness/state (ms)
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


async def manage_dimmers(module, result):
    alias = module.params['alias']
    state = module.params['state']
    mac = module.params['mac']
    targets = module.params['target']
    brightness = module.params['brightness']
    transition = module.params['transition']

    not_found = {}
    connected = []
    smart_dimmers = {}
    try:
        for target in targets:
            try:
                dimmer = await connect_device(module, target)
            except KasaException as e:
                not_found[target] = str(e)
                continue
            if dimmer is None:
                not_found[target] = 'No device responded'
                continue
            connected.append(dimmer)
            if not is_dimmable(dimmer):
                not_found[target] = 'Device is not dimmable (%s)' % dimmer.device_type
                continue
            smart_dimmers[target] = dimmer

        if not_found:
            result['not_found'] = list(not_found)
            return 'Failed to find at least one target dimmer: %s' % '; '.join('%s: %s' % kv for kv in not_found.items())

        result['smart_dimmers'] = {}
        for smart_dimmer in smart_dimmers.values():
            original_state = get_dimmer_info(smart_dimmer)

            if mac and not hasattr(smart_dimmer, 'set_mac'):
                return 'Device %s does not support setting the mac address' % smart_dimmer.host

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
            result['smart_dimmers'][smart_dimmer.host] = current_state
            result['changed'] = result['changed'] or (original_state != current_state)
            # Do not evaluate on_since as part of changed
            current_state['on_since'] = get_on_since(smart_dimmer)
    except KasaException as e:
        return 'Kasa device error: %s' % e
    finally:
        await disconnect_all(connected)

    return None


def main():
    module_args = dict(
        target=dict(type='list', elements='str', required=True),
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
        supports_check_mode=True
    )
    check_kasa_lib(module)

    if module.check_mode:
        module.exit_json(**result)

    targets = module.params['target']
    brightness = module.params['brightness']
    if not targets:
        module.fail_json(msg='Must specify at least one target', **result)
    if brightness is not None and (brightness < 0 or brightness > 100):
        module.fail_json(msg='Invalid brightness: must be [0-100]', **result)
    if len(targets) > 1 and (module.params['alias'] or module.params['mac']):
        module.fail_json(msg='Cannot set alias/mac for more than one device', **result)

    error = asyncio.run(manage_dimmers(module, result))
    if error:
        module.fail_json(msg=error, **result)
    module.exit_json(**result)


if __name__ == '__main__':
    main()
