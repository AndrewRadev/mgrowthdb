from typing import List

import sqlalchemy as sql
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from app.model.orm.orm_base import OrmBase
from app.model.lib.db import execute_into_df


class Bioreplicate(OrmBase):
    """
    A specific physical implementation of a particular experiment.

    This would usually be a specific vessel or a connected combination of
    vessels (``Compartment`` records). All bioreplicates of one particular
    experiment have the same experimental design. All measurements are made
    within the context of a bioreplicate.
    """

    __tablename__ = 'Bioreplicates'

    id:   Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(sql.String(100), nullable=False)

    position:     Mapped[str] = mapped_column(sql.String(100))
    biosampleUrl: Mapped[str] = mapped_column(sql.String)

    # Only set if the bioreplicate was generated and not uploaded
    calculationType: Mapped[str] = mapped_column(sql.String(50))

    experimentId: Mapped[str] = mapped_column(sql.ForeignKey('Experiments.publicId'), nullable=False)
    experiment: Mapped['Experiment'] = relationship(back_populates='bioreplicates')

    study: Mapped['Study'] = relationship(
        secondary='Experiments',
        viewonly=True,
    )

    measurementContexts: Mapped[List['MeasurementContext']] = relationship(
        order_by='MeasurementContext.subjectTypeOrdering, MeasurementContext.subjectName',
        back_populates='bioreplicate',
        cascade='all, delete-orphan'
    )
    measurements: Mapped[List['Measurement']] = relationship(
        order_by='Measurement.timeInSeconds',
        secondary='MeasurementContexts',
        viewonly=True,
    )

    @property
    def externalId(self):
        """
        For compatibility with other subjects of measurements.
        Always ``None``, since a bioreplicate is not an external record.
        """
        return None

    @property
    def isAverage(self):
        return self.calculationType == 'average'

    def select_contexts(self, subject_types, compartment_id=None):
        contexts = self.measurementContexts
        contexts = filter(lambda mc: mc.subjectType in subject_types, contexts)

        if compartment_id is not None:
            contexts = filter(lambda mc: mc.compartmentId == compartment_id, contexts)

        return list(contexts)

    def get_df(self, db_session):
        from app.model.orm import Measurement, MeasurementContext

        query = (
            sql.select(
                MeasurementContext.id.label("measurementContextId"),
                MeasurementContext.subjectType.label("subjectType"),
                MeasurementContext.subjectName.label("subjectName"),
                MeasurementContext.subjectExternalId.label("subjectExternalId"),
                Measurement.timeInHours.label("time"),
                Measurement.value,
                Measurement.std,
            )
            .join(MeasurementContext)
            .join(Bioreplicate)
            .where(
                Bioreplicate.id == self.id,
                Measurement.value.is_not(None),
            )
            .order_by(
                MeasurementContext.id,
                Measurement.timeInSeconds,
            )
        )

        return execute_into_df(db_session, query)
