"""Bir dosyayı okuyup çalışma alanına ekler. Ekranı bilmez: veritabanı ve yol alır, sonuç döndürür."""
from dataclasses import dataclass
from pathlib import Path

from core import dosya_okuyucu


@dataclass
class EklemeSonucu:
    ad: str
    yeni: bool          # False: aynı içerik bu alanda zaten vardı
    kesit_sayisi: int


def dosya_ekle(depo, alan_id, yol):
    """Dosyayı okur, kesitler ve kaydeder. Okunamazsa DosyaHatasi fırlatır."""
    yol = Path(yol)
    kesitler = dosya_okuyucu.dosyayi_oku(yol)
    ozet = dosya_okuyucu.ozet_hesapla(yol)
    tur = kesitler[0].tur
    _, yeni = depo.dosya_ekle(alan_id, yol.name, tur, yol.stat().st_size, ozet, kesitler)
    return EklemeSonucu(yol.name, yeni, len(kesitler))


def mesaj(sonuc):
    """Kullanıcıya gösterilecek kısa durum yazısı."""
    if not sonuc.yeni:
        return f"{sonuc.ad} zaten ekli."
    return f"{sonuc.ad} eklendi ({sonuc.kesit_sayisi} parça)."
