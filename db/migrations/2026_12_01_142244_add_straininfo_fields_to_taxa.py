import sqlalchemy as sql


def up(conn):
    query = """
        ALTER TABLE Taxa
        ADD straininfoStrainId INT,
        ADD straininfoDepositId INT
    """
    conn.execute(sql.text(query))


def down(conn):
    query = """
        ALTER TABLE Taxa
        DROP straininfoStrainId,
        DROP straininfoDepositId
    """
    conn.execute(sql.text(query))


if __name__ == "__main__":
    from app.model.lib.migrate import run
    run(__file__, up, down)
