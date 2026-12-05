import sqlalchemy as sql

from db import get_session
from app.model.orm import Taxon

from long_task_printer import LongTask

with get_session() as db_session:
    taxa = db_session.scalars(sql.select(Taxon)).all()
    taxon_count = db_session.scalar(sql.func.count(Taxon.id))

    long_task = LongTask(total_count=taxon_count)

    for taxon in taxa:
        with long_task.measure() as progress:
            print(f"[{progress}] {taxon.name}")
            searchable_name = Taxon.generate_searchable_name(taxon.name)

            # Only update if the replacement actually changes it. This should only
            # be the case with strains that have '[' in their name.
            if taxon.searchableName != searchable_name:
                taxon.searchableName = searchable_name
                db_session.add(taxon)
                db_session.flush()

    db_session.commit()
