from types import SimpleNamespace
import itertools

import sqlalchemy as sql

from app.model.orm import (
    Bioreplicate,
    Community,
    CommunityStrain,
    Experiment,
    MeasurementContext,
    MeasurementTechnique,
    Metabolite,
    Study,
    StudyStrain,
    StudyUser,
    Taxon,
)
from app.model.lib.techniques import (
    TECHNIQUE_SHORT_NAMES,
    TECHNIQUE_LONG_NAMES,
)


class ExperimentSearch:
    """
    A class that fetches `Experiment` records filtered by the given parameters.

    The different fields are used to build up SQL queries to fetch the right
    experiments, whose data is then expected to be further filtered by the
    `filter_experiment_data` method. The results are paginated.
    """

    def __init__(
        self,
        db_session,
        user=None,

        # Measurement properties:
        subject_types=None,
        technique_types=None,

        # Experiment properties:
        cultivation_mode="",
        community_size_op="eq",
        community_size=None,
        ph_filter=None,

        # Strain filter:
        strain_filters=None,
        filter_other_strains=True,

        # Metabolite filter:
        metabolite_filters=None,
        filter_other_metabolites=True,

        # Search configuration:
        sort_order='uploadDate_desc',
        per_page=10,
        offset=0,
        sql_options=None,
    ):
        self.db_session = db_session
        self.user       = user

        self.subject_types   = subject_types or ['bioreplicate', 'strain', 'metabolite']
        self.technique_types = technique_types or []

        self.cultivation_mode  = cultivation_mode
        self.community_size_op = community_size_op
        self.community_size    = community_size
        self.ph_filter         = ph_filter

        self.strain_filters           = strain_filters or []
        self.filter_other_strains     = filter_other_strains
        self.metabolite_filters       = metabolite_filters or []
        self.filter_other_metabolites = filter_other_metabolites

        self.per_page    = per_page
        self.offset      = offset
        self.sort_order  = sort_order
        self.sql_options = sql_options or ()

        self.total_count            = None
        self.has_strain_filters     = False
        self.has_metabolite_filters = False

    def fetch_results(self):
        "Build up SQL queries to fetch experiments and their total count"

        where_clauses = [self._build_publish_clause()]

        if self.sort_order == 'publicationDate_asc':
            order_clauses = [Study.publicationDate.asc(), Experiment.publicId.asc()]
        elif self.sort_order == 'publicationDate_desc':
            order_clauses = [Study.publicationDate.desc(), Experiment.publicId.asc()]
        elif self.sort_order == 'uploadDate_asc':
            order_clauses = [Experiment.publicId.asc()]
        else:
            order_clauses = [Experiment.publicId.desc()]

        if self.cultivation_mode != '':
            where_clauses.append(Experiment.cultivationMode == self.cultivation_mode)

        if self.community_size:
            if self.community_size_op == 'eq':
                where_clauses.append(Experiment.communitySize == int(self.community_size))
            elif self.community_size_op == 'gt':
                where_clauses.append(Experiment.communitySize > int(self.community_size))
                order_clauses.insert(0, Experiment.communitySize.asc())
            elif self.community_size_op == 'lt':
                where_clauses.append(Experiment.communitySize < int(self.community_size))
                order_clauses.insert(0, Experiment.communitySize.desc())

        db_query = (
            sql.select(Experiment)
            .join(Study)
            .join(StudyUser, isouter=True)
            .group_by(Experiment.publicId)
            .where(*where_clauses)
            .limit(self.per_page)
            .offset(self.offset)
            .options(*self.sql_options)
        )
        db_count_query = (
            sql.select(sql.func.count(Experiment.publicId.distinct()))
            .join(Study)
            .join(StudyUser, isouter=True)
            .where(*where_clauses)
        )

        db_query = db_query.order_by(*order_clauses)

        db_query       = self._apply_subject_type_filter(db_query)
        db_count_query = self._apply_subject_type_filter(db_count_query)

        db_query       = self._apply_technique_filter(db_query)
        db_count_query = self._apply_technique_filter(db_count_query)

        db_query       = self._apply_ph_filter(db_query)
        db_count_query = self._apply_ph_filter(db_count_query)

        db_query       = self._apply_strain_filters(db_query)
        db_count_query = self._apply_strain_filters(db_count_query)

        db_query       = self._apply_metabolite_filters(db_query)
        db_count_query = self._apply_metabolite_filters(db_count_query)

        self.results     = self.db_session.scalars(db_query).all()
        self.total_count = self.db_session.scalars(db_count_query).one()

        return self.results

    def filter_experiment_data(self, experiment):
        """
        Filter data from individual experiment records based on the given
        parameters. An object is built up with information necessary for the
        template code to determine what to show and what to hide from each
        experiment's measurement contexts.
        """

        bioreplicates = []
        compartments = []

        chebi_ids = {c for (c, a) in self.metabolite_filters if c is not None}
        ncbi_ids = {int(n) for n in self.strain_filters}

        context_data = []
        bioreplicate_compartment_pairs = [
            (b, c)
            for b in experiment.bioreplicates
            for c in experiment.compartments
        ]

        for b, c in bioreplicate_compartment_pairs:
            mcs = []

            for mc in b.select_contexts(compartment_id=c.id, subject_types=self.subject_types):
                if mc.subjectType == 'metabolite' and chebi_ids:
                    if not self.filter_other_metabolites:
                        # We add it regardless of filtering:
                        mcs.append(mc)
                    elif mc.subjectExternalId in chebi_ids:
                        mcs.append(mc)

                elif mc.subjectType == 'strain' and ncbi_ids:
                    if not self.filter_other_strains:
                        # We add it regardless of filtering:
                        mcs.append(mc)
                    else:
                        # Note: Annoying performance problem, but not much we can
                        # do -- we have to check for nested species, genus etc.
                        taxon = mc.get_subject(self.db_session).taxon

                        if taxon is None:
                            continue

                        if (
                            taxon.ncbiId in ncbi_ids or
                            taxon.speciesNcbiId in ncbi_ids or
                            taxon.genusNcbiId in ncbi_ids
                        ):
                            mcs.append(mc)

                elif self.technique_types:
                    if mc.technique.type in self.technique_types:
                        mcs.append(mc)
                else:
                    mcs.append(mc)

            if len(mcs):
                if b not in bioreplicates:
                    bioreplicates.append(b)
                if c not in compartments:
                    compartments.append(c)
                context_data.append((b, c, mcs))

        return SimpleNamespace(
            show_compartments=len(compartments) > 1,
            bioreplicates=bioreplicates,
            compartments=compartments,
            context_data=context_data,
        )

    def fetch_taxa(self):
        "Fetch the selected taxa from the database to show in the form filters"

        ncbi_ids = self.strain_filters
        if not ncbi_ids:
            return []

        taxa = self.db_session.scalars(
            sql.select(Taxon)
            .where(Taxon.ncbiId.in_(ncbi_ids), Taxon.isCanonical)
        ).all()

        taxa_by_id = {
            ncbi_id: next(group)
            for (ncbi_id, group) in itertools.groupby(taxa, lambda c: c.ncbiId)
        }

        return [taxa_by_id[int(ncbi_id)] for ncbi_id in self.strain_filters]

    def fetch_techniques(self):
        "Get technique names to show in the relevant form dropdown"

        techniques = []

        for key in TECHNIQUE_LONG_NAMES:
            techniques.append((
                key,
                TECHNIQUE_SHORT_NAMES[key],
                TECHNIQUE_LONG_NAMES[key],
            ))

        return techniques

    def fetch_metabolites(self):
        "Fetch the selected metabolites from the database to show in the form filters"

        chebi_ids = [c for (c, a) in self.metabolite_filters]
        if not chebi_ids:
            return []

        metabolites = self.db_session.scalars(
            sql.select(Metabolite)
            .where(Metabolite.chebiId.in_(chebi_ids))
        ).all()

        metabolites_by_id = {
            chebi_id: next(group)
            for (chebi_id, group) in itertools.groupby(metabolites, lambda c: c.chebiId)
        }

        return [(metabolites_by_id[chebi_id], action) for chebi_id, action in self.metabolite_filters]

    @property
    def metadata(self):
        "Attached in the HTML payload for the client side code"
        return {'totalCount': self.total_count}

    @property
    def has_more(self):
        if self.total_count is None:
            return False

        return self.total_count > self.offset + len(self.results)

    def _build_publish_clause(self):
        if self.user and self.user.isAdmin:
            # Noop, show everything
            return Study.publicId.isnot(None)
        elif self.user:
            return sql.or_(
                Study.isPublished,
                Study.ownerUuid == self.user.uuid,
                StudyUser.userUniqueID == self.user.uuid,
            )
        else:
            return Study.isPublished

    def _apply_subject_type_filter(self, query):
        if len(self.subject_types) == 0:
            return query

        return (
            query
            .join(Bioreplicate)
            .join(MeasurementContext)
            .where(MeasurementContext.subjectType.in_(self.subject_types))
        )

    def _apply_technique_filter(self, query):
        if not self.technique_types:
            return query

        return (
            query
            .join(MeasurementTechnique)
            .where(MeasurementTechnique.type.in_(self.technique_types))
        )

    def _apply_ph_filter(self, query):
        if not self.ph_filter:
            return query

        ph_clause = ()

        if self.ph_filter == 'increases':
            ph_clause = (MeasurementContext.valueDelta > 0,)
        elif self.ph_filter == 'decreases':
            ph_clause = (MeasurementContext.valueDelta < 0,)

        return (
            query
            .where(Bioreplicate.id.in_(
                sql.select(MeasurementContext.bioreplicateId)
                .join(MeasurementTechnique)
                .where(
                    MeasurementContext.subjectType == 'bioreplicate',
                    MeasurementTechnique.type == 'ph',
                    *ph_clause,
                )
            ))
        )
    def _apply_strain_filters(self, query):
        active_ncbi_ids = []

        for ncbi_id in self.strain_filters:
            if ncbi_id is None:
                continue

            self.has_strain_filters = True
            active_ncbi_ids.append(int(ncbi_id))

        if not self.has_strain_filters:
            return query

        return (
            query
            .where(Experiment.communityId.in_(
                sql.select(CommunityStrain.communityId)
                .join(StudyStrain)
                .join(Taxon)
                .where(sql.or_(
                    Taxon.ncbiId.in_(active_ncbi_ids),
                    Taxon.speciesNcbiId.in_(active_ncbi_ids),
                    Taxon.genusNcbiId.in_(active_ncbi_ids),
                ))
            ))
        )

    def _apply_metabolite_filters(self, query):
        active_filters = {
            'is measured': [],
            'increases': [],
            'decreases': [],
        }
        active_chebi_ids = []

        for chebi_id, action in self.metabolite_filters:
            if chebi_id is None:
                continue

            if action not in active_filters:
                continue

            self.has_metabolite_filters = True
            chebi_id = chebi_id.strip()
            active_filters[action].append(chebi_id)
            active_chebi_ids.append(chebi_id)

        or_clauses = []

        if not self.has_metabolite_filters:
            return query

        if active_filters['increases']:
            or_clauses.append(sql.and_(
                MeasurementContext.subjectExternalId.in_(active_filters['increases']),
                MeasurementContext.valueDelta > 0
            ))
        if active_filters['decreases']:
            or_clauses.append(sql.and_(
                MeasurementContext.subjectExternalId.in_(active_filters['decreases']),
                MeasurementContext.valueDelta < 0
            ))
        if active_filters['is measured']:
            or_clauses.append(
                MeasurementContext.subjectExternalId.in_(active_filters['is measured']),
            )

        return (
            query
            .where(Bioreplicate.id.in_(
                sql.select(MeasurementContext.bioreplicateId)
                .where(
                    MeasurementContext.subjectType == 'metabolite',
                    sql.or_(*or_clauses),
                )
            ))
        )
