# Elica Getup - Home Assistant Custom Integration

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/custom-components/hacs)
[![GitHub release](https://img.shields.io/github/release/dariocaregnato/homeassistant_elica_getup.svg)](https://github.com/dariocaregnato/homeassistant_elica_getup/releases)
[![License](https://img.shields.io/github/license/dariocaregnato/homeassistant_elica_getup.svg)](LICENSE)

**DISCLAIMER**: This is an **unofficial** integration for Elica Getup hoods. It is not affiliated with, endorsed by, or supported by Elica. Use at your own risk. By using this integration, you acknowledge and accept all risks associated with it, including potential issues with your device or Elica account. The author assumes no responsibility for any damages or issues that may arise from using this integration.

## Overview

Custom Home Assistant integration for controlling Elica Getup kitchen hoods via the Elica cloud API. This integration creates a single device with multiple entities for complete hood control.

## Features

This integration creates a single device with the following entities:

### Main Entities
- **Fan** (`fan.getup_fan`): Hood fan control with 5 preset modes
  - Speed 1, 2, 3
  - Boost 1, Boost 2
- **Light** (`light.getup_light`): Light control with brightness adjustment
- **Position** (`cover.getup_position`): Hood movement control (open/close)

### Sensors & Maintenance Buttons
- **Grease Filter** (`sensor.getup_filter_grease`): Grease filter remaining efficiency percentage (with `status` and `last_reset` attributes)
- **Carbon Filter** (`sensor.getup_filter_carbon`): Carbon filter remaining efficiency percentage (with `status` and `last_reset` attributes)
- **Reset Grease Filter** (`button.getup_reset_filter_grease`): Resets the grease filter saturation counter on Elica Cloud
- **Reset Carbon Filter** (`button.getup_reset_filter_carbon`): Resets the carbon filter saturation counter on Elica Cloud

## Requirements

- An Elica GetUp downdraft hood already paired in the official **Elica Connect** app in **Cloud mode** (not Wi-Fi Direct).
- Home Assistant `2024.12.0` or newer.

## Installation

### Via Home Assistant Marketplace (2026.11+) / HACS (Recommended)

1. Open **Settings → Marketplace** (or **HACS → Integrations** on Home Assistant 2026.10 and older)
2. Click the three dots (`⋮`) in the top right corner and select **Add from link** / **Custom repositories**
3. Add repository URL: `https://github.com/dariocaregnato/homeassistant_elica_getup`
4. Select category **Integration**
5. Search for **Elica Getup** and click **Download / Install**
6. Restart Home Assistant

### Manual Installation

1. Copy the `custom_components/elica_getup` folder to your `config/custom_components/` directory
2. Restart Home Assistant

## Configuration

1. Go to **Settings** → **Devices & Services**
2. Click **Add Integration**
3. Search for **Elica Getup**
4. Enter your credentials:
   - **Username**: Your Elica Connect app email address
   - **Password**: Your Elica Connect app password
   - **App Identifier**: Any random 16-character hexadecimal string (e.g., `a1b2c3d4e5f60718`). **You do not need to extract it from your phone** — just make one up or keep the suggested example.
   - **Device Name**: Custom name for your device (default: `Elica Getup`)

## Dashboard Example

Using [Mushroom Cards](https://github.com/piitaya/lovelace-mushroom), you can create a beautiful control interface for your Getup hood.

![Dashboard Example](assets/dashboard.png)

### Lovelace Card Configuration

```yaml
type: vertical-stack
cards:
  - type: custom:mushroom-title-card
    title: Elica GetUp
  - type: horizontal-stack
    cards:
      - type: custom:mushroom-cover-card
        entity: cover.getup_position
        name: Posizione
        show_buttons_control: true
        card_mod:
          style: |
            mushroom-shape-icon {
              {% if is_state('cover.getup_position', 'opening') or is_state('cover.getup_position', 'closing') %}
                animation: blink 1s linear infinite;
              {% endif %}
            }
            @keyframes blink {
              50% { opacity: 0.5; }
            }
      - type: custom:mushroom-light-card
        entity: light.getup_light
        name: Luce
        show_brightness_control: true
        use_light_color: true
        collapsible_controls: false
  - type: vertical-stack
    cards:
      - type: custom:mushroom-fan-card
        entity: fan.getup_fan
        name: Aspirazione
        icon_animation: true
        show_percentage_control: false
        card_mod:
          style: |
            ha-card {
              box-shadow: none;
              border-bottom: none;
              background: none;
            }
            mushroom-shape-icon {
              {% set speed = state_attr('fan.getup_fan', 'preset_mode') %}
              --icon-color: 
                {% if is_state('fan.getup_fan', 'off') %} var(--rgb-disabled)
                {% elif speed == '1' %} var(--rgb-green)
                {% elif speed == '2' %} var(--rgb-blue)
                {% elif speed == '3' %} var(--rgb-orange)
                {% else %} var(--rgb-red) {% endif %};
              
              animation: 
                {% if is_state('fan.getup_fan', 'on') %}
                  {% if speed == '1' %} rotation 2s linear infinite
                  {% elif speed == '2' %} rotation 1.2s linear infinite
                  {% elif speed == '3' %} rotation 0.8s linear infinite
                  {% else %} rotation 0.4s linear infinite {% endif %}
                {% else %} none {% endif %};
            }
            @keyframes rotation {
              0% { transform: rotate(0deg); }
              100% { transform: rotate(360deg); }
            }
      - type: custom:mushroom-chips-card
        alignment: center
        chips:
          - type: template
            content: "OFF"
            icon: mdi:power
            icon_color: "{% if is_state('fan.getup_fan', 'off') %}grey{% endif %}"
            tap_action:
              action: perform-action
              perform_action: fan.turn_off
              target:
                entity_id: fan.getup_fan
          - type: template
            content: "1"
            icon_color: >-
              {% if is_state_attr('fan.getup_fan', 'preset_mode', '1')
              %}green{% endif %}
            tap_action:
              action: perform-action
              perform_action: fan.set_preset_mode
              data:
                preset_mode: "1"
              target:
                entity_id: fan.getup_fan
          - type: template
            content: "2"
            icon_color: >-
              {% if is_state_attr('fan.getup_fan', 'preset_mode', '2')
              %}blue{% endif %}
            tap_action:
              action: perform-action
              perform_action: fan.set_preset_mode
              data:
                preset_mode: "2"
              target:
                entity_id: fan.getup_fan
          - type: template
            content: "3"
            icon_color: >-
              {% if is_state_attr('fan.getup_fan', 'preset_mode', '3')
              %}orange{% endif %}
            tap_action:
              action: perform-action
              perform_action: fan.set_preset_mode
              data:
                preset_mode: "3"
              target:
                entity_id: fan.getup_fan
          - type: template
            content: B1
            icon_color: >-
              {% if is_state_attr('fan.getup_fan', 'preset_mode', 'Boost 1')
              %}red{% endif %}
            tap_action:
              action: perform-action
              perform_action: fan.set_preset_mode
              data:
                preset_mode: Boost 1
              target:
                entity_id: fan.getup_fan
          - type: template
            content: B2
            icon_color: >-
              {% if is_state_attr('fan.getup_fan', 'preset_mode', 'Boost 2')
              %}red{% endif %}
            tap_action:
              action: perform-action
              perform_action: fan.set_preset_mode
              data:
                preset_mode: Boost 2
              target:
                entity_id: fan.getup_fan
        card_mod:
          style: |
            ha-card {
              box-shadow: none;
              background: none;
              padding-top: 0;
            }
  - type: custom:mushroom-chips-card
    alignment: center
    chips:
      - type: template
        content: "Grassi: {{ states('sensor.getup_filter_grease') }}%"
        icon: mdi:filter-outline
        icon_color: >-
          {% set v = states('sensor.getup_filter_grease') | int(0) %}
          {% if v <= 20 %}red{% elif v <= 40 %}orange{% else %}green{% endif %}
      - type: template
        content: "Carbone: {{ states('sensor.getup_filter_carbon') }}%"
        icon: mdi:molecule
        icon_color: >-
          {% set v = states('sensor.getup_filter_carbon') | int(0) %}
          {% if v <= 20 %}red{% elif v <= 40 %}orange{% else %}blue{% endif %}
    card_mod:
      style: |
        ha-card {
          box-shadow: none;
          background: none;
        }
  - type: custom:mushroom-chips-card
    alignment: center
    chips:
      - type: template
        content: "Reset grassi"
        icon: mdi:restart
        icon_color: grey
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.getup_reset_filter_grease
          confirmation:
            text: "This will reset the grease filter counter to 100%. Confirm only if you just cleaned the filter."
      - type: template
        content: "Reset carbone"
        icon: mdi:restart
        icon_color: grey
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.getup_reset_filter_carbon
          confirmation:
            text: "This will reset the carbon filter counter to 100%. Confirm only if you just regenerated or replaced the filter."
    card_mod:
      style: |
        ha-card {
          box-shadow: none;
          background: none;
          padding-top: 0;
        }
```

## Options

After setup, you can adjust behavior from **Settings** → **Devices & Services** → **Elica Getup** → **Configure**:

- **Polling interval** (`15–300` seconds, default `30`s): How frequently the coordinator polls the Elica cloud API.
- **Hood open/close duration** (`5–60` seconds, default `28`s): Expected physical duration of the downdraft movement.
- **Auto-close on fan off** (default `off`): If enabled, turning off the fan also shuts off the light and lowers the hood automatically (handy for single-command voice control like *"Hey Google, turn off the hood"*).

## Google Home & Voice Control (Matter Hub — RiDDiX)

This integration is designed to work smoothly with [RiDDiX Home-Assistant-Matter-Hub](https://github.com/RiDDiX/home-assistant-matter-hub) and Google Home / Apple Home / Alexa:

- **Non-blocking commands**: Raising or lowering the hood (and auto-raising when turning on the fan or light) runs in a cancellable background task so Matter / Google Home never hits command timeouts.
- **Accurate speed steps (`20%`–`100%`)**: The 5 speeds (`1`, `2`, `3`, `Boost 1`, `Boost 2`) map cleanly to Matter `FanControl` percentages (`20%`, `40%`, `60%`, `80%`, `100%`), and turning off from `Boost 1` / `Boost 2` resets the boost flag cleanly.
- **Composed Device (RiDDiX v2.1+)**: In RiDDiX Matter Hub you can group `fan.*`, `light.*`, and `cover.*` into a single **User Composed Device** (or assign separate `customName`s in Entity Mapping such as *"Cappa"*, *"Luce Cappa"*, *"Movimento Cappa"* for natural voice commands).
- **Optional Filter Monitoring (Air Purifier mapping)**: In RiDDiX Entity Mapping, mapping the fan entity as an **Air Purifier** and linking `sensor.*_filter_carbon` (or `sensor.*_filter_grease`) as its **Filter Life Sensor** surfaces remaining filter percentage directly in Google Home and Apple Home.
- **Single-command voice shutdown**: If you want *"Hey Google, turn off the hood"* to also lower the hood automatically, enable **Automatically close hood when turning off fan** in the integration options (no Google Home Cover Automation needed).

## Technical Notes

- Uses a Home Assistant `DataUpdateCoordinator` with shared `aiohttp` session, timeouts, automatic OAuth token refresh on `401`, and `ConfigEntryAuthFailed` re-authentication support.
- Hood movement (open/close) takes approximately 28 seconds and is tracked asynchronously; rapid Open/Close taps cancel the previous movement task cleanly without state flickering.
- Before turning on the fan or light while the hood is closed, the hood raises automatically and queues the target fan speed / brightness so it is applied reliably once raised.
- All communication is done via Elica's cloud API.

## Troubleshooting

### Authentication Failed
- Verify your Elica Connect app credentials are correct
- The App Identifier can be any random 16-character hex string — e.g. `a1b2c3d4e5f60718`

### Entities Not Updating
- Check your internet connection
- Verify the Elica cloud service is operational
- Check Home Assistant logs for errors

## Support

For issues, questions, or feature requests, please open an issue on [GitHub](https://github.com/dariocaregnato/homeassistant_elica_getup/issues).

## Disclaimer

This integration is provided "as is" without warranty of any kind. The author is not responsible for any damage to your device, loss of data, or any other issues that may arise from using this integration. Use at your own risk.

This is an independent project and is not affiliated with, endorsed by, or supported by Elica S.p.A.

## License

MIT License - see [LICENSE](LICENSE) file for details.

## Credits

Developed by [@dariocaregnato](https://github.com/dariocaregnato) for the Home Assistant community.
