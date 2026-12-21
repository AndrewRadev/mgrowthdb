"""
Static pages: home, about
"""

from pathlib import Path
from datetime import datetime

from flask import (
    g,
    render_template,
    current_app,
    redirect,
    url_for,
)
import sqlalchemy as sql
from werkzeug.exceptions import NotFound

from app.model.orm import (
    DemoProject,
    Experiment,
    MeasurementContext,
    MediumIngredient,
    Metabolite,
    Study,
    StudyMetabolite,
    StudyStrain,
    Taxon,
)
from app.model.lib.util import read_timestamp_date
from app.pages.help import HELP_TOPICS


def landing_home_page():
    HELP_TOPICS.process_once(debug=current_app.config["DEBUG"])
    help_topic_words = HELP_TOPICS.word_count

    experiment_count = g.db_session.scalars(
        sql.select(sql.func.count(sql.distinct(Experiment.publicId)))
        .join(Study)
        .where(Study.isPublished)
    ).one()

    measurement_context_count = g.db_session.scalars(
        sql.select(sql.func.count(sql.distinct(MeasurementContext.id)))
        .join(Study)
        .where(Study.isPublished)
    ).one()

    ncbi_taxa_count         = g.db_session.scalars(sql.select(sql.func.count(sql.func.distinct(Taxon.ncbiId)))).one()
    straininfo_taxa_count   = g.db_session.scalars(sql.select(sql.func.count(sql.func.distinct(Taxon.straininfoDepositId)))).one()
    metabolite_count        = g.db_session.scalars(sql.select(sql.func.count(Metabolite.id))).one()
    medium_ingredient_count = g.db_session.scalars(sql.select(sql.func.count(MediumIngredient.id))).one()

    study_strain_count = g.db_session.scalars(
        sql.select(sql.func.count(sql.distinct(StudyStrain.name)))
        .join(Study)
        .where(Study.isPublished)
        .where(StudyStrain.notUnknown)
    ).one()

    study_metabolite_count = g.db_session.scalars(
        sql.select(sql.func.count(sql.distinct(StudyMetabolite.chebiId)))
        .join(Study)
        .where(Study.isPublished)
    ).one()

    last_ncbi_update       = read_timestamp_date('var/external_data/last_ncbi_update.txt')
    last_straininfo_update = read_timestamp_date('var/external_data/last_straininfo_update.txt')
    last_chebi_update      = read_timestamp_date('var/external_data/last_chebi_update.txt')
    last_mediadive_update  = read_timestamp_date('var/external_data/last_mediadive_update.txt')

    return render_template(
        "pages/static/home.html",
        experiment_count=experiment_count,
        measurement_context_count=measurement_context_count,
        metabolite_count=metabolite_count,
        medium_ingredient_count=medium_ingredient_count,
        study_metabolite_count=study_metabolite_count,
        ncbi_taxa_count=ncbi_taxa_count,
        straininfo_taxa_count=straininfo_taxa_count,
        study_strain_count=study_strain_count,
        last_ncbi_update=last_ncbi_update,
        last_straininfo_update=last_straininfo_update,
        last_chebi_update=last_chebi_update,
        last_mediadive_update=last_mediadive_update,
        help_topic_words=help_topic_words,
    )


def landing_about_page():
    return render_template("pages/static/about.html")


def landing_demo_projects_page():
    demo_projects = g.db_session.scalars(
        sql.select(DemoProject)
        .order_by(DemoProject.position.asc())
    ).all()

    return render_template("pages/static/demo_projects.html", demo_projects=demo_projects)


def landing_id_redirect(uuid):
    uuid = uuid.lower()

    # Remove namespace if present:
    if uuid.startswith('mgdb:'):
        uuid = uuid.removeprefix('mgdb:')
    elif uuid.startswith('mgrowthdb:'):
        uuid = uuid.removeprefix('mgrowthdb:')

    if uuid.startswith('p'):
        numeric_id = int(uuid.removeprefix('pmgdb').removeprefix('p'))
        project_public_id = f"PMGDB{numeric_id:06d}"

        return redirect(url_for('project_show_page', publicId=project_public_id), 301)

    elif uuid.startswith('s'):
        numeric_id = int(uuid.removeprefix('smgdb').removeprefix('s'))
        study_public_id = f"SMGDB{numeric_id:08d}"

        return redirect(url_for('study_show_page', publicId=study_public_id), 301)

    elif uuid.startswith('e'):
        numeric_id = int(uuid.removeprefix('emgdb').removeprefix('e'))
        experiment_public_id = f"EMGDB{numeric_id:09d}"

        return redirect(url_for('experiment_show_page', publicId=experiment_public_id), 301)

    else:
        raise NotFound()
