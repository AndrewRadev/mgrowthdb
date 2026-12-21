"""
Search for studies based on name, used metabolites, microbial strains, and
other criteria.
"""
import io
import itertools

from flask import (
    g,
    render_template,
    request,
    make_response,
    send_file,
)
import sqlalchemy as sql
import pandas as pd

from app.view.forms.search_form import SearchForm, SearchFormClause
from app.model.lib.search_queries import dynamical_query
from app.model.lib.db import execute_into_df
from app.model.orm import (
    Bioreplicate,
    Community,
    Compartment,
    Experiment,
    Measurement,
    MeasurementContext,
    MeasurementTechnique,
    Study,
    StudyStrain,
    StudyUser,
)
from app.model.lib.study_search import StudySearch
from app.model.lib.experiment_search import ExperimentSearch
from app.model.lib.util import is_ajax


def search_index_page():
    search = StudySearch(
        g.db_session,
        user=g.current_user,
        query=request.args.get('q'),
        ncbiIds=request.args.getlist('ncbiIds'),
        chebiIds=request.args.getlist('chebiIds'),
        sort_order=request.args.get('sort', g.search_sort_order),
        publication_type=request.args.get('publicationType', ''),
        per_page=int(request.args.get('perPage', g.search_items_per_page)),
        offset=int(request.args.get('offset', '0')),
    )

    studies = search.fetch_results()

    render_params = dict(
        search=search,
        studies=studies,
        offset=0,
    )

    if is_ajax(request):
        html = render_template("pages/search/studies/_update.html", **render_params)
    else:
        html = render_template("pages/search/studies.html", **render_params)

    response = make_response(html)
    response.set_cookie('items-per-page', str(search.per_page))
    response.set_cookie('sort-order', str(search.sort_order))

    return response


def advanced_search_index_page():
    form = SearchForm(request.args)

    template_clause  = SearchFormClause()
    search_submitted = False
    study_ids        = []
    results          = []

    if form.data['clauses'] and form.data['clauses'][0]['value']:
        search_submitted = True

        if g.current_user and g.current_user.isAdmin:
            # Noop, show everything
            publish_clause = Study.publicId.isnot(None)
        elif g.current_user:
            publish_clause = sql.or_(
                Study.isPublished,
                StudyUser.userUniqueID == g.current_user.uuid
            )
        else:
            publish_clause = Study.isPublished

        query, values = dynamical_query(form.data['clauses'])
        value_dict = {f"value_{i}": v for i, v in enumerate(values)}
        study_ids = [
            studyId for (studyId,)
            in g.db_conn.execute(sql.text(query), value_dict)
        ]

        results = g.db_session.scalars(
            sql.select(Study)
            .distinct()
            .where(Study.publicId.in_(study_ids))
            .where(publish_clause)
            .order_by(Study.createdAt.desc())
        ).all()

    return render_template(
        "pages/search/advanced.html",
        search_submitted=search_submitted,
        form=form,
        template_clause=template_clause,
        results=results,
    )


