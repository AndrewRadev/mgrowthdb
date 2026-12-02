import tests.init  # noqa: F401

import unittest
from datetime import datetime, UTC

from app.model.lib.study_search import StudySearch
from tests.database_test import DatabaseTest


class TestStudySearch(DatabaseTest):
    def test_user_permissions(self):
        user1 = self.create_user()
        user2 = self.create_user()
        admin = self.create_user(isAdmin=True)

        s1 = self.create_study(name="Test study 1", publishedAt=datetime.now(UTC))
        s2 = self.create_study(name="Test study 2", publishedAt=datetime.now(UTC))

        # Not published, won't show up if there is no user:
        s3 = self.create_study(name="Test study 3", publishedAt=None)
        self.create_study_user(studyUniqueID=s3.uuid, userUniqueID=user2.uuid)

        # Owned by a particular user:
        s4 = self.create_study(name="Test study 4", publishedAt=None, ownerUuid=user1.uuid)

        search = StudySearch(self.db_session)
        self._assertEqualPublicIds(search.fetch_results(), [s2, s1])

        # Study shows up for its owner:
        search = StudySearch(self.db_session, user=user1)
        self._assertEqualPublicIds(search.fetch_results(), [s4, s2, s1])

        # Study shows up for a connected user:
        search = StudySearch(self.db_session, user=user2)
        self._assertEqualPublicIds(search.fetch_results(), [s3, s2, s1])

        # All studies show up for an admin
        search = StudySearch(self.db_session, user=admin)
        self._assertEqualPublicIds(search.fetch_results(), [s4, s3, s2, s1])

    def test_text_query(self):
        admin = self.create_user(isAdmin=True)

        s1 = self.create_study(name="Foo")
        s2 = self.create_study(name="Bar")
        s3 = self.create_study(name="FooBar")
        s4 = self.create_study(name="Test", description="Bar")
        s5 = self.create_study(name="Test", authorCache="foo, faust")

        search = StudySearch(self.db_session, user=admin, query="foo")
        self._assertEqualPublicIds(search.fetch_results(), [s5, s3, s1])

        search = StudySearch(self.db_session, user=admin, query="BAR")
        self._assertEqualPublicIds(search.fetch_results(), [s4, s3, s2])

        search = StudySearch(self.db_session, user=admin, query="foobar")
        self._assertEqualPublicIds(search.fetch_results(), [s3])

        search = StudySearch(self.db_session, user=admin, query="faust")
        self._assertEqualPublicIds(search.fetch_results(), [s5])

        # Pagination
        search = StudySearch(self.db_session, user=admin, query="bar", per_page=2)
        self._assertEqualPublicIds(search.fetch_results(), [s4, s3])
        self.assertTrue(search.has_more)

        search = StudySearch(self.db_session, user=admin, query="bar", per_page=2, offset=1)
        self._assertEqualPublicIds(search.fetch_results(), [s3, s2])
        self.assertFalse(search.has_more)

    def test_public_id_query(self):
        admin = self.create_user(isAdmin=True)

        p1 = self.create_project(publicId="PMGDB000001")

        s1  = self.create_study(publicId="SMGDB00000001", projectUuid=p1.uuid)
        s2  = self.create_study(publicId="SMGDB00000002", projectUuid=p1.uuid)
        s30 = self.create_study(publicId="SMGDB00000030")

        e1 = self.create_experiment(publicId="EMGDB000000001", studyId="SMGDB00000001")
        e2 = self.create_experiment(publicId="EMGDB000000002", studyId="SMGDB00000002")

        # Different formats of identifier:
        search = StudySearch(self.db_session, user=admin, query="SMGDB00000001")
        self._assertEqualPublicIds(search.fetch_results(), [s1])

        search = StudySearch(self.db_session, user=admin, query="smgdb2")
        self._assertEqualPublicIds(search.fetch_results(), [s2])

        search = StudySearch(self.db_session, user=admin, query="SMGDB30")
        self._assertEqualPublicIds(search.fetch_results(), [s30])

        search = StudySearch(self.db_session, user=admin, query="smgdb000000000000000001")
        self._assertEqualPublicIds(search.fetch_results(), [s1])

        # Searching by multiple study ids:
        search = StudySearch(self.db_session, user=admin, query="smgdb1 smgdb2")
        self._assertEqualPublicIds(search.fetch_results(), [s2, s1])

        # Searching by experiment:
        search = StudySearch(self.db_session, user=admin, query="emgdb1")
        self._assertEqualPublicIds(search.fetch_results(), [s1])

        search = StudySearch(self.db_session, user=admin, query="emgdb2")
        self._assertEqualPublicIds(search.fetch_results(), [s2])

        # Searching by project:
        search = StudySearch(self.db_session, user=admin, query="PMGDB000001")
        self._assertEqualPublicIds(search.fetch_results(), [s2, s1])

    def test_strain_query(self):
        admin = self.create_user(isAdmin=True)

        roseburia = self.create_taxon(name="Roseburia")
        blautia   = self.create_taxon(name="Blautia")

        s1 = self.create_study()
        self.create_study_strain(studyId=s1.publicId, taxonId=roseburia.id, ncbiId=roseburia.ncbiId)
        self.create_study_strain(studyId=s1.publicId, taxonId=blautia.id, ncbiId=blautia.ncbiId)

        s2 = self.create_study()
        self.create_study_strain(studyId=s2.publicId, taxonId=roseburia.id, ncbiId=roseburia.ncbiId)

        s3 = self.create_study()
        self.create_study_strain(studyId=s3.publicId, taxonId=blautia.id, ncbiId=blautia.ncbiId)

        # No connected strains, will not be returned:
        _s4 = self.create_study()

        search = StudySearch(self.db_session, user=admin, ncbiIds=[roseburia.ncbiId])
        self._assertEqualPublicIds(search.fetch_results(), [s2, s1])

        search = StudySearch(self.db_session, user=admin, ncbiIds=[blautia.ncbiId])
        self._assertEqualPublicIds(search.fetch_results(), [s3, s1])

        # Order by larger number of matches
        search = StudySearch(self.db_session, user=admin, ncbiIds=[roseburia.ncbiId, blautia.ncbiId])
        self._assertEqualPublicIds(search.fetch_results(), [s1, s3, s2])

        # Pagination
        search = StudySearch(self.db_session, user=admin, ncbiIds=[roseburia.ncbiId], per_page=1)
        self._assertEqualPublicIds(search.fetch_results(), [s2])
        self.assertTrue(search.has_more)

        search = StudySearch(self.db_session, user=admin, ncbiIds=[roseburia.ncbiId], per_page=1, offset=1)
        self._assertEqualPublicIds(search.fetch_results(), [s1])
        self.assertFalse(search.has_more)

    def test_strain_query_for_parent_taxa(self):
        admin = self.create_user(isAdmin=True)

        roseburia_genus = self.create_taxon(name="Roseburia", rank="genus")
        roseburia_intestinalis = self.create_taxon(
            name="Roseburia intestinalis",
            rank="species",
            genusNcbiId=roseburia_genus.ncbiId,
        )
        roseburia_intestinalis_l1 = self.create_taxon(
            name="Roseburia intestinalis L1-84",
            rank="strain",
            speciesNcbiId=roseburia_intestinalis.ncbiId,
            genusNcbiId=roseburia_genus.ncbiId,
        )
        roseburia_intestinalis_dsm = self.create_taxon(
            name="Roseburia intestinalis DSM 14610",
            rank="strain",
            ncbiId=roseburia_intestinalis_l1.ncbiId,
            speciesNcbiId=roseburia_intestinalis.ncbiId,
            genusNcbiId=roseburia_genus.ncbiId,
            canonicalId=roseburia_intestinalis.id,
        )

        s1 = self.create_study()
        self.create_study_strain(studyId=s1.publicId, taxonId=roseburia_genus.id)

        s2 = self.create_study()
        self.create_study_strain(studyId=s2.publicId, taxonId=roseburia_intestinalis.id)

        s3 = self.create_study()
        self.create_study_strain(studyId=s3.publicId, taxonId=roseburia_intestinalis_l1.id)

        # Search by strain:
        search = StudySearch(self.db_session, user=admin, ncbiIds=[roseburia_intestinalis_l1.ncbiId])
        self._assertEqualPublicIds(search.fetch_results(), [s3])

        search = StudySearch(self.db_session, user=admin, ncbiIds=[roseburia_intestinalis_dsm.ncbiId])
        self._assertEqualPublicIds(search.fetch_results(), [s3])

        # Search by species:
        search = StudySearch(self.db_session, user=admin, ncbiIds=[roseburia_intestinalis.ncbiId])
        self._assertEqualPublicIds(search.fetch_results(), [s3, s2])

        # Search by genus:
        search = StudySearch(self.db_session, user=admin, ncbiIds=[roseburia_genus.ncbiId])
        self._assertEqualPublicIds(search.fetch_results(), [s3, s2, s1])

    def test_metabolite_query(self):
        admin = self.create_user(isAdmin=True)

        glucose   = self.create_metabolite(name="glucose")
        trehalose = self.create_metabolite(name="trehalose")

        s1 = self.create_study()
        self.create_study_metabolite(studyId=s1.publicId, chebiId=glucose.chebiId)
        self.create_study_metabolite(studyId=s1.publicId, chebiId=trehalose.chebiId)

        s2 = self.create_study()
        self.create_study_metabolite(studyId=s2.publicId, chebiId=glucose.chebiId)

        s3 = self.create_study()
        self.create_study_metabolite(studyId=s3.publicId, chebiId=trehalose.chebiId)

        # No connected metabolites, will not be returned:
        _s4 = self.create_study()

        search = StudySearch(self.db_session, user=admin, chebiIds=[glucose.chebiId])
        self._assertEqualPublicIds(search.fetch_results(), [s2, s1])

        search = StudySearch(self.db_session, user=admin, chebiIds=[trehalose.chebiId])
        self._assertEqualPublicIds(search.fetch_results(), [s3, s1])

        # Order by larger number of matches:
        search = StudySearch(self.db_session, user=admin, chebiIds=[glucose.chebiId, trehalose.chebiId])
        self._assertEqualPublicIds(search.fetch_results(), [s1, s3, s2])

        # Pagination
        search = StudySearch(self.db_session, user=admin, chebiIds=[trehalose.chebiId], per_page=1)
        self._assertEqualPublicIds(search.fetch_results(), [s3])
        self.assertTrue(search.has_more)

        search = StudySearch(self.db_session, user=admin, chebiIds=[trehalose.chebiId], per_page=1, offset=1)
        self._assertEqualPublicIds(search.fetch_results(), [s1])
        self.assertFalse(search.has_more)

    def test_publication_types(self):
        published_study   = self.create_study(publicationType='publication', publishedAt=datetime.now(UTC))
        biorxiv_study     = self.create_study(publicationType='preprint',    publishedAt=datetime.now(UTC))
        unpublished_study = self.create_study(publicationType='dataset',     publishedAt=datetime.now(UTC))

        search = StudySearch(self.db_session)
        self._assertEqualPublicIds(search.fetch_results(), [unpublished_study, biorxiv_study, published_study])

        search = StudySearch(self.db_session, publication_type='publication')
        self._assertEqualPublicIds(search.fetch_results(), [published_study])

        search = StudySearch(self.db_session, publication_type='preprint')
        self._assertEqualPublicIds(search.fetch_results(), [biorxiv_study])

        search = StudySearch(self.db_session, publication_type='dataset')
        self._assertEqualPublicIds(search.fetch_results(), [unpublished_study])

        # Return all result for an unknown filter
        search = StudySearch(self.db_session, publication_type='[unsupported]')
        self._assertEqualPublicIds(search.fetch_results(), [unpublished_study, biorxiv_study, published_study])

    def test_pagination(self):
        admin = self.create_user(isAdmin=True)

        s1 = self.create_study(name="Foo")
        s2 = self.create_study(name="Bar")
        s3 = self.create_study(name="FooBar")
        s4 = self.create_study(name="Test", description="Bar")

        search = StudySearch(self.db_session, user=admin, per_page=2)
        self._assertEqualPublicIds(search.fetch_results(), [s4, s3])
        self.assertTrue(search.has_more)

        search = StudySearch(self.db_session, user=admin, per_page=4)
        self._assertEqualPublicIds(search.fetch_results(), [s4, s3, s2, s1])
        self.assertFalse(search.has_more)

        search = StudySearch(self.db_session, user=admin, per_page=5)
        self._assertEqualPublicIds(search.fetch_results(), [s4, s3, s2, s1])
        self.assertFalse(search.has_more)

        search = StudySearch(self.db_session, user=admin, per_page=2, offset=1)
        self._assertEqualPublicIds(search.fetch_results(), [s3, s2])
        self.assertTrue(search.has_more)

        search = StudySearch(self.db_session, user=admin, per_page=2, offset=2)
        self._assertEqualPublicIds(search.fetch_results(), [s2, s1])
        self.assertFalse(search.has_more)

        search = StudySearch(self.db_session, user=admin, per_page=2, offset=2)
        self._assertEqualPublicIds(search.fetch_results(), [s2, s1])
        self.assertFalse(search.has_more)

        # With strain query
        search = StudySearch(self.db_session, user=admin, query="bar", per_page=2)
        self._assertEqualPublicIds(search.fetch_results(), [s4, s3])
        self.assertTrue(search.has_more)

        search = StudySearch(self.db_session, user=admin, query="bar", per_page=2, offset=1)
        self._assertEqualPublicIds(search.fetch_results(), [s3, s2])
        self.assertFalse(search.has_more)

    def _assertEqualPublicIds(self, list1, list2):
        get_public_id = lambda s: s.publicId
        self.assertEqual(
            list(map(get_public_id, list1)),
            list(map(get_public_id, list2)),
        )


if __name__ == '__main__':
    unittest.main()
