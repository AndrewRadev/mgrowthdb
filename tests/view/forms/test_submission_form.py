import tests.init  # noqa: F401

import unittest

from tests.database_test import DatabaseTest
from app.view.forms.submission_form import SubmissionForm, DEFAULT_STUDY_DESIGN


class TestSubmissionForm(DatabaseTest):
    def test_initialization(self):
        # Create new submission without a study:
        user = self.create_user(uuid='test_user')
        form = SubmissionForm.create(db_session=self.db_session, user_uuid='test_user')

        self.assertIsNone(form.study_id)
        self.assertIsNone(form.project_id)
        self.assertIsNone(form.submission.studyDesign['study']['name'])

        # Create, given a study id:
        study = self.create_study(name="Test Study")
        study.lastSubmission = self.create_submission(studyDesign={'study': {'name': "Study 1"}})

        form = SubmissionForm.create(
            db_session=self.db_session,
            study_uuid=study.uuid,
            user_uuid='test_user',
        )
        form.init_from_existing_study()

        self.assertEqual(form.study_id, study.publicId)
        self.assertEqual(form.project_id, study.project.publicId)
        self.assertEqual(form.submission.studyDesign['study']['name'], "Study 1")

        # Load existing submission without a study:
        submission = self.create_submission(studyDesign={'study': {'name': "Study 2"}})
        form = SubmissionForm.load(
            submission_id=submission.id,
            db_session=self.db_session,
        )
        self.assertIsNone(form.study_id)
        self.assertIsNone(form.project_id)
        self.assertEqual(form.submission.studyDesign['study']['name'], "Study 2")

        # Load existing submission with a study:
        study = self.create_study()
        submission = self.create_submission(
            studyDesign={'study': {'name': 'Study 3'}},
            studyUniqueID=study.uuid,
            projectUniqueID=study.project.uuid,
        )

        form = SubmissionForm.load(
            submission_id=submission.id,
            db_session=self.db_session,
        )
        self.assertEqual(form.study_id, study.publicId)
        self.assertEqual(form.project_id, study.project.publicId)
        self.assertEqual(form.submission.studyDesign['study']['name'], 'Study 3')

    def test_project_and_studies(self):
        p1 = self.create_project(name="Project 1")
        p2 = self.create_project(name="Project 2")
        s2 = self.create_study(projectUuid=p2.uuid)

        # Initialize from existing study:
        submission_form = SubmissionForm.create(db_session=self.db_session, study_uuid=s2.uuid, user_uuid='test_user')
        submission_form.init_from_existing_study()
        self.assertEqual(submission_form.project_id, p2.publicId)

        submission_form.update_study_info({
            'project_uuid': p1.uuid,
            'project_name': 'Project 1 (updated)',
            'study_name':   'Study 1',
        })

        self.assertEqual(submission_form.project_id, p1.publicId)
        self.assertEqual(submission_form.submission.studyDesign['project']['name'], 'Project 1 (updated)')

        submission_form.update_study_info({
            'project_uuid':        p2.uuid,
            'project_name':        'Project 2 (updated)',
            'study_name':          'Study 2 (updated)',
            'project_description': 'Test',
            'study_description':   'Test',
        })

        self.assertEqual(submission_form.project_id, p2.publicId)
        self.assertEqual(submission_form.study_id, s2.publicId)
        self.assertEqual(submission_form.submission.studyDesign['project']['name'], 'Project 2 (updated)')
        self.assertEqual(submission_form.submission.studyDesign['study']['name'], 'Study 2 (updated)')
        self.assertEqual(submission_form.submission.studyDesign['project']['description'], 'Test')
        self.assertEqual(submission_form.submission.studyDesign['study']['description'], 'Test')

    def test_project_and_study_uniqueness_validation(self):
        p1 = self.create_project(name="Project 1")
        self.create_study(name="Study 1", projectUuid=p1.uuid)

        submission_form = SubmissionForm.create(db_session=self.db_session, user_uuid='test_user')
        valid_params = {
            'project_uuid': '_new',
            'project_name': 'Project 1 (new)',
            'study_name':   'Study 1 (new)',
        }

        submission_form.update_study_info(valid_params)
        self.assertEqual(submission_form.errors, {})

        submission_form.update_study_info({**valid_params, 'project_name': 'Project 1'})
        self.assertTrue(submission_form.has_error('project_name'))
        self.assertEqual(submission_form.errors.get('project_name'), ["Project name is taken"])
        self.assertEqual(submission_form.error_messages(), ["Project name is taken"])

    def test_study_reuse(self):
        s1 = self.create_study()

        # First submission, creates project and study:
        submission = self.create_submission(
            studyUniqueID=s1.uuid,
            studyDesign={**DEFAULT_STUDY_DESIGN, 'timeUnits': "m"},
        )
        self.db_session.add(submission)
        self.db_session.flush()

        submission_form = SubmissionForm.create(db_session=self.db_session, user_uuid='test_user')
        submission_form.update_study_info({
            'project_uuid':     '_new',
            'project_name':     'Project 2',
            'study_name':       'Study 2',
            'reuse_study_uuid': s1.uuid,
        })

        s2_study_design = submission_form.submission.studyDesign
        self.assertEqual(s2_study_design['timeUnits'], 'm')

    def test_strains(self):
        t1 = self.create_taxon(name="R. intestinalis")
        t2 = self.create_taxon(name="B. thetaiotaomicron")

        submission_form = SubmissionForm.create(db_session=self.db_session, user_uuid='test_user')
        self.assertEqual(submission_form.fetch_taxa(), [])

        submission_form.update_strains({'strains': [t1.id], 'custom_strains': []})
        submission = submission_form.submission

        self.assertEqual(
            [t.name for t in submission_form.fetch_taxa()],
            ['R. intestinalis'],
        )

        custom_strains = [
            {'name': 'R. intestinalis 2 ',     'species': t1.id},
            {'name': '  B. thetaiotaomicron 2', 'species': t2.id},
            {'name': 'R. intestinalis 3',     'species': t1.id},
            {'name': 'Nonexistent',           'species': '999'},
        ]
        submission_form.update_strains({'strains': [], 'custom_strains': custom_strains})

        self.assertEqual(
            sorted([(s['name'], s['species_name']) for s in submission.studyDesign['custom_strains']]),
            sorted([
                ('R. intestinalis 2',     'R. intestinalis'),
                ('R. intestinalis 3',     'R. intestinalis'),
                ('B. thetaiotaomicron 2', 'B. thetaiotaomicron'),
                ('Nonexistent',           None),
            ]),
        )

    def test_metabolites(self):
        m1 = self.create_metabolite(name="glucose")
        m2 = self.create_metabolite(name="trehalose")

        submission_form = SubmissionForm.create(db_session=self.db_session, user_uuid='test_user')
        self.assertEqual(submission_form.fetch_taxa(), [])

        study_design = submission_form.submission.studyDesign
        study_design['techniques'] = [{'metaboliteIds': [m1.chebiId]}]
        submission_form.update_study_design(study_design)

        self.assertEqual(
            [m.name for m in submission_form.fetch_metabolites_for_technique(0)],
            ['glucose'],
        )

        study_design['techniques'] = [{'metaboliteIds': [m1.chebiId, m2.chebiId]}]
        submission_form.update_study_design(study_design)
        self.assertEqual(
            [m.name for m in submission_form.fetch_metabolites_for_technique(0)],
            ['glucose', 'trehalose'],
        )

    def test_calculation_flags(self):
        submission_form = SubmissionForm.create(db_session=self.db_session, user_uuid='test_user')
        submission = submission_form.submission

        # By default, we calculate everything
        self.assertTrue(submission.studyDesign['calculateAverages'])
        self.assertTrue(submission.studyDesign['calculateGrowthrates'])
        self.assertEqual(submission.jobStatuses, {})

        submission_form.update_calculations({'calculateAverages': False, 'calculateGrowthrates': True})

        self.assertFalse(submission.studyDesign['calculateAverages'])
        self.assertTrue(submission.studyDesign['calculateGrowthrates'])
        self.assertEqual(submission.jobStatuses, {'calculateGrowthrates': 'pending'})

        # Missing flags means being set to False:
        submission_form.update_calculations({'calculateAverages': True})

        self.assertTrue(submission_form.submission.studyDesign['calculateAverages'])
        self.assertFalse(submission_form.submission.studyDesign['calculateGrowthrates'])
        self.assertEqual(submission.jobStatuses, {'calculateAverages': 'pending'})

        # Stringy arguments (from checkboxes) are also True:
        submission_form.update_calculations({'calculateGrowthrates': 'on'})

        self.assertFalse(submission_form.submission.studyDesign['calculateAverages'])
        self.assertTrue(submission_form.submission.studyDesign['calculateGrowthrates'])
        self.assertEqual(submission.jobStatuses, {'calculateGrowthrates': 'pending'})

    def test_technique_descriptions(self):
        submission_form = SubmissionForm.create(db_session=self.db_session, user_uuid='test_user')

        submission_form.update_study_design({
            'techniques': [
                {'type': 'fc',         'subjectType': 'bioreplicate'},
                {'type': 'od',         'subjectType': 'bioreplicate'},
                {'type': 'fc',         'subjectType': 'strain'},
                {'type': 'metabolite', 'subjectType': 'metabolite'},
            ]
        })
        self.assertEqual(
            [
                (subject_type, [t.type for t in techniques])
                for subject_type, techniques in submission_form.technique_descriptions()
            ],
            [
                ('Community-level', ['fc', 'od']),
                ('Strain-level',    ['fc']),
                ('Metabolite',      ['metabolite']),
            ]
        )

        # Sort them differently:
        submission_form.update_study_design({
            'techniques': [
                {'type': 'metabolite', 'subjectType': 'metabolite'},
                {'type': 'fc',         'subjectType': 'bioreplicate'},
                {'type': 'fc',         'subjectType': 'strain'},
                {'type': 'od',         'subjectType': 'bioreplicate'},
            ]
        })
        self.assertEqual(
            [
                (subject_type, [t.type for t in techniques])
                for subject_type, techniques in submission_form.technique_descriptions()
            ],
            [
                ('Community-level', ['fc', 'od']),
                ('Strain-level',    ['fc']),
                ('Metabolite',      ['metabolite']),
            ]
        )

        # Empty list results in empty description:
        submission_form.update_study_design({'techniques': []})
        self.assertEqual(list(submission_form.technique_descriptions()), [])


if __name__ == '__main__':
    unittest.main()
