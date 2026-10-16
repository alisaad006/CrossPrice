# CrossPrice Bronze -> Silver integration

## Files
- `cleaning.py`: shared cleaning and title parsing logic.
- `validation.py`: project's supplied record validation logic.
- `pipeline_minio.py`: reads JSON objects from Bronze, cleans/validates records,
  uploads valid records to Silver, and saves rejected records under quarantine.
- `run_amazon_silver.py` / `run_noon_silver.py`: source-specific entry points.

## Configuration
The scripts load `.env` from the current working directory. Required variables:
- `MINIO_ENDPOINT`
- `MINIO_ROOT_USER`
- `MINIO_ROOT_PASSWORD`
- `MINIO_BUCKET_NAME`

Optional:
- `MINIO_SECURE=false` (set true for HTTPS)
- `BRONZE_PREFIX_TEMPLATE=bronze/{source}/`
- `SILVER_PREFIX_TEMPLATE=silver/{source}/`
- `QUARANTINE_PREFIX_TEMPLATE=quarantine/{source}/`

**Important compatibility check:** the uploaded `run_amazon_ingestion.py` and
`run_noon_ingestion.py` show that `upload_to_bronze()` is called, but the actual
`ingestion/upload_to_minio.py` implementation was not supplied. Therefore the
default Bronze prefix `bronze/<source>/` must be checked against the actual
object names produced by that function. If the prefix differs, set
`BRONZE_PREFIX_TEMPLATE` in `.env` to match. This integration does not claim
to have been tested against the live MinIO instance.

## Run from the project root
Install/use the project's existing dependencies (`minio`, `python-dotenv`), then:
```bash
python transform/run_amazon_silver.py
python transform/run_noon_silver.py
```
Place `pipeline_minio.py`, `cleaning.py`, `validation.py`, and both runner scripts
together in the same `transform/` directory. If `validation.py` currently lives
elsewhere, copy it into `transform/` or adjust the import in `pipeline_minio.py`.

## Data behavior
- Raw Bronze JSON objects are read; arrays, single records, and wrappers with
  `data` or `products` arrays are supported.
- Cleaned records are validated with the supplied `validation.py`.
- Valid records are uploaded to `silver/<source>/cleaned_<UTC timestamp>.json`.
- Invalid records are retained in `quarantine/<source>/rejected_<UTC timestamp>.json`.
- This writes new objects; it does not delete or overwrite Bronze objects.
