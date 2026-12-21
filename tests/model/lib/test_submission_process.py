import tests.init  # noqa: F401

import json
import unittest
from datetime import datetime, timedelta, UTC

from freezegun import freeze_time
import sqlalchemy as sql

from app.model.orm import (
    Community,
    Compartment,
    Experiment,
    Project,
    Study,
    StudyStrain,
)
from app.view.forms.submission_form import SubmissionForm
from app.model.lib.submission_process import (
    _clear_study,
    _save_project,
    _save_study,
    _save_media,
    _save_compartments,
    _save_communities,
    _save_experiments,
    _save_study_techniques,
    _finalize_submission,
)
from tests.database_test import DatabaseTest


class TestSubmissionProcess(DatabaseTest):
    def setUp(self):
        super().setUp()

        self.submission = self.create_submission(
            studyDesign={
                'project': {'name': 'Test project'},
                'study':   {'name': 'Test study'}
            }
        )

    def test_project_and_study_creation(self):
        submission_form = SubmissionForm(submission_id=self.submission.id, db_session=self.db_session)

        # Creating a new project and study:
        project = self._get_by_uuid(Project, self.submission.projectUniqueID)
        study   = self._get_by_uuid(Study, self.submission.studyUniqueID)
        self.assertIsNone(project)
        self.assertIsNone(study)

        _save_project(self.db_session, submission_form)
        _save_study(self.db_session, submission_form)
        self.db_session.commit()

        project = self._get_by_uuid(Project, self.submission.projectUniqueID)
        study   = self._get_by_uuid(Study, self.submission.studyUniqueID)
        self.assertIsNotNone(project)
        self.assertIsNotNone(study)
        self.assertEqual(project.name, 'Test project')
        self.assertEqual(study.name, 'Test study')

        # Updating the existing project and study:
        submission_form.update_study_info({
            'project_uuid': self.submission.projectUniqueID,
            'study_name':   'Updated study name',
            'project_name': 'Updated project name',
            'authors':      json.dumps([{'given': 'John', 'family': 'Doe'}]),
            'authorCache':  'doe',
        })

        # Save the study, the project is not updated yet:
        _save_study(self.db_session, submission_form)
        self.db_session.flush()

        self.assertEqual(project.name, 'Test project')
        self.assertEqual(study.name, 'Updated study name')
        self.assertEqual(study.authors, [{'given': 'John', 'family': 'Doe'}])
        self.assertEqual(study.authorCache, 'doe')

        # Save project, both names are updated:
        _save_project(self.db_session, submission_form)
        self.db_session.flush()

        self.assertEqual(project.name, 'Updated project name')
        self.assertEqual(study.name, 'Updated study name')

    def test_study_publication_state(self):
        with freeze_time(datetime.now(UTC)) as frozen_time:
            submission_form = SubmissionForm(submission_id=self.submission.id, db_session=self.db_session)

            _save_project(self.db_session, submission_form)
            _save_study(self.db_session, submission_form)
            self.db_session.flush()

            study = self._get_by_uuid(Study, self.submission.studyUniqueID)

            # Initial study state: not published, can't be published
            self.assertFalse(study.isPublishable)
            self.assertFalse(study.isPublished)
            self.assertFalse(study.publish(self.db_session))

            # After 24 hours, it can be published:
            frozen_time.tick(delta=timedelta(hours=24, seconds=1))
            self.assertTrue(study.isPublishable)
            self.assertFalse(study.isPublished)

            # After explicitly publishing, it's published
            self.assertTrue(study.publish(self.db_session))
            self.db_session.add(study)
            self.db_session.commit()

            self.assertTrue(study.isPublishable)
            self.assertTrue(study.isPublished)

    def test_study_publication_state_with_embargo(self):
        with freeze_time(datetime.now(UTC)) as frozen_time:
            submission_form = SubmissionForm(submission_id=self.submission.id, db_session=self.db_session)

            embargo_string = (datetime.now(UTC) + timedelta(days=15)).strftime("%Y-%m-%d")
            submission_form.submission.studyDesign['study']['embargoExpiresAt'] = embargo_string
            submission_form.save()

            _save_project(self.db_session, submission_form)
            _save_study(self.db_session, submission_form)
            self.db_session.flush()

            study = self._get_by_uuid(Study, self.submission.studyUniqueID)

            print(study.embargoExpiresAt)

            # After 15 days, it still can't be published:
            frozen_time.tick(delta=timedelta(days=15, seconds=1))
            self.assertFalse(study.isPublishable)
            self.assertFalse(study.isPublished)

            # After 1 more day, it's publishable:
            frozen_time.tick(delta=timedelta(days=1))
            self.assertTrue(study.isPublishable)
            self.assertFalse(study.isPublished)

            # After explicitly publishing, it's published
            self.assertTrue(study.publish(self.db_session))
            self.db_session.add(study)
            self.db_session.commit()

            self.assertTrue(study.isPublishable)
            self.assertTrue(study.isPublished)

    def test_compartment_creation_with_media(self):
        self.create_medium_ingredient(mediadiveId="2095", name="dehydrated WC medium")
        self.create_medium_ingredient(mediadiveId="1157", name="L-Cysteine HCl")

        submission_form = SubmissionForm(submission_id=self.submission.id, db_session=self.db_session)
        submission_form.update_study_design({
            'media': [{
                "url": "https://mediadive.dsmz.de/medium/339",
                "name": "Wilkins-Chalgrens",
                "description": "",
                "components": [
                    {"mediadiveId": "2095", "massConcentration": 33, "molarConcentration": None},
                    {"mediadiveId": "1157", "massConcentration": 0.3, "molarConcentration": 1.90331},
                    # Ignored since they're empty
                    {"mediadiveId": ""},
                    {"mediadiveId": None},
                    {},
                ],
            }, {
                "url": "",
                "name": "Mucin",
                "description": "Mucin beads intended to emulate the texture of a human gut",
                "components": [],
            }],
            'compartments': [{
                'name': 'WC',
                'mediumName': 'Wilkins-Chalgrens',
            }, {
                'name': 'Mucin',
                'mediumName': 'Mucin',
            }]
        })
        submission_form.save()

        # Creating compartments defined by the self.submission
        study        = _save_study(self.db_session, submission_form)
        media        = _save_media(self.db_session, submission_form, study)
        compartments = _save_compartments(self.db_session, submission_form, study)

        self.db_session.flush()

        self.assertEqual(['Wilkins-Chalgrens', 'Mucin'], [c.name for c in media])
        self.assertEqual(['WC', 'Mucin'], [c.name for c in compartments])

        self.assertEqual(compartments[0].medium, media[0])
        self.assertEqual(compartments[1].medium, media[1])

    def test_compartment_creation_without_media(self):
        submission_form = SubmissionForm(submission_id=self.submission.id, db_session=self.db_session)
        submission_form.update_study_design({
            'compartments': [{
                'name': 'WC',
                'mediumName': 'Wilkins-Chalgren',
            }, {
                'name': 'Mucin',
                'mediumName': 'Mucin',
            }]
        })
        submission_form.save()

        # Creating compartments defined by the self.submission
        study        = _save_study(self.db_session, submission_form)
        compartments = _save_compartments(self.db_session, submission_form, study)

        self.db_session.flush()

        self.assertEqual(['WC', 'Mucin'], [c.name for c in compartments])
        self.assertEqual(compartments, study.compartments)
        self.assertEqual(2, self.db_session.scalar(sql.func.count(Compartment.id)))

        # Remove all compartments
        self.submission.studyDesign['compartments'] = []
        compartments = _save_compartments(self.db_session, submission_form, study)

        self.db_session.flush()
        self.db_session.refresh(study)

        self.assertEqual([], [c.name for c in compartments])
        self.assertEqual(compartments, study.compartments)
        self.assertEqual(0, self.db_session.scalar(sql.func.count(Compartment.id)))

    def test_community_creation(self):
        t_ri = self.create_taxon(name='Roseburia intestinalis')
        t_bh = self.create_taxon(name='Blautia hydrogenotrophica')

        submission_form = SubmissionForm(submission_id=self.submission.id, db_session=self.db_session)
        submission_form.update_study_design({
            'project': {'name': 'Test project'},
            'study':   {'name': 'Test study'},

            'custom_strains': [{
                'name': 'Custom strain',
                'description': 'test',
                'species': t_ri.id,
            }],

            'communities': [{
                'name': 'Full',
                'strainIdentifiers': [
                    f"existing|{t_ri.id}",
                    f"existing|{t_bh.id}",
                    'custom|Custom strain',
                ],
            }, {
                'name': 'RI',
                'strainIdentifiers': [f"existing|{t_ri.id}"]
            }, {
                'name': 'Blank',
                'strainIdentifiers': [],
            }]
        })

        # Creating compartments defined by the submission
        study       = _save_study(self.db_session, submission_form)
        communities = _save_communities(self.db_session, submission_form, study, user_uuid='user1')

        self.db_session.flush()

        self.assertEqual(['Full', 'RI', 'Blank'], [c.name for c in communities])
        self.assertEqual(communities, study.communities)
        self.assertEqual(3, self.db_session.scalar(sql.func.count(Community.id)))

        # Check existence of strains:
        s_ri     = self.db_session.scalar(sql.select(StudyStrain).where(StudyStrain.ncbiId == t_ri.ncbiId))
        s_bh     = self.db_session.scalar(sql.select(StudyStrain).where(StudyStrain.ncbiId == t_bh.ncbiId))
        s_custom = self.db_session.scalar(sql.select(StudyStrain).where(StudyStrain.name == 'Custom strain'))

        c_full, c_ri, c_blank = communities
        self.assertEqual(set(c_full.strains), {s_ri, s_bh, s_custom})

        # Remove all communities
        self.submission.studyDesign['communities'] = []
        communities = _save_communities(self.db_session, submission_form, study, user_uuid='user1')

        self.db_session.flush()
        self.db_session.refresh(study)

        self.assertEqual([], [c.name for c in communities])
        self.assertEqual(communities, study.communities)
        self.assertEqual(0, self.db_session.scalar(sql.func.count(Community.id)))

    def test_experiment_creation(self):
        t_ri = self.create_taxon(name='Roseburia intestinalis')
        t_bh = self.create_taxon(name='Blautia hydrogenotrophica')

        submission_form = SubmissionForm(submission_id=self.submission.id, db_session=self.db_session)
        submission_form.update_study_design({
            'timeUnits': 'h',
            'compartments': [
                {'name': 'WC',    'mediumName': 'WC'},
                {'name': 'MUCIN', 'mediumName': 'WC'}
            ],
            'communities': [
                {'name': 'RI', 'strainIdentifiers': [f"existing|{t_ri.id}", f"existing|{t_bh.id}"]},
            ],

            'experiments': [{
                'name': 'RI',
                'description': 'RI experiment',
                'cultivationMode': 'batch',
                'communityName': 'RI',
                'compartmentNames': ['WC', 'MUCIN'],
                'bioreplicates': [
                    {'name': 'RI_1'},
                    {'name': 'RI_2'},
                    {'name': 'RI_3'},
                ],
                'perturbations': [{
                    'description': 'Change everything',
                    'startTime': 10,
                    'endTime': 20,
                    'removedCompartmentName': 'MUCIN',
                    'addedCompartmentName': '',
                    'newCommunityName': 'RI',
                    'oldCommunityName': '',
                }]
            }]
        })

        # Create dependencies
        study        = _save_study(self.db_session, submission_form)
        communities  = _save_communities(self.db_session, submission_form, study, user_uuid='user1')
        compartments = _save_compartments(self.db_session, submission_form, study)

        experiments = _save_experiments(self.db_session, submission_form, study)
        submission_form.save()

        self.db_session.commit()

        self.assertEqual(len(experiments), 1)
        self.assertEqual(experiments, study.experiments)

        experiment = experiments[0]

        self.assertEqual(experiment.community, communities[0])
        self.assertEqual(experiment.communitySize, 2)
        self.assertEqual(len(experiment.compartments), 2)
        self.assertEqual(experiment.compartments, compartments)

        self.assertEqual(len(experiment.perturbations), 1)
        self.assertEqual(experiment.perturbations[0].newCommunityId, communities[0].id)

        self.assertEqual(len(experiment.bioreplicates), 3)
        self.assertEqual({'RI_1', 'RI_2', 'RI_3'}, {b.name for b in experiment.bioreplicates})

        # Generated experiment public ID is saved in the form:
        self.assertRegex(submission_form.submission.studyDesign['experiments'][0]['publicId'], r'^EMGDB\d+$')

        # Check that recreating experiments from the same study maintains their public ids:
        experiment_public_id = experiment.publicId

        # Create a new experiment
        new_experiment = self.create_experiment()
        self.assertNotEqual(experiment_public_id, new_experiment.publicId)

        self.db_session.refresh(study)

        # Redo upload and check that the public ids are the same:
        _clear_study(study)

        # Experiment is not deleted:
        self.assertIsNotNone(self.db_session.get(Experiment, experiment.publicId))

        _save_communities(self.db_session, submission_form, study, user_uuid='user1')
        _save_compartments(self.db_session, submission_form, study)
        experiments = _save_experiments(self.db_session, submission_form, study)

        self.assertEqual(submission_form.submission.studyDesign['experiments'][0]['publicId'], experiment_public_id)

    def test_experiment_removal(self):
        t_ri = self.create_taxon(name='Roseburia intestinalis')

        submission_form = SubmissionForm(submission_id=self.submission.id, db_session=self.db_session)
        submission_form.update_study_design({
            'timeUnits': 'h',
            'compartments': [{'name': 'WC', 'mediumName': 'WC'}],
            'communities': [{'name': 'RI', 'strainIdentifiers': [f"existing|{t_ri.id}"]}],

            'experiments': [{
                'name': 'RI_1',
                'description': 'RI experiment',
                'cultivationMode': 'batch',
                'communityName': 'RI',
                'compartmentNames': ['WC'],
                'bioreplicates': [{'name': 'RI_1_1'}],
                'perturbations': [],
            }, {
                'name': 'RI_2',
                'description': 'RI experiment',
                'cultivationMode': 'batch',
                'communityName': 'RI',
                'compartmentNames': ['WC'],
                'bioreplicates': [{'name': 'RI_2_1'}],
                'perturbations': [],
            }]
        })

        # Create dependencies
        study = _save_study(self.db_session, submission_form)
        _save_communities(self.db_session, submission_form, study, user_uuid='user1')
        _save_compartments(self.db_session, submission_form, study)
        experiments = _save_experiments(self.db_session, submission_form, study)
        submission_form.save()
        self.db_session.commit()

        experiment_public_ids = [e.publicId for e in experiments]

        # Both experiments exist in the database:
        self.assertIsNotNone(self.db_session.get(Experiment, experiment_public_ids[0]))
        self.assertIsNotNone(self.db_session.get(Experiment, experiment_public_ids[1]))

        # Remove experiment 2 from list, add a new one:
        experiment_data = submission_form.submission.studyDesign['experiments']
        experiment_data.pop()
        experiment_data.append({
            'name': 'RI_3',
            'description': 'RI experiment',
            'cultivationMode': 'batch',
            'communityName': 'RI',
            'compartmentNames': ['WC'],
            'bioreplicates': [{'name': 'RI_2_1'}],
            'perturbations': [],
        })

        # Redo upload
        _clear_study(study)
        _save_communities(self.db_session, submission_form, study, user_uuid='user1')
        _save_compartments(self.db_session, submission_form, study)
        experiments = _save_experiments(self.db_session, submission_form, study)
        submission_form.save()
        self.db_session.commit()

        self.assertEqual([e.name for e in experiments], ["RI_1", "RI_3"])

        # First experiment id doesn't change, the second one does:
        new_experiment_public_ids = [e.publicId for e in experiments]

        self.assertEqual(experiment_public_ids[0], new_experiment_public_ids[0])
        self.assertNotEqual(experiment_public_ids[1], new_experiment_public_ids[1])

        # The first experiment exists in the database, the second one doesn't
        self.assertIsNotNone(self.db_session.get(Experiment, experiment_public_ids[0]))
        self.assertIsNone(self.db_session.get(Experiment, experiment_public_ids[1]))

        # Do not allow inserting a different experiment by id:
        other_experiment = self.create_experiment()
        experiment_data = submission_form.submission.studyDesign['experiments']
        experiment_data.append({
            'publicId': other_experiment.publicId,
            'name': other_experiment.name,
            'description': 'Other experiment that should not be reassigned to this study',
            'cultivationMode': 'batch',
            'communityName': 'RI',
            'compartmentNames': ['WC'],
            'bioreplicates': [{'name': 'RI_2_1'}],
            'perturbations': [],
        })
        _clear_study(study)
        _save_communities(self.db_session, submission_form, study, user_uuid='user1')
        _save_compartments(self.db_session, submission_form, study)

        with self.assertRaises(ValueError):
            experiments = _save_experiments(self.db_session, submission_form, study)

    def test_measurement_technique_creation(self):
        m1 = self.create_metabolite(name='pyruvate')
        m2 = self.create_metabolite(name='butyrate')

        submission_form = SubmissionForm(submission_id=self.submission.id, db_session=self.db_session)
        submission_form.update_study_design({
            'techniques': [{
                'type': 'od',
                'units': '',
                'includeStd': False,
                'subjectType': 'bioreplicate',
                'metaboliteIds': [],
            }, {
                'type': 'fc',
                'units': 'Cells/mL',
                'includeStd': True,
                'subjectType': 'strain',
                'metaboliteIds': [],
            }, {
                'type': 'metabolite',
                'units': 'mM',
                'includeStd': False,
                'subjectType': 'strain',
                'metaboliteIds': [m1.chebiId, m2.chebiId],
            }]
        })
        submission_form.save()

        study = _save_study(self.db_session, submission_form)

        techniques = _save_study_techniques(self.db_session, submission_form, study)
        self.db_session.flush()

        self.assertEqual(len(techniques), 3)
        self.assertEqual(techniques, study.studyTechniques)
        self.assertEqual({m.name for m in study.metabolites}, {'pyruvate', 'butyrate'})

    def test_updating_study_before_publication(self):
        study = self.create_study(publishedAt=None)

        # Prepare previous submission
        previous_submission = self.create_submission(
            studyUniqueID=study.uuid,
            projectUniqueID=study.project.uuid,
            studyDesign={'study': {'name': 'Existing study'}},
        )
        study.lastSubmission = previous_submission
        self.db_session.add(study)
        self.db_session.commit()

        submission_form = SubmissionForm.create(self.db_session, user_uuid='test_user', study_uuid=study.uuid)
        current_submission = submission_form.submission

        self.assertNotEqual(current_submission, study.lastSubmission)
        self.assertEqual(current_submission.studyDesign['study']['name'], 'Existing study')
        self.assertFalse(current_submission.isPublished)

        _finalize_submission(self.db_session, submission_form, study, study.project)

        self.db_session.flush()
        self.db_session.refresh(study)
        self.db_session.refresh(current_submission)

        self.assertEqual(study.lastSubmission, current_submission)
        self.assertFalse(current_submission.isPublished)

    def test_updating_study_after_publication(self):
        study = self.create_study(publishedAt=datetime.now(UTC))

        # Prepare previous submission
        previous_submission = self.create_submission(
            studyUniqueID=study.uuid,
            projectUniqueID=study.project.uuid,
            studyDesign={'study': {'name': 'Existing study'}},
        )
        study.lastSubmission = previous_submission
        self.db_session.add(study)
        self.db_session.commit()

        submission_form = SubmissionForm.create(self.db_session, user_uuid='test_user', study_uuid=study.uuid)
        current_submission = submission_form.submission

        self.assertNotEqual(current_submission, study.lastSubmission)
        self.assertEqual(current_submission.studyDesign['study']['name'], 'Existing study')
        self.assertFalse(current_submission.isPublished)

        _finalize_submission(self.db_session, submission_form, study, study.project)

        self.db_session.flush()
        self.db_session.refresh(study)
        self.db_session.refresh(current_submission)

        self.assertEqual(study.lastSubmission, current_submission)
        self.assertTrue(current_submission.isPublished)

    def _get_by_uuid(self, model_class, uuid):
        return self.db_session.scalars(
            sql.select(model_class)
            .where(model_class.uuid == uuid),
        ).one_or_none()


if __name__ == '__main__':
    unittest.main()
