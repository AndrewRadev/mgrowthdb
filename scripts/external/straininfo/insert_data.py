import json
from pathlib import Path

import sqlalchemy as sql

from db import get_session
from app.model.orm import Taxon
from long_task_printer import LongTask

base_dir_path = Path('var/external_data/straininfo/')
base_dir_path.mkdir(exist_ok=True)

json_download_path = Path('var/external_data/straininfo/cache/')
if not json_download_path.exists():
    print(f"No folder for JSON data found: {json_download_path}")
    exit(1)

json_paths = list(sorted(json_download_path.iterdir()))
long_task = LongTask(total_count=len(json_paths))

with get_session() as db_session:
    for json_path in json_paths:
        with open(json_path) as f:
            data = json.load(f)

        with long_task.measure() as progress:
            print(f"[{progress} Working on {json_path}")

            for straininfo_id, entry in data.items():
                strain_data = entry[0]['strain']

                if strain_data['status'] != 'published online':
                    continue

                species_name = strain_data['taxon']['name']

                # Tuple of (strain name, deposit id)
                strain_names = []

                for designation in strain_data['relation'].get('designation', []):
                    strain_names.append((f"{species_name} {designation}", None))

                for deposit in strain_data['relation'].get('deposit', []):
                    if not deposit.get('erroneous', False):
                        strain_names.append((f"{species_name} {deposit['designation']}", deposit['siDP']))

                canonical_taxon = None
                for strain_name, _ in strain_names:
                    canonical_taxon = db_session.scalars(
                        sql.select(Taxon)
                        .where(Taxon.name == strain_name)
                        .limit(1)
                    ).one_or_none()

                    if canonical_taxon is not None:
                        break

                if not canonical_taxon:
                    # No match found, ignore these strains, since we have no
                    # NCBI id to associate them with:
                    continue

                for strain_name, straininfo_deposit_id in strain_names:
                    # Look for an existing taxon to update:
                    straininfo_taxon = db_session.scalars(
                        sql.select(Taxon)
                        .where(Taxon.name == strain_name, Taxon.isCanonical)
                        .limit(1)
                    ).one_or_none()

                    if straininfo_taxon == canonical_taxon:
                        # Update canonical taxon with straininfo data:
                        canonical_taxon.straininfoStrainId = straininfo_id
                        canonical_taxon.straininfoDepositId = straininfo_deposit_id

                        db_session.add(canonical_taxon)
                        continue

                    if not straininfo_taxon:
                        # Initialize new taxon if an existing one to update
                        # wasn't found:
                        straininfo_taxon = Taxon(
                            name=strain_name,
                            searchableName=Taxon.generate_searchable_name(strain_name),
                        )

                    straininfo_taxon.update(
                        ncbiId=canonical_taxon.ncbiId,
                        canonicalId=canonical_taxon.id,
                        parentNcbiId=canonical_taxon.parentNcbiId,
                        speciesNcbiId=canonical_taxon.speciesNcbiId,
                        genusNcbiId=canonical_taxon.genusNcbiId,
                        division=canonical_taxon.division,
                        rank="strain",
                        straininfoStrainId=straininfo_id,
                        straininfoDepositId=straininfo_deposit_id,
                    )
                    db_session.add(straininfo_taxon)

                db_session.commit()

# Record time of this update:
with open('var/external_data/last_straininfo_update.txt', 'w') as f:
    f.write(datetime.now(UTC).isoformat())
