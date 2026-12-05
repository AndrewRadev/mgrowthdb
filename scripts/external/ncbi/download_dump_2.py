import json
from pathlib import Path
from datetime import datetime, UTC

from long_task_printer import print_with_time

from app.model.lib.util import download_ftp_file, untar

base_dir_path = Path('var/external_data/ncbi/')
base_dir_path.mkdir(exist_ok=True)

taxonomy_tar_gz_path = base_dir_path / 'taxonomy.tar.gz'
taxonomy_dir_path    = base_dir_path / 'taxonomy'

with print_with_time("Downloading NCBI taxonomy dump"):
    ftp_url = "ftp://ftp.ncbi.nlm.nih.gov/pub/taxonomy/taxdump.tar.gz"
    download_ftp_file(ftp_url, taxonomy_tar_gz_path)

with print_with_time("Extracting NCBI taxonomy dump"):
    untar(taxonomy_tar_gz_path, taxonomy_dir_path, file_list=[
        'division.dmp',
        'merged.dmp',
        'names.dmp',
        'nodes.dmp',
        # Readme is here mostly for debugging purposes:
        'readme.txt',
    ])


def read_dmp_lines(path):
    with open(path) as f:
        for line in f.readlines():
            parts = line.split("\t|\t")
            parts[-1] = parts[-1].removesuffix("\t|\n").rstrip()
            yield parts

merges = {}
with print_with_time("Collecting merges"):
    for row in read_dmp_lines(taxonomy_dir_path / 'merged.dmp'):
        old_id = row[0]
        new_id = row[1]
        merges[old_id] = new_id

division_names = {}
with print_with_time("Collecting divisions"):
    for row in read_dmp_lines(taxonomy_dir_path / 'division.dmp'):
        code = row[0]
        name = row[2]
        division_names[code] = name

with print_with_time("Collecting names"):
    names = {}
    for row in read_dmp_lines(taxonomy_dir_path / 'names.dmp'):
        name_class = row[3]
        if name_class != 'scientific name':
            continue

        tax_id = row[0]
        name   = row[1]

        # Check for duplicates:
        assert tax_id not in names

        names[tax_id] = name

ignored_divisions = set([
    'Invertebrates',
    'Mammals',
    'Primates',
    'Rodents',
    'Unassigned',
    'Vertebrates',
])

with print_with_time("Collecting nodes"):
    nodes = {}
    for row in read_dmp_lines(taxonomy_dir_path / 'nodes.dmp'):
        tax_id      = row[0]
        parent_id   = row[1]
        rank        = row[2]
        division_id = row[4]

        division_name = division_names[division_id]

        if division_name in ignored_divisions:
            continue

        nodes[tax_id] = {
            'tax_id':    tax_id,
            'name':      names[tax_id],
            'parent_id': parent_id,
            'rank':      rank,
            'division':  division_name,
        }

with print_with_time("Writing data"):
    with open(base_dir_path / 'data_dump_2.json', 'w') as f:
        data_dump = {
            'merges': merges,
            'nodes': nodes,
        }
        json.dump(data_dump, f, indent=2)

# Record time of this update:
with open('var/external_data/last_ncbi_update.txt', 'w') as f:
    f.write(datetime.now(UTC).isoformat())
