from typing import List
from decimal import Decimal

import numpy as np
import sqlalchemy as sql
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
    column_property,
)

from app.model.orm.orm_base import OrmBase
from app.model.lib.db import execute_into_df


class MeasurementContext(OrmBase):
    """
    A collection of measurements of a particular subject with a particular technique.

    All connections between measurements and other entities are encapsulated
    here, so the individual ``Measurement`` objects can be packages of time and
    value alone.
    """

    __tablename__ = "MeasurementContexts"

    id: Mapped[int] = mapped_column(primary_key=True)

    bioreplicateId: Mapped[int] = mapped_column(sql.ForeignKey('Bioreplicates.id'))
    bioreplicate: Mapped['Bioreplicate'] = relationship(back_populates='measurementContexts')

    experiment: Mapped['Experiment'] = relationship(
        secondary='Bioreplicates',
        viewonly=True,
    )

    compartmentId: Mapped[int] = mapped_column(sql.ForeignKey('Compartments.id'))
    compartment: Mapped['Compartment'] = relationship(back_populates='measurementContexts')

    studyId: Mapped[str] = mapped_column(sql.ForeignKey('Studies.publicId'), nullable=False)
    study: Mapped['Study'] = relationship(back_populates='measurementContexts')

    techniqueId: Mapped[int] = mapped_column(sql.ForeignKey("MeasurementTechniques.id"))
    technique: Mapped['MeasurementTechnique'] = relationship(
        back_populates='measurementContexts'
    )

    measurements: Mapped[List['Measurement']] = relationship(
        back_populates='context',
        cascade='all, delete-orphan',
    )
    modelingResults: Mapped[List['ModelingResult']] = relationship(
        back_populates='measurementContext',
        cascade='all, delete-orphan',
    )

    calculationType: Mapped[str] = mapped_column(sql.String(50))

    subjectId:   Mapped[int] = mapped_column(sql.Integer,     nullable=False)
    subjectType: Mapped[str] = mapped_column(sql.String(100), nullable=False)

    # Denormalized name and external id for sorting and displaying purposes
    subjectName:       Mapped[str] = mapped_column(sql.String(1024), nullable=False)
    subjectExternalId: Mapped[str] = mapped_column(sql.String(100), nullable=False)

    subjectTypeOrdering = column_property(OrmBase.list_ordering(
        subjectType,
        ('bioreplicate', 'strain', 'metabolite'),
    ), deferred=True)

    growthRate: Mapped[Decimal] = mapped_column(sql.Numeric(20, 2), nullable=True)
    auc:        Mapped[Decimal] = mapped_column(sql.Numeric(21, 2), nullable=True)

    valueStart: Mapped[Decimal] = mapped_column(sql.Numeric(25, 3), nullable=True)
    valueEnd:   Mapped[Decimal] = mapped_column(sql.Numeric(25, 3), nullable=True)
    valueDelta: Mapped[Decimal] = mapped_column(sql.Numeric(25, 3), nullable=True)

    @property
    def readyModelingResults(self):
        return [mr for mr in self.modelingResults if mr.state == 'ready']

    @property
    def publishedModelingResults(self):
        return [mr for mr in self.readyModelingResults if mr.isPublished]

    @property
    def units(self):
        return self.technique.units

    def get_df(self, db_session):
        from app.model.orm import Measurement

        query = (
            sql.select(
                Measurement.timeInHours.label("time"),
                Measurement.value,
                Measurement.std,
            )
            .join(MeasurementContext)
            .where(
                MeasurementContext.id == self.id,
                Measurement.value.is_not(None),
            )
            .order_by(Measurement.timeInSeconds)
        )

        return execute_into_df(db_session, query)

    def get_short_label(self):
        from markupsafe import Markup, escape

        technique    = self.technique
        bioreplicate = self.bioreplicate
        compartment  = self.compartment
        experiment   = bioreplicate.experiment

        if technique.subjectType == 'metabolite':
            label_parts = [f"<b>{escape(self.subjectName)}</b>"]
            if self.technique.studyTechnique.label:
                label_parts.append(f"<b>({escape(self.technique.studyTechnique.label)})</b>")
        else:
            label_parts = [escape(technique.short_name)]

        if technique.subjectType == 'bioreplicate':
            label_parts.append('of the')

            if experiment.community and len(experiment.community.strains) == 1:
                label_parts.append('monoculture')
            else:
                label_parts.append('community')
        elif technique.subjectType == 'metabolite':
            # Nothing to add
            pass
        else:
            label_parts.append('of')
            label_parts.append(f"<b>{self.subjectName}</b>")

        label = ' '.join(label_parts)

        return Markup(label)

    def get_chart_label(self, model_name=None):
        from markupsafe import Markup, escape

        technique    = self.technique
        bioreplicate = self.bioreplicate
        compartment  = self.compartment
        experiment   = bioreplicate.experiment

        if technique.subjectType == 'metabolite':
            label_parts = [f"<b>{escape(self.subjectName)}</b>"]
            if self.technique.studyTechnique.label:
                label_parts.append(f"<b>({escape(self.technique.studyTechnique.label)})</b>")
        else:
            label_parts = [escape(technique.short_name)]

        if model_name:
            label_parts.append(f"({escape(model_name)} fit)")

        bioreplicate_label = f"<b>{escape(bioreplicate.name)}</b>"

        if len(experiment.compartments) > 1:
            bioreplicate_label = f"{bioreplicate_label}<sub>{escape(compartment.name)}</sub></b>"

        if technique.subjectType == 'bioreplicate':
            label_parts.append('of the')
            label_parts.append(bioreplicate_label)

            if experiment.community and len(experiment.community.strains) == 1:
                label_parts.append('monoculture')
            else:
                label_parts.append('community')
        elif technique.subjectType == 'metabolite':
            label_parts.append('in')
            label_parts.append(bioreplicate_label)
        else:
            label_parts.append('of')
            label_parts.append(f"<b>{self.subjectName}</b>")
            label_parts.append('in')
            label_parts.append(bioreplicate_label)

        label = ' '.join(label_parts)

        return Markup(label)

    def get_subject(self, db_session):
        if not hasattr(db_session, '_measurement_subject_cache'):
            setattr(db_session, '_measurement_subject_cache', {})

        cache_key = (self.subjectType, self.subjectId)
        if cache_key in db_session._measurement_subject_cache:
            return db_session._measurement_subject_cache[cache_key]

        from app.model.orm import Metabolite, StudyStrain, Bioreplicate

        if self.subjectType == 'metabolite':
            SubjectClass = Metabolite
        elif self.subjectType == 'strain':
            SubjectClass = StudyStrain
        elif self.subjectType == 'bioreplicate':
            SubjectClass = Bioreplicate
        else:
            raise ValueError(f"Unknown subject type: {self.subjectType}")

        subject = db_session.get(SubjectClass, self.subjectId)
        db_session._measurement_subject_cache[cache_key] = subject

        return db_session._measurement_subject_cache[cache_key]

    def calculate_auc(self):
        """
        This function can be called directly to calculate the AUC of a
        measurement context, but it will normally be called when a measurement
        context is created and its value will be stored in self.auc
        """
        times = []
        values = []

        for measurement in sorted(self.measurements, key=lambda m: m.timeInSeconds):
            if measurement.value is None:
                continue

            times.append(measurement.timeInSeconds)
            values.append(float(measurement.value))

        return np.trapezoid(values, times)

    def set_value_metrics(self):
        measurement_values = [m.value for m in self.measurements if m.value is not None]
        if len(measurement_values) == 0:
            return

        self.valueStart = measurement_values[0]
        self.valueEnd   = measurement_values[-1]
        self.valueDelta = self.valueEnd - self.valueStart
