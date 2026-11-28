import sqlalchemy as sql


def up(conn):
    query = """
        ALTER TABLE Taxa
        ADD `rank` VARCHAR(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin,
        ADD division VARCHAR(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin,
        ADD parentNcbiId varchar(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin,
        ADD speciesNcbiId varchar(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin,
        ADD genusNcbiId varchar(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
    """
    conn.execute(sql.text(query))


def down(conn):
    query = """
        ALTER TABLE Taxa
        DROP `rank`,
        DROP division,
        DROP parentNcbiId,
        DROP speciesNcbiId,
        DROP genusNcbiId;
    """
    conn.execute(sql.text(query))


if __name__ == "__main__":
    from app.model.lib.migrate import run
    run(__file__, up, down)
