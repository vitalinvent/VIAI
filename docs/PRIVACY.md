# Data handling and anonymization

Benchmark results, the SQLite database and the random hardware-profile UUID are stored locally. The app does not upload benchmark results automatically.

Some tests intentionally download software or model assets when the user starts a profile:

- Ollama may be installed from the official `ollama.com` installer for Windows or Linux.
- Ollama models, including Qwen3 and the embedding model, are downloaded from the Ollama model registry when absent.
- The pretrained Vision test may download official torchvision weights on first use.
- The confirmed QLoRA test may download Qwen3-0.6B and Python packages/model assets from Hugging Face if its compatible dependencies are installed.

These downloads are used locally for benchmarking. Prompts are synthetic test inputs. Prompts and generated responses are not written to benchmark results; only numeric measurements, model identifiers and non-sensitive runtime metadata are retained. The app may contact the configured localhost Ollama endpoint and the relevant official download/model hosts to perform a requested test. It does not send local documents or benchmark reports to those hosts.

An anonymized submission archive is built from an explicit allowlist. It includes a fresh random submission UUID, benchmark and normalizer versions, broad hardware class fields, test IDs, statuses, numeric metrics and durations. It excludes free-text diagnostic messages, hostname, username, IP/MAC addresses, serial numbers, local paths, prompt text, generated model output, logs, datasets, credentials, API tokens, environment variables and private local configuration files.

There is no email or SMTP submission path. Server upload is a separate menu action and requires explicit confirmation. The encrypted network payload is sent only to the configured HTTPS VIAI endpoint.


## Server uploads

Uploads are sent only after an explicit confirmation. The anonymized ZIP is encrypted with libsodium sealed-box encryption to the website's public key; the server retains the encrypted archive in MySQL. Parsed hardware-class fields and numeric metrics are stored separately in plaintext so administrators can query and chart them. The receiver never stores hostnames, usernames, network addresses, serial numbers, local paths, prompts or model responses from the VIAI allowlist.

The client uses only the server public key and does not contain a persistent token, HMAC secret, database password or private key. The server rate-limits uploads using a salted hash of the source IP; raw IP addresses are not stored in the rate-limit table. HTTPS, size limits, archive validation and moderation are required because sealed-box encryption does not authenticate the sender. Server-side structural validation is not proof of benchmark honesty; public data must remain moderated.
