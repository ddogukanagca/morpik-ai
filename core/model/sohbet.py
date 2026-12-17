"""Sohbet akışı: mesaj -> ara katman -> sağlayıcı -> iz günlüğü. Ekranı bilmez.
Sağlayıcı (model) yoksa cevap, dosyalarda bulunanlardan oluşur (core/yerel_cevap.py)."""
import sqlite3
import threading
import time
from dataclasses import replace

import ayarlar
from core import (ara_katman, icerik_arama, iz_gunlugu, klasor_sorulari, soru_turu, veritabani,
                  yerel_cevap)
from core.model import akilli_mod
from core.model.saglayici import Mesaj, SaglayiciHatasi

SISTEM_TALIMATI = (
    "Sen Morpik'sin: kullanıcının masaüstünde yaşayan sevimli bir piksel maskot ve "
    "yardımsever bir asistan. Kullanıcı Türkçe yazarsa Türkçe, kısa ve anlaşılır cevap ver."
)


class Sohbet:
    def __init__(self, saglayici, suzgecler=None, iz_dosyasi=None, depo=None, alan_id=None,
                 akilli=None, yalniz_dosyadan=False, koruma=None):
        self.saglayici = saglayici
        self.koruma = koruma              # core.koruma.Koruma ya da None (kalkan kapalı: eskisi gibi çalışır)
        # True (uygulamanın kullandığı): model yalnız açıklama sorularında ve yalnız dosyalardaki
        # parçalarla çalışır; dosya arama gibi işler modelsiz, anında yapılır.
        self.yalniz_dosyadan = yalniz_dosyadan
        self.suzgecler = suzgecler if suzgecler is not None else (koruma.giris_suzgecleri() if koruma else None)
        self.iz_dosyasi = iz_dosyasi or ayarlar.IZ_GUNLUGU
        self.depo = depo                  # veritabanı (yoksa sohbet yalnız bellekte tutulur)
        self.alan_id = alan_id or (depo.ilk_alan_id() if depo else None)
        self.sohbet_id = None             # ilk mesaj gidene kadar boş sohbet kaydı açılmaz
        self._kayit_kilidi = threading.Lock()
        self.gecmis = []                  # Mesaj listesi: modele gönderilen konuşma
        self.akilli = akilli              # AkilliMod (yoksa dosyalar kullanılmaz)
        self.son_hazirlik = None          # son sorunun arama bilgisi (röntgen penceresi için)
        self.son_kaynaklar = []           # son cevabın kullandığı kaynaklar (kartlar için)
        self.son_bulunanlar = []          # son cevabın gösterdiği dosyalar ("Aç" satırları için)

    # ---------- Hangi sohbetteyiz? ----------
    def yeni_sohbet(self, alan_id=None):
        """Boş bir sohbete geç. Kayıt, ilk mesaj gidince açılır (boş sohbetler birikmesin)."""
        with self._kayit_kilidi:          # arka plandaki kayıt, yarım değişmiş duruma bakmasın
            if alan_id:
                self.alan_id = alan_id
            self.sohbet_id = None
            self.gecmis = []
            self.son_hazirlik, self.son_kaynaklar, self.son_bulunanlar = None, [], []

    def ac(self, sohbet_id):
        """Eski bir sohbete dön: mesajlar veritabanından yüklenir ve konuşma kaldığı yerden sürer."""
        # Arka plandaki kayıt (_kaydet) bitmeden okumak eski bir geçmiş getirir; o yüzden hepsi kilit altında.
        # Alanlar okumalar bittikten sonra TEK SEFERDE değişir (yarım değişmiş durum görülmez).
        with self._kayit_kilidi:
            alan_id = self.depo.sohbet_alani(sohbet_id) or self.alan_id    # sohbetin kendi dosyaları
            gecmis = self.depo.mesajlari_getir(sohbet_id)
            self.sohbet_id, self.alan_id, self.gecmis = sohbet_id, alan_id, gecmis
            self.son_hazirlik, self.son_kaynaklar, self.son_bulunanlar = None, [], []
        return list(gecmis)

    def kaydi_ac(self, baslik):
        """İlk mesajdan önce klasör ya da dosya eklenirse sohbet hemen listede görünsün."""
        with self._kayit_kilidi:
            if self.depo and self.sohbet_id is None:
                self.sohbet_id = self.depo.sohbet_ekle(self.alan_id, veritabani.baslik_uret(baslik))

    def arama_alani(self, alan_id=None):
        """Nerede aranacak? Sohbete bir şey eklendiyse yalnız onlarda; eklenmediyse hepsinde."""
        alan_id = self.alan_id if alan_id is None else alan_id
        if self.depo and self.depo.alan_bos_mu(alan_id):
            return veritabani.TUM
        return alan_id

    def _son_yaz(self, gecmis, **alanlar):
        """Arama/cevap bilgisini, hâlâ aynı sohbetteysek yazar (başka sohbete geçildiyse onunkini ezmez)."""
        with self._kayit_kilidi:
            if self.gecmis is gecmis:
                for ad, deger in alanlar.items():
                    setattr(self, ad, deger)

    def gonder(self, kullanici_metni):
        """Kullanıcı mesajını gönderir; cevabı parça parça (metin olarak) üretir.
        Engellenirse ya da hata olursa anlaşılır bir metin üretip biter, çökmez."""
        self.son_hazirlik, self.son_kaynaklar, self.son_bulunanlar = None, [], []
        karar = ara_katman.uygula(kullanici_metni, self.suzgecler)
        if not karar.izin_var:
            yield karar.mesaj
            return

        # Cevap saniyeler sürer; bu sırada başka sohbete geçilirse cevap yine SORULDUĞU sohbete ait.
        with self._kayit_kilidi:
            gecmis, alan_id, sohbet_id = self.gecmis, self.alan_id, self.sohbet_id
        arama = self.arama_alani(alan_id)
        soru = Mesaj("user", karar.mesaj)
        hazirlik = None
        if self.saglayici is None or self.yalniz_dosyadan:
            hazirlik = self._modele_gidecekse(soru.metin, gecmis, arama)
            if hazirlik is None:
                yield from self._dosyalarda_bul(soru, gecmis, alan_id, sohbet_id, arama)
                return
        elif self.akilli:
            try:     # dosyalarda arama bozulsa bile sohbet durmaz
                hazirlik = self.akilli.hazirla(arama, soru.metin, list(gecmis))
            except Exception:
                yield "[Dosyalarda arama yapılamadı; genel bilgiyle cevaplıyorum.]\n"
        self._son_yaz(gecmis, son_hazirlik=hazirlik)      # arama sürerken başka sohbete geçildiyse ezmez
        gecmis.append(soru)
        # Dosya parçaları YALNIZ bu istekte modele gider; geçmişe ve veritabanına asıl soru yazılır.
        gonderilecek, talimat = list(gecmis), SISTEM_TALIMATI
        if self.yalniz_dosyadan:
            gonderilecek = gonderilecek[-(ayarlar.MODEL_GECMIS_MESAJ + 1):]
            talimat = akilli_mod.DOSYA_TALIMATI
        if hazirlik and hazirlik.baglamli_soru:
            baglamli = self.koruma.baglam_suz(hazirlik.baglamli_soru) if self.koruma else hazirlik.baglamli_soru
            gonderilecek[-1] = Mesaj("user", baglamli)
            if not self.yalniz_dosyadan:
                talimat += akilli_mod.EK_TALIMAT
        cevap = []
        giris = cikis = 0
        hata = None
        tamamlandi = False
        tampon = self.koruma.cikti_tamponu() if self.koruma else None    # cevabı kayar pencereyle süzer
        engel = None
        baslangic = time.perf_counter()
        try:
            try:
                akis = self.saglayici.yanit_akisi(gonderilecek, talimat)
                try:
                    for parca in akis:
                        if parca.metin:
                            cevap.append(parca.metin)
                            if tampon is None:
                                yield parca.metin
                            else:
                                serbest, engel = tampon.ekle(parca.metin)
                                if engel:
                                    break
                                if serbest:
                                    yield serbest
                        if parca.kullanim:
                            giris = parca.kullanim.giris_token
                            cikis = parca.kullanim.cikis_token
                finally:
                    if hasattr(akis, "close"):
                        akis.close()
                if tampon is not None and engel is None:
                    kalan, engel = tampon.bitir()
                    if kalan:
                        yield kalan
                if engel:
                    hata = engel.kural        # günlüğe yalnız kural adı yazılır, cevabın kendisi değil
                    yield engel.mesaj
                elif "".join(cevap).strip():      # yalnız boşluktan oluşan cevap da boş sayılır
                    tamamlandi = True
                else:
                    hata = "Boş cevap"
                    yield "[Morpik bu soruya cevap üretemedi. Başka türlü sormayı dene.]"
            except SaglayiciHatasi as e:
                hata = str(e)
                yield f"\n[{e}]"
                if self.yalniz_dosyadan and hazirlik:
                    # Model cevap yazamasa da bulunan yerler gösterilir.
                    self._son_yaz(gecmis, son_kaynaklar=self._kartlar(hazirlik, range(1, len(hazirlik.sonuclar) + 1)))
        finally:
            iz_gunlugu.kaydet(
                self.iz_dosyasi, self.saglayici.ad, self.saglayici.model,
                time.perf_counter() - baslangic, giris, cikis, hata,
            )
            # Yarım kalan ya da hatalı cevap saklanmaz: yalnız tamamlanan soru-cevap çiftleri kalır.
            if not tamamlandi:
                # Değere göre değil TAM BU nesne silinir: aynı mesaj daha önce de yazılmış olabilir.
                gecmis[:] = [m for m in gecmis if m is not soru]

        if not tamamlandi:
            return
        tam_cevap = "".join(cevap)
        gecmis.append(Mesaj("model", tam_cevap))
        kaynaklar = akilli_mod.kaynaklari_sec(hazirlik, tam_cevap)
        if self.yalniz_dosyadan and hazirlik:
            numaralar = [k.no for k in kaynaklar]
            if not numaralar and akilli_mod.BULAMADIM not in tam_cevap.replace("I", "ı").replace("İ", "i").casefold():
                numaralar = list(range(1, min(2, len(hazirlik.sonuclar)) + 1))   # numara yazmayı unuttuysa
                hazirlik.kullanilan = set(numaralar)
            kaynaklar = self._kartlar(hazirlik, numaralar)
        self._son_yaz(gecmis, son_kaynaklar=kaynaklar)
        yield from self._kaydet(gecmis, alan_id, sohbet_id, soru.metin, tam_cevap, kaynaklar)

    def _modele_gidecekse(self, soru, gecmis, alan_id):
        """Bu soruya model cevap yazacaksa arama sonucunu (Hazirlik) döndürür; yoksa None
        (dosya yeri sorusu, arama kelimesi, ilgili parça yok ya da model hazır değil)."""
        if (self.saglayici is None or self.akilli is None or soru_turu.yer_sorusu(soru)
                or self._klasorden_cevaplanir(soru, alan_id)):
            return None
        devam = bool(gecmis) and akilli_mod.gonderme_mi(soru)      # "peki ikincisi?"
        if not (soru_turu.aciklama_sorusu(soru) or devam) or akilli_mod.selamlasma_mi(soru):
            return None
        if not self.saglayici.hazir():
            return None
        try:
            h = self.akilli.hazirla(alan_id, soru, list(gecmis))
        except Exception:
            return None
        if h is None:
            return None
        kelimeler = icerik_arama.konu_kelimeleri(h.sorgu)
        ilgili = [s for s in (h.adaylar or h.sonuclar) if icerik_arama.ilgili_mi(s, kelimeler)]
        baglamli, alinan = akilli_mod.baglam_kur(soru, ilgili)
        return replace(h, sonuclar=alinan, baglamli_soru=baglamli) if baglamli else None

    def _klasorden_cevaplanir(self, soru, alan_id):
        """Bu soru seçili klasörlerin listesinden cevaplanabiliyor mu ("kaç dosya var")?"""
        if not self.depo or not klasor_sorulari.klasor_sorusu_mu(soru):
            return False
        kokler = [k["yol"] for k in self.depo.klasorleri_listele(alan_id)]
        return bool(kokler) and klasor_sorulari.cevapla(soru, self.depo.klasor_ogeleri(alan_id), kokler) is not None

    def _kartlar(self, hazirlik, numaralar):
        return [icerik_arama.kaynak_yap(self.depo, n, hazirlik.sonuclar[n - 1]) for n in numaralar
                if n <= len(hazirlik.sonuclar)]

    def _dosyalarda_bul(self, soru, gecmis, alan_id, sohbet_id, arama):
        """Model kullanmadan: seçilen klasörlerde ve dosyaların içinde arar."""
        if not self.depo:
            yield "[Veritabanı olmadan dosya arayamıyorum.]"
            return
        try:
            c = yerel_cevap.cevapla(self.depo, arama, soru.metin, list(gecmis), self.akilli)
        except Exception as e:     # arama bozulursa uygulama düşmesin
            yield f"[Arama yapılamadı ({type(e).__name__}).]"
            return
        metin = c.metin
        if self.koruma:                     # modelsiz cevap da dosyadaki sırrı ekrana getirmesin
            karar = self.koruma.cikti_suz(metin)
            metin = metin if karar.izin_var else karar.mesaj
        gecmis.extend([soru, Mesaj("model", metin)])
        self._son_yaz(gecmis, son_hazirlik=c.hazirlik, son_kaynaklar=c.kaynaklar, son_bulunanlar=c.bulunanlar)
        yield metin
        yield from self._kaydet(gecmis, alan_id, sohbet_id, soru.metin, metin, c.kaynaklar, c.bulunanlar)

    def _kaydet(self, gecmis, alan_id, sohbet_id, soru, cevap, kaynaklar, bulunanlar=()):
        if not self.depo:
            return
        with self._kayit_kilidi:
            if sohbet_id is None and self.gecmis is gecmis:
                sohbet_id = self.sohbet_id      # cevap yazılırken klasör eklendiyse kayıt açılmıştır
            try:
                yeni_id = self.depo.cift_kaydet(
                    alan_id, sohbet_id, veritabani.baslik_uret(soru), soru, cevap, kaynaklar, bulunanlar)
                if self.gecmis is gecmis:   # hâlâ aynı sohbetteyiz
                    self.sohbet_id = yeni_id
                hata = False
            except sqlite3.Error:
                hata = True
        if hata:
            yield "\n[Bu cevap geçmişe kaydedilemedi.]"
