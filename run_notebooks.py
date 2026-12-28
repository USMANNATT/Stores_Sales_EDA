"""Execute the numbered notebooks in order, keeping outputs outside Git."""
from pathlib import Path
import os
import shutil
import sys

import nbformat
from nbclient import NotebookClient
from tempfile import TemporaryDirectory
import json

root = Path(__file__).resolve().parent
folder = root / "notebooks"
output = root / "files" / "executed"


def execute(path):
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    with TemporaryDirectory() as tmp:
        spec = Path(tmp) / "kernels" / "sales"
        spec.mkdir(parents=True)
        (spec / "kernel.json").write_text(json.dumps({
            "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
            "display_name": "Sales", "language": "python"
        }))
        os.environ["JUPYTER_PATH"] = tmp
        client = NotebookClient(notebook, kernel_name="sales", timeout=None)
        client.on_cell_start = lambda cell, cell_index: print(cell_index, end=" ", flush=True)
        client.execute(cwd=str(folder))
    nbformat.write(notebook, output / path.name)
    if path.name.startswith("04_"):
        shutil.copy2(folder / "monthly_sales_dashboard.html", output)
    print("OK", path.name, flush=True)


if __name__ == "__main__":
    output.mkdir(parents=True, exist_ok=True)
    for path in sorted(folder.glob("[0-9][0-9]_*.ipynb")):
        print(path.name, flush=True)
        execute(path)
