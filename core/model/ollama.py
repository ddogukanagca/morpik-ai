"""Ollama: bilgisayardaki modellerle konuşur. İnternete istek GİTMEZ (yalnız 127.0.0.1). Ekranı bilmez.

Ollama arka planda çalışan bir programdır; ona bu bilgisayarın içinden HTTP ile istek atılır.
Ek paket gerekmez (Python'un kendi urllib'i).
"""
import http.client
import json
import urllib.error
import urllib.request

import ayarlar
from core.arama.gomme import GommeHatasi, GommeSaglayici, normallestir
from core.model.saglayici import AracCagrisi, Kullanim, Parca, SaglayiciHatasi, SohbetSaglayici

# Bilgisayarda ayarlı bir vekil sunucu (proxy) olsa bile istek dışarı çıkmasın.
_ACICI = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# Bağlantı, yarım kalan yanıt ve bozuk JSON hataları.
_HATALAR = (OSError, ValueError, http.client.HTTPException)

KAPALI = "Ollama çalışmıyor. Başlat menüsünden Ollama'yı aç."


def _istek(yol, govde=None, zaman_asimi=None):
    """Ollama'ya istek atar; açık cevap nesnesini döndürür. Hataları urllib hatası olarak bırakır."""
    veri = None if govde is None else json.dumps(govde).encode("utf-8")
    istek = urllib.request.Request(ayarlar.OLLAMA_ADRESI + yol, data=veri,
                                   headers={"Content-Type": "application/json"})
    return _ACICI.open(istek, timeout=zaman_asimi or ayarlar.OLLAMA_ZAMAN_ASIMI_SN)


def _hata_metni(e, model):
    if isinstance(e, urllib.error.HTTPError):
        if e.code == 404:
            return f"'{model}' modeli yüklü değil. Terminalde: ollama pull {model}"
        return f"Ollama isteği reddetti (kod {e.code})."
    if isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError):
        return "Model zamanında cevap vermedi."
    if isinstance(e, (ValueError, http.client.HTTPException)) \
            or isinstance(getattr(e, "reason", None), (ValueError, http.client.HTTPException)):
        return "Modelden gelen yanıt bozuk ya da yarım kaldı. Tekrar dene."
    return KAPALI


def yuklu_mu(model):
    """Ollama açık ve model indirilmiş mi?"""
    try:
        with _istek("/api/tags", zaman_asimi=ayarlar.OLLAMA_YOKLAMA_SN) as yanit:
            adlar = {m.get("name") for m in json.load(yanit).get("models") or []}
    except _HATALAR:
        return False
    return model in adlar or f"{model}:latest" in adlar


def _ileti(m):
    """Mesaj -> Ollama'nın beklediği biçim."""
    if m.rol == "arac":
        return {"role": "tool", "tool_name": m.arac_adi, "content": m.metin}
    ileti = {"role": "assistant" if m.rol == "model" else "user", "content": m.metin}
    if m.cagrilar:
        ileti["tool_calls"] = [{"function": {"name": c.ad, "arguments": c.girdi}} for c in m.cagrilar]
    return ileti


def _cagrilar(mesaj):
    """Cevaptaki araç istekleri. Model bozuk bir girdi yollarsa boş girdiyle geçer."""
    sonuc = []
    for c in mesaj.get("tool_calls") or []:
        if not isinstance(c, dict):
            continue
        f = c.get("function") if isinstance(c.get("function"), dict) else {}
        girdi = f.get("arguments")
        sonuc.append(AracCagrisi(str(f.get("name") or ""), girdi if isinstance(girdi, dict) else {}))
    return tuple(sonuc)


