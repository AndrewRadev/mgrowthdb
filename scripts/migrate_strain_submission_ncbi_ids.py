import sqlalchemy as sql
from sqlalchemy.orm.attributes import flag_modified

from db import get_session
from app.model.orm import Submission, Taxon

with get_session() as db_session:
    submissions = db_session.scalars(sql.select(Submission)).all()
    total_count = len(submissions)

    for i, submission in enumerate(submissions):
        print(f"Working on submission {submission.id}, {i + 1}/{total_count}")

        if '_strain_ncbi_ids' in submission.studyDesign:
            # We've already processed this submission
            continue

        strain_ncbi_ids = submission.studyDesign['strains']
        submission.studyDesign['_strain_ncbi_ids'] = strain_ncbi_ids

        taxon_ids = []

        # Migrate strains:
        for ncbi_id in strain_ncbi_ids:
            print(("Strain", ncbi_id))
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
            print(("Custom strain", ncbi_id))
            taxon = db_session.scalars(
                sql.select(Taxon)
                .where(Taxon.ncbiId == ncbi_id, Taxon.isCanonical)
            ).one()
            entry['_species_ncbi_id'] = ncbi_id
            entry['species'] = taxon.id
            custom_strains_with_taxa.append(entry)

        submission.studyDesign['custom_strains'] = custom_strains_with_taxa

        flag_modified(submission, 'studyDesign')
        db_session.add(submission)

    db_session.commit()
