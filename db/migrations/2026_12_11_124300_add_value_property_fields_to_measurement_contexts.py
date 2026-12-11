import sqlalchemy as sql


def up(conn):
    query = """
        ALTER TABLE MeasurementContexts
        ADD valueStart decimal(25,3) DEFAULT NULL,
        ADD valueEnd decimal(25,3) DEFAULT NULL,
        ADD valueDelta decimal(25,3) DEFAULT NULL,
        ADD INDEX MeasurementContexts_valueDelta (valueDelta)
    """
    conn.execute(sql.text(query))


def down(conn):
    query = """
        ALTER TABLE MeasurementContexts
        DROP INDEX MeasurementContexts_valueDelta,
        DROP valueStart,
        DROP valueEnd,
        DROP valueDelta
    """
    conn.execute(sql.text(query))


if __name__ == "__main__":
    from app.model.lib.migrate import run
    run(__file__, up, down)
