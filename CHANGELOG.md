# Changelog

All notable changes to this project will be documented in this file.
Releases are also published automatically on [GitHub Releases](https://github.com/narioinc/picokvm-ha/releases).

## [0.1.2]

- Added brand assets (`icon.png`, `icon@2x.png`, `logo.png`, `logo@2x.png`, `dark_logo.png`, `dark_logo@2x.png`) for Home Assistant & HACS Marketplace.
- Added official Home Assistant integration `categories` to `manifest.json`.
- Added Home Assistant diagnostics support (`diagnostics.py`) with password redaction.
- Added GitHub issue templates for bug reports and feature requests.

## [0.1.1]

- Added ATX **Power off (long press)** button entity and `picokvm.power_long_press` service (`setIOStatus`).
- Added automated GitHub Actions release workflow for HACS update notifications.

## [0.1.0]

- Initial release with native async `aiohttp` JSON-RPC 2.0 + cookie-auth client, UI config flow (user/reauth/reconfigure/options), binary sensors, sensors, buttons, and HID/WoL/virtual-media/RPC services.
