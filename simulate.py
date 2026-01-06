from __future__ import annotations

import base64
import json
import os
import random
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from typing import Optional

from dotenv import load_dotenv
from ascon import encrypt as ascon_encrypt


load_dotenv()


@dataclass
class AwsSettings:
    endpoint: str
    topic: str
    client_id: str
    root_ca: str
    cert: str
    private_key: str
    port: int = 8883


@dataclass
class SimulationConfig:
    device_id: str
    location: str
    fleet: str
    samples: int
    interval: float
    ascon_variant: str
    publish: bool


SIMULATION = SimulationConfig(
    device_id="lab-sensor-01",
    location="lab-bench",
    fleet="demo-fleet",
    samples=3,
    interval=1.5,
    ascon_variant="Ascon-128a",
    publish=True,
)

AWS_CONFIG = AwsSettings(
    endpoint="a2rjjnscbrd9xh-ats.iot.us-east-1.amazonaws.com",
    topic="sdk/test/python",
    client_id="basicPubSub",
    root_ca="certs/root-CA.crt",
    cert="certs/lab-sensor-01.cert.pem",
    private_key="certs/lab-sensor-01.private.key",
)


def decode_key() -> bytes:
    candidate = os.environ.get("ASCON_KEY_HEX")
    if not candidate:
        raise SystemExit("Set ASCON_KEY_HEX in your environment (.env) with your 128-bit key")
    try:
        key = bytes.fromhex(candidate)
    except ValueError as exc:
        raise SystemExit("ASCON_KEY_HEX must be a valid hex string") from exc
    if len(key) not in (16, 20):
        raise SystemExit("Ascon key must be 16 bytes (128-bit) or 20 bytes (80pq variant)")
    return key


def decode_aad() -> bytes:
    text = os.environ.get("ASCON_AAD")
    if not text:
        raise SystemExit("Set ASCON_AAD in your environment (.env) with your associated data string")
    return text.encode("utf-8")


def init_aws_client(settings: AwsSettings):
    if settings is None:
        return None
    try:
        from awscrt import mqtt
        from awsiot import mqtt_connection_builder
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise SystemExit(
            "Install awsiotsdk/awscrt (pip install -r requirements.txt) or drop --publish."
        ) from exc

    connection = mqtt_connection_builder.mtls_from_path(
        endpoint=settings.endpoint,
        port=settings.port,
        cert_filepath=settings.cert,
        pri_key_filepath=settings.private_key,
        client_id=settings.client_id,
        ca_filepath=settings.root_ca,
        clean_session=False,
        keep_alive_secs=30,
    )

    try:
        connection.connect().result(20)
    except Exception as exc:  # pragma: no cover - network failures
        raise SystemExit(f"Failed to connect to AWS IoT Core: {exc}") from exc

    return connection


def generate_reading(device_id: str, location: str, fleet: str, sample: int) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "device_id": device_id,
        "fleet": fleet,
        "location": location,
        "captured_at": now.isoformat(),
        "sample": sample,
        "measurements": {
            "temperature_c": round(random.gauss(24.0, 0.4), 2),
            "humidity_pct": round(random.gauss(45.0, 1.2), 2),
        },
    }


def encrypt_with_ascon(payload: dict, key: bytes, aad: bytes, variant: str) -> dict:
    serialized = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    nonce = secrets.token_bytes(16)
    raw = ascon_encrypt(key, nonce, aad, serialized, variant=variant)
    ciphertext, tag = raw[:-16], raw[-16:]
    return {
        "nonce_b64": base64.b64encode(nonce).decode("ascii"),
        "ciphertext_b64": base64.b64encode(ciphertext).decode("ascii"),
        "tag_b64": base64.b64encode(tag).decode("ascii"),
        "plaintext_hash": sha256(serialized).hexdigest(),
    }


def main() -> None:
    key = decode_key()
    aad = decode_aad()
    aws_settings = AWS_CONFIG if SIMULATION.publish else None
    client = init_aws_client(aws_settings) if aws_settings else None

    try:
        for sample in range(1, SIMULATION.samples + 1):
            plain = generate_reading(SIMULATION.device_id, SIMULATION.location, SIMULATION.fleet, sample)
            encrypted = encrypt_with_ascon(plain, key, aad, SIMULATION.ascon_variant)
            envelope = {
                "device_id": SIMULATION.device_id,
                "captured_at": plain["captured_at"],
                "ciphertext": encrypted,
                "aad": aad.decode("utf-8", errors="ignore"),
            }

            print("\n=== Plain payload ===")
            print(json.dumps(plain, indent=2))
            print("\n=== Ascon envelope ===")
            print(json.dumps(envelope, indent=2))

            if client and aws_settings:
                from awscrt import mqtt

                publish_future, _ = client.publish(
                    topic=aws_settings.topic,
                    payload=json.dumps(envelope),
                    qos=mqtt.QoS.AT_LEAST_ONCE,
                )
                publish_future.result()
                print(f"(sent encrypted payload to {aws_settings.topic})")

            if sample < SIMULATION.samples:
                time.sleep(SIMULATION.interval)
    finally:
        if client:
            disconnect_future = client.disconnect()
            if hasattr(disconnect_future, "result"):
                disconnect_future.result()


if __name__ == "__main__":
    main()
