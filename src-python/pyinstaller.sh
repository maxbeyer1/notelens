#!/bin/bash

poetry run pyinstaller \
  --onefile \
  --name notelens-backend \
  --distpath ../build \
  --hidden-import chromadb.telemetry.product.posthog \
  notelens/main.py

echo "Build complete."
echo "Running the built application..."

./build/notelens-backend