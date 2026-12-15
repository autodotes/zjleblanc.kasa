# Copyright: (c) 2022, Zach LeBlanc <zjleblanc3@gmail.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import traceback

from ansible.module_utils.basic import env_fallback, missing_required_lib

KASA_IMPORT_ERROR = None
try:
    from kasa import Device, Discover, KasaException, LightState, Module
    HAS_KASA = True
except ImportError:
    HAS_KASA = False
    KASA_IMPORT_ERROR = traceback.format_exc()
    Device = Discover = KasaException = LightState = Module = None

KASA_USERNAME_ENV = 'KASA_USERNAME'
KASA_PASSWORD_ENV = 'KASA_PASSWORD'


def kasa_auth_argument_spec():
    """Common authentication options.

    Explicit module parameters win. When unset, the values fall back to the
    KASA_USERNAME / KASA_PASSWORD environment variables. The collection's
    action plugins read those from the controller environment (e.g. an AAP
    credential injector); env_fallback covers variables set on the managed host.
    """
    return dict(
        username=dict(type='str', required=False, fallback=(env_fallback, [KASA_USERNAME_ENV])),
        password=dict(type='str', required=False, no_log=True, fallback=(env_fallback, [KASA_PASSWORD_ENV])),
    )


def kasa_auth_required_together():
    return [['username', 'password']]


def check_kasa_lib(module):
    if not HAS_KASA:
        module.fail_json(msg=missing_required_lib('python-kasa>=0.13.0'), exception=KASA_IMPORT_ERROR)


def get_credentials(module):
    """Return kwargs for python-kasa discovery/connection calls."""
    username = module.params.get('username')
    password = module.params.get('password')
    if username and password:
        return dict(username=username, password=password)
    return {}


async def connect_device(module, target):
    """Discover a single device by host, authenticate if needed, and refresh its state.

    Returns the device or None if nothing answered at the target.
    """
    device = await Discover.discover_single(target, **get_credentials(module))
    if device is None:
        return None
    await device.update()
    return device


async def disconnect_all(devices):
    for device in devices:
        try:
            await device.disconnect()
        except Exception:  # pylint: disable=broad-except
            pass


def get_light(device):
    """Return the Light module for the device, or None if the device has no light interface."""
    return device.modules.get(Module.Light)


def is_dimmable(device):
    light = get_light(device)
    return light is not None and light.has_feature('brightness')


async def set_power(device, on, transition=None):
    """Turn a device on/off, using a light transition when requested and supported."""
    light = get_light(device)
    if transition is not None and light is not None:
        await light.set_state(LightState(light_on=on, transition=transition))
    elif on:
        await device.turn_on()
    else:
        await device.turn_off()


def get_on_since(device):
    on_since = device.on_since
    return on_since.isoformat() if on_since is not None else None


def get_device_info(device):
    info = {
        "alias": device.alias,
        "host": device.host,
        "model": device.model,
        "type": str(device.device_type),
        "hw_info": device.hw_info,
        "on": device.is_on
    }
    children = getattr(device, 'children', None)
    if children:
        info["children"] = [get_child_info(child, index) for index, child in enumerate(children)]
    return info


def get_child_info(child, index):
    """Info for one socket of a multi-socket device (e.g. EP40, power strips)."""
    return {
        "alias": child.alias,
        "index": index,
        "id": child.device_id,
        "on": child.is_on,
    }


def get_socket(device, socket):
    """Resolve a socket of a multi-socket device by alias, or by 0-based index.

    Aliases take precedence over indexes. Raises ValueError if the device has no
    sockets or nothing matches.
    """
    children = list(getattr(device, 'children', None) or [])
    if not children:
        raise ValueError('Device does not have multiple sockets')
    socket = str(socket)
    for child in children:
        if child.alias == socket:
            return child
    if socket.isdigit() and int(socket) < len(children):
        return children[int(socket)]
    raise ValueError('Socket "%s" not found; available sockets: %s' % (
        socket, ', '.join('%d: %s' % (i, c.alias) for i, c in enumerate(children))))


def get_dimmer_info(dimmer):
    dimmer_info = get_device_info(dimmer)
    light = get_light(dimmer)
    dimmer_info.update({
        "brightness": light.brightness if light is not None and light.has_feature('brightness') else None
    })
    return dimmer_info
