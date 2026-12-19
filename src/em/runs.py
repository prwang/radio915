"""Checkpoints of long computations, kept on disk and tracked in a local SQLite database (src/CLAUDE.md rule 10).

A step is a piece of a computation with a result: a solution, a gradient, a pass of an adaption. Its key is a hash of its name, of the code it
depends on (functions by their source, files by their contents) and of its inputs (numbers, strings, arrays, and the keys of the steps it starts
from). A step whose key is in the database with its files on disk is read back instead of computed; so a run that stopped resumes after the last
good step, and a step whose code or inputs changed is computed again with everything after it. A computed step returns its result as read back from
its files, so that a run that resumes and one that does not go on with the same data (a mesh read from .vol is not bit for bit the mesh in memory).

Results: a dict of numpy arrays (one .npz), ngsolve meshes (.vol) and JSON values. Files: src/em/cache/runs/<key>/; database src/em/cache/runs.sqlite;
both outside version control (.gitignore). List the runs and their steps: python3 runs.py   (a data readout: 45 s limit)
"""
import hashlib, inspect, json, os, shutil, sqlite3, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "cache", "runs")
DB = os.path.join(HERE, "cache", "runs.sqlite")


def _db():
    os.makedirs(DIR, exist_ok=True)
    c = sqlite3.connect(DB)
    c.executescript("""create table if not exists runs (id integer primary key, program text, started real, finished real, status text);
                       create table if not exists steps (key text primary key, run integer, program text, name text, seconds real, created real, bytes integer);
                       create table if not exists uses (run integer, key text, at real, computed integer);""")
    return c


def digest(h, v):
    """Feed v into the hash h: a function by its source, an existing file by its contents, arrays, dicts, lists and other values by their bytes or repr."""
    if callable(v) and not isinstance(v, type):
        h.update(inspect.getsource(v).encode())
    elif isinstance(v, str) and os.path.isfile(v):
        h.update(open(v, "rb").read())
    elif isinstance(v, np.ndarray):
        h.update(str((v.dtype, v.shape)).encode()); h.update(np.ascontiguousarray(v).tobytes())
    elif isinstance(v, dict):
        for k in sorted(v):
            h.update(str(k).encode()); digest(h, v[k])
    elif isinstance(v, (list, tuple)):
        for q in v:
            digest(h, q)
    else:
        h.update(repr(v).encode())


def key(name, code, inputs):
    """The key of a step: hash of its name, code and inputs."""
    h = hashlib.sha256(name.encode())
    digest(h, code)
    digest(h, inputs)
    return h.hexdigest()[:20]


def stored(name, code, inputs):
    """The stored result of a step, read only (no run is recorded): a Result, or None if the step is not in the database with its files."""
    k = key(name, code, inputs)
    path = os.path.join(DIR, k)
    if not os.path.isfile(DB):
        return None
    with _db() as c:
        row = c.execute("select seconds from steps where key = ?", (k,)).fetchone()
    if not (row and os.path.isfile(os.path.join(path, "done"))):
        return None
    r = Result(Run._read(path))
    r.key = k
    return r


class Result(dict):
    """The result of a step; key identifies it as an input of later steps."""
    key = ""


class Run:
    """One run of a program. step(name, code, inputs, compute) returns the stored result if there is one, else computes and stores it."""

    def __init__(self, program):
        self.program = program
        with _db() as c:
            self.id = c.execute("insert into runs (program, started, status) values (?, ?, 'running')", (program, time.time())).lastrowid

    def step(self, name, code, inputs, compute):
        k = key(name, code, inputs)
        path = os.path.join(DIR, k)
        with _db() as c:
            row = c.execute("select seconds from steps where key = ?", (k,)).fetchone()
        if row and os.path.isfile(os.path.join(path, "done")):
            out = self._read(path)
            print(f"[checkpoint] {name}: read back (computed in {row[0]:.0f} s, key {k})", flush=True)
            computed = 0
        else:
            t = time.time()
            out = compute()
            shutil.rmtree(path, ignore_errors=True)
            self._write(path, out)
            out = self._read(path)                                         # the run goes on with what a resumed run would read
            with _db() as c:
                c.execute("insert or replace into steps values (?, ?, ?, ?, ?, ?, ?)", (k, self.id, self.program, name, time.time() - t, time.time(),
                                                                                     sum(os.path.getsize(os.path.join(path, f)) for f in os.listdir(path))))
            computed = 1
        with _db() as c:
            c.execute("insert into uses values (?, ?, ?, ?)", (self.id, k, time.time(), computed))
        r = Result(out)
        r.key = k
        return r

    def finish(self, ok=True):
        with _db() as c:
            c.execute("update runs set finished = ?, status = ? where id = ?", (time.time(), "done" if ok else "failed", self.id))

    @staticmethod
    def _write(path, out):
        import ngsolve as ng
        os.makedirs(path)
        arrays, meta = {}, {}
        for k, v in out.items():
            if isinstance(v, ng.Mesh):
                v.ngmesh.Save(os.path.join(path, k + ".vol"))
                meta[k] = "mesh"
            elif isinstance(v, np.ndarray):
                arrays[k] = v
                meta[k] = "array"
            else:
                meta[k] = ["json", v]
        np.savez(os.path.join(path, "arrays.npz"), **arrays)
        json.dump(meta, open(os.path.join(path, "meta.json"), "w"))
        open(os.path.join(path, "done"), "w").close()                      # written last: a step without it is not a checkpoint

    @staticmethod
    def _read(path):
        import ngsolve as ng
        meta = json.load(open(os.path.join(path, "meta.json")))
        arrays = np.load(os.path.join(path, "arrays.npz"))
        return {k: ng.Mesh(os.path.join(path, k + ".vol")) if v == "mesh" else arrays[k] if v == "array" else v[1] for k, v in meta.items()}


if __name__ == "__main__":
    with _db() as c:
        for rid, prog, st, fin, status in c.execute("select * from runs order by id"):
            print(f"run {rid} {prog} {time.strftime('%Y-%m-%d %H:%M', time.localtime(st))} {status}" + (f", {fin - st:.0f} s" if fin else ""))
            for name, secs, computed, key in c.execute("select s.name, s.seconds, u.computed, u.key from uses u join steps s on s.key = u.key where u.run = ? order by u.at", (rid,)):
                print(f"   {'computed' if computed else 'read    '} {name:40s} {secs:7.0f} s  {key}")
