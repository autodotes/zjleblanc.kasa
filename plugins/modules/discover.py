#!/usr/bin/python

# Copyright: (c) 2022, Zach LeBlanc <zjleblanc3@gmail.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

DOCUMENTATION = r'''
---
module: discover

short_description: Discover kasa smart devices

version_added: "1.0.0"

description:
    - Broadcast discovery queries and return information about the Kasa/Tapo smart devices that respond.
    - Devices that require authentication are only fully reported when O(username) and O(password)
      (or the E(KASA_USERNAME) and E(KASA_PASSWORD) environment variables) are provided.

options:
    target:
        description: The target address where to send the broadcast discovery queries if multi-homing (e.g. 192.168.xxx.255)
        required: false
        type: str
        default: 255.255.255.255
    timeout:
        description: How long to wait for responses (seconds)
        required: false
        type: int
        default: 5
    discovery_packets:
        description: Number of discovery packets to broadcast
        required: false
        type: int
        default: 3
    interface:
        description: Bind to specific interface
        required: false
        type: str

extends_documentation_fragment:
    - zjleblanc.kasa.auth

author:
    - Zach LeBlanc (@zjleblanc)
'''

EXAMPLES = r'''
- name: Discover Kasa smart devices on network
  zjleblanc.kasa.discover:

- name: Discover Kasa smart devices on a specific subnet
  zjleblanc.kasa.discover:
    target: 192.168.0.255

- name: Discover devices that require authentication
  zjleblanc.kasa.discover:
    username: "{{ kasa_username }}"
    password: "{{ kasa_password }}"
'''

RETURN = r'''
smart_devices:
    description:
      - The discovered Kasa smart devices.
      - Multi-socket devices (e.g. EP40 outdoor plug, power strips) include a C(children) list with the alias, index, id, and on state of each socket.
    type: list
    elements: dict
    returned: always
failed_devices:
    description: Devices that responded to discovery but could not be queried (for example, missing or invalid credentials)
    type: list
    elements: dict
    returned: when at least one device could not be queried
'''

import asyncio

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.zjleblanc.kasa.plugins.module_utils.common import (
    Discover,
    KasaException,
    check_kasa_lib,
    disconnect_all,
    get_credentials,
    get_device_info,
    kasa_auth_argument_spec,
    kasa_auth_required_together,
)


async def run_discovery(module):
    result = dict(changed=False)

    found_devices = await Discover.discover(
        target=module.params['target'],
        discovery_timeout=module.params['timeout'],
        discovery_packets=module.params['discovery_packets'],
        interface=module.params['interface'],
        **get_credentials(module)
    )

    smart_devices = []
    failed_devices = []
    try:
        for host, device in found_devices.items():
            try:
                await device.update()
                smart_devices.append(get_device_info(device))
            except KasaException as e:
                failed_devices.append({'host': host, 'error': str(e)})
    finally:
        await disconnect_all(found_devices.values())

    result['smart_devices'] = smart_devices
    if failed_devices:
        result['failed_devices'] = failed_devices
    if smart_devices:
        result['changed'] = True
    return result


def main():
    module_args = dict(
        target=dict(type='str', required=False, default='255.255.255.255'),
        timeout=dict(type='int', required=False, default=5),
        discovery_packets=dict(type='int', required=False, default=3),
        interface=dict(type='str', required=False, default=None),
    )
    module_args.update(kasa_auth_argument_spec())

    module = AnsibleModule(
        argument_spec=module_args,
        required_together=kasa_auth_required_together(),
        supports_check_mode=True
    )
    check_kasa_lib(module)

    if module.check_mode:
        module.exit_json(changed=False)

    result = asyncio.run(run_discovery(module))
    module.exit_json(**result)


if __name__ == '__main__':
    main()
