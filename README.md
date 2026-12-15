# Ansible Collection - zjleblanc.kasa

The kasa collection contains modules for automating [Kasa Smart](https://www.kasasmart.com/) devices.

[Galaxy](https://galaxy.ansible.com/ui/repo/published/zjleblanc/kasa/) | [Changelog](CHANGELOG.md)

## Requirements

- Python >= 3.11 on the host running the modules
- [python-kasa](https://github.com/python-kasa/python-kasa) 0.13.x (`pip install -r requirements.txt`)

## Authentication

Newer Kasa firmware and Tapo devices (KLAP/AES protocols) require your TP-Link cloud account credentials. Every module accepts `username` and `password`. Credentials are resolved in this order:

1. `username` / `password` module parameters
2. `KASA_USERNAME` / `KASA_PASSWORD` environment variables on the controller (e.g. injected by an Automation Controller credential)
3. `KASA_USERNAME` / `KASA_PASSWORD` environment variables on the managed host

Legacy devices that do not need authentication ignore these values.

### Automation Controller / AWX credential type

Run `playbooks/configure_credential_type.yml` (requires `ansible.controller`) or create a credential type manually with:

Input configuration:
```yaml
fields:
  - id: username
    type: string
    label: Username
  - id: password
    type: string
    label: Password
    secret: true
required:
  - username
  - password
```

Injector configuration:
```yaml
env:
  KASA_USERNAME: "{{ username }}"
  KASA_PASSWORD: "{{ password }}"
```

Attach a credential of this type to your job template; tasks need no credential parameters.

## Content

### Modules

#### discover

The discover module can be used to find Kasa smart devices on your network and return useful information about them.

Example:
```yaml
    - name: Discover smart devices
      zjleblanc.kasa.discover:
```

Output:
```json
{
    "changed": true,
    "smart_devices": [
        {
            "alias": "Kitchen Lights",
            "host": "192.168.0.100",
            "hw_info": {
                "dev_name": "Smart Wi-Fi Light Switch",
                "hwId": "<id>",
                "hw_ver": "5.0",
                "mac": "<mac>",
                "mic_type": "IOT.SMARTPLUGSWITCH",
                "oemId": "<oem>",
                "sw_ver": "1.0.9 Build 221011 Rel.195547"
            },
            "model": "HS200(US)",
            "on": false,
            "type": "DeviceType.Plug"
        },
        ...
    ]
}
```

#### smart_device

The smart_device module can be used to find Kasa smart devices on your network and return useful information about them.

Examples:
```yaml
    - name: Get info about known smart device
      zjleblanc.kasa.smart_device:
        target: 192.168.0.100

    - name: Set alias for known smart device
      zjleblanc.kasa.smart_device:
        target: 192.168.0.100
        alias: Entryway Lights

    - name: Turn on known smart device
      zjleblanc.kasa.smart_device:
        target: 192.168.0.100
        state: enabled

    - name: Turn off known smart devices
      zjleblanc.kasa.smart_device:
        target:
            - 192.168.0.100
            - 192.168.0.101
            - 192.168.0.102
        state: enabled

    - name: Manage several devices with different settings in one task
      zjleblanc.kasa.smart_device:
        devices:
          - target: 192.168.0.100
            state: enabled
          - target: 192.168.0.101
            state: disabled
          - target: 192.168.0.102
            alias: Porch Light

    - name: Manage devices by alias using discovery results
      zjleblanc.kasa.smart_device:
        devices: "{{ kasa_devices | zjleblanc.kasa.kasa_devices_to_targets(r_discovery.smart_devices) }}"
      vars:
        kasa_devices:
          - name: Kitchen Lights
            state: enabled
          - name: Porch Light
            state: disabled

    - name: Control one socket of a two-socket outdoor plug (EP40)
      zjleblanc.kasa.smart_device:
        target: 192.168.0.120
        socket: Front Yard Lights   # socket alias, or 0-based index such as "1"
        state: enabled

    - name: Mix single plugs and individual sockets by alias
      zjleblanc.kasa.smart_device:
        devices: "{{ kasa_devices | zjleblanc.kasa.kasa_devices_to_targets(r_discovery.smart_devices) }}"
      vars:
        kasa_devices:
          - name: Front Porch Lights   # HS200
            state: enabled
          - name: Front Yard Lights    # EP40 socket
            state: enabled
          - name: Front Yard Slot      # EP40 socket
            state: disabled
```

Multi-socket devices (such as the EP40 outdoor plug or power strips) share one IP address. Use `socket` to control a single socket by its alias or 0-based index; without `socket`, the action applies to the whole device. `kasa_devices_to_targets` resolves socket aliases from `discover` results to `target` + `socket` automatically. Settings for sockets on the same device are applied in order over one connection, and the result has one entry per host with a `children` list showing each socket's state:

```json
"192.168.0.120": {
    "alias": "Front Yard Plug",
    "host": "192.168.0.120",
    "model": "EP40(US)",
    "on": true,
    "type": "DeviceType.Strip",
    "children": [
        {"alias": "Front Yard Lights", "id": "<id>00", "index": 0, "on": true},
        {"alias": "Front Yard Slot", "id": "<id>01", "index": 1, "on": false}
    ],
    ...
}
```

Use `devices` instead of looping over the module: the module runs once and connects to and updates all devices concurrently. Top-level `state` is used as the default for entries that omit it. `devices` is mutually exclusive with `target`, `alias`, and `mac`.

Output:
```json
{
    "changed": true,
    "smart_devices": {
        "192.168.0.100": {
            "alias": "Kitchen Lights",
            "host": "192.168.0.100",
            "hw_info": {
                "dev_name": "Smart Wi-Fi Light Switch",
                "hwId": "<id>",
                "hw_ver": "5.0",
                "mac": "<mac>",
                "mic_type": "IOT.SMARTPLUGSWITCH",
                "oemId": "<oem>",
                "sw_ver": "1.0.9 Build 221011 Rel.195547"
            },
            "model": "HS200(US)",
            "on": true,
            "type": "DeviceType.Plug"
        },
        ...
    }
}
```

#### smart_dimmer

The smart_dimmer module can be used to find Kasa smart dimmers on your network and return useful information about them.

Examples:
```yaml
    - name: Get info about known smart dimmer
      zjleblanc.kasa.smart_dimmer:
        target: 192.168.0.100

    - name: Set alias for known smart dimmer
      zjleblanc.kasa.smart_dimmer:
        target: 192.168.0.100
        alias: Outdoor Dimming Lights

    - name: Turn on known smart dimmer
      zjleblanc.kasa.smart_dimmer:
        target: 192.168.0.100
        state: enabled

    - name: Turn off known smart dimmers
      zjleblanc.kasa.smart_dimmer:
        target:
            - 192.168.0.100
            - 192.168.0.101
            - 192.168.0.102
        brightness: 50
        transition: 100
        state: enabled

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
```

As with `smart_device`, `devices` handles all dimmers concurrently in one module run. Top-level `state`, `brightness`, and `transition` are used as defaults for entries that omit them.

Output:
```json
{
    "changed": false,
    "smart_dimmers": {
        "192.168.0.100": {
            "alias": "Outdoor Dimming Lights",
            "brightness": 75,
            "host": "192.168.0.100",
            "hw_info": {
                "dev_name": "Wi-Fi Smart Dimmer",
                "hwId": "50B3F5C5DF12106A8C85E8903749DF1B",
                "hw_ver": "3.0",
                "mac": "6C:5A:B0:EE:8F:07",
                "mic_type": "IOT.SMARTPLUGSWITCH",
                "oemId": "774577CB2E1782A8BA53CDBBA136FAE6",
                "sw_ver": "1.0.3 Build 210202 Rel.190636"
            },
            "model": "HS220(US)",
            "on": false,
            "on_since": null,
            "type": "DeviceType.Dimmer"
        },
        ...
    }
}
```
