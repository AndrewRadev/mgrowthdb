import sqlalchemy as sql

from app.model.orm import (
    Bioreplicate,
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
        subject_types=[],
        sort_order='uploadDate_desc',
        per_page=10,
        offset=0,
    ):
        self.db_session    = db_session
        self.user          = user
        self.subject_types = subject_types
        self.per_page      = per_page
        self.offset        = offset
        self.sort_order    = sort_order

        self.has_more = False

    def fetch_results(self):
        publish_clause = self._build_publish_clause()

        if self.sort_order == 'publicationDate_asc':
            order_clauses = (Study.publicationDate.asc(),)
        elif self.sort_order == 'publicationDate_desc':
            order_clauses = (Study.publicationDate.desc(),)
        elif self.sort_order == 'uploadDate_asc':
            order_clauses = (Experiment.publicId.asc(),)
        else:
            order_clauses = (Experiment.publicId.desc(),)

        db_query = (
            sql.select(Experiment)
            .join(Study)
            .join(StudyUser, isouter=True)
            .group_by(Experiment.publicId)
            .where(publish_clause)
            .limit(self.per_page)
            .offset(self.offset)
        )
        db_count_query = (
            sql.select(sql.func.count(Experiment.publicId.distinct()))
            .join(Study)
            .join(StudyUser, isouter=True)
            .where(publish_clause)
        )

        db_query = db_query.order_by(*order_clauses)

        if self.subject_types:
            apply_query = lambda q: (
                q
                .join(Bioreplicate)
                .join(MeasurementContext)
                .where(MeasurementContext.subjectType.in_(self.subject_types))
            )
            db_query = apply_query(db_query)
            db_count_query = apply_query(db_count_query)

        print(db_query)

        results = self.db_session.scalars(db_query).all()
        count   = self.db_session.scalars(db_count_query).one()

        if count > self.offset + len(results):
            self.has_more = True

        return results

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
