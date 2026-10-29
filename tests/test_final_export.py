"""Exercise the notebook's final export without touching project datasets."""

import contextlib
import ctypes
from ctypes import wintypes
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd


class FinalExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.target = self.folder / "train_sales_transactions_oil_holidays_merged.csv"
        self.target.write_bytes(b"previous complete export\n")
        self.frame = pd.DataFrame({"store_nbr": [1, 2], "sales": [3.5, 0.0]})
        notebook = Path(__file__).resolve().parents[1] / "notebooks/main.ipynb"
        cells = json.loads(notebook.read_bytes())["cells"]
        self.source = next(
            "".join(c["source"]) for c in cells
            if c["cell_type"] == "code"
            and "".join(c["source"]).startswith("# 7.6 Save the final dataset")
        )

    def run_export(self):
        namespace = {
            "path": str(self.folder),
            "train_stores_transactions_oil_holidays_merged": self.frame,
        }
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exec(compile(self.source, "notebook final export", "exec"), namespace)
        return Path(namespace["output_path"]), output.getvalue()

    def assert_complete_csv(self, path):
        pd.testing.assert_frame_equal(pd.read_csv(path), self.frame)

    def test_replaces_existing_csv_after_complete_write(self):
        result, output = self.run_export()
        self.assertEqual(result, self.target)
        self.assert_complete_csv(result)
        self.assertEqual(list(self.folder.iterdir()), [self.target])
        self.assertIn(str(result), output)

    def test_denied_replacement_preserves_old_and_complete_new_file(self):
        previous = self.target.read_bytes()
        with patch("os.replace", side_effect=PermissionError("replacement denied")):
            result, output = self.run_export()
        self.assertNotEqual(result, self.target)
        self.assertEqual(self.target.read_bytes(), previous)
        self.assert_complete_csv(result)
        self.assertIn(str(result), output)
        self.assertIn("preserved", output)

    def test_failed_write_preserves_existing_and_removes_partial_file(self):
        previous = self.target.read_bytes()

        def failed_write(frame, handle, **kwargs):
            handle.write("partial csv")
            raise OSError("simulated disk write failure")

        with patch.object(pd.DataFrame, "to_csv", failed_write):
            with self.assertRaisesRegex(OSError, "disk write failure"):
                self.run_export()
        self.assertEqual(self.target.read_bytes(), previous)
        self.assertEqual(list(self.folder.iterdir()), [self.target])

    @unittest.skipUnless(os.name == "nt", "Windows file-sharing regression")
    def test_actual_windows_lock_uses_alternative_then_recovers(self):
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateFileW.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
            ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
        ]
        kernel.CreateFileW.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.CloseHandle.restype = wintypes.BOOL
        previous = self.target.read_bytes()
        # Share mode 0 prevents replacement until this handle is released.
        handle = kernel.CreateFileW(str(self.target), 0x80000000, 0, None, 3, 0x80, None)
        if handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            alternative, output = self.run_export()
            self.assertNotEqual(alternative, self.target)
            self.assert_complete_csv(alternative)
            self.assertIn(str(alternative), output)
        finally:
            kernel.CloseHandle(handle)
        self.assertEqual(self.target.read_bytes(), previous)
        recovered, _ = self.run_export()
        self.assertEqual(recovered, self.target)
        self.assert_complete_csv(recovered)
        self.assert_complete_csv(alternative)


if __name__ == "__main__":
    unittest.main()
