# viperctl

Command-line lighting control for the Patriot Viper V770. It talks to the keyboard over HID, so Linux does not need the Windows GUI.

The official app writes keyboard brightness `0` when applying lighting. This tool sends the real `0-50` brightness value.

## Install

```powershell
cd viperctl
python -m pip install -e .
python -m viperctl status
```

If the `viperctl` script directory is on `PATH`, the same command is `viperctl status`.

## Commands

```powershell
viperctl status
viperctl effects
viperctl set --effect static --color red --brightness 40
viperctl set --effect wave --speed 7
viperctl palm --effect static --color white --brightness 30
```

Add `--json` when another tool needs structured output.

`set` and `palm` are read-modify-write: omitted flags keep the current value. Each write is read back, and the command fails if the keyboard did not accept it.

Speed for keyboard lighting is `0` slowest through `10` fastest.

## Linux

The control interface is a hidraw node for USB `04d9:a12e`. If opening it fails with a permission error, add a udev rule:

```udev
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="04d9", ATTRS{idProduct}=="a12e", MODE="0660", TAG+="uaccess"
```

Then reload udev and replug the keyboard.

## Library

```python
from viperctl import ViperV770

with ViperV770.open() as keyboard:
    print(keyboard.get_lighting())
    keyboard.set_lighting(color=1, brightness=40)
```

Per-key profile upload is not in this first CLI. The device layer is the place to add it.
