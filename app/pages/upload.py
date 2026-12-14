import io

import sqlalchemy as sql
from sqlalchemy.orm.exc import NoResultFound
from werkzeug.exceptions import BadRequest
from flask import (
    g,
    render_template,
    session,
    request,
    redirect,
    url_for,
    send_file,
)

from app.model.orm import ExcelFile, Taxon
import app.model.lib.data_spreadsheet as data_spreadsheet
from app.model.lib.submission_process import (
    persist_submission_to_database,
    validate_data_file,
)
from app.model.lib.errors import LoginRequired
from app.model.lib.util import is_ajax
from app.model.lib.crossref_fetcher import CrossrefFetcher
from app.model.lib.mediadive_fetcher import MediadiveFetcher
from app.view.forms.submission_form import SubmissionForm
from app.view.forms.upload_step2_form import UploadStep2Form
from app.view.forms.upload_step3_form import UploadStep3Form
from app.view.forms.upload_step4_form import UploadStep4Form
from app.view.forms.upload_step5_form import UploadStep5Form, UploadStep5BatchForm


def upload_status_page():
    if request.method == 'POST':
        submission_form = _create_submission_form(study_uuid=request.form.get('study_uuid'))
        return redirect(url_for('upload_step1_page', id=submission_form.submission.id))

    submission_form = _load_submission_form(session.get('submission_id', None), step=0)
    if submission_form is None:
        # Then there was a mismatch between the session and the database, clear the submission id:
        del session['submission_id']
        return redirect(url_for('upload_status_page'))

    if g.current_user:
        user_submissions = [s for s in g.current_user.submissions if not s.isPublished]
    else:
        user_submissions = []

    return render_template(
        "pages/upload/index.html",
        submission_form=submission_form,
        user_submissions=user_submissions,
    )


def upload_step1_page(id):
    submission_form = _load_submission_form(id, step=1)

    if request.method == 'POST':
        submission_form.update_study_info(request.form)

        if len(submission_form.errors) == 0:
            session['submission_id'] = submission_form.save()
            return redirect(url_for('upload_step2_page', id=id))

    return render_template(
        "pages/upload/index.html",
        submission_form=submission_form,
    )


def upload_authors_json():
    _require_user()
    fetcher = CrossrefFetcher(request.form['doi'])

    try:
        fetcher.make_request()

        return {
            'doi':             fetcher.doi,
            'licenseUrl':      fetcher.license_url,
            'publicationType': fetcher.publication_type,
            'publicationDate': fetcher.publication_date,
            'studyName':       fetcher.title,
            'authors':         fetcher.authors,
            'authorCache':     fetcher.author_cache,

            'authorsHtml': render_template(
                'pages/upload/step1/_authors.html',
                authors=fetcher.authors,
                authorCache=fetcher.author_cache,
                publicationType=fetcher.publication_type,
                publicationDate=fetcher.publication_date,
            )
        }
    except ValueError as e:
        return {
            'authorsHtml': render_template('pages/upload/step1/_authors.html', error=str(e)),
        }

def upload_mediadive_info_json():
    _require_user()
    fetcher = MediadiveFetcher.from_url(request.form['url'])

    if fetcher is None:
        raise ClientError('Not a MediaDive URL')

    if fetcher.make_request():
        return {
            'mediumName': fetcher.medium_name,
            'componentHtml': render_template(
                'pages/upload/step4/_medium_components.html',
                medium_index=request.form['mediumIndex'],
                component_data=fetcher.component_data,
            )
        }
    else:
        raise ClientError('Error making MediaDive request')


def upload_preview_fragment():
    _require_user()
    text = request.form.get('text', '').strip()

    return render_template('pages/upload/step1/_preview.html', text=text)


def upload_step2_page(id):
    submission_form = _load_submission_form(id, step=2)
    upload_form     = _init_upload_form(UploadStep2Form, submission_form.submission)

    if is_ajax(request):
        return _step2_partial(upload_form, submission_form)

    if request.method == 'POST':
        submission_form.update_strains(upload_form.data)

        if upload_form.validate():
            session['submission_id'] = submission_form.save()
            return redirect(url_for('upload_step3_page', id=id))

    return render_template(
        "pages/upload/index.html",
        submission_form=submission_form,
        upload_form=upload_form,
    )


def _step2_partial(upload_form, submission_form):
    submission_form.update_strains(upload_form.data)

    if upload_form.validate():
        session['submission_id'] = submission_form.save()

    return render_template(
        "pages/upload/step2/_subform_list.html",
        submission_form=submission_form,
        upload_form=upload_form,
    )


def upload_taxon_preview_fragment():
    taxon_ids = request.form['taxonIds'].split(',')

    taxa = g.db_session.scalars(
        sql.select(Taxon)
        .where(Taxon.id.in_(taxon_ids))
        .order_by(Taxon.name)
    ).all()

    return render_template(
        "pages/upload/step2/_taxon_preview.html",
        taxa=taxa,
    )


def upload_custom_strain_preview_fragment():
    taxon_id = request.form['taxonId']
    taxon = g.db_session.get_one(Taxon, taxon_id)

    return render_template(
        "pages/upload/step2/_custom_strain_preview.html",
        taxon=taxon,
    )

def upload_step3_page(id):
    submission_form = _load_submission_form(id, step=3)
    upload_form     = _init_upload_form(UploadStep3Form, submission_form.submission)

    if is_ajax(request):
        return _step3_partial(upload_form, submission_form)

    if request.method == 'POST':
        submission_form.update_techniques(upload_form.data)

        if upload_form.validate():
            session['submission_id'] = submission_form.save()
            return redirect(url_for('upload_step4_page', id=id))

    return render_template(
        "pages/upload/index.html",
        submission_form=submission_form,
        upload_form=upload_form,
    )


