import unittest

from sayac import say


class Gorunen(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(say("Elma, elma armut."), {"elma": 2, "armut": 1})
