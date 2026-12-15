#!/bin/bash
# Build Netgen/NGSolve 6.2.2608 from source into ~/opt/ngsolve (no arm64 wheel exists). No root needed; apt packages come from setup-root.sh.
# Needs ccache (apt): the build uses it, and so does ngscxx when src/em/fem.py compiles integrands at run time.
# ngsolve-simd-conj.patch: NGSolve's generated code for complex integrands needs conj of its SIMD complex type (src/em/fem.py compiled()).
# Pinned to Graviton with Neoverse V3. On an older Graviton, set CPU=neoverse-v2 (or v1) and rebuild.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
CPU=${CPU:-neoverse-v3}
V=$HOME/opt/ngsolve-venv; SRC=$HOME/opt/src/ngsolve; B=$HOME/opt/src/ngsolve-build
[ -d "$V" ] || python3 -m venv "$V"
"$V/bin/pip" install -q numpy scipy matplotlib shapely jax scikit-rf pyvista pyyaml pybind11-stubgen
[ -d "$SRC" ] || { git clone -q --depth 1 --branch v6.2.2608 https://github.com/NGSolve/ngsolve.git "$SRC"; git -C "$SRC" submodule update --init --recursive --depth 1; }
git -C "$SRC" apply --reverse --check "$HERE/ngsolve-simd-conj.patch" 2>/dev/null || git -C "$SRC" apply "$HERE/ngsolve-simd-conj.patch"   # conj of SIMD<Complex> for compiled integrands
export PATH=$V/bin:$PATH
export CFLAGS="-mcpu=$CPU" CXXFLAGS="-mcpu=$CPU -flax-vector-conversions"     # the NEON header relies on implicit vector conversions (GCC rejects them by default)
mkdir -p "$B"; cd "$B"
cmake "$SRC" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$HOME/opt/ngsolve" -DPython3_EXECUTABLE="$V/bin/python" -DPython3_ROOT_DIR="$V" \
  -DUSE_GUI=OFF -DUSE_NATIVE_ARCH=OFF -DUSE_MKL=OFF -DUSE_UMFPACK=ON -DBUILD_UMFPACK=OFF -DUMFPACK_DIR=/usr -DUSE_MPI=OFF \
  -DUSE_OCC=ON -DBUILD_OCC=OFF -DBUILD_STUB_FILES=OFF -DUSE_CCACHE=ON
make -j16
make -C ngsolve install > install.log        # the superbuild installs Netgen but only builds NGSolve

# make the install importable in the venv (the path inside the install prefix depends on the Python version)
SP=$(dirname "$(find "$HOME/opt/ngsolve" -type d -name ngsolve -path '*packages*' | head -1)")
echo "$SP" > "$("$V/bin/python" -c 'import site; print(site.getsitepackages()[0])')/ngsolve.pth"
"$V/bin/python" -c 'import ngsolve, netgen.occ; print("NGSolve", ngsolve.__version__)'
echo BUILD_OK
