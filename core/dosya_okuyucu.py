"""Dosyayı türüne göre okuyup kesitlere böler. Ekranı bilmez: yol alır, kesit listesi döndürür.

Desteklenen: .pdf, .docx, .txt, .md ve kod dosyaları (ayarlar.KOD_UZANTILARI).
Hatalar DosyaHatasi olarak, kullanıcıya gösterilebilecek Türkçe mesajla gelir.
"""
import hashlib
from pathlib import Path

import ayarlar
from core import parcalama


class DosyaHatasi(Exception):
    """Dosya okunamadı. Mesajı kullanıcıya olduğu gibi gösterilebilir."""


def desteklenen_uzantilar():
    return {".pdf", ".docx"} | ayarlar.METIN_UZANTILARI | ayarlar.KOD_UZANTILARI


def ozet_hesapla(yol):
    """Dosya içeriğinin parmak izi (sha256). Aynı dosya iki kez eklenmesin diye kullanılır."""
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def _metni_coz(ham):
    """Türkçe dosyalar bazen UTF-8 değil Windows-1254'tür; sırayla dener."""
    for kodlama in ("utf-8-sig", "cp1254"):
        try:
            return ham.decode(kodlama)
        except UnicodeDecodeError:
            continue
    return ham.decode("latin-1", errors="replace")


def dosyayi_oku(yol):
    """Dosyayı okuyup Kesit listesi döndürür."""
    yol = Path(yol)
    if not yol.is_file():
        raise DosyaHatasi(f"Dosya bulunamadı: {yol.name}")
    uzanti = yol.suffix.lower()
    if uzanti not in desteklenen_uzantilar():
        raise DosyaHatasi(
            f"'{uzanti or yol.name}' türü desteklenmiyor. Desteklenenler: PDF, Word (.docx), "
            "metin/markdown ve kod dosyaları.")
    if yol.stat().st_size > ayarlar.MAKS_DOSYA_MB * 1024 * 1024:
        raise DosyaHatasi(f"{yol.name} çok büyük (en fazla {ayarlar.MAKS_DOSYA_MB} MB).")

    if uzanti == ".pdf":
        kesitler = _pdf_oku(yol)
    elif uzanti == ".docx":
        kesitler = _docx_oku(yol)
    else:
        tur = "kod" if uzanti in ayarlar.KOD_UZANTILARI else "metin"
        kesitler = parcalama.metin_kesitleri(_metni_coz(yol.read_bytes()), yol.name, tur)

    if not kesitler:
        raise DosyaHatasi(f"{yol.name} içinde okunabilir metin bulunamadı.")
    return kesitler


def _pdf_oku(yol):
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError:
        raise DosyaHatasi("PDF okumak için 'pypdf' paketi gerekli: py -m pip install pypdf")
    try:
        okuyucu = PdfReader(str(yol))
        if okuyucu.is_encrypted:
            raise DosyaHatasi(f"{yol.name} şifreli, okunamıyor.")
        sayfalar = [(s.extract_text() or "") for s in okuyucu.pages]
    except DosyaHatasi:
        raise
    except (PdfReadError, Exception) as e:
        raise DosyaHatasi(f"{yol.name} okunamadı ({type(e).__name__}).")
    if not any(s.strip() for s in sayfalar):
        raise DosyaHatasi(
            f"{yol.name} içinde metin yok. Taranmış (resim) bir PDF olabilir; bu sürüm resimden yazı okumaz.")
    return parcalama.sayfa_kesitleri(sayfalar, yol.name)


def _docx_oku(yol):
    try:
        from docx import Document
    except ImportError:
        raise DosyaHatasi("Word okumak için 'python-docx' paketi gerekli: py -m pip install python-docx")
    try:
        belge = Document(str(yol))
        paragraflar = [p.text for p in belge.paragraphs]
        for tablo in belge.tables:           # tablo hücrelerindeki yazı da aranabilsin
            for satir in tablo.rows:
                hucreler = [h.text.strip() for h in satir.cells if h.text.strip()]
                if hucreler:
                    paragraflar.append(" | ".join(hucreler))
    except Exception as e:
        raise DosyaHatasi(f"{yol.name} okunamadı ({type(e).__name__}).")
    paragraflar = [p for p in paragraflar if p.strip()]   # numaralar boş olmayan paragrafları sayar
    return parcalama.paragraf_kesitleri(paragraflar, yol.name)
