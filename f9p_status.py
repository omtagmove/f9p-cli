
import time
from serial import Serial
from pyubx2 import UBXReader
from pyubx2.ubxtypes_core import UBX_PROTOCOL

PORT = "/dev/ttyACM0"
BAUD = 115200

# UBX-NAV-SVIN poll request
POLL_SVIN = bytes.fromhex("B5 62 01 3B 00 00 3C B5")

print("Connecting to F9P...")

with Serial(PORT, BAUD, timeout=0.2) as stream:
    reader = UBXReader(stream, protfilter=UBX_PROTOCOL)

    stream.reset_input_buffer()
    stream.write(POLL_SVIN)

    print("Waiting for NAV-SVIN response...")

    deadline = time.monotonic() + 10

    while time.monotonic() < deadline:
        raw, msg = reader.read()

        if msg and msg.identity == "NAV-SVIN":
            print("\nSurvey-in response:")
            print(msg)

            print("\nSurvey status:")
            print("Duration:", msg.dur, "seconds")
            print("Mean accuracy:", msg.meanAcc)
            print("Observations:", msg.obs)
            print("Valid:", msg.valid)
            print("Active:", msg.active)
            break
    else:
        print("No NAV-SVIN response received.")
