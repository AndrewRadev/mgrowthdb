import tests.init  # noqa: F401

from tests.page_test import PageTest
from app.model.lib.dev import bootstrap_study


class TestLanding(PageTest):
    def test_redirecting_to_entities(self):
        p2    = self.create_project(publicId="PMGDB000002")
        s123  = self.create_study(publicId="SMGDB00000123")
        e5678 = self.create_experiment(publicId="EMGDB000005678")

        # Request study directly
        for path in ['/id/s123/', '/id/S123/', '/id/S0000123/', '/id/SMGDB00000123/']:
            response = self.client.get(path)
            self.assertEqual(response.location, '//localhost/study/SMGDB00000123/')

        # Redirect to /<id>/:
        response = self.client.get('/id/s123')
        self.assertEqual(response.location, 'http:localhost/id/s123/')

        # Respond to different namespaces
        for path in ['/id/mgdb:s123/', '/id/mgrowthdb:s123/']:
            response = self.client.get(path)
            self.assertEqual(response.location, '//localhost/study/SMGDB00000123/')

        # Find projects:
        for path in ['/id/p2/', '/id/p0002/', '/id/mgdb:P0002/', '/id/PMGDB000002/']:
            response = self.client.get(path)
            self.assertEqual(response.location, '//localhost/project/PMGDB000002/')

        # Find experiments:
        for path in ['/id/e5678/', '/id/mgrowthdb:E5678/', '/id/EMGDB000005678/']:
            response = self.client.get(path)
            self.assertEqual(response.location, '//localhost/experiment/EMGDB000005678/')


if __name__ == '__main__':
    unittest.main()
