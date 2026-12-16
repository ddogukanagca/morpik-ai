"""Dosyayı türüne göre okuyup kesitlere böler. Ekranı bilmez: yol alır, kesit listesi döndürür.

Desteklenen: .pdf, .docx, .txt, .md ve kod dosyaları (ayarlar.KOD_UZANTILARI).
Hatalar DosyaHatasi olarak, kullanıcıya gösterilebilecek Türkçe mesajla gelir.
"""
import hashlib
import zipfile
from pathlib import Path

import ayarlar
from core.dosya import parcalama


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
        else:
            tur = "kod" if uzanti in ayarlar.KOD_UZANTILARI else "metin"
            metin = _metni_coz(yol.read_bytes())
            _boyut_denetle(yol, len(metin))
            kesitler = parcalama.metin_kesitleri(metin, yol.name, tur)
    except OSError as e:     # başka program kilitlemiş, izin yok vb.
        raise DosyaHatasi(f"{yol.name} açılamadı ({type(e).__name__}). Başka bir programda açık olabilir.")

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
        raise DosyaHatasi("PDF okumak için 'pypdf' paketi gerekli: py -m pip install pypdf")
    try:
        okuyucu = PdfReader(str(yol))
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
        with zipfile.ZipFile(yol) as z:      # .docx aslında sıkıştırılmış bir klasördür
            if sum(i.file_size for i in z.infolist()) > ayarlar.MAKS_ACIK_MB * 1024 * 1024:
                raise DosyaHatasi(f"{yol.name} açıldığında çok büyük, eklenmedi.")
        belge = Document(str(yol))
        paragraflar = [p.text for p in belge.paragraphs]
        for tablo in belge.tables:           # tablo hücrelerindeki yazı da aranabilsin
            for satir in tablo.rows:
                hucreler = [h.text.strip() for h in satir.cells if h.text.strip()]
                if hucreler:
                    paragraflar.append(" | ".join(hucreler))
    except DosyaHatasi:
        raise
    except Exception as e:
        raise DosyaHatasi(f"{yol.name} okunamadı ({type(e).__name__}).")
    paragraflar = [p for p in paragraflar if p.strip()]   # numaralar boş olmayan paragrafları sayar
    _boyut_denetle(yol, sum(len(p) for p in paragraflar))
    return parcalama.paragraf_kesitleri(paragraflar, yol.name)
