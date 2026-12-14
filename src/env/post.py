"""Show pictures on the local RDP desktop, one tab each, with the matplotlib zoom and pan tools.
Run: DISPLAY=:10 ~/opt/ngsolve-venv/bin/python src/env/post.py a.png b.png ...   (stays open until the window is closed)"""
import os
import sys
import tkinter as tk
from tkinter import ttk
import matplotlib.image as mi
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
root = tk.Tk()
root.title("TX915: " + ", ".join(os.path.basename(p) for p in sys.argv[1:]))
root.geometry("1400x950")
tabs = ttk.Notebook(root)
tabs.pack(fill="both", expand=True)
for p in sys.argv[1:]:
    frame = ttk.Frame(tabs)
    tabs.add(frame, text=os.path.basename(p))
    fig = Figure()
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(mi.imread(p), interpolation="antialiased")
    ax.axis("off")
    canvas = FigureCanvasTkAgg(fig, frame)
    NavigationToolbar2Tk(canvas, frame)
    canvas.get_tk_widget().pack(fill="both", expand=True)
root.mainloop()
