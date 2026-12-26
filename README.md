# OpenCode MiniToo

See which [OpenCode](https://opencode.ai/) sessions need you without switching windows. This macOS plugin displays three sessions on a Divoom MiniToo over Bluetooth, with a title, project icon or colored dot, project name and status.

<img src="sample.png" width="400" alt="AGENTS dashboard showing one session waiting for input, one running and one finished">

`ASK` (permission or question) comes first, then `RUN`, followed by recent `DONE`, `ERR` or `STOP` sessions. The header counts all running and waiting sessions, even if only three fit. Finished subagents and archived sessions are hidden.

## Install on macOS

You'll need OpenCode v2 with the `opencode` CLI on your PATH, Node.js 22+ with npm, Python 3.9+ with venv, and Apple's Command Line Tools (`xcode-select --install`). Tested with OpenCode 2.2.5 and MiniToo firmware 2.4.0. Use one Mac and one MiniToo.

1. Pair **Divoom MiniToo-Audio** in System Settings → Bluetooth and close the Divoom phone app.
2. Install in a permanent, writable directory:

   ```sh
   git clone https://github.com/ntoporcov/opencode-minitoo.git
   cd opencode-minitoo
   npm run setup
   npm run devices
   ```

   Setup builds the Swift helper, installs JS dependencies and creates an isolated Python environment. `devices` lists paired MiniToos. Grant Bluetooth access if macOS asks.

3. Add the **absolute directory path printed by setup** to the existing `plugins` array in your [OpenCode config](https://opencode.ai/v2/docs/config). For example:

   ```json
   {
     "plugins": ["/Users/you/opencode-minitoo"]
   }
   ```

4. Restart OpenCode and start a session. The display should change within a few seconds. Run `opencode api get /api/plugin` to check whether `minitoo` is active.

### Optional: choose a device or CLI

If multiple MiniToos are paired, replace the string entry with this object, using your own address. Both options are optional:

```json
{
  "package": "/Users/you/opencode-minitoo",
  "options": {
    "address": "AA:BB:CC:DD:EE:FF",
    "cli": "/opt/homebrew/bin/opencode"
  }
}
```

## How it works

The server plugin listens for session, permission and form events and refreshes once per minute as a fallback. It queries the local OpenCode CLI for active sessions and the latest 40 sessions across projects. Pillow renders an eight-frame loop at 160 × 128. The Swift helper maintains one Bluetooth Classic RFCOMM connection on channel 1 and checks the device acknowledgement. No firmware changes are required.

Session titles and project names appear on a physical screen. The plugin doesn't fetch session messages. Project artwork is decoded locally from embedded images. The last render (`preview.png`, `frame.bin`) may contain personal information; these files and local settings are ignored by Git. The MiniToo may keep showing the last frame after disconnecting.

## Troubleshooting

- **No hardware yet?** `npm run preview` renders the fictional sessions above to `sample.png`. `npm test` runs the session ordering, device selection and packet tests without Bluetooth.
- **No update?** Check `status.json` for the latest transfer result and `error.log` for CLI errors. Check `opencode api get /api/session/active` in the same environment. Rerun setup if you move the directory or change CLI installations.
- **RFCOMM error?** Close other display clients, switch Mac audio output to another device, disconnect the MiniToo in Bluetooth settings without forgetting it, and let the plugin reconnect. Power-cycle the speaker if needed.
- **Pause:** create a file named `paused` in this directory. Remove it to resume. Changes take effect on the next refresh.
- **Update:** stop OpenCode, run `git pull --ff-only` and `npm run setup`, then restart. **Uninstall:** remove the plugin entry, restart OpenCode, then remove the checkout.

## Credits and license

MIT. The Swift transport is adapted from [ruvnet/minitoo-control](https://github.com/ruvnet/minitoo-control/tree/d606eab71ddfcc6448a3e32a947a2e076475570c) ([original license](LICENSE.transport)). Thanks to [bugzmanov/divoom-minitoo](https://github.com/bugzmanov/divoom-minitoo) for documenting the protocol. Independent community project, unaffiliated with Divoom or OpenCode.
