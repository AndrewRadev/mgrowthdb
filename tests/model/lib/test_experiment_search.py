import tests.init  # noqa: F401

import unittest
from datetime import datetime, UTC

from app.model.lib.experiment_search import ExperimentSearch
from tests.database_test import DatabaseTest


class TestExperimentSearch(DatabaseTest):
    def test_user_permissions(self):
        user1 = self.create_user()
        user2 = self.create_user()
        admin = self.create_user(isAdmin=True)

        s1 = self.create_study(name="Test study 1", publishedAt=datetime.now(UTC))
        e11 = self._create_measured_experiment(studyId=s1.publicId)
        e12 = self._create_measured_experiment(studyId=s1.publicId)
        s2 = self.create_study(name="Test study 2", publishedAt=datetime.now(UTC))
        e21 = self._create_measured_experiment(studyId=s2.publicId)

        # Not published, won't show up if there is no user:
        s3 = self.create_study(name="Test study 3", publishedAt=None)
        e31 = self._create_measured_experiment(studyId=s3.publicId)
        e32 = self._create_measured_experiment(studyId=s3.publicId)
        self.create_study_user(studyUniqueID=s3.uuid, userUniqueID=user2.uuid)

        # Owned by a particular user:
        s4 = self.create_study(name="Test study 4", publishedAt=None, ownerUuid=user1.uuid)
        e41 = self._create_measured_experiment(studyId=s4.publicId)

        search = ExperimentSearch(self.db_session)
        self._assertEqualPublicIds(search.fetch_results(), [e21, e12, e11])

        # Experiments show up for their study's owner:
        search = ExperimentSearch(self.db_session, user=user1)
        self._assertEqualPublicIds(search.fetch_results(), [e41, e21, e12, e11])

        # Experiment shows up for a study's connected user:
        search = ExperimentSearch(self.db_session, user=user2)
        self._assertEqualPublicIds(search.fetch_results(), [e32, e31, e21, e12, e11])

        # All studies show up for an admin
        search = ExperimentSearch(self.db_session, user=admin)
        self._assertEqualPublicIds(search.fetch_results(), [e41, e32, e31, e21, e12, e11])

    def test_pagination(self):
        admin = self.create_user(isAdmin=True)

        s1 = self.create_study()
        e11 = self._create_measured_experiment(studyId=s1.publicId)
        e12 = self._create_measured_experiment(studyId=s1.publicId)
        s2 = self.create_study()
        e21 = self._create_measured_experiment(studyId=s2.publicId)
        e22 = self._create_measured_experiment(studyId=s2.publicId)
        s3 = self.create_study()
        e31 = self._create_measured_experiment(studyId=s3.publicId)
        e32 = self._create_measured_experiment(studyId=s3.publicId)

        search = ExperimentSearch(self.db_session, user=admin, per_page=3)
        self._assertEqualPublicIds(search.fetch_results(), [e32, e31, e22])
        self.assertTrue(search.has_more)

        search = ExperimentSearch(self.db_session, user=admin, per_page=2, offset=1)
        self._assertEqualPublicIds(search.fetch_results(), [e31, e22])
        self.assertTrue(search.has_more)

    def test_filtering_by_subject_type(self):
        s = self.create_study(publishedAt=datetime.now(UTC))

        e1 = self._create_measured_experiment(
            studyId=s.publicId,
            subject_types=['bioreplicate', 'strain'],
        )
        e2 = self._create_measured_experiment(
            studyId=s.publicId,
            subject_types=['bioreplicate', 'metabolite'],
        )
        e3 = self._create_measured_experiment(
            studyId=s.publicId,
            subject_types=['strain', 'metabolite'],
        )

        search = ExperimentSearch(self.db_session)
        self._assertEqualPublicIds(search.fetch_results(), [e3, e2, e1])

        search = ExperimentSearch(self.db_session, subject_types=['strain'])
        self._assertEqualPublicIds(search.fetch_results(), [e3, e1])

        search = ExperimentSearch(self.db_session, subject_types=['metabolite'])
        self._assertEqualPublicIds(search.fetch_results(), [e3, e2])

        search = ExperimentSearch(self.db_session, subject_types=['strain', 'metabolite'])
        self._assertEqualPublicIds(search.fetch_results(), [e3, e2, e1])

        search = ExperimentSearch(self.db_session, subject_types=['bioreplicate'])
        self._assertEqualPublicIds(search.fetch_results(), [e2, e1])

    def test_extracting_data_based_on_filters(self):
        s = self.create_study(publishedAt=datetime.now(UTC))

        e = self.create_experiment(studyId=s.publicId)

        c1 = self.create_compartment(studyId=s.publicId)
        self.create_experiment_compartment(compartmentId=c1.id, experimentId=e.publicId)
        c2 = self.create_compartment(studyId=s.publicId)
        self.create_experiment_compartment(compartmentId=c2.id, experimentId=e.publicId)

        b1 = self.create_bioreplicate(experimentId=e.publicId)
        b2 = self.create_bioreplicate(experimentId=e.publicId)
        b3 = self.create_bioreplicate(experimentId=e.publicId)
        b4 = self.create_bioreplicate(experimentId=e.publicId)

        mc1 = self.create_measurement_context(bioreplicateId=b1.id, compartmentId=c1.id, subjectType='bioreplicate')
        mc2 = self.create_measurement_context(bioreplicateId=b2.id, compartmentId=c1.id, subjectType='strain')
        mc3 = self.create_measurement_context(bioreplicateId=b3.id, compartmentId=c2.id, subjectType='metabolite')
        mc4 = self.create_measurement_context(bioreplicateId=b4.id, compartmentId=c2.id, subjectType='metabolite')

        search = ExperimentSearch(self.db_session, subject_types=['bioreplicate'])
        experiment_data = search.filter_experiment_data(e)
        self.assertEqual(experiment_data.bioreplicates, [b1])
        self.assertEqual(experiment_data.compartments, [c1])
        self.assertEqual(experiment_data.context_data, [
            (b1, c1, [mc1])
        ])

        search = ExperimentSearch(self.db_session, subject_types=['strain', 'metabolite'])
        experiment_data = search.filter_experiment_data(e)
        self.assertEqual(experiment_data.bioreplicates, [b2, b3, b4])
        self.assertEqual(experiment_data.compartments, [c1, c2])
        self.assertEqual(experiment_data.context_data, [
            (b2, c1, [mc2]),
            (b3, c2, [mc3]),
            (b4, c2, [mc4]),
        ])

    def test_filtering_by_cultivation_mode(self):
        s = self.create_study(publishedAt=datetime.now(UTC))
        e1 = self._create_measured_experiment(studyId=s.publicId, cultivationMode='batch')
        e2 = self._create_measured_experiment(studyId=s.publicId, cultivationMode='chemostat')

        search = ExperimentSearch(self.db_session, cultivation_mode='batch')
        self.assertEqual(search.fetch_results(), [e1])

        search = ExperimentSearch(self.db_session, cultivation_mode='chemostat')
        self.assertEqual(search.fetch_results(), [e2])

    def test_filtering_by_community_size(self):
        s = self.create_study(publishedAt=datetime.now(UTC))

        e1 = self._create_measured_experiment(studyId=s.publicId, communitySize=1)
        e2 = self._create_measured_experiment(studyId=s.publicId, communitySize=2)
        e3 = self._create_measured_experiment(studyId=s.publicId, communitySize=3)

        search = ExperimentSearch(self.db_session, community_size=1)
        self.assertEqual(search.fetch_results(), [e1])

        search = ExperimentSearch(self.db_session, community_size="2")
        self.assertEqual(search.fetch_results(), [e2])

        search = ExperimentSearch(self.db_session, community_size=3)
        self.assertEqual(search.fetch_results(), [e3])

    def test_filtering_by_metabolite(self):
        s = self.create_study(publishedAt=datetime.now(UTC))

        e1 = self._create_measured_experiment(studyId=s.publicId, subject_types=['metabolite'])
        mc1 = e1.bioreplicates[0].measurementContexts[0]
        chebi_id_1 = mc1.subjectExternalId

        e2 = self._create_measured_experiment(studyId=s.publicId, subject_types=['metabolite'])
        mc2 = e2.bioreplicates[0].measurementContexts[0]
        chebi_id_2 = mc2.subjectExternalId

        e3 = self._create_measured_experiment(studyId=s.publicId)

        self.db_session.commit()

        search = ExperimentSearch(self.db_session, metabolite_filters=[(chebi_id_1, 'is measured')])
        self.assertEqual(search.fetch_results(), [e1])

        search = ExperimentSearch(self.db_session, metabolite_filters=[(chebi_id_2, 'is measured')])
        self.assertEqual(search.fetch_results(), [e2])

        search = ExperimentSearch(self.db_session, metabolite_filters=[
            (chebi_id_1, 'is measured'),
            (chebi_id_2, 'is measured'),
        ])
        self.assertEqual(search.fetch_results(), [e2, e1])

    def test_filtering_by_ph(self):
        s = self.create_study(publishedAt=datetime.now(UTC))

        e1 = self._create_measured_experiment(studyId=s.publicId, subject_types=['bioreplicate'])
        mc1 = e1.bioreplicates[0].measurementContexts[0]
        mc1.technique.type = 'ph'
        mc1.valueDelta = 3

        e2 = self._create_measured_experiment(studyId=s.publicId, subject_types=['bioreplicate'])
        mc2 = e2.bioreplicates[0].measurementContexts[0]
        mc2.technique.type = 'ph'
        mc2.valueDelta = -2

        e3 = self._create_measured_experiment(studyId=s.publicId)

        self.db_session.commit()

        search = ExperimentSearch(self.db_session, ph_filter='is measured')
        self.assertEqual(search.fetch_results(), [e2, e1])

        search = ExperimentSearch(self.db_session, ph_filter='increases')
        self.assertEqual(search.fetch_results(), [e1])

        search = ExperimentSearch(self.db_session, ph_filter='decreases')
        self.assertEqual(search.fetch_results(), [e2])

    def test_filtering_by_technique(self):
        s = self.create_study(publishedAt=datetime.now(UTC))

        e1 = self._create_measured_experiment(studyId=s.publicId, subject_types=['bioreplicate'])
        mc1 = e1.bioreplicates[0].measurementContexts[0]
        mc1.technique.type = 'fc'

        e2 = self._create_measured_experiment(studyId=s.publicId, subject_types=['bioreplicate'])
        mc2 = e2.bioreplicates[0].measurementContexts[0]
        mc2.technique.type = 'od'

        e3 = self._create_measured_experiment(studyId=s.publicId, subject_types=['strain'])
        mc3 = e3.bioreplicates[0].measurementContexts[0]
        mc3.technique.type = 'fc'

        self.db_session.commit()

        search = ExperimentSearch(self.db_session, technique_filter=['fc'])
        self.assertEqual(search.fetch_results(), [e3, e1])

        search = ExperimentSearch(self.db_session, technique_filter=['od'])
        self.assertEqual(search.fetch_results(), [e2])

        search = ExperimentSearch(self.db_session, technique_filter=['fc', 'od'])
        self.assertEqual(search.fetch_results(), [e3, e2, e1])

    def test_filtering_by_strain(self):
        s = self.create_study(publishedAt=datetime.now(UTC))

        e1 = self._create_measured_experiment(studyId=s.publicId, subject_types=['strain'])
        c1 = e1.community
        ncbi_id_1 = self.create_community_strain(communityId=c1.id).strain.taxon.ncbiId

        e2 = self._create_measured_experiment(studyId=s.publicId, subject_types=['strain'])
        c2 = e2.community
        ncbi_id_2 = self.create_community_strain(communityId=c2.id).strain.taxon.ncbiId

        e3 = self._create_measured_experiment(studyId=s.publicId)

        self.db_session.commit()

        search = ExperimentSearch(self.db_session, strain_filters=[ncbi_id_1])
        self.assertEqual(search.fetch_results(), [e1])

        search = ExperimentSearch(self.db_session, strain_filters=[ncbi_id_2])
        self.assertEqual(search.fetch_results(), [e2])

        search = ExperimentSearch(self.db_session, strain_filters=[ncbi_id_1, ncbi_id_2])
        self.assertEqual(search.fetch_results(), [e2, e1])

    def _create_measured_experiment(self, subject_types=None, **params):
        subject_types = subject_types or ['bioreplicate', 'strain', 'metabolite']

        e = self.create_experiment(**params)
        b = self.create_bioreplicate(experimentId=e.publicId)

        for subject_type in subject_types:
            self.create_measurement_context(bioreplicateId=b.id, subjectType=subject_type)

        return e

    def _assertEqualPublicIds(self, list1, list2):
        get_public_id = lambda s: s.publicId
        self.assertEqual(
            list(map(get_public_id, list1)),
            list(map(get_public_id, list2)),
        )


if __name__ == '__main__':
    unittest.main()
