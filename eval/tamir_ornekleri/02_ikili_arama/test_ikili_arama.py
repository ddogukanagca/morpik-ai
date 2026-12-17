import unittest

from arama import ikili_ara


class Gorunen(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(ikili_ara([1, 3, 5, 7], 7), 3)
        self.assertEqual(ikili_ara([1, 3, 5, 7], 1), 0)
