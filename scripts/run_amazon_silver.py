import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from transform.silver_pipeline import run_pipeline

if __name__ == "__main__":
    run_pipeline("amazon")
