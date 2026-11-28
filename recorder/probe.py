"""Explicit, read-only BLE or TCP probe. No recording, deletion, OTA, or automatic ACK."""
import argparse
import asyncio
from .protocol import *

async def scan(seconds):
    from bleak import BleakScanner
    for device, ad in (await BleakScanner.discover(timeout=seconds, return_adv=True)).values():
        if SERVICE.lower() in [u.lower() for u in ad.service_uuids]:
            print(device.address, ad.local_name or device.name, 'RSSI', ad.rssi)

async def probe(args):
    kind, cmd, reply_kind, reply_cmd = QUERIES[args.query]
    packet = Frame(0, command(kind,cmd)).encode()
    done = asyncio.Event()
    decoders = {}
    def consume(channel, chunk):
        decoder = decoders.setdefault(channel, Decoder())
        for frame in decoder.feed(bytes(chunk)):
            # No raw audio or filenames in default console output.
            pair = frame.payload[:2]
            print(f'{channel}: seq={frame.seq} type/cmd={pair.hex()} payload_bytes={len(frame.payload)}')
            if args.query == 'battery' and pair == b'\x00\x04' and len(frame.payload)==3:
                print('battery:', frame.payload[2])
            if args.query == 'files' and pair == b'\x02\x01':
                try: print('file-list entries in frame:',len(parse_file_list(frame.payload[2:])))
                except ValueError as e: print('file-list decode:',e)
            if pair == bytes((reply_kind,reply_cmd)):
                done.set()
    if args.transport == 'ble':
        from bleak import BleakClient
        async with BleakClient(args.device, timeout=args.timeout) as client:
            if client.services.get_service(SERVICE) is None: raise RuntimeError('expected recorder service missing')
            for uuid in (NOTIFY,KEY,OTA):
                if client.services.get_characteristic(uuid) is not None:
                    await client.start_notify(uuid, lambda sender,data,u=uuid: consume(u,data))
            await client.write_gatt_char(WRITE,packet,response=False)
            await asyncio.wait_for(done.wait(),args.timeout)
    else:
        reader,writer=await asyncio.wait_for(asyncio.open_connection(*TCP_ENDPOINT),args.timeout)
        try:
            writer.write(packet); await writer.drain()
            async def read():
                while not done.is_set():
                    chunk=await reader.read(4096)
                    if not chunk: raise ConnectionError('device closed TCP')
                    consume('tcp',chunk)
            await asyncio.wait_for(read(),args.timeout)
        finally:
            writer.close(); await writer.wait_closed()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    s=sub.add_parser('scan'); s.add_argument('--seconds',type=float,default=8)
    q=sub.add_parser('query'); q.add_argument('query',choices=QUERIES); q.add_argument('--transport',choices=['ble','tcp'],default='ble'); q.add_argument('--device'); q.add_argument('--timeout',type=float,default=12)
    args=p.parse_args()
    if args.action=='query' and args.transport=='ble' and not args.device: p.error('--device is required for BLE')
    asyncio.run(scan(args.seconds) if args.action=='scan' else probe(args))

if __name__=='__main__': main()
