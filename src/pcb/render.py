"""Pictures of the board with kicad-cli: layers plotted to PDF, rasterised with pdftoppm and cropped to the board.
Usage: python3 render.py <out.png> <layer list> [dpi]   e.g. F.Cu,F.Silkscreen,Edge.Cuts"""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "tx915_frontend.kicad_pcb")


def render(out, layers, dpi=400, theme=None):
    with tempfile.TemporaryDirectory() as td:
        pdf = os.path.join(td, "b.pdf")
        cmd = ["kicad-cli", "pcb", "export", "pdf", "--mode-single", "-l", layers, "-o", pdf, "--scale", "1",
               "--drill-shape-opt", "2", "--bg-color", "#FFFFFF", PCB]
        if theme:
            cmd[4:4] = ["--theme", theme]
        subprocess.run(cmd, check=True, capture_output=True)
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", pdf, os.path.join(td, "p")], check=True)
        im = Image.open(os.path.join(td, "p.png")).convert("RGB")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        box = ImageChops.difference(im, bg).getbbox()
        pad = int(dpi / 25.4 * 1.5)
        im = im.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad)))
        im.save(out)
    return out


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 400)
