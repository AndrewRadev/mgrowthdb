import sqlalchemy as sql


def up(conn):
    query = """
        ALTER TABLE Taxa
        ADD searchableName varchar(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin
    """
    conn.execute(sql.text(query))

    # Bootstrap searchable names with the original name, will migrate
    # additional changes into a script
    query = "UPDATE Taxa SET searchableName = LOWER(name)"
    conn.execute(sql.text(query))

    query = """
        ALTER TABLE Taxa
        MODIFY searchableName varchar(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
        ADD INDEX Taxa_searchableName (searchableName)
    """
    conn.execute(sql.text(query))


def down(conn):
    query = """
        ALTER TABLE Taxa
        DROP INDEX Taxa_searchableName,
        DROP searchableName
    """
    conn.execute(sql.text(query))


if __name__ == "__main__":
    from app.model.lib.migrate import run
    run(__file__, up, down)
