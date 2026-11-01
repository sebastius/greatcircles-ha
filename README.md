# Great Circles for Home Assistant

<img src="custom_components/greatcircles/brand/icon.png" alt="" width="96" align="right">

A custom Home Assistant integration for the **Great Circles** LED lamp by
[brainsmoke](https://github.com/brainsmoke), running the
[leddriver3d](https://github.com/brainsmoke/leddriver3d) firmware.

Fully local: it talks to the lamp's own web interface over your network, no cloud.
Each lamp becomes its own device, so you can add as many as you have.

> **Unofficial.** This project is not affiliated with or endorsed by brainsmoke.
> All credit for the lamp, its design and its firmware goes to
> [brainsmoke/leddriver3d](https://github.com/brainsmoke/leddriver3d).

## Features

For every lamp you get:

| Entity | What it does |
|---|---|
| Light | On/off, brightness, **effect** = animation, RGB colour = first colour of the running animation |
| Animation (select) | Pick an animation (Lorenz, Fire, Gradient, Spots, …) |
| Next / previous animation (buttons) | Step through the animations |
| Number entities | Sliders for each animation's settings (speed, fade, exponent, …) and gamma |
| Text entities | Each animation's colours as `#rrggbb` (see the colour picker below) |
| Select entities | Multiple-choice settings of an animation, where the firmware has them |
| Auto-advance (switch) + interval (number, seconds) | Go to the next animation automatically while the lamp is on |
| Rescan animations (button) | Re-learn the animation list, e.g. after a firmware update |

The lamp only exposes an animation's settings while that animation is running, so
those entities are *unavailable* the rest of the time.

## Installation

### HACS (custom repository)

1. In HACS, open the menu (⋮) → **Custom repositories**.
2. Add `https://github.com/sebastius/greatcircles-ha` with type **Integration**.
3. Install **Brainsmoke Great Circles** and restart Home Assistant.

### Manual

Copy `custom_components/greatcircles` into the `custom_components` folder of your
Home Assistant configuration directory, then restart Home Assistant.

## Setup

**Settings → Devices & services → Add integration → "Brainsmoke Great Circles"**, then enter:

- **Name**: e.g. *Living room*
- **Host**: the lamp's IP address or host name
- **API key**: the key configured in the lamp's firmware (optional, see below)

While it's being added, the lamp quickly steps through all its animations once to learn
them, then returns to where it was.

Give the lamp a fixed IP address (a DHCP reservation in your router). If the address
changes anyway, use **⋮ → Reconfigure** on the lamp's entry.

## How it works

The firmware has no JSON API, so the integration reads the lamp's web page (`GET /`,
every 15 seconds) and sends the same form POSTs as the web interface (`/on`, `/off`,
`/next`, `/brightness`, `/ani/<animation>/<setting>`), with an `X-API-Key` header when a
key is configured. It also uses the page's CSRF token, which is why it works without a
key too.

There is no "select animation" command in the firmware, so choosing an animation steps
through them with `/next` / `/previous`, taking the shortest way round.

## Example card

```yaml
type: entities
entities:
  - light.great_circles
  - select.great_circles_animation
  - number.great_circles_gamma
```

Entity IDs depend on the name you give the lamp and on your Home Assistant language.

### Colour picker

Home Assistant has no colour entity type, so colours are text entities. The
integration ships a dashboard row that shows them as a real colour picker; it is
loaded automatically, no extra resource needed:

```yaml
type: entities
entities:
  - type: custom:greatcircles-color-row
    entity: text.great_circles_lorenz_color_a
```

Auto-advance runs in Home Assistant, not on the lamp. Its countdown restarts
whenever the animation changes, also when you change it by hand.

## Development

`tests/` runs the integration in a real Home Assistant test instance against a simulated
lamp. The simulator uses the firmware's own `configform.py`, which the tests download
from a pinned commit of [leddriver3d](https://github.com/brainsmoke/leddriver3d) on the
first run (it isn't included in this repository).

```bash
pip install pytest-homeassistant-custom-component
cd tests && pytest
```

## Disclaimer

This entire project (code, tests, documentation and icon) was written by an AI coding
assistant, guided and tested on a real lamp by a human. Review it as you would any other
third-party code before you rely on it.

## License

[MIT](LICENSE) for the code in this repository. The leddriver3d firmware and the Great
Circles design belong to their author and are not covered by this license.
