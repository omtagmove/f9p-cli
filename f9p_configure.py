
from serial import Serial
from pyubx2 import UBXMessage, UBXReader
from pyubx2.ubxtypes_core import UBX_PROTOCOL
import time

PORT = "/dev/ttyACM0"
BAUD = 115200

accuracy_m = float(input("Enter survey-in accuracy target in metres (e.g. 0.5 or 0.2): "))
duration_s = int(input("Enter minimum survey duration in seconds (e.g. 300): "))

if accuracy_m <= 0 or duration_s <= 0:
    raise ValueError("Accuracy and duration must be greater than zero.")

# CFG-TMODE-SVIN_ACC_LIMIT uses units of 0.1 mm
accuracy_value = round(accuracy_m * 10000)

cfg_data = [
    ("CFG_TMODE_MODE", 1),                 # Survey-in mode
    ("CFG_TMODE_SVIN_ACC_LIMIT", accuracy_value),
    ("CFG_TMODE_SVIN_MIN_DUR", duration_s),
]

# RAM + Battery-backed RAM + Flash
msg = UBXMessage.config_set(7, 0, cfg_data)

print("\nApplying configuration:")
print(f"Accuracy target: {accuracy_m} m")
print(f"Accuracy value:  {accuracy_value}")
print(f"Minimum duration: {duration_s} seconds")

with Serial(PORT, BAUD, timeout=1) as stream:
    reader = UBXReader(stream, protfilter=UBX_PROTOCOL)

    stream.reset_input_buffer()
    stream.write(msg.serialize())
    stream.flush()

    print("\nWaiting for receiver acknowledgement...")

    deadline = time.monotonic() + 5

    while time.monotonic() < deadline:
        raw, response = reader.read()

        if response and response.identity == "ACK-ACK":
            print("SUCCESS: Receiver acknowledged configuration.")
            break

        if response and response.identity == "ACK-NAK":
            print("ERROR: Receiver rejected configuration.")
            break
    else:
        print("No acknowledgement received. Configuration is unverified.")
