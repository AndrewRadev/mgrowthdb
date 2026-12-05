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

            if '_strain_ncbi_ids' in submission.studyDesign:
                # We've already processed this submission
                continue

            # Migrate strains:
            strain_ncbi_ids = submission.studyDesign['strains']
            submission.studyDesign['_strain_ncbi_ids'] = strain_ncbi_ids
            taxon_ids = []
            for ncbi_id in strain_ncbi_ids:
                taxon = db_session.scalars(
                    sql.select(Taxon)
                    .where(Taxon.ncbiId == ncbi_id, Taxon.isCanonical)
                ).one()
                taxon_ids.append(taxon.id)
            submission.studyDesign['strains'] = taxon_ids

            # Migrate custom strains:
            custom_strains_with_taxa = []
            for entry in submission.studyDesign['custom_strains']:
                ncbi_id = entry['species']
                taxon = db_session.scalars(
                    sql.select(Taxon)
                    .where(Taxon.ncbiId == ncbi_id, Taxon.isCanonical)
                ).one()
                entry['_species_ncbi_id'] = ncbi_id
                entry['species'] = taxon.id
                custom_strains_with_taxa.append(entry)
            submission.studyDesign['custom_strains'] = custom_strains_with_taxa

            # Migrate community strains:
            processed_communities = []
            for community in submission.studyDesign['communities']:
                processed_strain_identifiers = []

                for identifier in community['strainIdentifiers']:
                    if identifier.startswith('existing|'):
                        ncbi_id = identifier.removeprefix('existing|')
                        taxon = db_session.scalars(
                            sql.select(Taxon)
                            .where(Taxon.ncbiId == ncbi_id, Taxon.isCanonical)
                        ).one()
                        processed_strain_identifiers.append(f"existing|{taxon.id}")
                    else:
                        processed_strain_identifiers.append(identifier)

                    community['strainIdentifiers'] = processed_strain_identifiers
                processed_communities.append(community)
            submission.studyDesign['communities'] = processed_communities

            flag_modified(submission, 'studyDesign')
            db_session.add(submission)

        db_session.commit()
