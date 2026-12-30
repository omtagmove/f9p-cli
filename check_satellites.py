import serial
from pyubx2 import UBXReader

PORT = "/dev/ttyACM0"

with serial.Serial(PORT, 115200, timeout=2) as stream:
    reader = UBXReader(stream)

    for _ in range(30):
        raw, msg = reader.read()

        if msg and msg.identity in ("NAV-SAT", "NAV-PVT", "NAV-SVIN"):
            print(msg)
