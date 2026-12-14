import re
from typing import List

import sqlalchemy as sql
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)
from sqlalchemy.ext.hybrid import hybrid_property

from app.model.orm.orm_base import OrmBase


class Taxon(OrmBase):
    """
    A taxon record imported from NCBI.

    This entity is independent from any particular study and it represents the
    general information about a specific taxon.
    """

    __tablename__ = 'Taxa'

    id: Mapped[int] = mapped_column(primary_key=True)

    ncbiId: Mapped[int] = mapped_column(sql.Integer)
    name:   Mapped[str] = mapped_column(sql.String(512))

    # Name cleaned up for searching and ordering:
    searchableName: Mapped[str] = mapped_column(sql.String(512))

    canonicalId: Mapped[int] = mapped_column(sql.Integer)
    parentNcbiId:  Mapped[int] = mapped_column(sql.Integer)
    speciesNcbiId: Mapped[int] = mapped_column(sql.Integer)
    genusNcbiId:   Mapped[int] = mapped_column(sql.Integer)

    rank:     Mapped[str] = mapped_column(sql.String(30))
    division: Mapped[str] = mapped_column(sql.String(30))

    straininfoStrainId:  Mapped[int] = mapped_column(sql.Integer)
    straininfoDepositId: Mapped[int] = mapped_column(sql.Integer)

    studyStrains: Mapped[List['StudyStrain']] = relationship(
        back_populates="taxon"
    )

    @hybrid_property
    def isCanonical(self):
        return self.canonicalId == None

    @property
    def short_name(self):
        return re.sub(r'^([A-Z])[A-Za-z]+ ', r'\1. ', self.name)

    @property
    def externalIdentifiers(self):
        identifiers = [f"NCBI:{self.ncbiId}"]

        if self.straininfoStrainId:
            identifiers.append(f"SI:{self.straininfoStrainId}")

        return identifiers

    @staticmethod
    def search_by_name(db_session, term, page=1, per_page=10):
        term = term.lower().strip()
        if len(term) <= 0:
            return [], 0

        limit  = per_page
        offset = (page - 1) * per_page

        term_pattern = '%'.join(term.split()) + '%'

        results = db_session.scalars(
            sql.select(Taxon)
            .distinct()
            .where(Taxon.searchableName.like(term_pattern))
            .order_by(Taxon.searchableName.asc())
            .limit(limit)
            .offset(offset)
        ).all()

        results = [
            {'id': taxon.id, 'text': f"{taxon.name} ({', '.join(taxon.externalIdentifiers)})"}
            for taxon in results
        ]

        total_count = db_session.scalars(
            sql.select(sql.func.count(Taxon.ncbiId.distinct()))
            .where(Taxon.searchableName.like(term_pattern))
        ).one()

        has_more = (page * per_page < total_count)

        return results, has_more

    @staticmethod
    def move_ncbi_ids(db_session, old_id, new_id):
        """
        Move a certain NCBI ID to a new one, based on the "merged.dmp" file of
        an NCBI data dump.
        """
        existing_taxon = db_session.scalars(
            sql.select(Taxon)
            .where(Taxon.ncbiId == new_id)
            .limit(1)
        ).one_or_none()

        if existing_taxon:
            db_session.execute(sql.delete(Taxon).where(Taxon.ncbiId == old_id))
        else:
            db_session.execute(
                sql.update(Taxon)
                .where(Taxon.ncbiId == old_id)
                .values(ncbiId=new_id)
            )

    @staticmethod
    def generate_searchable_name(name):
        searchable_name = name.strip().lower()

        if searchable_name.startswith('['):
            searchable_name = re.sub(r'^\[(.*?)\]', r'\1', searchable_name)
        if searchable_name.startswith("'"):
            searchable_name = re.sub(r"^'(.*?)'", r'\1', searchable_name)

        return searchable_name

    def get_canonical_name(self, db_session):
        if self.canonicalId is None:
            return self.name
        else:
            return db_session.get_one(Taxon, self.canonicalId).name

    def update_from_ncbi_data(self, data_entry, data_dump):
        """
        Update a Taxon record based on a full NCBI data dump organized into a
        JSON file. The individual `data_entry` is used to extract the basic
        data, and the parent records are looked up in the `data_dump`
        dictionary.
        """
        parent_id = data_entry['parent_id']

        if self.name != data_entry['name']:
            self.name = data_entry['name']
            self.searchableName = Taxon.generate_searchable_name(self.name)

        self.rank         = data_entry['rank']
        self.division     = data_entry['division']
        self.parentNcbiId = parent_id

        if self.rank == 'genus':
            self.genusNcbiId = self.ncbiId
        elif self.rank == 'species':
            self.speciesNcbiId = self.ncbiId

        # We loop through parent records, since the parent of a strain might
        # not be a species, there might be groups etc between the hierarchical
        # levels we are looking for.
        while parent_id is not None:
            if parent_entry := data_dump.get(parent_id):
                if parent_entry['rank'] == 'genus':
                    self.genusNcbiId = parent_id
                elif parent_entry['rank'] == 'species':
                    self.speciesNcbiId = parent_id

                if self.genusNcbiId is None or self.speciesNcbiId is None:
                    # The parent entry was not of a genus or rank, so we take
                    # the grandparent and keep trying:
                    parent_id = parent_entry['parent_id']
                else:
                    break
            else:
                # Parent entry for the id was not found, we won't set anything
                break
