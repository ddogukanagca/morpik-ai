"""Dosyayı türüne göre okuyup kesitlere böler. Ekranı bilmez: yol alır, kesit listesi döndürür.

Desteklenen: .pdf, .docx, .pptx, .txt, .md ve kod dosyaları (ayarlar.KOD_UZANTILARI).
Hatalar DosyaHatasi olarak, kullanıcıya gösterilebilecek Türkçe mesajla gelir.
"""
import hashlib
import logging
import posixpath
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import ayarlar
from core.dosya import ocr, parcalama

logging.getLogger("pypdf").setLevel(logging.CRITICAL)   # bozuk PDF uyarıları terminali doldurmasın


class DosyaHatasi(Exception):
    """Dosya okunamadı. Mesajı kullanıcıya olduğu gibi gösterilebilir.
    gecici: sorun dosyanın kendisinde değil (kilitli, eksik paket); sonra yeniden denenmeli."""

    def __init__(self, mesaj, gecici=False):
        super().__init__(mesaj)
        self.gecici = gecici


RESIM_UZANTILARI = {".jpg", ".jpeg", ".png", ".bmp"}


def desteklenen_uzantilar():
    return {".pdf", ".docx", ".pptx"} | RESIM_UZANTILARI | ayarlar.METIN_UZANTILARI | ayarlar.KOD_UZANTILARI


def ozet_hesapla(yol):
    """Dosya içeriğinin parmak izi (sha256). Aynı dosya iki kez eklenmesin diye kullanılır."""
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def _metni_coz(ham):
    """Türkçe dosyalar bazen UTF-8 değil Windows-1254'tür; sırayla dener."""
    if ham.startswith((b"\xff\xfe", b"\xfe\xff")):    # Not Defteri'nin "Unicode" kaydı (UTF-16)
        return ham.decode("utf-16", errors="replace")
    for kodlama in ("utf-8-sig", "cp1254"):
        try:
            return ham.decode(kodlama)
        except UnicodeDecodeError:
            continue
    return ham.decode("latin-1", errors="replace")


def dosyayi_oku(yol):
    """Dosyayı okuyup Kesit listesi döndürür."""
    yol = Path(yol)
    if yol.is_dir():
        raise DosyaHatasi(f"{yol.name} bir klasör. İçindeki dosyaları seçip ekle.")
    if not yol.is_file():
        raise DosyaHatasi(f"Dosya bulunamadı: {yol.name}")
    uzanti = yol.suffix.lower()
    if uzanti not in desteklenen_uzantilar():
        raise DosyaHatasi(
            f"'{uzanti or yol.name}' türü desteklenmiyor. Desteklenenler: PDF, Word (.docx), "
            "metin/markdown ve kod dosyaları.")
    try:
        if yol.stat().st_size > ayarlar.MAKS_DOSYA_MB * 1024 * 1024:
            raise DosyaHatasi(f"{yol.name} çok büyük (en fazla {ayarlar.MAKS_DOSYA_MB} MB).")
        if uzanti == ".pdf":
            kesitler = _pdf_oku(yol)
        elif uzanti == ".docx":
            kesitler = _docx_oku(yol)
        elif uzanti in RESIM_UZANTILARI:
            kesitler = _resim_oku(yol)
        elif uzanti == ".pptx":
            kesitler = _pptx_oku(yol)
        else:
            tur = "kod" if uzanti in ayarlar.KOD_UZANTILARI else "metin"
            metin = _metni_coz(yol.read_bytes())
            _boyut_denetle(yol, len(metin))
            kesitler = parcalama.metin_kesitleri(metin, yol.name, tur)
    except OSError as e:     # başka program kilitlemiş, izin yok vb.
        raise DosyaHatasi(f"{yol.name} açılamadı ({type(e).__name__}). Başka bir programda açık olabilir.",
                          gecici=True)

    if not kesitler:
        raise DosyaHatasi(f"{yol.name} içinde okunabilir metin bulunamadı.")
    return kesitler


def _boyut_denetle(yol, karakter):
    """Küçük görünen bir dosya açılınca dev bir metne dönüşebilir; belleği doldurmasın."""
    if karakter > ayarlar.MAKS_METIN_KARAKTER:
        raise DosyaHatasi(f"{yol.name} içindeki yazı çok uzun; bölerek ekle.")