def experiment_search_page():
    search = ExperimentSearch(
        g.db_session,
        user=g.current_user,

        # Measurement properties:
        subject_types=request.args.getlist('subjectTypes') or [],
        technique_types=request.args.getlist('techniqueTypes') or [],

        # Experiment properties:
        cultivation_mode=request.args.get('cultivationMode', ''),
        community_size_op=request.args.get('communitySizeOp'),
        community_size=request.args.get('communitySize'),
        ph_filter=request.args.get('ph-action'),

        # Strain filter:
        strain_filters=request.args.getlist('taxon-ncbiId'),
        filter_other_strains=_get_checkbox_value('filterOtherStrains', default=True),

        # Metabolite filter:
        metabolite_filters=_extract_filters(request.args, ['metabolite-chebiId', 'metabolite-action']),
        filter_other_metabolites=_get_checkbox_value('filterOtherMetabolites', default=True),

        # Search configuration:
        sort_order=request.args.get('sort', g.search_sort_order),
        per_page=int(request.args.get('perPage', g.search_items_per_page)),
        offset=int(request.args.get('offset', '0')),
        sql_options=(
            # Level 1:
            sql.orm.selectinload(Experiment.compartments),
            sql.orm.selectinload(Experiment.community),
            sql.orm.selectinload(Experiment.bioreplicates),
            # Level 2:
            sql.orm.selectinload(Experiment.community, Community.strains),
            sql.orm.selectinload(Experiment.bioreplicates, Bioreplicate.measurementContexts),
            # Level 3:
            sql.orm.selectinload(
                Experiment.community,
                Community.strains,
                StudyStrain.taxon,
            ),
            sql.orm.selectinload(
                Experiment.bioreplicates,
                Bioreplicate.measurementContexts,
                MeasurementContext.technique,
            ),
            # Level 4:
            sql.orm.selectinload(
                Experiment.bioreplicates,
                Bioreplicate.measurementContexts,
                MeasurementContext.technique,
                MeasurementTechnique.studyTechnique,
            ),
        ),
    )

    experiments = search.fetch_results()

    render_params = dict(
        search=search,
        experiments=experiments,
        offset=0,
    )

    if is_ajax(request):
        html = render_template("pages/search/experiments/_update.html", **render_params)
    else:
        html = render_template("pages/search/experiments.html", **render_params)

    response = make_response(html)
    response.set_cookie('items-per-page', str(search.per_page))
    response.set_cookie('sort-order', str(search.sort_order))

    return response


def search_download_csv():
    context_ids = request.form.getlist('contextId')

    query = (
        sql.select(
            MeasurementContext.id.label("ID"),
            Study.publicId.label("study"),
            Experiment.publicId.label("experiment"),
            Bioreplicate.name.label("bioreplicate"),
            Compartment.name.label("compartment"),
            Measurement.timeInHours.label("time"),
            Measurement.value,
            Measurement.std,
        )
        .select_from(Measurement)
        .join(MeasurementContext)
        .join(Bioreplicate)
        .join(Experiment)
        .join(Compartment)
        .join(Study)
        .where(
            MeasurementContext.id.in_(context_ids),
            Measurement.value.is_not(None),
        )
        .order_by(
            Study.publicId,
            Experiment.publicId,
            MeasurementContext.subjectTypeOrdering,
            MeasurementContext.subjectName,
            Measurement.timeInSeconds,
        )
    )

    df = execute_into_df(g.db_session, query)

    return send_file(
        io.BytesIO(df.to_csv(index=False).encode('utf-8')),
        as_attachment=True,
        download_name="search_results.csv",
    )


def _extract_filters(multi_dict, keys):
    """
    A helper that takes entries in the multi dict with the same name and zips
    them together into tuples so they can be iterated together.

    Example:
    - Input: ?value=1value_label=foo&value=2&value_label=bar
    - Invocation: _extract_filters(request.args, ['value', 'value_label'])
    - Output: [('1', 'foo'), ('2', 'bar')]
    """
    entries = []

    for key in keys:
        entries.append(multi_dict.getlist(key))

    return list(itertools.zip_longest(*entries))


def _get_checkbox_value(name, default):
    """
    A helper that gives us the value of a checkbox, while looking for a hidden
    input with an underscored name in case the checkbox is missing. This solves
    the problem that when a checkbox is unchecked, nothing is submitted, so
    it's impossible to apply a different "default" value and a "missing" value.
    """

    # We expect a checkbox with this name, and a hidden input with an
    # underscored name:
    checkbox_value = request.args.get(name)
    hidden_value = request.args.get(f"_{name}")

    if checkbox_value is None and hidden_value is None:
        # First request, no values, return the given default
        return default
    if checkbox_value is None:
        # Only hidden input is present, return its value:
        return hidden_value == 'true'
    else:
        # Both inputs are present, so checkbox been ticked
        return True
