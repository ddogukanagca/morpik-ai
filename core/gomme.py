"""Gömme (embedding) sözleşmesi ve vektör işlemleri. Ekranı ve ağı bilmez.

GÖMME NEDİR? Bir metni, anlamını temsil eden bir sayı listesine (vektör) çeviririz. Anlamca yakın
metinlerin vektörleri birbirine yakın olur: "işlemler birbirini bekliyor" ile "deadlock oluştu"
kelime olarak hiç ortak değil ama vektörleri yakındır. Yakınlığı "kosinüs benzerliği" ile ölçeriz.
Vektörleri uzunluğu 1 olacak şekilde ayarlarsak (normalleştirme) kosinüs benzerliği sade bir
çarpımlar toplamına (nokta çarpımı) iner.
"""
import math
from array import array


class GommeHatasi(Exception):
    def __init__(self, mesaj, kota_doldu=False):
        super().__init__(mesaj)
        self.kota_doldu = kota_doldu


class GommeSaglayici:
    """Her gömme sağlayıcısının uyması gereken sözleşme (sohbet sağlayıcısındaki gibi)."""
    ad = "taslak"
    model = ""
    boyut = None      # vektör uzunluğu; None = denetlenmez

    def gom(self, metinler, gorev="belge"):
        """metinler listesi -> vektör listesi (aynı sırada).
        gorev: "belge" (aranacak parçalar) ya da "sorgu" (kullanıcının sorusu). Bazı modeller ikisini
        farklı gömer ve doğru işaretlemek sonuçları iyileştirir."""
        raise NotImplementedError


def normallestir(vektor):
    """Vektörü uzunluğu 1 olacak şekilde ölçekler. Sıfır vektörde olduğu gibi döner."""
    uzunluk = math.sqrt(sum(x * x for x in vektor))
    return [x / uzunluk for x in vektor] if uzunluk else list(vektor)


def nokta_carpimi(a, b):
    """İki normalleştirilmiş vektörün nokta çarpımı = kosinüs benzerliği (-1 ile 1; 1 = aynı yön)."""
    return sum(x * y for x, y in zip(a, b, strict=True))   # boyutlar farklıysa sessizce kırpma


def baytlara(vektor):
    """Vektörü veritabanında saklamak için 4 baytlık ondalık sayılar dizisine çevirir."""
    return array("f", vektor).tobytes()


def vektore(bayt):
    a = array("f")
    a.frombytes(bayt)
    return a.tolist()
