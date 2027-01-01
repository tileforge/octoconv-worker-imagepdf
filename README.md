# 🐙 OctoConv ImagePDF Worker

Turn one PNG into a single-page PDF with img2pdf. Run it locally with
Python or enable the `imagepdf` profile in OctoConv Standalone.

<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="assets/readme/hero-mobile.svg">
    <img src="assets/readme/hero.svg" width="100%"
         alt="One PNG image on a single PDF page.">
  </picture>
</p>

[Quick start](#quick-start) · [Use with OctoConv](#use-with-octoconv) · [Protocol](#protocol-status) ·
[Worker setup](docs/worker.md) · [Manifest](schema/manifest-imagepdf.json) · [Sample PNG](testdata/sample.png)

## Quick start

**Convert the [sample PNG](testdata/sample.png) locally** with Python 3.11 or later.
Run the example from this repository. It writes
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

## Use with OctoConv

Core must support ImagePDF dispatch, approve `octoconv.convert.imagepdf`
and allow new jobs. Standalone defaults to `IMAGEPDF_ADMISSION_ENABLED=true`.
The `imagepdf` profile works independently of the libvips `image` profile.

From the root of a fresh [OctoConv Standalone](https://github.com/tileforge/octoconv/blob/main/deploy/standalone/README.md) checkout, run

```sh
./octoconv install --profiles imagepdf
```

**Existing installation.** Changing profiles can restart Core. During a
maintenance window, stop new submissions, [pause active roles](https://github.com/tileforge/octoconv/blob/main/deploy/standalone/README.md#pause-for-maintenance)
and wait for running jobs to finish. Add `imagepdf` to `COMPOSE_PROFILES`
in `deploy/standalone/.env`, keeping the profiles already enabled.
From `deploy/standalone`, run `(unset COMPOSE_PROFILES && docker compose up -d --build)`
so the shell does not override the saved list. Check worker sessions
and resume only the roles you paused.

**Convert the sample through Core.** Check that `GET /v1/formats` lists
PNG to PDF under `operations.convert.image`. If the pair is missing, check
the worker status and [admission settings](https://github.com/tileforge/octoconv/blob/main/docs/OPERATIONS.md#imagepdf-rollout)
before submitting.

From the ImagePDF repository root, use Bash, curl and a
[client key](https://github.com/tileforge/octoconv/blob/main/deploy/standalone/README.md#client-access).

```bash
# Use curl 7.76 or later for --fail-with-body.
# Use a trusted host. Before entering a key, check that Core owns the
# loopback port with docker compose ps core in deploy/standalone.
# Set API_PORT to the published port if it differs from 8090.
API="http://127.0.0.1:${API_PORT:-8090}"
read -rs -p 'OctoConv API key ' OCTOCONV_API_KEY
printf 'Authorization: ApiKey %s\n' "$OCTOCONV_API_KEY" |
  curl -q --noproxy 127.0.0.1 -sS --fail-with-body "$API/v1/jobs" -H @- \
  -F operation=convert -F target=pdf -F file=@testdata/sample.png
```

Enter the `job_id` from the response to [check the job](https://github.com/tileforge/octoconv/blob/main/docs/API.md).

```bash
read -r -p 'Job ID ' JOB_ID
printf 'Authorization: ApiKey %s\n' "$OCTOCONV_API_KEY" |
  curl -q --noproxy 127.0.0.1 -sS --fail-with-body "$API/v1/jobs/$JOB_ID" -H @-
```

Repeat the status request while the job is `queued` or `active`. If it
fails, check `error_code`. When the status is `done`, open `download_url`
to get a one-page PDF containing the sample image.
Verify signed downloads with the [installation CA](https://github.com/tileforge/octoconv/blob/main/deploy/standalone/README.md#client-access). Send the API key only to Core.

## Protocol status

| Property | Value |
|---|---|
| Input and output | One PNG → one PDF page |
| Capability | `octoconv.convert.imagepdf` version 1 |
| Wire format | [Worker Protocol v2](https://github.com/tileforge/octoconv/blob/main/docs/WORKER-PROTOCOL.md) |
| Assignment parameters | Omit the field or send `{}` |

The job uses the image quota and attempt timeout. [Worker setup](docs/worker.md)
covers older Core versions, remote enrollment and manual registration.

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

## License

This repository does not specify a project license.
