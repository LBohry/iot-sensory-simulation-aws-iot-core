# Demo flow

1. Run `python simulate.py` (defaults live in the `SIMULATION` constant near the top of the script).
2. Point to the console and call out the two back-to-back JSON blobs:
	- the *plain payload* with temperature and humidity, so everyone knows what the device really sees.
	- the *Ascon envelope* that contains only `nonce_b64`, `ciphertext_b64`, `tag_b64`, and a SHA-256 of the cleartext.
3. Optional: set `SIMULATION.publish = False` if you want a strictly offline demo, or leave it `True` to highlight the "sent to AWS IoT Core" log line after every envelope.

That’s it—no config files, no mystery plumbing. The file is small enough to walk through live.

## Anatomy of `simulate.py`

| Step | What happens | Why it matters |
| --- | --- | --- |
| Sensor tick | `generate_reading` produces two numbers with mild noise. | Keeps the payload realistic without extra code. |
| Serialization | Plain JSON is built once per sample. | Exactly what you would store pre-encryption if this were persistent. |
| Ascon seal | `encrypt_with_ascon` grabs a random 128-bit nonce, calls `ascon.encrypt`, and splits ciphertext/tag. | Shows modern AEAD (Ascon-128a) before the network stack ever runs. |
| Envelope print | Both the plain payload and encrypted envelope are dumped to stdout. | Professor can literally see the before/after representation. |
| Optional MQTT | If `--publish` is supplied, the ciphertext envelope is sent over mutual TLS using the AWS IoT Device SDK v2 (`awsiotsdk`/`awscrt`). | Mirrors the AWS connection-kit sample so the exact same TLS stack reaches IoT Core. |

## Keys and secrets cheat sheet

| Name | How to set | Purpose |
| --- | --- | --- |
| `ASCON_KEY_HEX` (loaded from `.env`) | Default file ships with `7f6cbe13a4d9c28b5e0f1a3c7d2e4b16`; regenerate anytime with `python - <<<'import secrets; print(secrets.token_hex(16))'` | 128-bit secret shared with the decryptor. Protects confidentiality + integrity. |
| `ASCON_AAD` (loaded from `.env`) | Any short string you pick—use fleet, firmware build, whatever context you want to bind. | Binds ciphertext to a context like fleet or firmware version. |
| `AWS_CONFIG.root_ca` | Download AmazonRootCA1 from AWS IoT console or `https://www.amazontrust.com/repository/AmazonRootCA1.pem`. | Verifies AWS IoT Core identity. |
| `AWS_CONFIG.cert` | Thing certificate from AWS IoT. | Device identity for mutual TLS. |
| `AWS_CONFIG.private_key` | Private key paired with the cert. | Signs the TLS handshake; keep it offline otherwise. |

Every time you re-run the simulator, a fresh nonce is generated, so even identical readings encrypt to different ciphertext. That’s the property you want to highlight.

## AWS IoT setup in plain English

1. **Create a Thing** in the AWS IoT Core console. Name it after `SIMULATION.device_id`.
2. **Download the security bundle** (certificate, private key, AmazonRootCA1). Store them under a `certs/` folder and point `AWS_CONFIG.cert`, `AWS_CONFIG.private_key`, and `AWS_CONFIG.root_ca` to those files.
3. **Attach a policy** that allows `iot:Connect`, `iot:Publish`, and optionally `iot:Receive` on your topic, e.g. `demo/fleet/lab-sensor-01/*` or the wizard’s `sdk/test/python` topic.
4. **Copy the ATS endpoint** from IoT Core → Settings → "Endpoint" and paste it into `AWS_CONFIG.endpoint`. Update `AWS_CONFIG.topic` or `AWS_CONFIG.client_id` as needed.
5. **Run with `SIMULATION.publish = True`** once the certs are in place. Because the simulator now uses the same SDK as `start.ps1`, the connection behavior matches the wizard sample. You should see a "sent to AWS IoT Core" confirmation after each envelope.

Downstream, you would decrypt inside a Lambda or container by reversing the process: base64 decode nonce/ciphertext/tag, call `ascon.decrypt` with the same key + AAD, and compare the stored `plaintext_hash` before trusting the reading.
