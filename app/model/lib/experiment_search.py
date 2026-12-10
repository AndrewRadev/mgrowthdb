from types import SimpleNamespace

import sqlalchemy as sql

from app.model.orm import (
    Bioreplicate,
    Community,
    CommunityStrain,
    Experiment,
    MeasurementContext,
    Study,
    StudyUser,
)


class ExperimentSearch:
    def __init__(
        self,
        db_session,
        user=None,
        subject_types=None,
        cultivation_mode="",
        community_size=None,
        sort_order='uploadDate_desc',
        per_page=10,
        offset=0,
    ):
        self.db_session       = db_session
        self.user             = user
        self.subject_types    = subject_types or ['bioreplicate', 'strain', 'metabolite']
        self.cultivation_mode = cultivation_mode
        self.community_size   = community_size
        self.per_page         = per_page
        self.offset           = offset
        self.sort_order       = sort_order

        self.has_more = False

    def fetch_results(self):
        where_clauses = [self._build_publish_clause()]

        if self.sort_order == 'publicationDate_asc':
            order_clauses = (Study.publicationDate.asc(),)
        elif self.sort_order == 'publicationDate_desc':
            order_clauses = (Study.publicationDate.desc(),)
        elif self.sort_order == 'uploadDate_asc':
            order_clauses = (Experiment.publicId.asc(),)
        else:
            order_clauses = (Experiment.publicId.desc(),)

        if self.cultivation_mode != '':
            where_clauses.append(Experiment.cultivationMode == self.cultivation_mode)

        if self.community_size:
            where_clauses.append(Experiment.communitySize == int(self.community_size))

        db_query = (
            sql.select(Experiment)
            .join(Study)
            .join(StudyUser, isouter=True)
            .group_by(Experiment.publicId)
            .where(*where_clauses)
            .limit(self.per_page)
            .offset(self.offset)
        )
        db_count_query = (
            sql.select(sql.func.count(Experiment.publicId.distinct()))
            .join(Study)
            .join(StudyUser, isouter=True)
            .where(*where_clauses)
        )

        db_query = db_query.order_by(*order_clauses)

        # Apply subject type filter:
        apply_query = lambda q: (
            q
            .join(Bioreplicate)
            .join(MeasurementContext)
            .where(MeasurementContext.subjectType.in_(self.subject_types))
        )
        db_query = apply_query(db_query)
        db_count_query = apply_query(db_count_query)

        results = self.db_session.scalars(db_query).all()
        count   = self.db_session.scalars(db_count_query).one()

        if count > self.offset + len(results):
            self.has_more = True

        return results

    def filter_experiment_data(self, experiment):
        bioreplicates = []
        compartments = []

        context_data = []
        for b, c in [(b, c) for b in experiment.bioreplicates for c in experiment.compartments]:
            mcs = b.select_contexts(compartment_id=c.id, subject_types=self.subject_types)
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
