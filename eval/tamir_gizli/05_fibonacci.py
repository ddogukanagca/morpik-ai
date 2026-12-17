import unittest

from dizi import fibonacci


class Gizli(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(fibonacci(0), [])
        self.assertEqual(fibonacci(8), [0, 1, 1, 2, 3, 5, 8, 13])