class OllamaSaglayici(SohbetSaglayici):
    ad = "ollama"

    def __init__(self, model=None):
        self.model = model or ayarlar.SOHBET_MODELI

    def hazir(self):
        return yuklu_mu(self.model)

    def isit(self):
        """Modeli belleğe yükletir (soru sormadan). Olmazsa sessizce geçer: ilk soru bekler, o kadar."""
        try:
            with _istek("/api/generate", {"model": self.model, "keep_alive": ayarlar.OLLAMA_BELLEKTE_TUT,
                                          "options": {"num_ctx": ayarlar.OLLAMA_BAGLAM_TOKEN}}) as yanit:
                yanit.read()
        except _HATALAR:
            pass

    def yanit_akisi(self, mesajlar, sistem_talimati="", araclar=None):
        iletiler = [{"role": "system", "content": sistem_talimati}] if sistem_talimati else []
        iletiler += [_ileti(m) for m in mesajlar]
        baglam, en_fazla = ((ayarlar.AJAN_BAGLAM_TOKEN, ayarlar.AJAN_EN_FAZLA_CEVAP_TOKEN) if araclar
                            else (ayarlar.OLLAMA_BAGLAM_TOKEN, ayarlar.OLLAMA_EN_FAZLA_CEVAP_TOKEN))
        govde = {"model": self.model, "messages": iletiler, "stream": True,
                 # Sohbette iç düşünme yok (cevap hemen akmaya başlasın); kod tamirinde doğruluk için açık.
                 "think": bool(araclar) and ayarlar.AJAN_DUSUNSUN,
                 "keep_alive": ayarlar.OLLAMA_BELLEKTE_TUT,
                 "options": {"num_ctx": baglam, "temperature": ayarlar.OLLAMA_SICAKLIK,
                             "num_predict": en_fazla}}
        if araclar:
            govde["tools"] = araclar
        try:
            with _istek("/api/chat", govde) as yanit:
                for satir in yanit:          # her satır ayrı bir JSON parçasıdır
                    if not satir.strip():
                        continue
                    veri = json.loads(satir)
                    if not isinstance(veri, dict):
                        raise SaglayiciHatasi("Modelden beklenmeyen bir yanıt geldi.")
                    if veri.get("error"):
                        raise SaglayiciHatasi(f"Model hata verdi: {str(veri['error'])[:200]}")
                    kullanim = None
                    if veri.get("done"):
                        kullanim = Kullanim(veri.get("prompt_eval_count", 0), veri.get("eval_count", 0))
                    mesaj = veri.get("message")
                    if not isinstance(mesaj, dict):          # "message": null gelirse boş parça say
                        mesaj = {}
                    icerik = mesaj.get("content")
                    yield Parca(icerik if isinstance(icerik, str) else "", kullanim, _cagrilar(mesaj))
        except _HATALAR as e:
            raise SaglayiciHatasi(_hata_metni(e, self.model))


class OllamaGomme(GommeSaglayici):
    ad = "ollama"

    def __init__(self, model=None, boyut=None):
        self.model = model or ayarlar.GOMME_MODELI
        self.boyut = boyut or ayarlar.GOMME_BOYUTU

    def gom(self, metinler, gorev="belge"):
        # EmbeddingGemma soruyu ve belgeyi bu ön eklerle ayırt eder (model kartındaki biçim).
        on_ek = "task: search result | query: " if gorev == "sorgu" else "title: none | text: "
        govde = {"model": self.model, "input": [on_ek + m for m in metinler],
                 "keep_alive": ayarlar.OLLAMA_BELLEKTE_TUT}
        sure = ayarlar.SORGU_GOMME_ZAMAN_ASIMI_SN if gorev == "sorgu" else None
        try:
            with _istek("/api/embed", govde, sure) as yanit:
                veri = json.load(yanit)
        except _HATALAR as e:
            raise GommeHatasi(_hata_metni(e, self.model))
        if isinstance(veri, dict) and veri.get("error"):
            raise GommeHatasi(f"Model hata verdi: {str(veri['error'])[:200]}")
        vektorler = veri.get("embeddings") if isinstance(veri, dict) else None
        if not isinstance(vektorler, list):          # Ollama çalışıyor ama yanıt beklenen biçimde değil
            raise GommeHatasi("Modelden beklenmeyen bir yanıt geldi.")
        if not all(isinstance(v, list) for v in vektorler):
            raise GommeHatasi("Modelden beklenmeyen bir yanıt geldi.")
        if len(vektorler) != len(metinler):
            raise GommeHatasi("Model beklenenden farklı sayıda vektör döndürdü.")
        if any(len(v) != self.boyut for v in vektorler):
            raise GommeHatasi(f"Model {self.boyut} sayılık vektör vermedi; ayarlar.py'deki GOMME_BOYUTU'na bak.")
        try:
            return [normallestir(v) for v in vektorler]
        except (TypeError, ValueError):          # sayı olmayan eleman
            raise GommeHatasi("Modelden beklenmeyen bir yanıt geldi.")
