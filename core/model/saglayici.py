"""Sağlayıcı arayüzü: "bir yapay zeka modeliyle nasıl konuşulur" sözleşmesi.

Yerel model (Ollama) bu sözleşmeye uyacak. Böylece sohbet kodu hangi modelin
arkada çalıştığını bilmek zorunda kalmaz (sağlayıcı değiştirmek tek satırlık iş olur).
Ekranı bilmez.
"""
from dataclasses import dataclass, field


@dataclass
class AracCagrisi:
    """Modelin "şu aracı şu girdiyle çalıştır" isteği."""
    ad: str
    girdi: dict = field(default_factory=dict)


@dataclass
class Mesaj:
    rol: str     # "user" (kullanıcı), "model" (yapay zeka) ya da "arac" (bir aracın sonucu)
    metin: str
    cagrilar: tuple = ()     # model mesajında: istenen araçlar (AracCagrisi)
    arac_adi: str = ""       # "arac" mesajında: hangi aracın sonucu


@dataclass
class Kullanim:
    """Bir model çağrısının ne kadar 'token' harcadığı. Token = modelin saydığı metin parçası
    (kabaca bir kelimenin bir parçası). Kota ve maliyet token ile ölçülür."""
    giris_token: int = 0
    cikis_token: int = 0


@dataclass
class Parca:
    """Akıştan gelen bir parça. Model cevabı birden fazla parça halinde gönderir."""
    metin: str = ""
    kullanim: Kullanim | None = None   # genelde yalnız son parçada dolu gelir
    cagrilar: tuple = ()               # bu parçada gelen araç istekleri (AracCagrisi)


class SaglayiciHatasi(Exception):
    """Sağlayıcıdan gelen hataların hepsi buna çevrilir; ekran anlaşılır mesaj gösterebilir."""

    def __init__(self, mesaj, kota_doldu=False):
        super().__init__(mesaj)
        self.kota_doldu = kota_doldu


class SohbetSaglayici:
    """Her sağlayıcının uyması gereken sözleşme."""

    ad = "taslak"
    model = ""

    def hazir(self):
        """Model şu an cevap verebilir durumda mı? Yoklaması olmayan sağlayıcılar hep hazır sayılır."""
        return True

    def yanit_akisi(self, mesajlar, sistem_talimati="", araclar=None):
        """Mesaj listesini alır, cevabı parça parça (Parca) üretir.

        araclar: modelin isteyebileceği fonksiyonların tanımları (kod tamiri ajanı verir).
        Model araç isterse parçaların `cagrilar` alanı dolu gelir; aracı ÇALIŞTIRMAK çağıranın işidir.
        """
        raise NotImplementedError
