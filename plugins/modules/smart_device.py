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
        description: The target ip address(es) for the smart device(s)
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


async def manage_devices(module, result):
    alias = module.params['alias']
    state = module.params['state']
    mac = module.params['mac']
    targets = module.params['target']

    not_found = {}
    smart_devices = {}
    try:
        for target in targets:
            try:
                dev = await connect_device(module, target)
            except KasaException as e:
                not_found[target] = str(e)
                continue
            if dev is None:
                not_found[target] = 'No device responded'
            else:
                smart_devices[target] = dev

        if not_found:
            result['not_found'] = list(not_found)
            return 'Failed to find at least one target: %s' % '; '.join('%s: %s' % kv for kv in not_found.items())

        result['smart_devices'] = {}
        for smart_device in smart_devices.values():
            original_state = get_device_info(smart_device)

            if mac and not hasattr(smart_device, 'set_mac'):
                return 'Device %s does not support setting the mac address' % smart_device.host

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
            result['smart_devices'][smart_device.host] = current_state
            result['changed'] = result['changed'] or (original_state != current_state)
            # Do not evaluate on_since as part of changed
            current_state['on_since'] = get_on_since(smart_device)
    except KasaException as e:
        return 'Kasa device error: %s' % e
    finally:
        await disconnect_all(smart_devices.values())

    return None


def main():
    module_args = dict(
        target=dict(type='list', elements='str', required=True),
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
        supports_check_mode=True
    )
    check_kasa_lib(module)

    if module.check_mode:
        module.exit_json(**result)

    targets = module.params['target']
    if not targets:
        module.fail_json(msg='Must specify at least one target', **result)
    if len(targets) > 1 and (module.params['alias'] or module.params['mac']):
        module.fail_json(msg='Cannot set alias/mac for more than one device', **result)

    error = asyncio.run(manage_devices(module, result))
    if error:
        module.fail_json(msg=error, **result)
    module.exit_json(**result)


if __name__ == '__main__':
    main()
