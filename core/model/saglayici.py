"""Sağlayıcı arayüzü: "bir yapay zeka modeliyle nasıl konuşulur" sözleşmesi.

Gemini de, ileride Ollama da bu sözleşmeye uyar. Böylece sohbet kodu hangi modelin
arkada çalıştığını bilmek zorunda kalmaz (sağlayıcı değiştirmek tek satırlık iş olur).
Ekranı bilmez.
"""
from dataclasses import dataclass, field


@dataclass
class Mesaj:
    rol: str     # "user" (kullanıcı) ya da "model" (yapay zeka)
    metin: str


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


class SaglayiciHatasi(Exception):
    """Sağlayıcıdan gelen hataların hepsi buna çevrilir; ekran anlaşılır mesaj gösterebilir."""

    def __init__(self, mesaj, kota_doldu=False):
        super().__init__(mesaj)
        self.kota_doldu = kota_doldu


class SohbetSaglayici:
    """Her sağlayıcının uyması gereken sözleşme."""

    ad = "taslak"
    model = ""

    def yanit_akisi(self, mesajlar, sistem_talimati="", araclar=None):
        """Mesaj listesini alır, cevabı parça parça (Parca) üretir.

        araclar: KANCA. Proje 2'de modele verilecek fonksiyon tanımları buradan geçecek.
        Şimdilik kullanılmaz; destekleyen sağlayıcı yoksa araclar boş kalmalıdır.
        """
        raise NotImplementedError
