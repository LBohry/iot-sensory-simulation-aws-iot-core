# Ascon IoT Mini

One file (`simulate.py`) fabricates two basic sensor readings, prints the plaintext JSON, and immediately shows the Ascon-encrypted envelope that you would upload to AWS IoT Core. Keep it small, keep it obvious that **everything leaves the device already sealed with Ascon**.

## Quick start

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python simulate.py
```

Each iteration prints two sections:

1. `=== Plain payload ===` → the clear sensor JSON (temperature + humidity).
2. `=== Ascon envelope ===` → nonce, ciphertext, tag, and SHA-256 hash of the original message.

## Keys and associated data

- `.env` already ships with `ASCON_KEY_HEX=7f6cbe13a4d9c28b5e0f1a3c7d2e4b16` so the script runs with zero flags. Replace that value with your own 32-character hex string when you’re ready; the simulator always reads from that environment variable.
- `ASCON_AAD` is extra context that the decryptor must supply. Set it in `.env` the same way—changing it without re-encrypting will fail authentication.
- The script defaults to the Ascon-128a parameter set via `SIMULATION.ascon_variant`. Change it in the file if you need `Ascon-128` or `Ascon-80pq`.

## Optional AWS IoT upload

The simulator now loads its MQTT values directly from the `AWS_CONFIG` constant inside `simulate.py`. By default it will attempt to publish every sample using:

- Endpoint: `a2rjjnscbrd9xh-ats.iot.us-east-1.amazonaws.com`
- Topic: `sdk/test/python`
- Client ID: `basicPubSub`
- Root CA: `certs/root-CA.crt`
- Device cert: `certs/lab-sensor-01.cert.pem`
- Private key: `certs/lab-sensor-01.private.key`

All five TLS files are straight from the AWS IoT console: create a Thing, download its cert+key bundle, keep them safe, and attach an IoT policy that allows `iot:Connect`/`iot:Publish` to the topic you chose. Swap any of those paths or identifiers by editing `AWS_CONFIG`. To run completely offline, flip `SIMULATION.publish` to `False`.

## Simulator knobs

- `SIMULATION.samples` (default 3) and `SIMULATION.interval` (seconds) control how many payloads you see and how fast.
- `SIMULATION.device_id`, `SIMULATION.location`, and `SIMULATION.fleet` simply annotate the JSON.
- Because Ascon is stateless besides the key, every run generates a brand-new nonce so ciphertexts are unique even for identical readings.

## More info

[DOCUMENTATION.md](DOCUMENTATION.md) walks through what the script prints, how the keys map to AWS IoT, and how to explain the security story during a demo.
