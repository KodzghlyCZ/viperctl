# viperctl

Command-line client for the Patriot Viper V770. It uses the `viper` library, which talks to the keyboard over HID.

The library lives in [KodzghlyCZ/viper](https://github.com/KodzghlyCZ/viper). A GUI should import that library directly.

## Install

```powershell
git clone https://github.com/KodzghlyCZ/viper.git
git clone https://github.com/KodzghlyCZ/viperctl.git
python -m pip install -e .\viper
python -m pip install -e .\viperctl
python -m viperctl status
```

If the `viperctl` script directory is on `PATH`, the same command is `viperctl status`.

## Commands

```powershell
viperctl status
viperctl effects
viperctl set --effect static --color red --brightness 40
viperctl set --effect static --color '#FF2000' --brightness 50
viperctl set --effect wave --speed 7
viperctl palm --effect static --color '#FF3000' --brightness 50
viperctl keys --profile 1
viperctl key --all --color '#FF2000' --profile 1
viperctl key --key esc --color '#FF0000' --profile 1
viperctl game on
viperctl winlock off
viperctl rate 250
viperctl response 10
viperctl keymap
viperctl keymap --key pause --to scrolllock
viperctl keymap --key pause --combo ctrl,c
viperctl keymap --key pause --media mute
viperctl keymap --key pause --macro 0
viperctl keymap --key pause --disable
viperctl keymap --key pause --reset
viperctl macro
viperctl macro --slot 0 --export macro0.bin
viperctl backup
viperctl restore %USERPROFILE%\.viperctl\backups\viper-YYYYMMDD-HHMMSS.json
viperctl reset --yes
```

Add `--json` when another tool needs structured output.

`set` and `palm` are read-modify-write: omitted flags keep the current value. Keyboard writes are read back, and the command fails if the keyboard did not accept them. The palm-rest query keeps reporting the previous stored color after a write, so `palm` treats the keyboard ACK as success and remembers the last written palm state for later commands.

Speed for keyboard lighting is `0` slowest through `10` fastest.

Report rate is `125`, `250`, `500`, or `1000` Hz. Changing it can make the keyboard reappear on USB. Response time is `2`, `4`, `8`, `10`, `16`, or `20` ms.

`backup` saves lighting, palette, settings, keymap, lighting profiles, and all 32 macro slots. `restore` writes that snapshot back and checks the keymap and macros by readback. The first keymap or macro write also saves the current map as the default used by `keymap --reset`.

`macro --import` accepts a 192-byte raw slot. `keymap --macro` can assign a key to a slot.

`reset --yes` sends the factory-reset command. Lighting, keymap, macros, and settings return to the keyboard defaults.

Protocol details are in the `viper` repo, in `docs/protocol.md`.
