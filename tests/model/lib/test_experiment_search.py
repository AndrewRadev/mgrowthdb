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
        e11 = self.create_experiment(studyId=s1.publicId)
        e12 = self.create_experiment(studyId=s1.publicId)
        s2 = self.create_study(name="Test study 2", publishedAt=datetime.now(UTC))
        e21 = self.create_experiment(studyId=s2.publicId)

        # Not published, won't show up if there is no user:
        s3 = self.create_study(name="Test study 3", publishedAt=None)
        e31 = self.create_experiment(studyId=s3.publicId)
        e32 = self.create_experiment(studyId=s3.publicId)
        self.create_study_user(studyUniqueID=s3.uuid, userUniqueID=user2.uuid)

        # Owned by a particular user:
        s4 = self.create_study(name="Test study 4", publishedAt=None, ownerUuid=user1.uuid)
        e41 = self.create_experiment(studyId=s4.publicId)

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
        e11 = self.create_experiment(studyId=s1.publicId)
        e12 = self.create_experiment(studyId=s1.publicId)
        s2 = self.create_study()
        e21 = self.create_experiment(studyId=s2.publicId)
        e22 = self.create_experiment(studyId=s2.publicId)
        s3 = self.create_study()
        e31 = self.create_experiment(studyId=s3.publicId)
        e32 = self.create_experiment(studyId=s3.publicId)

        search = ExperimentSearch(self.db_session, user=admin, per_page=3)
        self._assertEqualPublicIds(search.fetch_results(), [e32, e31, e22])
        self.assertTrue(search.has_more)

        search = ExperimentSearch(self.db_session, user=admin, per_page=2, offset=1)
        self._assertEqualPublicIds(search.fetch_results(), [e31, e22])
        self.assertTrue(search.has_more)

    def test_filtering_by_subject_type(self):
        user = self.create_user()
        s = self.create_study(publishedAt=datetime.now(UTC), ownerUuid=user.uuid)

        e1 = self.create_experiment(studyId=s.publicId)
        b1 = self.create_bioreplicate(experimentId=e1.publicId)
        mc11 = self.create_measurement_context(bioreplicateId=b1.id, subjectType='bioreplicate')
        mc12 = self.create_measurement_context(bioreplicateId=b1.id, subjectType='strain')

        e2 = self.create_experiment(studyId=s.publicId)
        b2 = self.create_bioreplicate(experimentId=e2.publicId)
        mc21 = self.create_measurement_context(bioreplicateId=b2.id, subjectType='bioreplicate')
        mc21 = self.create_measurement_context(bioreplicateId=b2.id, subjectType='metabolite')

        search = ExperimentSearch(self.db_session, user=user)
        self._assertEqualPublicIds(search.fetch_results(), [e2, e1])

        search = ExperimentSearch(self.db_session, user=user, subject_types=['strain'])
        self._assertEqualPublicIds(search.fetch_results(), [e1])

        search = ExperimentSearch(self.db_session, user=user, subject_types=['metabolite'])
        self._assertEqualPublicIds(search.fetch_results(), [e2])

        search = ExperimentSearch(self.db_session, user=user, subject_types=['strain', 'metabolite'])
        self._assertEqualPublicIds(search.fetch_results(), [e2, e1])

        search = ExperimentSearch(self.db_session, user=user, subject_types=['bioreplicate'])
        self._assertEqualPublicIds(search.fetch_results(), [e2, e1])

    def _assertEqualPublicIds(self, list1, list2):
        get_public_id = lambda s: s.publicId
        self.assertEqual(
            list(map(get_public_id, list1)),
            list(map(get_public_id, list2)),
        )


if __name__ == '__main__':
    unittest.main()
