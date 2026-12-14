# Plugins - zjleblanc.kasa

```
plugins
├── README.md
├── action
│   ├── discover.py
│   ├── smart_device.py
│   └── smart_dimmer.py
├── doc_fragments
│   └── auth.py
├── filter
│   └── kasa.py
├── module_utils
│   └── common.py
├── modules
│   ├── discover.py
│   ├── smart_device.py
│   └── smart_dimmer.py
└── plugin_utils
    └── kasa_action.py
```

The action plugins pass `KASA_USERNAME` / `KASA_PASSWORD` from the controller environment to the modules when the task does not set `username` / `password`.
