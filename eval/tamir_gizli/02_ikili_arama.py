import unittest

from arama import ikili_ara


class Gizli(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(ikili_ara([5], 5), 0)
        self.assertEqual(ikili_ara([1, 3], 2), -1)
        self.assertEqual(ikili_ara([], 1), -1)
