import sqlalchemy as sql


def up(conn):
    query = """
        ALTER TABLE Experiments
        ADD communitySize INT NOT NULL DEFAULT 0;
    """
    conn.execute(sql.text(query))

    query = """
        UPDATE Experiments
        SET communitySize = (
            SELECT COUNT(CommunityStrains.id)
            FROM CommunityStrains
            INNER JOIN Communities ON CommunityStrains.communityId = Communities.id
            WHERE Communities.id = Experiments.communityId
        )
    """
    conn.execute(sql.text(query))


def down(conn):
    query = """
        ALTER TABLE Experiments
        DROP communitySize
    """
    conn.execute(sql.text(query))


if __name__ == "__main__":
    from app.model.lib.migrate import run
    run(__file__, up, down)
