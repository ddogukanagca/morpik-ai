import unittest
from types import SimpleNamespace

from google.genai import errors

from core.model.gemini_saglayici import GeminiSaglayici
from core.model.saglayici import Mesaj, SaglayiciHatasi


def hata(kod):
    return errors.APIError(kod, {"error": {"message": "test"}})


def parca(metin):
    return SimpleNamespace(text=metin, usage_metadata=None)


class SahteModeller:
    """Sırayla verilen senaryoları uygular: Exception ise fırlatır, liste ise parça üretir."""
    def __init__(self, *senaryolar):
        self.senaryolar, self.cagri = list(senaryolar), 0

    def generate_content_stream(self, **kw):
        s = self.senaryolar[self.cagri]
        self.cagri += 1
        if isinstance(s, Exception):
            raise s
        return iter(s)


def kur(*senaryolar):
    g = GeminiSaglayici(api_anahtari="sahte", bekleme=(0, 0))
    g._istemci = SimpleNamespace(models=SahteModeller(*senaryolar))
    return g


def calistir(g):
    return "".join(p.metin for p in g.yanit_akisi([Mesaj("user", "x")]))


class YenidenDenemeTesti(unittest.TestCase):
    def test_yogunluk_gecince_cevap_gelir(self):
        g = kur(hata(503), hata(503), [parca("selam")])
        self.assertEqual(calistir(g), "selam")
        self.assertEqual(g._istemci.models.cagri, 3)

    def test_hep_yogunsa_anlasilir_hata(self):
        g = kur(hata(503), hata(503), hata(503))
        with self.assertRaises(SaglayiciHatasi) as c:
            calistir(g)
        self.assertIn("yoğun", str(c.exception))
        self.assertEqual(g._istemci.models.cagri, 3)

    def test_kota_hatasi_yeniden_denenmez(self):
        g = kur(hata(429), [parca("asla gelmez")])
        with self.assertRaises(SaglayiciHatasi) as c:
            calistir(g)
        self.assertTrue(c.exception.kota_doldu)
        self.assertEqual(g._istemci.models.cagri, 1)

    def test_gecersiz_anahtar_yeniden_denenmez(self):
        g = kur(hata(403), [parca("x")])
        with self.assertRaises(SaglayiciHatasi):
            calistir(g)
        self.assertEqual(g._istemci.models.cagri, 1)


if __name__ == "__main__":
    unittest.main()
