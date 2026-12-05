import json
from pathlib import Path
from datetime import datetime, UTC

import sqlalchemy as sql
import requests

from db import get_session
from app.model.orm import Taxon
from long_task_printer import print_with_time, LongTask

base_dir_path = Path('var/external_data/straininfo/')
base_dir_path.mkdir(exist_ok=True)

json_download_path = Path('var/external_data/straininfo/cache/')
json_download_path.mkdir(exist_ok=True)

with get_session() as db_session:
    with print_with_time("Fetch species IDs"):
        species_ncbi_ids = db_session.scalars(
            sql.select(Taxon.parentNcbiId)
            .distinct()
            .where(
                Taxon.rank == 'strain',
                Taxon.division == 'Bacteria',
                Taxon.isCanonical,
            )
        ).all()

    with print_with_time("Fetch species records"):
        species = db_session.scalars(
            sql.select(Taxon)
            .distinct()
            .where(
                Taxon.ncbiId.in_(species_ncbi_ids),
                Taxon.isCanonical,
            )
        ).all()

    straininfo_base_url = "https://api.straininfo.dsmz.de/v2"
    long_task = LongTask(total_count=len(species))

    for taxon in species:
        species_json = {}

        # So we don't redownload again. This should probably be conditional, or
        # in the update script we should clear out the downloaded data
        file_path = json_download_path / f"species_{taxon.ncbiId:08}.json"
        if file_path.exists():
            print(f"> Skipping {taxon.id}/{taxon.ncbiId}/{taxon.name}, file downloaded")
            long_task.skip(1)
            continue

        with long_task.measure() as progress:
            print(f"[{progress}] Working on {taxon.id}/{taxon.ncbiId}/{taxon.name}")

            response = requests.get(f"{straininfo_base_url}/search/strain/tax_name/{taxon.name}")
            if response.status_code == 404:
                print(" > 404")
                continue

            response_json = response.json()
            strain_count = len(response_json)
            print(f" > Strain count: {strain_count}")

            for i, strain_id in enumerate(response_json):
                print(f" > Working on strain {strain_id}, {i + 1}/{strain_count}")
                response = requests.get(
                    f"{straininfo_base_url}/data/strain/min/{strain_id}",
                )
                response_json = response.json()
                species_json[strain_id] = response_json

            with open(file_path, 'w') as f:
                json.dump(species_json, f, indent=2)

# Record time of this update:
with open('var/external_data/last_straininfo_update.txt', 'w') as f:
    f.write(datetime.now(UTC).isoformat())
