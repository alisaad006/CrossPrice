"""Run Bronze -> Cleaning -> Silver for Amazon."""
from pipeline_minio import run_pipeline

if __name__ == "__main__":
    run_pipeline("amazon")
