import tempfile
import unittest
from pathlib import Path

from core.dosya import dosya_okuyucu
from core.dosya.dosya_okuyucu import DosyaHatasi
from core.dosya.parcalama import etiket

try:
    import pypdf  # noqa: F401
    PDF_VAR = True
except ImportError:
    PDF_VAR = False

try:
    import docx  # noqa: F401
    DOCX_VAR = True
except ImportError:
    DOCX_VAR = False


def pdf_uret(sayfalar):
    """Her sayfası verilen metni içeren küçük bir PDF üretir (test için, kütüphanesiz).
    Metin yalnızca ASCII olmalı (standart Helvetica yazı tipi)."""
    nesneler = []   # her biri bir nesnenin gövdesi (bytes)
    sayfa_no = [3 + 2 * i for i in range(len(sayfalar))]       # sayfa nesnelerinin numaraları
    nesneler.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kidler = " ".join(f"{n} 0 R" for n in sayfa_no)
    nesneler.append(f"<< /Type /Pages /Kids [{kidler}] /Count {len(sayfalar)} >>".encode())
    for i, metin in enumerate(sayfalar):
        icerik_no = sayfa_no[i] + 1
        nesneler.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> "
            f"/Contents {icerik_no} 0 R >>".encode())
        akis = "BT /F1 12 Tf 50 750 Td " + " ".join(
            f"({satir}) Tj 0 -16 Td" for satir in metin.split("\n") if satir) + " ET"
        nesneler.append(f"<< /Length {len(akis)} >>\nstream\n{akis}\nendstream".encode())
    cikti = bytearray(b"%PDF-1.4\n")
    konumlar = []
    for no, govde in enumerate(nesneler, start=1):
        konumlar.append(len(cikti))
        cikti += f"{no} 0 obj\n".encode() + govde + b"\nendobj\n"
    xref = len(cikti)
    cikti += f"xref\n0 {len(nesneler) + 1}\n0000000000 65535 f \n".encode()
    for k in konumlar:
        cikti += f"{k:010d} 00000 n \n".encode()
    cikti += (f"trailer\n<< /Size {len(nesneler) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF").encode()
    return bytes(cikti)


@unittest.skipUnless(PDF_VAR, "pypdf kurulu değil")
class PdfTesti(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.klasor = Path(self.k.name)

    def tearDown(self):
        self.k.cleanup()

    def test_sayfa_numaralari_dogru(self):
        yol = self.klasor / "ders.pdf"
        yol.write_bytes(pdf_uret(["deadlock birinci sayfada", "semafor ikinci sayfada", "thread ucuncu sayfada"]))
        kesitler = dosya_okuyucu.dosyayi_oku(yol)
        self.assertEqual([k.sayfa for k in kesitler], [1, 2, 3])
        self.assertIn("deadlock", kesitler[0].metin)
        self.assertIn("semafor", kesitler[1].metin)
        self.assertEqual(etiket(kesitler[2]), "ders.pdf · Sayfa 3")
        self.assertTrue(all(k.tur == "pdf" for k in kesitler))

    def test_bos_sayfa_atlanir_numara_korunur(self):
        yol = self.klasor / "bosluklu.pdf"
        yol.write_bytes(pdf_uret(["ilk", "", "son"]))
        self.assertEqual([k.sayfa for k in dosya_okuyucu.dosyayi_oku(yol)], [1, 3])

    def test_hic_metin_yoksa_anlasilir_hata(self):
        yol = self.klasor / "taranmis.pdf"
        yol.write_bytes(pdf_uret(["", ""]))
        with self.assertRaises(DosyaHatasi) as c:
            dosya_okuyucu.dosyayi_oku(yol)
        self.assertIn("okunabilir yazı", str(c.exception))

    def test_bozuk_pdf_cokmez(self):
        yol = self.klasor / "bozuk.pdf"
        yol.write_bytes(b"bu bir pdf degil")
        with self.assertRaises(DosyaHatasi):
            dosya_okuyucu.dosyayi_oku(yol)

    def test_uzun_sayfa_ayni_sayfa_numarasiyla_bolunur(self):
        yol = self.klasor / "uzun.pdf"
        satirlar = "\n".join(f"satir {i} " + "kelime " * 12 for i in range(40))
        yol.write_bytes(pdf_uret([satirlar]))
        kesitler = dosya_okuyucu.dosyayi_oku(yol)
        self.assertGreater(len(kesitler), 1)
        self.assertTrue(all(k.sayfa == 1 for k in kesitler))


@unittest.skipUnless(DOCX_VAR, "python-docx kurulu değil")
class DocxTesti(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.yol = Path(self.k.name) / "rapor.docx"

    def tearDown(self):
        self.k.cleanup()

    def test_paragraflar_ve_tablo_okunur(self):
        from docx import Document
        d = Document()
        d.add_paragraph("Birinci paragraf: Şişli'de güzel bir gün.")
        d.add_paragraph("")                       # boş paragraf sayılmaz
        d.add_paragraph("İkinci paragraf.")
        t = d.add_table(rows=1, cols=2)
        t.rows[0].cells[0].text = "ad"
        t.rows[0].cells[1].text = "değer"
        d.save(self.yol)
        kesitler = dosya_okuyucu.dosyayi_oku(self.yol)
        metin = "\n".join(k.metin for k in kesitler)
        self.assertIn("Şişli'de güzel", metin)      # Türkçe karakterler bozulmadı
        self.assertIn("ad | değer", metin)          # tablo da okundu
        self.assertEqual((kesitler[0].bas, kesitler[0].bit), (1, 3))   # boş paragraf atlandı: 3 paragraf
        self.assertEqual(etiket(kesitler[0]), "rapor.docx · Paragraf 1-3")

    def test_bos_belge(self):
        from docx import Document
        Document().save(self.yol)
        with self.assertRaises(DosyaHatasi):
            dosya_okuyucu.dosyayi_oku(self.yol)

    def test_bozuk_docx_cokmez(self):
        self.yol.write_bytes(b"zip degil")
        with self.assertRaises(DosyaHatasi):
            dosya_okuyucu.dosyayi_oku(self.yol)


if __name__ == "__main__":
    unittest.main()
