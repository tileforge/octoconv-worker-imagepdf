import io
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
        Image.new("RGB", (20, 10), "red").save(source, "PNG")
        plan = {"enabled": True, "format": "webp", "sizes": [128, 512],
                "links": ["https://objects/a", "https://objects/b"]}
        args = (source.getvalue(), {"extensions": {"preview": plan}},
                None, SimpleNamespace(outcome=None))
        self.assertEqual(preview_receipts(*args, time.time() + 1), [])
        put.assert_not_called()
        put.side_effect = [(503, b""), (200, b"")]
        outputs = preview_receipts(*args, time.time() + 60)
        self.assertEqual([o["ordinal"] for o in outputs], [2])
        self.assertEqual(put.call_args.kwargs["headers"], {"Content-Type": "image/webp"})
        with Image.open(io.BytesIO(put.call_args.kwargs["body"])) as converted:
            self.assertEqual(converted.size, (512, 512))

    @patch("octoconv_worker_imagepdf.previews.request")
    def test_absent_or_invalid(self, put):
        for a in ({}, {"extensions": {"preview": {"enabled": True}}}):
            self.assertEqual(preview_receipts(b"bad", a, None, None, 0), [])
        put.assert_not_called()
