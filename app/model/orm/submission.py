import os
from typing import Optional
from datetime import datetime, UTC
from pathlib import Path
import shutil
import subprocess

import simplejson as json
import sqlalchemy as sql
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy_utc.sqltypes import UtcDateTime

from app.model.orm.orm_base import OrmBase


class Submission(OrmBase):
    """
    A temporary container for the data of a ``Study``, uploaded by a particular ``User``.

    The study design is stored in a JSON field, built up over several steps in
    a frontend form. The study measurements are stored in an uploaded excel
    file. Both of these are processed to create individual entities that are
    accessible to the public.
    """

    __tablename__ = 'Submissions'

    id: Mapped[int] = mapped_column(primary_key=True)

    projectUniqueID: Mapped[str] = mapped_column(sql.String(100), nullable=False)
    studyUniqueID:   Mapped[str] = mapped_column(sql.String(100), nullable=False)

    project: Mapped[Optional['Project']] = relationship(
        foreign_keys=[projectUniqueID],
        primaryjoin="Submission.projectUniqueID == Project.uuid",
    )
    study: Mapped[Optional['Study']] = relationship(
        foreign_keys=[studyUniqueID],
        primaryjoin="Submission.studyUniqueID == Study.uuid",
    )

    userUniqueID: Mapped[str] = mapped_column(sql.ForeignKey('Users.uuid'), nullable=False)
    user: Mapped['User'] = relationship(back_populates='submissions')

    studyDesign: Mapped[sql.JSON] = mapped_column(sql.JSON, nullable=False)

    dataFileId: Mapped[int] = mapped_column(sql.ForeignKey('ExcelFiles.id'), nullable=True)
    dataFile: Mapped[Optional['ExcelFile']] = relationship(
        foreign_keys=[dataFileId],
        cascade='all, delete-orphan',
        single_parent=True,
    )

    createdAt:   Mapped[datetime] = mapped_column(UtcDateTime, server_default=sql.FetchedValue())
    updatedAt:   Mapped[datetime] = mapped_column(UtcDateTime, server_default=sql.FetchedValue())
    publishedAt: Mapped[datetime] = mapped_column(UtcDateTime, server_default=sql.FetchedValue(), nullable=True)

    changelogText: Mapped[sql.String] = mapped_column(sql.String, nullable=True)

    jobStatuses: Mapped[sql.JSON] = mapped_column(sql.JSON, nullable=False)

    @hybrid_property
    def isPublished(self):
        return self.publishedAt != None

    @property
    def maxEmbargoDate(self):
        return self.createdAt.replace(year=self.createdAt.year + 1)

    @property
    def completedStepCount(self):
        return sum([
            1 if self.projectUniqueID and self.studyUniqueID else 0,
            1 if len(self.studyDesign.get('strains', [])) + len(self.studyDesign.get('custom_strains', [])) > 0 else 0,
            1 if len(self.studyDesign.get('techniques', [])) > 0 else 0,
            1 if len(self.studyDesign.get('compartments', [])) > 0 and len(self.studyDesign.get('communities', [])) > 0 else 0,
            1 if len(self.studyDesign.get('experiments', [])) > 0 else 0,
            1 if self.dataFileId else 0,
            1 if self.study and self.study.isPublished else 0,
        ])

    def build_techniques(self):
        from app.model.orm import StudyTechnique, MeasurementTechnique

        study_techniques = []

        for technique_data in self.studyDesign['techniques']:
            cell_types = technique_data.get('cellTypes', [])
            study_technique = StudyTechnique(**StudyTechnique.filter_keys(technique_data))

            for cell_type in cell_types:
                mt = MeasurementTechnique(**MeasurementTechnique.filter_keys(technique_data), cellType=cell_type)
                study_technique.measurementTechniques.append(mt)

            if len(cell_types) == 0:
                mt = MeasurementTechnique(**MeasurementTechnique.filter_keys(technique_data))
                study_technique.measurementTechniques.append(mt)

            study_techniques.append(study_technique)

        return study_techniques

    def export_data(self, message, timestamp=None):
        assert(self.study is not None)
        assert(self.study.isPublished)

        if timestamp is None:
            timestamp = datetime.now(UTC)

        app_env = os.getenv('APP_ENV', 'development')

        if app_env == 'test':
            base_dir = Path("var/test/export")
        else:
            base_dir = Path("static/export")

        study_dir = base_dir / self.study.publicId
        study_dir.mkdir(parents=True, exist_ok=True)

        # Clean up previous files:
        for file in study_dir.glob('*.csv'):
            file.unlink()
        for file in study_dir.glob('*.json'):
            file.unlink()

        # Export study design:
        with open(study_dir / 'study_design.json', 'w') as f:
            json.dump(self.studyDesign, f, use_decimal=True, indent=2)

        # Export data files:
        # (Note: file should always exist, but it might not in tests)
        if self.dataFile:
            for name, df in self.dataFile.extract_sheets().items():
                file_name = '_'.join(name.lower().split()) + '.csv'
                df.to_csv(study_dir / file_name, index=False)

        # Record a changelog entry
        with open(study_dir / 'changes.log', 'a') as f:
            print(f"[{timestamp.isoformat()}] {message}", file=f)

        # Zip data for batch downloads
        if zip_exe := shutil.which('zip'):
            f'zip {self.study.publicId}.zip -r {self.study.publicId}/'

            subprocess.run(
                [zip_exe, f"{self.study.publicId}.zip", '-r', f"{self.study.publicId}/"],
                cwd=base_dir
            )
            subprocess.run(
                [zip_exe, f"all_studies.zip", '-r', f"{self.study.publicId}/"],
                cwd=base_dir
            )

    def convert_ncbi_ids_to_database_ids(self, db_session):
        """
        Utility function that migrates a submission that uses NCBI IDs in its
        study design, rather than database IDs. This should not be called on
        submissions created after around December 2026, but is meant to be used
        to migrate old data.
        """

        from app.model.orm import Taxon

        if '_strain_ncbi_ids' in self.studyDesign:
            # We've already processed this self
            return

        # Migrate strains:
        strain_ncbi_ids = self.studyDesign['strains']
        self.studyDesign['_strain_ncbi_ids'] = strain_ncbi_ids
        taxon_ids = []
        for ncbi_id in strain_ncbi_ids:
            taxon = db_session.scalars(
                sql.select(Taxon)
                .where(Taxon.ncbiId == ncbi_id, Taxon.isCanonical)
            ).one()
            taxon_ids.append(taxon.id)
        self.studyDesign['strains'] = taxon_ids

        # Migrate custom strains:
        custom_strains_with_taxa = []
        for entry in self.studyDesign['custom_strains']:
            ncbi_id = entry['species']
            taxon = db_session.scalars(
                sql.select(Taxon)
                .where(Taxon.ncbiId == ncbi_id, Taxon.isCanonical)
            ).one()
            entry['_species_ncbi_id'] = ncbi_id
            entry['species'] = taxon.id
            custom_strains_with_taxa.append(entry)
        self.studyDesign['custom_strains'] = custom_strains_with_taxa

        # Migrate community strains:
        processed_communities = []
        for community in self.studyDesign['communities']:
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
        self.studyDesign['communities'] = processed_communities
