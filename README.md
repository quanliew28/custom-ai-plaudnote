# custom-ai-plaudnote

Independent interoperability research for the supplied OEM recorder card. Not affiliated with PLAUD; compatibility with actual PLAUD-branded hardware is not established. Prototype, not a finished app.

## Status
- Android SDK frame encoding independently reproduced and compared against both vendor Java implementations (six matching vectors).
- iOS headers and archive object symbols reviewed; HarmonyOS declarations reviewed.
- Python protocol core and read-only diagnostic BLE/TCP probe provided. No physical recorder tests yet. No vendor binary redistributed.
- No automatic ACK, firmware upgrade, delete, binding, recording control or cloud upload in the diagnostic probe.

## Start on macOS
Requires Python 3.10+. Use Bluetooth permission for your terminal application. The optional Bleak dependency and real device paths are untested here.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m unittest discover -s tests -v
pip install -r requirements-ble.txt
python -m recorder.probe scan
python -m recorder.probe query battery --device YOUR_DEVICE_ID
python -m recorder.probe query files --device YOUR_DEVICE_ID
```
macOS uses a CoreBluetooth identifier, not the physical MAC. For TCP, manually join your own recorder hotspot, ensure routing to 192.168.1.1 belongs to it, then optionally run `python -m recorder.probe query battery --transport tcp`. Some devices may only accept file/OTA commands over TCP, or require BLE handshake/ACK; timeout is not proof of incompatibility. Only test your own hardware. Never send commands to an unrelated network host.

## Repository contents
- `docs/SDK-AUDIT.md`: source inventory, static evidence and conflicts.
- `docs/PROTOCOL.md`: English command map and encoding details.
- `docs/HANDOFF.md`: target architecture, milestone acceptance gates and hardware test plan.
- `recorder/protocol.py`: framing, CRC, stream decoder, sequence, metadata and import helpers.
- `recorder/probe.py`: experimental read-only diagnostic utility.
- `tests/test_protocol.py`: tests including vendor-generated vectors.

## Publish privately
The GitHub integration available during creation could not create a repository. From a Mac with GitHub CLI installed and authenticated:

```sh
git init -b main
git add .
git commit -m "Initial OEM recorder protocol research and testable core"
gh repo create custom-ai-plaudnote --private --source=. --remote=origin --push
```
If GitHub CLI is not installed: `brew install gh`, then `gh auth login`. Review files and vendor agreements before publishing. No open-source license is asserted for the vendor materials; verify your own licensing decisions before public release.
