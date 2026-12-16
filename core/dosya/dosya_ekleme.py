"""Bir dosyayı okuyup çalışma alanına ekler. Ekranı bilmez: veritabanı ve yol alır, sonuç döndürür."""
from dataclasses import dataclass
from pathlib import Path

from core.dosya import dosya_okuyucu


@dataclass
class EklemeSonucu:
    ad: str
    yeni: bool          # False: aynı içerik bu alanda zaten vardı
    kesit_sayisi: int


def dosya_ekle(depo, alan_id, yol):
    """Dosyayı okur, kesitler ve kaydeder. Okunamazsa DosyaHatasi fırlatır."""
    yol = Path(yol)
    kesitler = dosya_okuyucu.dosyayi_oku(yol)
    try:
        ozet, boyut = dosya_okuyucu.ozet_hesapla(yol), yol.stat().st_size
    except OSError as e:     # okuduktan hemen sonra silindi ya da kilitlendi
        raise dosya_okuyucu.DosyaHatasi(f"{yol.name} açılamadı ({type(e).__name__}).")
    _, yeni = depo.dosya_ekle(alan_id, yol.name, kesitler[0].tur, boyut, ozet, kesitler)
    return EklemeSonucu(yol.name, yeni, len(kesitler))


def mesaj(sonuc):
    """Kullanıcıya gösterilecek kısa durum yazısı."""
    if not sonuc.yeni:
        return f"{sonuc.ad} zaten ekli."
    return f"{sonuc.ad} eklendi ({sonuc.kesit_sayisi} parça)."
