import sqlalchemy as sql

# Names can temporarily not be unique due to renames during import. NCBI ids
# can be non-unique since we'll be adding StrainInfo records with the same NCBI
# ids.

def up(conn):
    query = """
        ALTER TABLE Taxa
        DROP INDEX Taxa_ncbiId,
        DROP INDEX Taxa_name,
        ADD INDEX Taxa_ncbiId (ncbiId),
        ADD INDEX Taxa_name (name),
        ADD isCanonical tinyint(1) NOT NULL DEFAULT '1'
    """
    conn.execute(sql.text(query))


def down(conn):
    # Can't make indexes unique after there have been duplicates, so ignore the
    # index changes going back.

    query = "ALTER TABLE Taxa DROP isCanonical"
    conn.execute(sql.text(query))


if __name__ == "__main__":
    from app.model.lib.migrate import run
    run(__file__, up, down)
