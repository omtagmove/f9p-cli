
import time
from serial import Serial
from pyubx2 import UBXReader
from pyubx2.ubxtypes_core import UBX_PROTOCOL

PORT = "/dev/ttyACM0"
BAUD = 115200
POLL_SVIN = bytes.fromhex("B5 62 01 3B 00 00 3C B5")

print("===================================")
print("       ZED-F9P SURVEY MONITOR")
print("===================================")

try:
    with Serial(PORT, BAUD, timeout=0.2) as stream:
        reader = UBXReader(stream, protfilter=UBX_PROTOCOL)

        print(f"Connected to {PORT}")
        print("Monitoring survey status...")
        print("Press Ctrl+C to stop.\n")

        while True:
            stream.reset_input_buffer()
            stream.write(POLL_SVIN)
            stream.flush()

            deadline = time.monotonic() + 5
            found = False

            while time.monotonic() < deadline:
                raw, msg = reader.read()

                if msg and msg.identity == "NAV-SVIN":
                    accuracy_mm = msg.meanAcc / 10

                    print("-----------------------------------")
                    print("Survey Duration :", msg.dur, "seconds")
                    print("Observations    :", msg.obs)
                    print(f"Mean Accuracy   : {accuracy_mm:.1f} mm")
                    print("Valid           :", msg.valid)
                    print("Active          :", msg.active)

                    if msg.valid and not msg.active:
                        print("STATUS          : SURVEY COMPLETED")
                    elif msg.active:
                        print("STATUS          : SURVEY IN PROGRESS")
                    else:
                        print("STATUS          : NOT VALID")

                    found = True
                    break

            if not found:
                print("No NAV-SVIN response received.")

            time.sleep(1)

except KeyboardInterrupt:
    print("\nMonitoring stopped.")

except Exception as e:
    print("\nConnection error:", e)
