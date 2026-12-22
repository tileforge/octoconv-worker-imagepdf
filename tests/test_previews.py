import io
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from octoconv_worker_imagepdf.previews import preview_receipts


class Previews(unittest.TestCase):
    @patch("octoconv_worker_imagepdf.previews.request")
    def test_partial_upload(self, put):
        source = io.BytesIO()
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (20, 10), "red").save(source, "PNG", exif=exif)
        plan = {"enabled": True, "format": "webp", "sizes": [128, 512],
                "links": ["https://objects/a", "https://objects/b"]}
        args = (source.getvalue(), {"extensions": {"preview": plan}},
                None, SimpleNamespace(outcome=None, preview_lease=time.time() + 60))
        self.assertEqual(preview_receipts(*args, time.time() + 1), [])
        put.assert_not_called()
        put.side_effect = [(503, b""), (200, b"")]
        outputs = preview_receipts(*args, time.time() + 60)
        self.assertEqual([o["ordinal"] for o in outputs], [2])
        self.assertEqual(put.call_args.kwargs["headers"], {"Content-Type": "image/webp"})
        with Image.open(io.BytesIO(put.call_args.kwargs["body"])) as converted:
            self.assertEqual(converted.size, (512, 512))
            self.assertEqual(converted.convert("RGB").getpixel((256, 20)), (255, 0, 0))
            self.assertEqual(converted.convert("RGB").getpixel((20, 256)), (255, 255, 255))
            self.assertFalse(put.call_args.kwargs["read_body"])

    @patch("octoconv_worker_imagepdf.previews.request")
    def test_absent_or_invalid(self, put):
        for a in ({}, {"extensions": {"preview": {"enabled": True}}}):
            self.assertEqual(preview_receipts(b"bad", a, None, SimpleNamespace(preview_lease=0), 0), [])
        put.assert_not_called()

    @patch("octoconv_worker_imagepdf.previews._MAX_WAIT", 0.25)
    @patch("octoconv_worker_imagepdf.previews.request")
    def test_slow_put(self, put):
        source = io.BytesIO()
        Image.new("RGB", (16, 16)).save(source, "PNG")
        plan = {"enabled": True, "format": "png", "sizes": [128],
                "links": ["https://files.test/a"]}
        release = threading.Event()
        put.side_effect = lambda *a, **k: (release.wait(5), b"")
        start = time.monotonic()
        try:
            got = preview_receipts(source.getvalue(), {"extensions": {"preview": plan}},
                                   None, SimpleNamespace(outcome=None, preview_lease=time.time() + 60), time.time() + 60)
            self.assertEqual(got, [])
            self.assertLess(time.monotonic() - start, 2)
            put.assert_called_once()
        finally:
            release.set()
