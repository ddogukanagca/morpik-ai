import unittest

from siparis import odenecek


class Gorunen(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(odenecek({"canta": 1}, "OKUL20"), 472)
