# SDK static audit — 2026-11-28

## Scope and evidence
Input: the supplied Chinese communication specification, two ZIP files and one HAR. Findings marked bytecode are directly supported by Java class disassembly or execution; declarations describe SDK author intent, not independent hardware validation. No device, Bluetooth runtime, Ark disassembler or Apple hardware was available. This is targeted static interoperability analysis, not exhaustive decompilation, security testing or firmware audit. No proprietary code or archive is distributed.

| Archive | SHA-256 | Contents |
|---|---|---|
| 蓝牙_录音卡片sdk518.zip | `1fd15d58dd08d54ceb7416e06c99d2535cfde077a20205580301b8a5b5ebc6d9` | PNode.h, libPNote.a, pnote_20260313081243.aar, Android 2025-12-24 and iOS 2026-1-5 markdown guides |
| 蓝牙+wifi_录音卡片sdk515.zip | `aa4d4291b6b0c33d2edc5e792676ae13f5c4b5a9e7c1434731b25a0dcb9d000c` | PNode.h, libPNote.a, pnote_20260428121522.aar, both guides 2026.04.23 |
| 鸿蒙版SDK.har | `76b71e22f5c2d914e57f88518a9f5a41af435f72203964f281feb0120f53968b` | gzip/tar HarmonyOS bytecode HAR, modules.abc, source map, .d.ets declarations; @sinicloud/har_recordersdk 1.0.1, compatible SDK 23, manifest declares Apache-2.0 (does not establish licensing for other SDKs) |

## API comparison
| Capability | 518 public API | 515 public API | Harmony declarations |
|---|---|---|---|
| Scan/connect/disconnect, battery/capacity, serial/version, gain | yes | yes | yes |
| Start/pause/resume/stop, hardware button replies | yes | yes | yes |
| File list, import, cancellation, deletion | yes | yes | yes |
| Range download | yes | yes | no public range method seen in RecorderDevice declaration |
| WiFi hotspot, TCP connect/state/disconnect | no | yes | yes |
| OTA version, enter, send | no | yes | yes |
| Low power get/set | no | yes | yes |

Both iOS archives contain ARM64 Mach-O PNode.o; both contain BabyCentralManager, NSData+CRC16, DataEncapsulation, DataParser, LongSocketClient and other objects. Strings reveal WiFi/OTA/low-power methods even in 518 iOS binary, but the older header does not expose them. Do not assume internal methods are supported. Older Android also contains DeviceWiFiSocket and endpoint string; newer uses LongSocketClient. Android SDKs expose three separate callbacks for structured device events, live recording bytes and file bytes, plus optional logs. Harmony RecorderDevice has parallel events and JSON compatibility wrappers; public JSON cmd IDs are not wire command IDs. iOS header has same three data streams. All supplied Android and iOS guides specify live audio as Opus, 16 kHz mono, 40 bytes per frame; actual packet duration, file container and encoding changes remain unverified.

## Evidence and conflicts
- `com.wind.pnote.bluetooth.Cmd.base` in both AAR classes.jar: writes magic 90, incremented seq mod 256, LE length, CRC16_XMODEM over length+payload, LE CRC. `BaseInstruct(byte[])` reads both fields using LITTLE_ENDIAN Java signed short. Local implementation caps payload at 32767 conservatively.
- `InstructionUtil.getCRC` is an unrelated reflected 0xA001 algorithm with initial 0xffff and byte swap; not used in the observed encoder.
- Both Android `Cmd.ack(int)` construct `[03, received_seq]` then call normal `base` (independently allocated header sequence). This contradicts document `[03]` and matching header sequence. No active ACK use verified. Two-byte ACK collides with button commands, so never globally classify by length or type alone. Explicit trace-based validation required.
- `Cmd.checkTime` resets seq and encodes LE year followed by local calendar fields. Spec asks Beijing time; prototype explicitly converts supplied aware time to UTC+8. Validate behavior on time zone changes.
- `Cmd.getFileData` builds `[02,02,offset LE32,full name]`; range variant `[02,0c,start LE32,end LE32,full name]`. No 20-byte truncation. `Cmd.delFileData` prefixes four zero bytes and full name. Harmony Codec declaration distinguishes single delete from multi delete with LE count and fixed 20-byte names; latter not enabled.
- `FileListResponseInstruct` reads count and each duration/size using `ByteUtils.byteArrayToInt` (BE). Base record 28 bytes, extra bytes allocated uniformly across name fields. Vendor appends `opus` if substring absent. Prototype uses explicit `.opus` suffix normalization, retains original wire name; real device testing needed. Strict malformed input checks are original hardening.
- `BluetoothConstants` Android service string appears as `000AE20-...` (7 leading hex digits); Harmony BleUuid supplies corrected 8-digit full service UUID. Use `0000ae20`.
- Harmony BleTransport declarations indicate app is scanning, initiating GATT client connection, subscribing to AE22/AE23/AE24; document's device-master wording likely application-role confusion. Actual GAP roles still need capture.
- Harmony declaration recommends MTU negotiation; says default MTU can truncate long frames. No assumption that all firmware can fragment. BLE and TCP need separate stream decoders; prototype additionally separates each BLE characteristic until real traces demonstrate shared fragments.
- `WindBluetoothService` new bytecode initializes TCP endpoint 192.168.1.1:27689, invokes OTA writer and file sender. LongSocketClient has reconnect/heartbeat options and internal buffering; actual configuration not exhaustively audited.
- Harmony `RecorderDevice.sendOtaFile` says WiFi-only OTA on hardware and 1024-byte data chunks; comments conflict on final size frame route: one says TCP, dedicated `sendOtaMd5` says AE24. Android guides say WiFi TCP must be connected for OTA. Do not assume the name MD5 implies cryptographic verification; no firmware signature verified. No OTA implementation provided.
- Manufacturer advertising XOR 0x35 is reversible obfuscation, not security. OS company-ID handling and MAC byte order unverified. No authentication or encryption mechanism established by these materials.

## Reproducible local checks
Extract classes.jar from each AAR (`unzip -p ... classes.jar`), then use `javap -p -c -constants -classpath classes.jar com.wind.pnote.bluetooth.Cmd`, `BaseInstruct`, `bluetooth.response.FileListResponseInstruct`, `util.ByteUtils`, `service.WindBluetoothService` and `ui.PNote` (all under com.wind.pnote; Cmd and BaseInstruct under bluetooth). To reproduce the six fixture frames, compile a Java driver invoking Cmd.base for payloads `0003`, `0001`, `0200`, `0313`, `0400`, `0300` in that order on a fresh JVM per SDK. Both produced identical frames in tests/test_protocol.py. Use `tar -tzf` for HAR, `llvm-ar t` for iOS archive; inspect locally, don't commit vendor contents.
