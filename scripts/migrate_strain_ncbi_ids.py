import sqlalchemy as sql
from sqlalchemy.orm.attributes import flag_modified

from db import get_session
from app.model.orm import Submission, Taxon, StudyStrain

from long_task_printer import print_with_time

with get_session() as db_session:
    with print_with_time("Migrate StudyStrain records' taxonIds"):
        study_strains = db_session.scalars(
            sql.select(StudyStrain)
            .where(
                StudyStrain.taxonId.is_(None),
                # Ignore "Unknown" study strains:
                StudyStrain.ncbiId > 0,
            )
        ).all()
        total_count = len(study_strains)

        for i, study_strain in enumerate(study_strains):
            taxon = db_session.scalars(
                sql.select(Taxon)
                .where(
                    Taxon.ncbiId == study_strain.ncbiId,
                    Taxon.isCanonical,
                )
            ).one()
            study_strain.taxonId = taxon.id
            db_session.add(study_strain)

        db_session.commit()

    with print_with_time("Migrate submission strain data"):
        submissions = db_session.scalars(sql.select(Submission)).all()
        total_count = len(submissions)

        for i, submission in enumerate(submissions):
            print(f"Working on submission {submission.id}, {i + 1}/{total_count}")

            submission.convert_ncbi_ids_to_database_ids(db_session)

            flag_modified(submission, 'studyDesign')
            db_session.add(submission)

        db_session.commit()
