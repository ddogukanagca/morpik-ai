"""Gemini ile gömme. Ekranı bilmez."""
import time

from google import genai
from google.genai import errors, types

import ayarlar
from core.arama.gomme import GommeHatasi, GommeSaglayici, normallestir

_GOREV = {"belge": "RETRIEVAL_DOCUMENT", "sorgu": "RETRIEVAL_QUERY"}


class GeminiGomme(GommeSaglayici):
    ad = "gemini"

    def __init__(self, model=None, api_anahtari=None, bekleme=None):
        self.model = model or ayarlar.EMBEDDING_MODELI
        self.boyut = ayarlar.GOMME_BOYUTU
        anahtar = api_anahtari or ayarlar.env_oku("GEMINI_API_KEY")
        if not anahtar:
            raise GommeHatasi("GEMINI_API_KEY bulunamadı. .env dosyasına anahtarını yaz.")
        self._istemci = genai.Client(
            api_key=anahtar, http_options=types.HttpOptions(timeout=ayarlar.ISTEK_ZAMAN_ASIMI_SN * 1000))
        self._bekleme = bekleme if bekleme is not None else ayarlar.YENIDEN_DENEME_BEKLEME_SN

    def gom(self, metinler, gorev="belge"):
        if not metinler:
            return []
        # Soru beklerken kullanıcı ekrana bakıyor: kısa süre, yeniden deneme yok (kelime araması yeter).
        bekleme, ek = self._bekleme, {}
        if gorev == "sorgu":
            bekleme = ()
            ek["http_options"] = types.HttpOptions(timeout=ayarlar.SORGU_GOMME_ZAMAN_ASIMI_SN * 1000)
        ayar = types.EmbedContentConfig(
            task_type=_GOREV[gorev], output_dimensionality=self.boyut, **ek)
        for deneme in range(len(bekleme) + 1):
            try:
                yanit = self._istemci.models.embed_content(
                    model=self.model, contents=list(metinler), config=ayar)
                # Boyutu 3072'den küçülttüğümüz için vektörleri kendimiz normalleştiriyoruz.
                vektorler = [normallestir(e.values) for e in yanit.embeddings]
                if len(vektorler) != len(metinler):
                    raise GommeHatasi("Gemini beklenenden farklı sayıda vektör döndürdü.")
                return vektorler
            except errors.APIError as e:
                kod = getattr(e, "code", None)
                if kod in (500, 503, 504) and deneme < len(bekleme):
                    time.sleep(bekleme[deneme])      # Google yoğun: biraz bekleyip yeniden dene
                    continue
                raise self._cevir(e) from e
            except GommeHatasi:
                raise
            except Exception as e:
                raise GommeHatasi(f"Gemini'ye ulaşılamadı: {type(e).__name__}") from e

    @staticmethod
    def _cevir(e):
        kod = getattr(e, "code", None)
        if kod == 429:
            return GommeHatasi("Gömme kotası doldu, biraz sonra tekrar dene.", kota_doldu=True)
        # Google geçersiz anahtara da 400 der; o durumda mesajında "API key" geçer.
        if kod in (401, 403) or (kod == 400 and "api key" in str(e).lower()):
            return GommeHatasi("API anahtarı geçersiz ya da gömme modeli için izin yok.")
        if kod == 400:
            return GommeHatasi("Google isteği reddetti (parça çok uzun ya da geçersiz olabilir).")
        if kod == 404:
            return GommeHatasi("Gömme modeli bulunamadı. ayarlar.py içindeki EMBEDDING_MODELI adını kontrol et.")
        if kod in (500, 503, 504):
            return GommeHatasi("Google'ın sunucuları şu an yoğun. Biraz sonra tekrar dene.")
        return GommeHatasi(f"Gemini gömme hatası ({kod}).")
