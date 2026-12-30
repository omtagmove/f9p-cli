#!/usr/bin/env python3
"""Timestamped bidirectional serial telemetry link test for YRRC/SiK radios."""

import argparse
import csv
import threading
import time
from datetime import datetime
from pathlib import Path

import serial


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def main():
    parser = argparse.ArgumentParser(
        description="Send timestamped heartbeats and log received radio messages."
    )
    parser.add_argument("--port", default="/dev/ttyUSB0",
                        help="Serial port (default: /dev/ttyUSB0)")
    parser.add_argument("--baud", type=int, default=57600,
                        help="Serial baud rate (default: 57600)")
    parser.add_argument("--name", required=True,
                        help="Unique station name, e.g. Base or Rover")
    parser.add_argument("--interval", type=float, default=1.0,
                        help="Heartbeat interval in seconds (default: 1)")
    parser.add_argument("--log-dir", default="radio_logs",
                        help="Directory for CSV logs (default: radio_logs)")
    args = parser.parse_args()

    if args.interval <= 0:
        parser.error("--interval must be greater than zero")

    log_dir = Path(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in args.name)
    start_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = log_dir / f"{safe_name}_{start_tag}.csv"

    try:
        radio = serial.Serial(
            port=args.port,
            baudrate=args.baud,
            timeout=0.2,
            write_timeout=2,
            rtscts=False,
            xonxoff=False,
        )
    except serial.SerialException as exc:
        raise SystemExit(
            f"Could not open {args.port}: {exc}\n"
            "Check the port name, permissions, USB connection, and that Minicom is closed."
        )

    stop_event = threading.Event()
    stats_lock = threading.Lock()
    stats = {
        "rx_total": 0,
        "rx_hb": 0,
        "last_peer": None,
        "last_peer_seq": None,
        "peer_missing": 0,
        "last_rx_monotonic": None,
    }

    log_file = log_path.open("w", newline="", encoding="utf-8")
    writer = csv.writer(log_file)
    writer.writerow(["local_timestamp", "event", "station", "sequence",
                     "peer_or_message", "received_count", "estimated_missing"])
    log_file.flush()

    print(f"[{timestamp()}] Station={args.name} | Port={args.port} | Baud={args.baud}")
    print(f"[{timestamp()}] CSV log: {log_path.resolve()}")
    print(f"[{timestamp()}] Heartbeat interval: {args.interval}s")
    print("Keep both scripts running. Incoming packets confirm radio reception.")
    print("Press Ctrl+C to stop.\n", flush=True)

    def receive_loop():
        while not stop_event.is_set():
            try:
                raw = radio.readline()
                if not raw:
                    continue

                received_at = timestamp()
                message = raw.decode("utf-8", errors="replace").strip()
                if not message:
                    continue

                peer = "unknown"
                seq_text = ""
                event = "RX_DATA"

                # Heartbeat format: HB|station_name|sequence|sender_epoch
                parts = message.split("|")
                if len(parts) >= 3 and parts[0] == "HB":
                    peer = parts[1]
                    seq_text = parts[2]
                    event = "RX_HEARTBEAT"
                    try:
                        seq = int(seq_text)
                    except ValueError:
                        seq = None

                    with stats_lock:
                        stats["rx_total"] += 1
                        stats["rx_hb"] += 1
                        stats["last_rx_monotonic"] = time.monotonic()
                        stats["last_peer"] = peer
                        if seq is not None:
                            previous = stats["last_peer_seq"]
                            if previous is not None and peer == stats.get("seq_peer"):
                                if seq > previous + 1:
                                    stats["peer_missing"] += seq - previous - 1
                            stats["last_peer_seq"] = seq
                            stats["seq_peer"] = peer
                        rx_count = stats["rx_total"]
                        missing = stats["peer_missing"]
                    print(f"[{received_at}] RX HEARTBEAT from {peer}: seq={seq_text} "
                          f"(received={rx_count}, estimated_missing={missing})",
                          flush=True)
                else:
                    with stats_lock:
                        stats["rx_total"] += 1
                        stats["last_rx_monotonic"] = time.monotonic()
                        rx_count = stats["rx_total"]
                        missing = stats["peer_missing"]
                    print(f"[{received_at}] RX DATA: {message}", flush=True)

                with stats_lock:
                    rx_count = stats["rx_total"]
                    missing = stats["peer_missing"]
                writer.writerow([received_at, event, args.name, seq_text, peer,
                                 rx_count, missing])
                log_file.flush()

            except (serial.SerialException, OSError) as exc:
                if not stop_event.is_set():
                    print(f"[{timestamp()}] Serial receive error: {exc}", flush=True)
                break

    receiver = threading.Thread(target=receive_loop, daemon=True)
    receiver.start()

    sequence = 0
    last_report = time.monotonic()
    last_report_rx = 0
    last_report_missing = 0

    try:
        while True:
            sequence += 1
            sent_at = timestamp()
            # Use a newline so readline() at the receiving end gets a complete packet.
            packet = f"HB|{args.name}|{sequence}|{time.time():.3f}\n".encode("utf-8")

            try:
                radio.write(packet)
                radio.flush()
                print(f"[{sent_at}] TX HEARTBEAT seq={sequence}", flush=True)
                writer.writerow([sent_at, "TX_HEARTBEAT", args.name, sequence, "",
                                 "", ""])
                log_file.flush()
            except (serial.SerialException, OSError) as exc:
                print(f"[{timestamp()}] Serial transmit error: {exc}", flush=True)
                break

            time.sleep(args.interval)

            if time.monotonic() - last_report >= 10:
                with stats_lock:
                    rx_now = stats["rx_total"]
                    missing_now = stats["peer_missing"]
                    last_rx = stats["last_rx_monotonic"]
                    peer = stats["last_peer"]
                delta = rx_now - last_report_rx
                missing_delta = missing_now - last_report_missing
                if last_rx is None:
                    freshness = "no packets received yet"
                else:
                    age = time.monotonic() - last_rx
                    freshness = f"last packet {age:.1f}s ago"
                print(
                    f"[{timestamp()}] STATUS: peer={peer or 'none'}, "
                    f"received_last_10s={delta}, estimated_missing_total={missing_now} "
                    f"(+{missing_delta} this interval), {freshness}",
                    flush=True,
                )
                last_report_rx = rx_now
                last_report_missing = missing_now
                last_report = time.monotonic()

    except KeyboardInterrupt:
        print(f"\n[{timestamp()}] Stopping test...", flush=True)
    finally:
        stop_event.set()
        try:
            radio.close()
        finally:
            log_file.close()
        print(f"[{timestamp()}] Log saved to: {log_path.resolve()}", flush=True)


if __name__ == "__main__":
    main()
