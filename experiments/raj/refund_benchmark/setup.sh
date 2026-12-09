#!/usr/bin/env bash
# Uses the existing CUDA toolkit, CMake and system libraries. No sudo.
set -euo pipefail
cd "$(dirname "$0")"
uv sync --frozen
mkdir -p vendor/toolchain/debs models logs results
if [ ! -x vendor/toolchain/usr/bin/g++-12 ]; then
  (
    cd vendor/toolchain/debs
    apt download gcc-12 g++-12 cpp-12 libgcc-12-dev libstdc++-12-dev
    for pkg in ./*.deb; do dpkg-deb -x "$pkg" ..; done
  )
fi
if [ ! -d vendor/llama.cpp/.git ]; then
  git clone https://github.com/ggml-org/llama.cpp.git vendor/llama.cpp
  git -C vendor/llama.cpp checkout 19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4
fi
cmake -S vendor/llama.cpp -B vendor/llama.cpp/build-cuda \
  -DGGML_CUDA=ON -DCMAKE_CUDA_HOST_COMPILER="$PWD/vendor/toolchain/usr/bin/g++-12" \
  -DCMAKE_CUDA_ARCHITECTURES=89 -DLLAMA_CURL=OFF \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_USE_PREBUILT_UI=OFF
cmake --build vendor/llama.cpp/build-cuda --target llama-server -j 6
uv run hf download unsloth/Qwen3-4B-Instruct-2507-GGUF \
  Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
  --revision a06e946bb6b655725eafa393f4a9745d460374c9 --local-dir models
uv run model_manifest.py
