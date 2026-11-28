import unittest, struct
from binascii import crc_hqx
from datetime import datetime, timezone
from recorder.protocol import *

class Tests(unittest.TestCase):
    def test_crc(self): self.assertEqual(crc_hqx(b'123456789',0),0x31c3)
    def test_vendor_vectors(self):
        # Both Android classes.jar Cmd.base executed independently; identical output.
        vectors=['5a000bdd02000003','5a0149fd02000001','5a020a8b02000200','5a03699a02000313','5a04ac2102000400','5a053bb802000300']
        for seq, (p, expected) in enumerate(zip([b'\0\3',b'\0\1',b'\2\0',b'\3\x13',b'\4\0',b'\3\0'],vectors)):
            f=Frame(seq,p); self.assertEqual(f.encode().hex(),expected); self.assertEqual(Frame.decode(bytes.fromhex(expected)),f)
    def test_fragment(self):
        f=Frame(255,b'\x02\x04'+bytes(range(160))); d=Decoder()
        out=[]
        for b in f.encode(): out.extend(d.feed(bytes([b])))
        self.assertEqual(out,[f])
    def test_coalesce(self):
        a=Frame(1,b'\0\3'); b=Frame(2,b'\0\4\x64'); self.assertEqual(Decoder().feed(b'junk'+a.encode()+b.encode()),[a,b])
    def test_crc_reject(self):
        x=bytearray(Frame(1,b'\0\3').encode()); x[-1]^=1
        with self.assertRaises(ValueError): Frame.decode(x)
        self.assertEqual(Decoder().feed(x+Frame(2,b'\0\4').encode()),[Frame(2,b'\0\4')])
    def test_bad_length(self):
        with self.assertRaises(ValueError): Frame.decode(b'\x5a\0\0\0\0\0')
        with self.assertRaises(ValueError): Frame(0,b'').encode()
    def test_sequence(self):
        s=Sequence(); self.assertEqual([s.next() for _ in range(257)],list(range(256))+[0])
    def test_ack(self): self.assertEqual(ack_candidates(7,9),(Frame(7,b'\3'),Frame(9,b'\3\7')))
    def test_import(self): self.assertEqual(import_payload('note 2026-06-26_16-54-32.opus',256),b'\2\2\0\1\0\0note 2026-06-26_16-54-32.opus')
    def test_invalid_name(self):
        with self.assertRaises(ValueError): import_payload('../x')
    def test_list(self):
        p=struct.pack('>III',1,60,2400)+b'note 20251231121212.'
        self.assertEqual(parse_file_list(p),[Recording(60,2400,'note 20251231121212.','note 20251231121212.opus')])
    def test_long_list(self):
        name=b'note 2026-06-26_16-54-32.opus'; p=struct.pack('>III',1,5,200)+name
        self.assertEqual(parse_file_list(p)[0].request_name,name.decode())
    def test_empty_list(self): self.assertEqual(parse_file_list(b'\0'*4),[])
    def test_truncated_list(self):
        with self.assertRaises(ValueError): parse_file_list(b'\0\0\0\1')
    def test_advertisement(self): self.assertEqual(decode_advertisement(bytes(x^53 for x in [3,1,2,3,4,5,6])),(3,'01:02:03:04:05:06'))
    def test_clock(self): self.assertEqual(clock_payload(datetime(2026,1,1,tzinfo=timezone.utc)),b'\0\0\xea\x07\x01\x01\x08\0\0')
if __name__=='__main__': unittest.main()