def _pdf_oku(yol):
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError:
        raise DosyaHatasi("PDF okumak için 'pypdf' paketi gerekli: py -m pip install pypdf", gecici=True)
    try:
        # "with": okuma bitince dosya hemen serbest kalsın (Windows'ta açık dosya taşınamaz/silinemez).
        with open(yol, "rb") as dosya:
            okuyucu = PdfReader(dosya)
            # Bazı PDF'ler yalnız kopyalamaya karşı "şifreli"dir ve boş parolayla açılır.
            if okuyucu.is_encrypted and not okuyucu.decrypt(""):
                raise DosyaHatasi(f"{yol.name} şifreli, okunamıyor.")
            sayfalar, toplam = [], 0
            for s in okuyucu.pages:
                sayfalar.append(s.extract_text() or "")
                toplam += len(sayfalar[-1])
                _boyut_denetle(yol, toplam)
    except DosyaHatasi:
        raise
    except OSError as e:
        raise DosyaHatasi(f"{yol.name} açılamadı ({type(e).__name__}).", gecici=True)
    except (PdfReadError, Exception) as e:
        # DependencyError: şifreli PDF için ek paket eksik. Dosyanın suçu değil, kalıcı hata sayılmaz.
        raise DosyaHatasi(f"{yol.name} okunamadı ({type(e).__name__}).",
                          gecici=type(e).__name__ == "DependencyError")
    if sum(len(s.strip()) for s in sayfalar) < ayarlar.OCR_METINSIZ_ESIGI * len(sayfalar):
        # Taranmış PDF: sayfalar aslında resim. Resimden okunur; hangisi daha doluysa o kalır.
        okunan = _ocr(yol, ocr.pdf_sayfalari)
        sayfalar = [max(eski, yeni, key=lambda s: len(s.strip()))
                    for eski, yeni in zip(sayfalar, okunan + [""] * len(sayfalar))]
    if not any(s.strip() for s in sayfalar):
        raise DosyaHatasi(f"{yol.name} içinde okunabilir yazı bulunamadı.")
    return parcalama.sayfa_kesitleri(sayfalar, yol.name)


def _ocr(yol, okuyucu):
    try:
        return okuyucu(yol)
    except ocr.OcrHatasi as e:
        raise DosyaHatasi(f"{yol.name}: {e}", gecici=True)


def _resim_oku(yol):
    metin = _ocr(yol, ocr.resim)
    if len(metin.strip()) < ayarlar.OCR_METINSIZ_ESIGI // 2:
        raise DosyaHatasi(f"{yol.name} içinde okunabilir yazı bulunamadı.")
    kesitler = parcalama.metin_kesitleri(metin, yol.name, "resim")
    for k in kesitler:
        k.bas = k.bit = None          # resimde "satır numarası" anlamsız: kartta yalnız ad yazsın
    return kesitler


_SLAYT = re.compile(r"ppt/slides/slide(\d+)\.xml")
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _slayt_sirasi(z):
    """Slaytların SUNUMDAKİ sırası ([zip içindeki yollar]). Slaytlar sürüklenip yeri değiştiyse dosya adı
    (slide15.xml) sırayı vermez. Okunamazsa None: çağıran dosya adındaki numaraya döner."""
    try:
        hedefler = {r.get("Id"): r.get("Target") for r in ElementTree.fromstring(z.read("ppt/_rels/presentation.xml.rels"))}
        adlar = set(z.namelist())
        sirali = []
        for s in ElementTree.fromstring(z.read("ppt/presentation.xml")).iter(f"{_P}sldId"):
            hedef = (hedefler.get(s.get(f"{_R}id")) or "").replace("\\", "/")
            yol = posixpath.normpath(hedef[1:] if hedef.startswith("/") else posixpath.join("ppt", hedef))
            if _SLAYT.fullmatch(yol) and yol in adlar:
                sirali.append(yol)
        return sirali[:ayarlar.MAKS_SLAYT] or None
    except Exception:
        return None


