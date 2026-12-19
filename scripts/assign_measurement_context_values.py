import sqlalchemy as sql

from db import get_session
from app.model.orm import MeasurementContext

from long_task_printer import LongTask

with get_session() as db_session:
    measurement_contexts = db_session.scalars(sql.select(MeasurementContext)).all()
    mc_count = db_session.scalar(sql.func.count(MeasurementContext.id))

    long_task = LongTask(total_count=mc_count)

    for mc in measurement_contexts:
        with long_task.measure() as progress:
            print(f"[{progress}] {mc.id}")
            mc.set_value_metrics()
            db_session.add(mc)

    db_session.commit()
