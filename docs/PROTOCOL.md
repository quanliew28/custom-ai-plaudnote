# English wire protocol reference

Sources: supplied Chinese protocol; Android bytecode and vendor guide; Harmony declarations (see SDK-AUDIT). Not hardware-certified. All numbers decimal unless 0x prefix. Requests and replies are direction-sensitive.

## Transport and frame
BLE primary service AE20, write without response AE21, notification AE22, button notification AE23, OTA write without response/notify AE24. Standard UUID base 0000XXXX-0000-1000-8000-00805f9b34fb. App initiates GATT connection according to SDK. WiFi device hosts TCP at 192.168.1.1:27689; join device AP first. BLE connection may still be required; network handover and credentials not specified.

Frame `[5A][seq u8][CRC u16 LE][payload length u16 LE][payload]`. CRC16/XMODEM polynomial 0x1021, init 0, no reflection, xorout 0; input exact two length bytes followed by payload. Sequence wraps 255 to 0. Example battery query sequence zero: `5a000bdd02000003`. Payload `[type u8][cmd u8][params]`, with ACK exception. Document ACK `[03]`, header seq echoed; Android helper `[03, received_seq]`, separate header seq. Do not enable automatic ACK until capture. A response is matched by `(type, cmd, direction, channel, pending operation)` rather than sequence alone. Do not confuse SDK JSON event IDs with wire IDs.

## Type 0 — control
| Cmd | Direction | Parameters / meaning |
|---|---|---|
| 0 | A→D | sync time: LE16 year, month/day/hour/min/sec u8, Beijing UTC+8 |
| 1 / 2 | A→D / D→A | capacity query / remaining then total LE32 KB |
| 3 / 4 | A→D / D→A | battery query / u8 0–100 percent, 110 charging |
| 5 / 6 | A→D / D→A | settings query / three bool bytes auto-clear, hide, privacy |
| 7 / 8 / 9 | A→D | set respective setting, u8 0 off, 1 on |
| 10 / 11 | A→D / D→A | firmware version query / string |
| 12 / 13 | A→D / D→A | MAC/SN query / string s+colon-separated MAC per spec; actual formats vary |
| 14 | D→A | mode bitmask: bit0 playing, 1 recording, 2 USB, 3 transcription, 4 import, 5 paused playback, 6 busy; zero idle; may coexist |
| 15 | D→A | device initiated unbind |
| 16 / 17 | A→D | bind success notification / unbind |
| 18 | A→D | app state u8 1 foreground, 2 background |
| 19 / 20 | A→D / D→A | open WiFi / status 0 success,1 fail + SSID bytes |
| 21 / 22 | A→D / D→A | close WiFi / reply |
| 23 | D→A | phone on hotspot u8 1 yes 0 no; suppressed if TCP already connected per spec |
| 24 | A→D | query phone on hotspot |
| 25 / 26 | A→D / D→A | low power query / u8 boolean |
| 27 / 28 | A→D / D→A | set low power u8 boolean / 0 success,1 failure |

## Type 1 — audio/live recording
| Cmd | Direction | Parameters / meaning |
|---|---|---|
| 0 | A→D | start live recording |
| 0 | D→A | recording name before live stream |
| 1 | D→A | live Opus bytes |
| 2 | A→D | stop |
| 3 | A→D | 0 resume,1 pause |
| 4 | D→A | state 0 resume,1 pause,2 stop + LE32 file size; document additionally mentions duration at end but doesn't define its position |
| 5 | D→A | highlight event, no params (spec only) |

Live audio guides state 16 kHz mono, 40-byte Opus frames. Confirm actual boundaries, packet duration and file format; never infer an Ogg container from `.opus` suffix.

## Type 2 — files
| Cmd | Direction | Parameters / meaning |
|---|---|---|
| 0 / 1 | A→D / D→A | request list / count BE32 and records below |
| 2 | A→D | LE32 resume offset + complete filename, SDK evidence overrides spec's 20-byte claim |
| 3 | D→A | transfer started + filename |
| 4 | D→A | file bytes, WiFi spec states 10× BLE payload size |
| 5 | D→A | u8 0 done,1 missing,2 offset too large,3 stopped/other |
| 6 | A→D | all requested imports finished |
| 7 / 11 | A→D / D→A | cancel transfer / cancellation reply |
| 8 | A→D | delete: single 4 zero bytes + full name; multi count + fixed names (validate) |
| 9 / 10 | A→D / D→A | delete all / u8 0 success,1 fail; legacy firmware may omit reply |
| 12 | A→D | LE32 start + LE32 end + complete name; end inclusive/exclusive unknown |
| 13 | D→A | single deletion status 0 success,1 fail; legacy may omit |
| 18 | D→A | list upload finished, documented value 0 |

List parameters `[count BE32][record...]`. Each record `[duration seconds BE32][size bytes BE32][name >=20 bytes]`. All entries same stride `(params length - 4)/count`. Spec name examples `note 20251231121212.` and `call 20251231121212.` with `opus` omitted; newer naming may contain hyphens/underscores and full suffix. File list may span multiple frames; collect until cmd18, not just first response. Preserve names separately from safe local storage IDs.

## Type 3 — buttons / ACK
| Cmd | Direction | Parameters / meaning |
|---|---|---|
| 1 / 2 | D→A / A→D | hardware start / reply 1 success 2 fail |
| 3 / 4 | D→A / A→D | save event + LE32 size / reply 1 success 2 fail |
| 5 / 6 | D→A / A→D | pause event / result 1 success 2 fail |
| 7 / 8 | D→A / A→D | resume event / result 1 success 2 fail |
| 19 / 20 | A→D / D→A | recording state query / 1 recording 2 idle |
| 21 / 22 | A→D / D→A | duration query / LE16 seconds + LE32 size |
| 23 / 24 | A→D / D→A | active filename query / name (inferred direction from SDK) |
| 25 / 26 | A→D / D→A | gain query / 1 low,2 medium,3 high |
| 27 / 28 | A→D / D→A | set gain 1–3 / 0 success,1 fail |
| 29 / 30 | A→D / D→A | offline transfer delay u8 milliseconds / 0 success,1 fail (spec only) |

ACK ambiguous as described above. App-start recording is type1 cmd0; button replies are not substitutes for that operation.

## Type 4 — OTA (research only; disabled)
0 query version code; 1 reply version code (width unknown); 2 enter upgrade; 3 reply 0 ready,1 rejected,2 WiFi disconnected; 4 firmware chunks (spec 160 BLE/1024 WiFi; SDK guidance WiFi only); 5 file value/size LE (Harmony comment says LE32 size, route conflict); 6 verify result 0 accepted/1 failed. Spec says BLE disconnect or 30 seconds no data exits upgrade. No other commands or buttons during upgrade. Verify signed firmware, authorization, exact route, rollback protection and recovery before any testing; do not test on valuable hardware.

## Advertisement
AD type FF manufacturer payload category u8 + 6-byte MAC XOR 0x35. Category 3 WiFi card. Validate actual manufacturer/company ID splitting and address order on each OS. This is not authentication.
