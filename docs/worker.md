# Run the ImagePDF client

[Local example](../README.md#quick-start) · [Protocol](https://github.com/tileforge/octoconv/blob/main/docs/WORKER-PROTOCOL.md) · [Manifest](../schema/manifest-imagepdf.json)

## Contract

The bundled [schema](../schema/v1.schema.json) mirrors
[Core at 8eb031d](https://github.com/tileforge/octoconv/blob/8eb031dc333514b88e6411aae9d7169da954d9c9/docs/worker-protocol/v1.schema.json).
Its schema ID ends in `v2`. The filename and `/worker/v1/` paths are stable.
The capability version stays at 1. The worker rejects unknown parameters
and mismatched capabilities before requesting any files.

Core must support ImagePDF dispatch. Older installations can open sessions
but always return empty pulls for this capability. With a matching Core,
PNG to PDF uses the image quota and timeout. Only an enabled, approved
`octoconv.convert.imagepdf` worker can receive the job.

## Standalone

Add `imagepdf` to `COMPOSE_PROFILES` for a local worker or to `REMOTE_WORKERS`
for remote enrollment. For a remote worker follow the [enrollment guide](https://github.com/tileforge/octoconv/blob/main/deploy/standalone/REMOTE.md)
with `--type imagepdf`. The launcher arguments are
`remote IMAGEPDF python -m octoconv_worker_imagepdf`.

The launcher supplies the six `IMAGEPDF_PROTOCOL_*` settings. All six
are required together, including `IMAGEPDF_PROTOCOL_MANIFEST_PATH`.
If any is present, the worker ignores the older connection variables.

## Manual configuration

Use a Core installation with the exact manifest approved for the UUID in
`worker.id`. Use an operator-issued certificate and matching key. After
installing the package in editable mode, run from the repository root.

```bash
export IMAGEPDF_CORE_URL='https://workers.example.org:8443'
export IMAGEPDF_CLIENT_CERT=/identity/public.crt
export IMAGEPDF_CLIENT_KEY=/identity/private.key
export IMAGEPDF_CLIENT_CA=/identity/ca.crt
export IMAGEPDF_WORKER_ID="$(cat /identity/worker.id)"
export IMAGEPDF_MANIFEST_PATH=schema/manifest-imagepdf.json
.venv/bin/python -m octoconv_worker_imagepdf
```

The manifest path above is the default. Legacy configurations that omit
`IMAGEPDF_CLIENT_CA` use system trust for both connections. Standalone
requires an explicit installation CA. The CLI uses mutual TLS 1.3
for Core and a separate HTTPS context for signed file links. Both trust
the configured CA. The CLI only presents the worker certificate to Core.
The client refuses redirects and rejects `IMAGEPDF_FILE_ACCESS=gateway`.
It needs no database, queue or shared object store credentials.

## Session lifecycle

- The client sends heartbeats while pulling and processing an assignment.
  Drain lets current work finish and then closes the session.
- The worker renews the lease until it covers the deadline or Core accepts
  completion. Truncated replies are retried within the current lease.
- Cancellation, termination and lost leases result in a `stopped` report.
  Cancellation before upload stops the upload. A cancelled assignment
  arriving on a pending pull is reported before any download.

The [sample](../testdata/sample.png) came from Core commit
`756c4ab242779c3d3c5a5a9400450fd63f6633d8`. The earlier measurement
used Python 3.15.2 and img2pdf 0.6.3.

## Automatic previews

On supporting Core versions, send the optional multipart field
`preview={"enabled":true,"sizes":[128,512,1280],"format":"webp"}`.
The worker can also return PNG previews. Each preview uses the input PNG,
with a 32-megapixel source limit for this optional step. Missing previews
do not prevent PDF delivery. When disabled, the worker only uploads the PDF.
