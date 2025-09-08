#!/bin/bash

poetry run pyinstaller \
  --onefile \
  --name notelens-backend \
  --distpath ../build \
  --collect-submodules chromadb \
  notelens/main.py

echo "Build complete."
