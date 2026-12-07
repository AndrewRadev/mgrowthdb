import sqlalchemy as sql


def up(conn):
    query = """
        ALTER TABLE StudyStrains
        ADD taxonId INT DEFAULT NULL,
        ADD CONSTRAINT StudyStrains_taxonId
            FOREIGN KEY (taxonId) REFERENCES Taxa (id)
            ON DELETE CASCADE
            ON UPDATE CASCADE
    """
    conn.execute(sql.text(query))


def down(conn):
    query = """
        ALTER TABLE StudyStrains
        DROP CONSTRAINT StudyStrains_taxonId,
        DROP taxonId
    """
    conn.execute(sql.text(query))


if __name__ == "__main__":
    from app.model.lib.migrate import run
    run(__file__, up, down)
