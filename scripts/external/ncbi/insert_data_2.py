import json
from pathlib import Path

import sqlalchemy as sql
from long_task_printer import print_with_time, LongTask

from db import get_session
from app.model.orm import Taxon

base_dir_path = Path('var/external_data/ncbi/')
base_dir_path.mkdir(exist_ok=True)

with open(base_dir_path / 'data_dump_2.json') as f:
    data_dump = json.load(f)

with get_session() as db_session:
    # Change NCBI ids of records as instructed by the data dump:
    with print_with_time("Moving old NCBI ids"):
        for old_id, new_id in data_dump['merges'].items():
            Taxon.move_ncbi_ids(db_session, old_id, new_id)

    modified_count = 0
    batch_update_threshold = 100
    long_task = LongTask(
        total_count=len(data_dump['nodes']),
        max_samples=batch_update_threshold * 4,
    )

    # Import record data:
    for tax_id, entry in data_dump['nodes'].items():
        with long_task.measure() as progress:
            print(f"[{progress}] Working on NCBI:{tax_id}, {entry['name']}")

            taxon = db_session.scalars(
                sql.select(Taxon)
                .where(
                    Taxon.ncbiId == int(tax_id),
                    Taxon.isCanonical == True,
                )
                .limit(1)
            ).one_or_none()

            if taxon:
                taxon.update_from_ncbi_data(entry, data_dump)
                db_session.add(taxon)
                modified_count += 1

        if modified_count > batch_update_threshold:
            db_session.commit()
            modified_count = 0

    db_session.commit()

    # Delete records with no rank and division:
    db_session.execute(
        sql.delete(Taxon)
        .where(Taxon.rank.is_(None), Taxon.division.is_(None))
    )
    db_session.commit()
