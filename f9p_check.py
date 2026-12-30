
from serial import Serial
from pyubx2 import UBXReader

PORT = "/dev/ttyACM0"
BAUD = 115200

print(f"Connecting to F9P on {PORT}...")

with Serial(PORT, BAUD, timeout=2) as stream:
    reader = UBXReader(stream)

    print("Listening for receiver messages. Press Ctrl+C to stop.")

    try:
        while True:
            raw, msg = reader.read()
            if msg:
                print(msg)
    except KeyboardInterrupt:
        print("\nStopped.")
