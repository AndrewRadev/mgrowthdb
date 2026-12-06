import tests.init  # noqa: F401

import unittest

from app.model.orm import Taxon
from tests.database_test import DatabaseTest


class TestTaxon(DatabaseTest):
    def test_search_basic(self):
        self.create_taxon(ncbiId="1", name="Vibrio pelagius")
        self.create_taxon(ncbiId="2", name="Anaerovibrio")
        self.create_taxon(ncbiId="3", name="Brevibacterium linens")

        # Results only consider the prefix
        results, _ = Taxon.search_by_name(self.db_session, 'Vibrio')
        self.assertEqual(
            ['Vibrio pelagius (NCBI:1)'],
            [r['text'] for r in results]
        )

        # Matches are case-insensitive:
        results, _ = Taxon.search_by_name(self.db_session, 'Vib')
        self.assertEqual(
            sorted(['Vibrio pelagius (NCBI:1)']),
            sorted([r['text'] for r in results])
        )

        results, _ = Taxon.search_by_name(self.db_session, '')
        self.assertEqual([], [r['text'] for r in results])

        results, _ = Taxon.search_by_name(self.db_session, ' ')
        self.assertEqual([], [r['text'] for r in results])

    def test_search_with_starting_bracket(self):
        self.create_taxon(ncbiId="1", name="Clostridioides difficile")
        self.create_taxon(ncbiId="2", name="[Clostridium] hiranonis")

        # Results match an optional starting bracket, ordered by name
        results, _ = Taxon.search_by_name(self.db_session, 'Clost')
        self.assertEqual(
            ['Clostridioides difficile (NCBI:1)', '[Clostridium] hiranonis (NCBI:2)'],
            [r['text'] for r in results]
        )

        results, _ = Taxon.search_by_name(self.db_session, 'Clostridium')
        self.assertEqual(
            ['[Clostridium] hiranonis (NCBI:2)'],
            [r['text'] for r in results]
        )

    def test_search_by_multiple_words(self):
        self.create_taxon(ncbiId="1", name="Salmonella enterica serovar Infantis")
        self.create_taxon(ncbiId="2", name="Salmonella enterica serovar Moscow")

        # Words are searched separately:
        results, _ = Taxon.search_by_name(self.db_session, 'salmonella infantis')
        self.assertEqual(
            ['Salmonella enterica serovar Infantis (NCBI:1)'],
            [r['text'] for r in results]
        )

        # Words are searched in order:
        results, _ = Taxon.search_by_name(self.db_session, 'infantis salmonella')
        self.assertEqual(
            [],
            [r['text'] for r in results]
        )

    def test_pagination(self):
        self.create_taxon(name="Test 1 foo")
        self.create_taxon(name="Test 2 foo")
        self.create_taxon(name="Test 3 bar")
        self.create_taxon(name="Test 4 bar")

        # Two per page, two pages:
        results, has_more = Taxon.search_by_name(self.db_session, 'Test', page=1, per_page=2)
        self.assertEqual(len(results), 2)
        self.assertTrue(has_more)

        results, has_more = Taxon.search_by_name(self.db_session, 'Test', page=2, per_page=2)
        self.assertEqual(len(results), 2)
        self.assertFalse(has_more)

        # Three per page, two pages:
        results, has_more = Taxon.search_by_name(self.db_session, 'Test', page=1, per_page=3)
        self.assertEqual(len(results), 3)
        self.assertTrue(has_more)

        results, has_more = Taxon.search_by_name(self.db_session, 'Test', page=2, per_page=3)
        self.assertEqual(len(results), 1)
        self.assertFalse(has_more)

        # Page ten, no results:
        results, has_more = Taxon.search_by_name(self.db_session, 'Test', page=10, per_page=3)
        self.assertEqual(len(results), 0)
        self.assertFalse(has_more)

        # Pagination correctly takes into account two-word searches:
        results, has_more = Taxon.search_by_name(self.db_session, 'Test foo', page=1, per_page=1)
        self.assertEqual(len(results), 1)
        self.assertTrue(has_more)

    def test_move_ncbi_ids(self):
        t1 = self.create_taxon(ncbiId=1234, name="Taxon 1")
        t2 = self.create_taxon(ncbiId=1234, name="Alias of Taxon 1")
        t3 = self.create_taxon(ncbiId=6000, name="Existing taxon")

        Taxon.move_ncbi_ids(self.db_session, 1234, 5678)

        self.db_session.refresh(t1)
        self.db_session.refresh(t2)
        self.db_session.refresh(t3)

        self.assertEqual(t1.ncbiId, 5678)
        self.assertEqual(t1.name, "Taxon 1")

        self.assertEqual(t2.ncbiId, 5678)
        self.assertEqual(t2.name, "Alias of Taxon 1")

        # No error for nonexistent ids
        Taxon.move_ncbi_ids(self.db_session, 9999, 5678)

        # Does not move a taxon to an existing one, just deletes it
        Taxon.move_ncbi_ids(self.db_session, 5678, 6000)

        self.assertIsNone(self.db_session.get(Taxon, t1.id))
        self.assertIsNone(self.db_session.get(Taxon, t2.id))
        self.db_session.refresh(t3)

        self.assertEqual(t3.name, "Existing taxon")

    def test_update_from_ncbi_data(self):
        t1 = self.create_taxon(ncbiId=1000, name="Escherichia")
        t2 = self.create_taxon(ncbiId=2000, name="E. coli")
        t3 = self.create_taxon(ncbiId=3000, name="E. coli K-12")

        data = {
            # Parent not in data dump, so will be ignored:
            '1000': {'tax_id': '1000', 'name': 'Escherichia', 'rank': 'genus', 'division': 'Bacteria', 'parent_id': None},
            # This record should be skipped over for species/genus calculation:
            '1500': {'tax_id': '1500', 'name': 'Escherichia+', 'rank': '<ignored>', 'division': 'Bacteria', 'parent_id': '1000'},
            '2000': {'tax_id': '2000', 'name': 'E. coli',      'rank': 'species',   'division': 'Bacteria', 'parent_id': '1500'},
            '3000': {'tax_id': '3000', 'name': 'E. coli K-12', 'rank': 'strain',    'division': 'Bacteria', 'parent_id': '2000'},
        }

        t1.update_from_ncbi_data(data['1000'], data)
        self.db_session.commit()
        self.db_session.refresh(t1)

        self.assertEqual(t1.parentNcbiId, None)
        self.assertEqual(t1.speciesNcbiId, None)
        self.assertEqual(t1.genusNcbiId, 1000)

        t2.update_from_ncbi_data(data['2000'], data)
        self.db_session.commit()
        self.db_session.refresh(t2)

        self.assertEqual(t2.parentNcbiId, 1500)
        self.assertEqual(t2.speciesNcbiId, t2.ncbiId)
        self.assertEqual(t2.genusNcbiId, t1.ncbiId)

        t3.update_from_ncbi_data(data['3000'], data)
        self.db_session.commit()
        self.db_session.refresh(t3)

        self.assertEqual(t3.parentNcbiId, t2.ncbiId)
        self.assertEqual(t3.speciesNcbiId, t2.ncbiId)
        self.assertEqual(t3.genusNcbiId, t1.ncbiId)

    def test_generate_searchable_name(self):
        self.assertEqual(Taxon.generate_searchable_name('Roseburia intestinalis L1-82'), 'roseburia intestinalis l1-82')
        self.assertEqual(Taxon.generate_searchable_name('[Clostridioides] difficile'), 'clostridioides difficile')
        self.assertEqual(Taxon.generate_searchable_name("'Acacia arabica' phytoplasma"), 'acacia arabica phytoplasma')

if __name__ == '__main__':
    unittest.main()
