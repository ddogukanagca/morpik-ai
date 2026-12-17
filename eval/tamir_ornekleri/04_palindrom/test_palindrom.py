import unittest

from metin import palindrom_mu


class Gorunen(unittest.TestCase):
    def test_davranis(self):
        self.assertTrue(palindrom_mu("Ey Edip Adanada pide ye"))
