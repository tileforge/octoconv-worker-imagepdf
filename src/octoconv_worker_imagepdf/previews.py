"""Optional previews of the PNG supplied for conversion."""

import hashlib
import io
import threading
import time

from PIL import Image, ImageOps

from octoconv_worker_imagepdf.origin import request, require_https

# A stalled socket must not block completion or spawn unbounded background work.
_SLOT = threading.BoundedSemaphore(1)
_MAX_WAIT = 12


def preview_receipts(png, assignment, file_ctx, stop, deadline):
    """Report only successful uploads. Keep the primary PDF independent."""
    if not assignment.get("extensions"):
        return []
    now = time.time()
    # Reserve time for the terminal call even if no renewal succeeds.
    budget = min(_MAX_WAIT, deadline - now - 20, stop.preview_lease - now - 15)
    if budget <= 0 or not _SLOT.acquire(blocking=False):
        return []
    until = time.monotonic() + budget
    done = threading.Event()
    lock = threading.Lock()
    receipts = []

    def collect(receipt):
        with lock:
            receipts.append(receipt)

    def run():
        try:
            _upload(png, assignment, file_ctx, stop, until, collect)
        finally:
            _SLOT.release()
            done.set()

    try:
        threading.Thread(target=run, daemon=True).start()
    except RuntimeError:
        _SLOT.release()
        return []
    done.wait(max(0, until - time.monotonic()))
    with lock:
        return receipts.copy()


def _upload(png, assignment, file_ctx, stop, until, collect):
    try:
        plan = assignment.get("extensions", {}).get("preview")
        if not isinstance(plan, dict) or plan.get("enabled") is not True:
            return []
        fmt = plan["format"]
        sizes, links = plan["sizes"], plan["links"]
        if (fmt not in ("webp", "png") or plan.get("animated")
                or not isinstance(sizes, list) or not 1 <= len(sizes) <= 3
                or not isinstance(links, list) or len(links) != len(sizes)
                or not all(type(n) is int and 64 <= n <= 1280 for n in sizes)
                or sorted(set(sizes)) != sizes):
            return []
        if stop.outcome or until <= time.monotonic():
            return []
        with Image.open(io.BytesIO(png), formats=["PNG"]) as source:
            if source.width * source.height > 32_000_000:
                return []
            rgba = ImageOps.exif_transpose(source).convert("RGBA")
            rgba.info.clear()
        for ordinal, (size, url) in enumerate(zip(sizes, links, strict=True), 1):
            if stop.outcome or time.monotonic() >= until:
                break
            try:
                require_https(url)
                thumb = ImageOps.pad(rgba, (size, size), method=Image.Resampling.LANCZOS, color="white")
                buf = io.BytesIO()
                thumb.save(buf, format=fmt.upper(), lossless=True, method=2)
                data = buf.getvalue()
                timeout = min(3, until - time.monotonic())
                if stop.outcome or timeout <= 0 or len(data) > 8 << 20:
                    continue
                status, _ = request("PUT", url, body=data, context=file_ctx,
                                    headers={"Content-Type": "image/" + fmt},
                                    read_body=False, timeout=timeout)
                if 200 <= status < 300:
                    collect({"ordinal": ordinal, "byte_size": len(data),
                                     "sha256": hashlib.sha256(data).hexdigest()})
            except Exception:
                continue
    except Exception:
        return
