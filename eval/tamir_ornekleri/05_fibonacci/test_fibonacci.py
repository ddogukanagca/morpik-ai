import unittest

from dizi import fibonacci


class Gorunen(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(fibonacci(5), [0, 1, 1, 2, 3])
