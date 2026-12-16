"""Resimden ve taranmış PDF'ten yazı okuma (OCR). Ekranı bilmez.

OCR = resimdeki harfleri tanıyıp yazıya çevirme. Windows'un içindeki okuyucu kullanılır (ocr.ps1).
PDF sayfaları önce resme çevrilir (PySide6 içindeki QtPdf). Geçici resimler iş bitince silinir.
"""
import json
import subprocess
import tempfile
import threading
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage, QImageReader, QPainter
from PySide6.QtPdf import QPdfDocument

import ayarlar

BETIK = Path(__file__).with_name("ocr.ps1")
# QtPdf'in altındaki PDFium aynı anda iki iş parçacığından kullanılamaz (klasör okuma + elle ekleme).
_PDF_KILIDI = threading.Lock()


class OcrHatasi(Exception):
    """Okuyucu çalıştırılamadı (dosyanın suçu değil)."""


def _tani(resim_yollari, klasor):
    """Resimlerin yazılarını aynı sırada döndürür."""
    if not resim_yollari:
        return []
    liste = Path(klasor) / "liste.txt"
    liste.write_text("\n".join(map(str, resim_yollari)), encoding="utf-8")
    komut = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned",
             "-File", str(BETIK), "-Liste", str(liste), "-Dil", ayarlar.OCR_DILI]
    try:
        sonuc = subprocess.run(komut, capture_output=True, timeout=ayarlar.OCR_ZAMAN_ASIMI_SN,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        satirlar = sonuc.stdout.decode("utf-8", errors="replace").split("\n")
        metinler = [json.loads(s) for s in satirlar if s.strip()]
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        raise OcrHatasi(f"resimden yazı okunamadı ({type(e).__name__}).")
    if sonuc.returncode != 0 or len(metinler) != len(resim_yollari):
        raise OcrHatasi("Windows yazı okuyucusu çalışmadı (Türkçe OCR dil paketi kurulu mu? "
                        "ZIP ile indirdiysen README'deki 'Engellemeyi kaldır' adımına bak).")
    return metinler


def _hazirla(resim, hedef):
    """Resmi okuyucunun sevdiği hale getirir: çok büyükse küçültür, saydam zemini beyaz yapar."""
    sinir = ayarlar.OCR_EN_FAZLA_KENAR
    if max(resim.width(), resim.height()) > sinir:
        resim = resim.scaled(sinir, sinir, aspectMode=Qt.KeepAspectRatio, mode=Qt.SmoothTransformation)
    beyaz = QImage(resim.size(), QImage.Format_RGB32)
    beyaz.fill(QColor("white"))
    boyaci = QPainter(beyaz)
    boyaci.drawImage(0, 0, resim)
    boyaci.end()
    if not beyaz.save(str(hedef), "PNG"):
        raise OcrHatasi("geçici resim yazılamadı.")
    return hedef


def resim(yol):
    """Bir resim dosyasındaki yazı ("" olabilir)."""
    okuyucu = QImageReader(str(yol))
    okuyucu.setAutoTransform(True)          # telefon fotoğrafı yan duruyorsa düzelt
    goruntu = okuyucu.read()
    if goruntu.isNull():
        return ""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as klasor:
        return _tani([_hazirla(goruntu, Path(klasor) / "resim.png")], klasor)[0]


def pdf_sayfalari(yol):
    """PDF'in sayfalarını resme çevirip okur: [1. sayfanın yazısı, 2. ...]."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as klasor:
        with _PDF_KILIDI:          # yalnız resme çevirme sırayla; yazı tanıma (uzun iş) beklemez
            yollar = _sayfalari_ciz(yol, klasor)
        return _tani(yollar, klasor)


def _sayfalari_ciz(yol, klasor):
    belge = QPdfDocument()
    if belge.load(str(yol)) != QPdfDocument.Error.None_:
        return []
    try:
        yollar = []
        for no in range(min(belge.pageCount(), ayarlar.OCR_EN_FAZLA_SAYFA)):
            nokta = belge.pagePointSize(no)
            oran = ayarlar.OCR_EN_FAZLA_KENAR / max(nokta.width(), nokta.height(), 1)
            goruntu = belge.render(no, QSize(int(nokta.width() * oran), int(nokta.height() * oran)))
            if goruntu.isNull():
                goruntu = QImage(10, 10, QImage.Format_RGB32)     # sıra bozulmasın
                goruntu.fill(QColor("white"))
            yollar.append(_hazirla(goruntu, Path(klasor) / f"{no:03}.png"))
        return yollar
    finally:
        belge.close()
