"""Gemini sağlayıcısı: Google'ın resmi `google-genai` paketiyle konuşur. Ekranı bilmez."""
import time

from google import genai
from google.genai import errors, types

import ayarlar
from core.model.saglayici import Kullanim, Parca, SaglayiciHatasi, SohbetSaglayici


class GeminiSaglayici(SohbetSaglayici):
    ad = "gemini"

    def __init__(self, model=None, api_anahtari=None, bekleme=None):
        self.model = model or ayarlar.SOHBET_MODELI
        anahtar = api_anahtari or ayarlar.env_oku("GEMINI_API_KEY")
        if not anahtar:
            raise SaglayiciHatasi("GEMINI_API_KEY bulunamadı. .env dosyasına anahtarını yaz.")
        # Zaman aşımı: sunucu yanıt vermezse sonsuza kadar bekleme.
        self._istemci = genai.Client(
            api_key=anahtar, http_options=types.HttpOptions(timeout=ayarlar.SOHBET_ZAMAN_ASIMI_SN * 1000)
        )
        self._bekleme = bekleme if bekleme is not None else ayarlar.YENIDEN_DENEME_BEKLEME_SN

    def yanit_akisi(self, mesajlar, sistem_talimati="", araclar=None):
        if araclar:
            raise NotImplementedError("Araç kullanımı Proje 2'de eklenecek.")
        # Gemini, yapay zekanın rolünü "model" diye adlandırır; bizim Mesaj.rol ile aynı.
        icerik = [
            types.Content(role=m.rol, parts=[types.Part(text=m.metin)]) for m in mesajlar
        ]
        ayar = types.GenerateContentConfig(system_instruction=sistem_talimati or None)
        son_kullanim = None
        metin_geldi = False
        for deneme in range(len(self._bekleme) + 1):
            try:
                for parca in self._istemci.models.generate_content_stream(
                    model=self.model, contents=icerik, config=ayar
                ):
                    if parca.usage_metadata:  # her parçada güncel toplam gelir, sonuncusu geçerli
                        u = parca.usage_metadata
                        son_kullanim = Kullanim(u.prompt_token_count or 0, u.candidates_token_count or 0)
                    if parca.text:
                        metin_geldi = True
                    yield Parca(parca.text or "")
                break
            except errors.APIError as e:
                # 500/503/504 = Google'ın sunucusu o an yoğun ya da arızalı (bizim hatamız değil).
                # Henüz ekrana hiç metin gelmediyse sessizce biraz bekleyip yeniden deneriz.
                gecici = getattr(e, "code", None) in (500, 503, 504)
                if gecici and not metin_geldi and deneme < len(self._bekleme):
                    time.sleep(self._bekleme[deneme])
                    continue
                raise self._cevir(e) from e
            except Exception as e:  # internet yok, zaman aşımı vb.
                raise SaglayiciHatasi(f"Gemini'ye ulaşılamadı: {type(e).__name__}") from e
        if son_kullanim:
            yield Parca(kullanim=son_kullanim)

    @staticmethod
    def _cevir(e):
        """Google hatalarını anlaşılır Türkçe mesaja çevirir."""
        kod = getattr(e, "code", None)
        if kod == 429:
            return SaglayiciHatasi("Ücretsiz kotam doldu, biraz sonra tekrar dene.", kota_doldu=True)
        # Google geçersiz anahtara da 400 der; o durumda mesajında "API key" geçer.
        if kod in (401, 403) or (kod == 400 and "api key" in str(e).lower()):
            return SaglayiciHatasi("API anahtarı geçersiz ya da bu işleme izni yok. .env dosyasını kontrol et.")
        if kod == 400:
            return SaglayiciHatasi("Google isteği reddetti. Sohbet çok uzadıysa yeni bir sohbet aç.")
        if kod in (404,):
            return SaglayiciHatasi("Model bulunamadı. ayarlar.py içindeki SOHBET_MODELI adını kontrol et.")
        if kod in (500, 503, 504):
            return SaglayiciHatasi("Google'ın sunucuları şu an yoğun. Biraz sonra tekrar dene.")
        return SaglayiciHatasi(f"Gemini hatası ({kod}).")
