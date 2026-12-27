"""The installer: which files it picks, and that it accepts only what GitHub's fingerprint says. No network."""
import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import install


def release(tag, *names):
    return {"tag_name": tag, "assets": [{"name": n} for n in names]}


class Installing(unittest.TestCase):
    def test_the_right_build_is_chosen(self):
        full = ["llama-b9-bin-win-cpu-x64.zip", "llama-b9-bin-win-vulkan-x64.zip", "llama-b9-bin-win-vulkan-arm64.zip", "llama-b9-bin-win-rocm-10.0-x64.zip",
                "llama-b9-bin-win-cuda-12.4-x64.zip", "llama-b9-bin-win-cuda-13.5-x64.zip", "cudart-llama-bin-win-cuda-12.4-x64.zip", "cudart-llama-bin-win-cuda-13.5-x64.zip"]
        releases = [release("b10", "llama-b10-bin-win-cpu-x64.zip"), release("b9", *full)]      # the newest is not finished yet
        for kind, wanted in (("", [full[1]]), ("--amd", [full[3]]), ("--nvidia", [full[5], full[7]])):
            tag, files = install.choose(releases, kind)
            self.assertEqual((tag, [f["name"] for f in files]), ("b9", wanted))
        with self.assertRaises(SystemExit):
            install.choose(releases[:1], "")

    def test_a_changed_download_is_refused(self):
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as z:
            z.writestr("build/llama-server.exe", "x")
        data = packed.getvalue()
        asset = {"name": "a.zip", "size": len(data), "browser_download_url": "https://example.com/a.zip", "digest": f"sha256:{hashlib.sha256(data).hexdigest()}"}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(install, "ask", side_effect=lambda _: io.BytesIO(data)):
            install.fetch(asset, Path(folder))
            self.assertTrue((Path(folder) / "unpacked" / "build" / "llama-server.exe").exists())
            for digest in ("sha256:0", None):
                with self.assertRaises(SystemExit):
                    install.fetch({**asset, "digest": digest}, Path(folder))


if __name__ == "__main__":
    unittest.main()