def _step3_partial(upload_form, submission_form):
    submission_form.update_study_design(upload_form.data)

    if upload_form.validate():
        session['submission_id'] = submission_form.save()

    return render_template(
        "pages/upload/step3/_subform_list.html",
        submission_form=submission_form,
        upload_form=upload_form,
    )


def upload_step4_page(id):
    submission_form = _load_submission_form(id, step=4)
    upload_form     = _init_upload_form(UploadStep4Form, submission_form.submission)

    if is_ajax(request):
        return _step4_partial(upload_form, submission_form, request.args['subform_type'])

    if request.method == 'POST':
        submission_form.update_study_design(upload_form.data)

        if upload_form.validate():
            session['submission_id'] = submission_form.save()
            return redirect(url_for('upload_step5_page', id=id))

    return render_template(
        "pages/upload/index.html",
        submission_form=submission_form,
        upload_form=upload_form,
    )


def _step4_partial(upload_form, submission_form, subform_type):
    submission_form.update_study_design(upload_form.data)

    if upload_form.validate():
        session['submission_id'] = submission_form.save()

    return render_template(
        f"pages/upload/step4/_{subform_type}_subform_list.html",
        submission_form=submission_form,
        upload_form=upload_form,
    )


def upload_step5_page(id):
    submission_form = _load_submission_form(id, step=5)
    upload_form     = _init_upload_form(UploadStep5Form, submission_form.submission)

    if is_ajax(request):
        return _step5_partial(upload_form, submission_form)

    if request.method == 'POST':
        submission_form.update_study_design(upload_form.data)

        if upload_form.validate():
            session['submission_id'] = submission_form.save()
            return redirect(url_for('upload_step6_page', id=id))

    return render_template(
        "pages/upload/index.html",
        submission_form=submission_form,
        upload_form=upload_form,
    )


def upload_step5_batch_page(id):
    submission_form = _load_submission_form(id, step=5)
    upload_form     = _init_upload_form(UploadStep5Form, submission_form.submission)
    batch_form      = UploadStep5BatchForm(request.form)

    # TODO (2026-11-10) Validation

    if request.method == 'POST':
        experiment_data = batch_form.get_experiment_data()
        submission_form.submission.studyDesign['experiments'].extend(experiment_data)
        submission_form.save()

        return redirect(url_for('upload_step5_page', id=id))

    return render_template(
        "pages/upload/index.html",
        submission_form=submission_form,
        upload_form=upload_form,
    )


def upload_step5_clear_action(id):
    submission_form = _load_submission_form(id, step=5)

    submission_form.submission.studyDesign['experiments'] = []
    submission_form.save()

    return redirect(url_for('upload_step5_page', id=id))


def _step5_partial(upload_form, submission_form):
    submission_form.update_study_design(upload_form.data)

    if upload_form.validate():
        session['submission_id'] = submission_form.save()

    return render_template(
        "pages/upload/step5/_subform_list.html",
        submission_form=submission_form,
        upload_form=upload_form,
    )


def upload_step6_page(id):
    submission_form = _load_submission_form(id, step=6)
    submission = submission_form.submission
    errors = []

    if request.method == 'POST':
        if request.files['data-template']:
            submission.dataFile = ExcelFile.from_upload(request.files['data-template'])

        submission_form.update_calculations(request.form)

        submission.changelogText = request.form.get('changelogText')
        submission_form.save()

        if not submission.dataFile:
            errors = ["No data file uploaded"]

        if not errors:
            errors = validate_data_file(submission_form)

        if not errors:
            errors = persist_submission_to_database(submission_form)

        if not errors:
            return redirect(url_for('upload_step7_page', id=id))
    else:
        errors = validate_data_file(submission_form)

    return render_template(
        "pages/upload/index.html",
        submission_form=submission_form,
        errors=errors,
    )


def download_data_template_xlsx(id):
    submission_form = _load_submission_form(id, step=6)
    spreadsheet = data_spreadsheet.create_excel(submission_form)

    return send_file(
        io.BytesIO(spreadsheet),
        as_attachment=True,
        download_name="template_data.xlsx",
    )


def upload_spreadsheet_preview_fragment(id):
    submission_form = _load_submission_form(id, step=6)

    excel_file = ExcelFile.from_upload(request.files['file'])
    errors = validate_data_file(submission_form, excel_file)

    return render_template(
        "pages/upload/step6/spreadsheet_preview.html",
        excel_file=excel_file,
        errors=errors,
    )


def upload_step7_page(id):
    submission_form = _load_submission_form(id, step=7)

    if request.method == 'POST':
        study = submission_form.submission.study

        if study and study.isPublishable:
            study.publish(g.db_session)
            submission_form.submission.export_data(message="Study published")

            return redirect(url_for('study_show_page', publicId=study.publicId))

    return render_template(
        "pages/upload/index.html",
        submission_form=submission_form,
    )


def _require_user():
    if g.current_user is None:
        raise LoginRequired()


def _create_submission_form(study_uuid):
    if g.current_user is None:
        raise LoginRequired()

    submission_form = SubmissionForm.create(
        db_session=g.db_session,
        user_uuid=g.current_user.uuid,
        study_uuid=study_uuid,
    )
    session['submission_id'] = submission_form.submission.id

    return submission_form


def _load_submission_form(submission_id, step):
    if step > 0 and g.current_user is None:
        raise LoginRequired()

    try:
        return SubmissionForm.load(
            db_session=g.db_session,
            submission_id=submission_id,
            step=step,
        )
    except NoResultFound as e:
        return None


def _init_upload_form(form_class, submission):
    if request.method == 'POST':
        return form_class(request.form)
    else:
        return form_class(data=submission.studyDesign)
