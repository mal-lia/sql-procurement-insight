"""
run_pipeline.py
================
Orchestrates the full Extract -> Transform -> Load -> Analyze pipeline.

Usage:
    python run_pipeline.py
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = ["src/extract.py", "src/transform.py", "src/load.py", "src/analyze.py"]


def main():
    for step in STEPS:
        print(f"\n{'='*60}\nRunning {step}\n{'='*60}")
        result = subprocess.run([sys.executable, str(ROOT / step)])
        if result.returncode != 0:
            print(f"Pipeline stopped: {step} failed.")
            sys.exit(1)
    print("\nPipeline finished successfully.")


if __name__ == "__main__":
    main()
