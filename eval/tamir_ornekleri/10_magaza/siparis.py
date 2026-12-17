"""Sipariş toplamı: ürünler (KDV dahil) + kupon indirimi + kargo."""
from indirim import indirimli
from kargo import kargo_ucreti
from urunler import StokYok, stok_yeterli, urun_bul


def satir_tutari(ad, adet):
    urun = urun_bul(ad)
    ham = urun["fiyat"] * adet
    return ham + ham * urun["kdv"] / 100


def ara_toplam(sepet):
    toplam = 0
    for ad, adet in sepet.items():
        if not stok_yeterli(ad, adet):
            raise StokYok(ad)
        toplam += satir_tutari(ad, adet)
    return toplam


def odenecek(sepet, kupon=None):
    tutar = ara_toplam(sepet)
    indirimli_tutar = indirimli(tutar, kupon)
    return round(indirimli_tutar + kargo_ucreti(tutar), 2)
