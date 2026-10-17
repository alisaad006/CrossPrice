import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from transform.pipeline_minio import run_pipeline

if __name__ == "__main__":
    run_pipeline("amazon")
    run_pipeline("noon")
