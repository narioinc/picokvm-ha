# Luckfox PicoKVM Integration for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

Home Assistant custom integration for the [Luckfox PicoKVM](https://github.com/LuckfoxTECH/kvm) (KVM-over-IP).

This integration implements the Luckfox PicoKVM **JSON-RPC 2.0** (`POST /api/rpc`) and **session-cookie authentication** (`POST /auth/login-local`) protocol natively on Home Assistant's `aiohttp` async HTTP stack with **zero external PyPI dependencies**.

## Features

- **UI Config Flow** with automatic device ID discovery, `noPassword` and local password support, automatic re-authentication on expired sessions, Reconfigure flow, and configurable polling interval.
- **Binary Sensors**:
  - Video Signal (`video_ready`)
  - Host Keyboard LEDs: Num Lock, Caps Lock, Scroll Lock, plus optional Compose & Kana LEDs
- **Sensors**:
  - Video Resolution (e.g. `1920x1080`)
  - Video Frame Rate (`fps`)
  - Video Error (`none`, `no_signal`, `no_lock`, `out_of_range`)
  - USB Gadget State (`configured`, `suspended`, `not attached`, ...)
  - Optional diagnostic Video Width & Height (`px`)
- **Buttons**:
  - Power Button (`triggerPower`, short press)
  - Power Off (Long Press) (`setIOStatus` high for 6 s, then low — ATX force power off)
  - Reset Button (`triggerReset`)
  - USB Wakeup (`sendUsbWakeupSignal`)
  - Unmount Virtual Media (`unmountImage`)
  - Reboot PicoKVM (`reboot`)
- **Services** (usable in automations and scripts):
  - `picokvm.power_long_press` — Hold ATX power button for a custom duration (1–15 s, default 6 s)
  - `picokvm.type_text` — Type US-ASCII strings via USB HID keyboard emulation
  - `picokvm.key_press` — Press a single named key (`Enter`, `Esc`, `F2`, `ArrowUp`, etc.)
  - `picokvm.key_combo` — Send modifier combinations (`Ctrl+Alt+Del`, `Win+L`, etc.)
  - `picokvm.click` — Absolute HID mouse click (`0..32767`)
  - `picokvm.send_wol` — Broadcast Wake-on-LAN magic packet from the PicoKVM
  - `picokvm.mount_http` / `picokvm.mount_storage` / `picokvm.mount_built_in` / `picokvm.unmount_image` — Virtual media management
  - `picokvm.rpc` — Call any PicoKVM JSON-RPC 2.0 method directly (with optional response data)

## Installation

### HACS (Recommended)

1. Open **HACS** in Home Assistant.
2. Click the three-dot menu in the top right and select **Custom repositories**.
3. Add `https://github.com/narioinc/picokvm-ha` with category **Integration**.
4. Search for **Luckfox PicoKVM** and click **Download**.
5. Restart Home Assistant.
6. Go to **Settings -> Devices & Services -> Add Integration** and search for **Luckfox PicoKVM**.

### Manual Installation

1. Copy the `custom_components/picokvm` directory into your Home Assistant `/config/custom_components/picokvm` folder. For example, from the Home Assistant SSH add-on:

   ```bash
   mkdir -p /config/custom_components
   git clone --depth 1 https://github.com/narioinc/picokvm-ha.git /tmp/picokvm-ha
   cp -r /tmp/picokvm-ha/custom_components/picokvm /config/custom_components/
   rm -rf /tmp/picokvm-ha
   ```

2. Restart Home Assistant (**Settings -> System -> Restart**).
3. Go to **Settings -> Devices & Services -> Add Integration**, search for **Luckfox PicoKVM**, and enter your device URL (e.g., `http://192.168.1.50`) and password (leave blank for `noPassword` mode).

## Example Automation

```yaml
action: picokvm.key_combo
data:
  combo: "Ctrl+Alt+Del"
```

```yaml
action: picokvm.rpc
data:
  method: getJigglerState
response_variable: jiggler
```

## Protocol & Acknowledgments

Protocol design is based on the Luckfox PicoKVM firmware's public JSON-RPC 2.0 API and USB HID Boot-Protocol reports, inspired by [onurcelep/picokvm-client](https://github.com/onurcelep/picokvm-client).

## License

Apache License 2.0 — see [LICENSE](LICENSE).
