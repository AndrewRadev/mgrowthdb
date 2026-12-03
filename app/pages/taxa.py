import json

import sqlalchemy as sql
from flask import request, g, render_template, url_for

from db import get_connection
from app.model.orm import Taxon, StudyStrain
from app.model.lib.util import read_timestamp_date


def taxon_show_page(id):
    taxon = g.db_session.get_one(Taxon, id)

    straininfo_name = taxon.name
    species_taxon   = None
    genus_taxon     = None

    if taxon.canonicalId:
        canonical_taxon = g.db_session.get(Taxon, taxon.canonicalId)
    else:
        canonical_taxon = taxon
        straininfo_strain = g.db_session.scalars(
            sql.select(Taxon)
            .where(Taxon.ncbiId == canonical_taxon.ncbiId)
            .order_by(Taxon.name.asc())
            .limit(1)
        ).one_or_none()
        if straininfo_strain:
            straininfo_name = straininfo_strain.name

    other_taxa = g.db_session.scalars(
        sql.select(Taxon)
        .where(Taxon.ncbiId == taxon.ncbiId, Taxon.id != taxon.id)
        .order_by(Taxon.name.asc())
    ).all()

    if taxon.speciesNcbiId != taxon.ncbiId:
        species_taxon = _get_taxon_by_ncbi_id(taxon.speciesNcbiId)
    if taxon.genusNcbiId != taxon.ncbiId:
        genus_taxon = _get_taxon_by_ncbi_id(taxon.genusNcbiId)

    study_count = g.db_session.scalars(
        sql.select(sql.func.count(StudyStrain.id))
        .where(StudyStrain.taxonId == taxon.id)
    ).one()
    search_url = url_for('search_index_page', ncbiIds=taxon.ncbiId)

    last_ncbi_update = read_timestamp_date('var/external_data/last_ncbi_update.txt')

    return render_template(
        "pages/taxa/show.html",
        taxon=taxon,
        canonical_taxon=canonical_taxon,
        species_taxon=species_taxon,
        genus_taxon=genus_taxon,
        straininfo_name=straininfo_name,
        other_taxa=other_taxa,
        study_count=study_count,
        search_url=search_url,
        last_ncbi_update=last_ncbi_update,
    )


def taxon_completion_json():
    term         = request.args.get('term', '')
    page         = int(request.args.get('page', '1'))
    with_studies = bool(request.args.get('with-studies', ''))
    per_page     = 10

    if with_studies:
        results, has_more = StudyStrain.search_by_name(g.db_session, term, page, per_page)
    else:
        results, has_more = Taxon.search_by_name(g.db_session, term, page, per_page)

    return json.dumps({
        'results': results,
        'pagination': {'more': has_more},
    })


def _get_taxon_by_ncbi_id(ncbi_id):
    if ncbi_id is None:
        return None

    return g.db_session.scalars(
        sql.select(Taxon)
        .where(Taxon.ncbiId == ncbi_id, Taxon.isCanonical)
        .limit(1)
    ).one_or_none()
