"""
One-time move of the old Bronze files into the new layout with a category folder:

    bronze/<source>/dt=YYYY-MM-DD/<file>.json
 -> bronze/<source>/mobiles/dt=YYYY-MM-DD/<file>.json

File contents are NOT changed (Bronze stays raw). Old files don't have a
"category" field inside; Silver takes the category from the folder name.

    python scripts/migrate_bronze_add_category.py            # dry run: only shows what would move
    python scripts/migrate_bronze_add_category.py --apply    # copy, verify size, then delete the old copy
"""

import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from minio.commonconfig import CopySource

from ingestion.minio_client import get_bucket_name, get_minio_client

DEFAULT_CATEGORY = "mobiles"
OLD_LAYOUT = re.compile(r"^bronze/(?P<source>[a-z0-9_]+)/(?P<rest>dt=\d{4}-\d{2}-\d{2}/.+)$")


def main() -> None:
    apply = "--apply" in sys.argv
    client, bucket = get_minio_client(), get_bucket_name()

    to_move = []
    for obj in client.list_objects(bucket, prefix="bronze/", recursive=True):
        m = OLD_LAYOUT.match(obj.object_name)
        if m:  # files already under bronze/<source>/<category>/ don't match
            new_name = f"bronze/{m['source']}/{DEFAULT_CATEGORY}/{m['rest']}"
            to_move.append((obj.object_name, new_name, obj.size))

    if not to_move:
        print("Nothing to migrate - all Bronze files already have a category folder.")
        return

    for old, new, _ in to_move:
        print(f"{'MOVE' if apply else 'would move'}: {old}  ->  {new}")

    if not apply:
        print(f"\nDry run: {len(to_move)} files. Run again with --apply to move them.")
        return

    moved = 0
    for old, new, size in to_move:
        client.copy_object(bucket, new, CopySource(bucket, old))
        if client.stat_object(bucket, new).size != size:
            print(f"[ERROR] size mismatch after copy, keeping the old file: {old}")
            continue
        client.remove_object(bucket, old)
        moved += 1

    print(f"\nDone: moved {moved}/{len(to_move)} files.")


if __name__ == "__main__":
    main()