def _pptx_oku(yol):
    """PowerPoint aslında sıkıştırılmış XML dosyalarıdır; her slayttaki yazılar okunur (ek paket gerekmez)."""
    try:
        with zipfile.ZipFile(yol) as z:
            if sum(i.file_size for i in z.infolist()) > ayarlar.MAKS_ACIK_MB * 1024 * 1024:
                raise DosyaHatasi(f"{yol.name} açıldığında çok büyük, eklenmedi.")
            sirali = _slayt_sirasi(z)
            if sirali:         # sunumdaki gerçek sıra: "Slayt 3" ekranda üçüncü slayttır
                slaytlar = {n: ad for n, ad in enumerate(sirali, start=1)}
            else:
                slaytlar = {int(m.group(1)): ad for ad in z.namelist() if (m := _SLAYT.fullmatch(ad))}
            # Numara uydurma dev bir değer olsa da bellek dolmasın.
            sayfalar = [""] * max((n for n in slaytlar if 0 < n <= ayarlar.MAKS_SLAYT), default=0)
            toplam = 0
            for no, ad in sorted(slaytlar.items()):
                if not 0 < no <= len(sayfalar):
                    continue
                kok = ElementTree.fromstring(z.read(ad))
                satirlar = ["".join((e.text or "") if e.tag == f"{_A}t" else " "          # satır sonu: kelimeler yapışmasın
                                    for e in p.iter() if e.tag in (f"{_A}t", f"{_A}br", f"{_A}tab"))
                            for p in kok.iter(f"{_A}p")]
                sayfalar[no - 1] = "\n".join(s for s in satirlar if s.strip())
                toplam += len(sayfalar[no - 1])
                _boyut_denetle(yol, toplam)
    except DosyaHatasi:
        raise
    except OSError as e:            # başka program kilitlemiş olabilir: dosya bozuk sayılmaz, sonra denenir
        raise DosyaHatasi(f"{yol.name} şu an açılamadı ({type(e).__name__}); sonra tekrar denenecek.",
                          gecici=True)
    except Exception as e:
        raise DosyaHatasi(f"{yol.name} okunamadı ({type(e).__name__}).")
    _boyut_denetle(yol, sum(len(s) for s in sayfalar))
    kesitler = parcalama.sayfa_kesitleri(sayfalar, yol.name)
    for k in kesitler:
        k.tur = "pptx"
    return kesitler


def _docx_oku(yol):
    try:
        from docx import Document
    except ImportError:
        raise DosyaHatasi("Word okumak için 'python-docx' paketi gerekli: py -m pip install python-docx",
                          gecici=True)
    try:
        with zipfile.ZipFile(yol) as z:      # .docx aslında sıkıştırılmış bir klasördür
            if sum(i.file_size for i in z.infolist()) > ayarlar.MAKS_ACIK_MB * 1024 * 1024:
                raise DosyaHatasi(f"{yol.name} açıldığında çok büyük, eklenmedi.")
        belge = Document(str(yol))
        paragraflar = [p.text for p in belge.paragraphs]
        for tablo in belge.tables:           # tablo hücrelerindeki yazı da aranabilsin
            gorulen = {}                       # birleştirilmiş hücre (yatay ya da dikey) bütün tabloda bir kez alınır
            for satir in tablo.rows:
                hucreler = []
                for h in satir.cells:
                    if id(h._tc) in gorulen:
                        continue
                    gorulen[id(h._tc)] = h._tc        # nesne tutulur: kimlik numarası başkasına geçmesin
                    if h.text.strip():
                        hucreler.append(h.text.strip())
                if hucreler:
                    paragraflar.append(" | ".join(hucreler))
    except DosyaHatasi:
        raise
    except OSError as e:
        raise DosyaHatasi(f"{yol.name} şu an açılamadı ({type(e).__name__}); sonra tekrar denenecek.",
                          gecici=True)
    except Exception as e:
        raise DosyaHatasi(f"{yol.name} okunamadı ({type(e).__name__}).")
    paragraflar = [p for p in paragraflar if p.strip()]   # numaralar boş olmayan paragrafları sayar
    _boyut_denetle(yol, sum(len(p) for p in paragraflar))
    return parcalama.paragraf_kesitleri(paragraflar, yol.name)
