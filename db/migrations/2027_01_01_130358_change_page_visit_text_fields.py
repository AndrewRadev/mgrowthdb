import sqlalchemy as sql


def up(conn):
    query = """
        ALTER TABLE PageVisits
        MODIFY `query` TEXT DEFAULT NULL,
        MODIFY `referrer` TEXT DEFAULT NULL
    """
    conn.execute(sql.text(query))


def down(conn):
    query = """
        ALTER TABLE PageVisits
        MODIFY `query` VARCHAR(255) DEFAULT NULL,
        MODIFY `referrer` VARCHAR(255) DEFAULT NULL
    """
    conn.execute(sql.text(query))


if __name__ == "__main__":
    from app.model.lib.migrate import run
    run(__file__, up, down)
