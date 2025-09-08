#!/bin/bash

poetry run pyinstaller \
  --onefile \
  --name notelens-backend \
  --distpath ../build \
  --collect-submodules chromadb \
  --hidden-import onnxruntime \
  --hidden-import tokenizers \
  --hidden-import tqdm \
  notelens/main.py

echo "Build complete."
