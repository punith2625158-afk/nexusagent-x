import unittest
from unittest.mock import patch
from local_model import strict_json, chat

class TransportBoundsTests(unittest.TestCase):
    def test_overflowing_json_numbers(self):
        for raw in ('1e999', '-1e999', '{"score":1e999}', '[1e999]', 'NaN', 'Infinity'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    strict_json(raw)

    def test_finite_json_numbers(self):
        self.assertEqual(strict_json('{"x":1e3,"y":0.125}'), {"x":1000.0,"y":0.125})

    def test_bad_transport_parameters_fail_before_network(self):
        with patch('local_model.urllib.request.build_opener') as opener:
            for args in ({'limit':0},{'limit':-1},{'limit':1048577},{'limit':True},
                         {'timeout':0},{'timeout':float('nan')},{'timeout':float('inf')},{'timeout':301}):
                with self.subTest(args=args):
                    with self.assertRaises(ValueError):
                        chat({}, **args)
            opener.assert_not_called()
