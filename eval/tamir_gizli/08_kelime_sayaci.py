import unittest

from sayac import say


class Gizli(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(say("a a a"), {"a": 3})
        self.assertEqual(say("Su! SU? su"), {"su": 3})
