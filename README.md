# Great Circles in Home Assistant, over MQTT

<img src="icon.png" alt="" width="96" align="right">

MQTT support for the firmware of the **Great Circles** LED lamp by
[brainsmoke](https://github.com/brainsmoke)
([leddriver3d](https://github.com/brainsmoke/leddriver3d)). The lamp announces itself to
Home Assistant using MQTT discovery: no plugin needed.

> **Unofficial.** Not affiliated with or endorsed by brainsmoke.

This repository used to contain a custom integration (HACS plugin), which this replaces.
The old code is still available in the git history.

This has been submitted to leddriver3d as
[pull request #1](https://github.com/brainsmoke/leddriver3d/pull/1). Once that is merged, you no
longer need this repository.

## What you get

- A light: on/off, brightness, animation (as effect) and colour (the first colour of the
  running animation)
- A select for the animation, and next / previous buttons
- Gamma, and every setting of every animation, also of those not currently running.
  Additional colours are text fields (`#rrggbb`)

Changes made in the lamp's own web interface show up in Home Assistant as well.

## Installation

You need an MQTT broker (for example the Mosquitto add-on), the MQTT integration in Home
Assistant, and a lamp that can be reached over USB serial and already runs the leddriver3d
firmware. Reflashing is not needed, `umqtt` is part of the pre-built firmware.

If you used the old plugin: remove it from Home Assistant first, or the lamp shows up twice.

Get the code. The patch is made against leddriver3d commit `cd4984a`:

```bash
git clone https://github.com/sebastius/greatcircles-ha
git clone https://github.com/brainsmoke/leddriver3d
cd leddriver3d
git checkout cd4984a
git apply ../greatcircles-ha/leddriver3d-mqtt.patch
cp ../greatcircles-ha/mqtt.py firmware/esp32/fs/
cd firmware/esp32/fs
```

**Do not simply upload the patched files.** Your lamp may run an older version, and the current
`main.py` does not start with an older `conf/load.py`. Instead, patch the files that are on the
lamp. This needs `ampy` (`pip install adafruit-ampy`):

```bash
export ESPTTY=/dev/ttyUSB0
mkdir -p ../lamp ../lamp-backup
(
  set -e
  for f in config.py configform.py player.py setup.py main.py; do
    ampy -p "$ESPTTY" get /$f ../lamp-backup/$f
    cp ../lamp-backup/$f ../lamp/$f
    git diff -- $f | patch ../lamp/$f
  done
) && echo "OK to upload"
```

Messages like `Hunk #2 succeeded at 144 (offset -10 lines)` are fine. Only continue if it ends with
`OK to upload`:

```bash
ampy -p "$ESPTTY" put mqtt.py /mqtt.py
for f in config.py configform.py player.py setup.py main.py; do
  ampy -p "$ESPTTY" put ../lamp/$f /$f
done
../tools/micropython_screen.sh
```

The original files are in `../lamp-backup`, upload those to go back.

Press ctrl-C, run `setup_mqtt()`, enter the broker's details, and restart with ctrl-D.
Without these settings MQTT stays off.

## Good to know

- MQTT runs in its own thread, next to the existing frame queue, so that the LEDs keep
  getting their frames.
- There is no TLS: its handshake would stall the animation. MQTT traffic, including the
  broker password, is unencrypted, so keep it on a network you trust.
- Home Assistant only has a colour wheel for lights, so the additional colours are hex codes. The
  lamp's own web page has proper colour pickers, use the *Visit* link on the device page.

## Which lamps?

Used on a real Great Circles lamp. The code follows the firmware's own settings form, so it is not
specific to that model. These ESP32 configurations were only tested in a simulation on a PC,
against a real MQTT broker:

| Configuration | |
|---|---|
| `greatcircles` | works on a real lamp |
| `greatcircles_v1`, `aluball`, `chiral_big`, `chiral_tiling`, `minipoly`, `odsphere`, `odsphere_orig` | works in simulation |
| `obegraensad` | works in simulation, after fixing a typo in its `conf/load.py` (`'animation'=Gradient` should be `'animation':Gradient`), without that the firmware does not start, with or without MQTT |

It does not apply to the parts of leddriver3d that do not use the ESP32 firmware, such as the
Padauk and STM32 code.

## Disclaimer

Written by an AI coding assistant, guided by a human. Review it before you rely on it.

## License

[MIT](LICENSE) for the code in this repository. The leddriver3d firmware and the Great
Circles design belong to their author and are not covered by this license.
