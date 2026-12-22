# 🐙 OctoConv ImagePDF Worker

Wrap one PNG in a single-page PDF with img2pdf. Run the converter locally or use
the Python client to test Worker Protocol v2.

<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="assets/readme/hero-mobile.svg">
    <img src="assets/readme/hero.svg" width="100%"
         alt="One PNG image on a single PDF page.">
  </picture>
</p>

[Quick start](#quick-start) · [Worker setup](docs/worker.md) · [Manifest](schema/manifest-imagepdf.json) · [Sample PNG](testdata/sample.png)

## Quick start

Use Python 3.11 or later. Run the example from this repository. It writes
`sample.pdf` next to the checkout's README and verifies the page count.
No running Core or worker certificate is required.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python - <<'PY'
from pathlib import Path
from pypdf import PdfReader
from octoconv_worker_imagepdf.convert import png_to_pdf

pdf = Path("sample.pdf")
pdf.write_bytes(png_to_pdf(Path("testdata/sample.png").read_bytes()))
assert len(PdfReader(pdf).pages) == 1
print(pdf.resolve())
PY
```

## Protocol status

| Property | Value |
|---|---|
| Input and output | One PNG → one PDF page |
| Capability | `octoconv.convert.imagepdf` version 1 |
| Wire format | [Worker Protocol v2](https://github.com/tileforge/octoconv/blob/main/docs/WORKER-PROTOCOL.md) |
| Assignment parameters | Omit the field or send `{}` |

## Use with OctoConv

With a [Standalone](https://github.com/tileforge/octoconv/tree/main/deploy/standalone)
version that includes the `imagepdf` profile, add `imagepdf` to
`COMPOSE_PROFILES` in `deploy/standalone/.env`. Run `docker compose up -d --build`
from that directory. The profile is independent of the libvips `image` worker.

Check that `GET /v1/formats` lists PNG to PDF under `operations.convert.image`.
Send a multipart `POST /v1/jobs` with `file` set to the PNG, `operation=convert`
and `target=pdf`. Use the same API key to poll the returned job ID.
[Worker setup](docs/worker.md) covers older configurations and manual registration.

### Optional resource metrics

Set `OCTOCONV_WORKER_METRICS=1` inside a dedicated container with a private
cgroup v2 namespace to report CPU usage, memory and process uptime to Core.
100% CPU represents one logical CPU. Set `OCTOCONV_WORKER_VERSION` to an
optional build identifier. Unsupported counters are omitted. By default
the worker sends the original protocol v2 heartbeat.

## Verification

From the repository root with [mise](https://mise.jdx.dev/), run

```sh
mise install
mise run build
mise run lint
mise run test
```

The tests require `openssl` on `PATH` to generate a temporary TLS certificate
for each run. The test suite removes it on exit.

`build` installs the worker in editable mode in `.venv-mise/` so it can
read the local schema and sample files. `test` prepares that environment
and runs unittest. `lint` uses Ruff to check imports, syntax and common
Python errors. The manual `.venv` setup above remains independent.

For direct checks in the manual environment, run

```bash
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m octoconv_worker_imagepdf.measure
```

The [recorded 30-run sample](measurements/sample-png-30.json) measured
a nearest-rank p99 of 0.010163 seconds. The local budget calculation
rounds up twice the p99 and applies a 10-second minimum. It does not
configure Core. Run the measurement on your host for a local result.
