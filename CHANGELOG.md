# Changelog

All notable changes to this collection will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

### Added

- `username` / `password` options on all modules for devices requiring authentication (KLAP/AES protocols), with a shared `auth` documentation fragment. Values fall back to `KASA_USERNAME` / `KASA_PASSWORD`, resolved from task parameters, then the controller environment (via action plugins), then the managed host.
- Action plugins for `discover`, `smart_device`, and `smart_dimmer` that pass controller env credentials into the modules when the task omits them.
- `playbooks/configure_credential_type.yml` to create an Automation Controller credential type that injects `KASA_USERNAME` / `KASA_PASSWORD`.
- `discover` returns `failed_devices` for devices that responded but could not be queried.
- `meta/execution-environment.yml` so execution environment builds pick up `requirements.txt`.
- README authentication and requirements sections for KLAP/AES devices and Automation Controller credentials.
- pre-commit hooks for whitespace, YAML, secrets, shell, Python syntax, and ansible-lint.
- GitHub Actions publish workflow that tags the commit, stamps `galaxy.yml`, builds the collection, and publishes it to Ansible Galaxy.
- This changelog.

### Changed

- Require `python-kasa>=0.13.0,<0.14.0` (Python >= 3.11) and drop the `asyncio` PyPI package. Modules now use the `Device` / `Module.Light` APIs instead of the removed `SmartDevice` / `SmartDimmer` classes.
- `smart_dimmer` supports any device with a brightness-capable light module, not only `DeviceType.Dimmer`. `target` accepts a list, matching its documentation.
- `on_since` is returned as an ISO 8601 string. Device connections are closed after each run.
- `galaxy.yml` version is the `0.0.0-semantic-version` placeholder substituted at publish time. A commit message containing `#major` or `#minor` bumps that component; otherwise the workflow increments the patch version.
- Collection links now point at the `autodotes/zjleblanc.kasa` GitHub repository.
- `meta/runtime.yml` requires Ansible `>=2.15.0`, and `galaxy.yml` includes the `tools` tag required by ansible-lint.
- Module examples use the sequence indentation ansible-lint expects, and trailing whitespace and missing final newlines were normalized.

### Fixed

- `brightness: 0` and `transition` are no longer ignored when managing dimmable devices.

## [1.1.0] and earlier

Releases prior to this file being introduced were tracked only via [GitHub tags](https://github.com/autodotes/zjleblanc.kasa/tags) and commit history.
