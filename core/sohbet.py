"""Sohbet akışı: mesaj -> ara katman -> sağlayıcı -> iz günlüğü. Ekranı bilmez."""
import sqlite3
import time

import ayarlar
from core import ara_katman, iz_gunlugu, veritabani
from core.saglayici import Mesaj, SaglayiciHatasi

SISTEM_TALIMATI = (
    "Sen Morpik'sin: kullanıcının masaüstünde yaşayan sevimli bir piksel maskot ve "
    "yardımsever bir asistan. Kullanıcı Türkçe yazarsa Türkçe, kısa ve anlaşılır cevap ver."
)


class Sohbet:
    def __init__(self, saglayici, suzgecler=None, iz_dosyasi=None, depo=None, alan_id=None):
        self.saglayici = saglayici
        self.suzgecler = suzgecler
        self.iz_dosyasi = iz_dosyasi or ayarlar.IZ_GUNLUGU
        self.depo = depo                  # veritabanı (yoksa sohbet yalnız bellekte tutulur)
        self.alan_id = alan_id or (depo.ilk_alan_id() if depo else None)
        self.sohbet_id = None             # ilk mesaj gidene kadar boş sohbet kaydı açılmaz
        self.gecmis = []                  # Mesaj listesi: modele gönderilen konuşma

    # ---------- Hangi sohbetteyiz? ----------
    def yeni_sohbet(self, alan_id=None):
        """Boş bir sohbete geç. Kayıt, ilk mesaj gidince açılır (boş sohbetler birikmesin)."""
        if alan_id:
            self.alan_id = alan_id
        self.sohbet_id = None
        self.gecmis = []

    def ac(self, sohbet_id):
        """Eski bir sohbete dön: mesajlar veritabanından yüklenir ve konuşma kaldığı yerden sürer."""
        self.sohbet_id = sohbet_id
        self.gecmis = self.depo.mesajlari_getir(sohbet_id)
        return list(self.gecmis)

    def gonder(self, kullanici_metni):
        """Kullanıcı mesajını gönderir; cevabı parça parça (metin olarak) üretir.
        Engellenirse ya da hata olursa anlaşılır bir metin üretip biter, çökmez."""
        karar = ara_katman.uygula(kullanici_metni, self.suzgecler)
        if not karar.izin_var:
            yield karar.mesaj
            return

        # Cevap saniyeler sürer; bu sırada başka sohbete geçilirse cevap yine SORULDUĞU sohbete ait.
        gecmis, alan_id, sohbet_id = self.gecmis, self.alan_id, self.sohbet_id
        soru = Mesaj("user", karar.mesaj)
        gecmis.append(soru)
        cevap = []
        giris = cikis = 0
        hata = None
        tamamlandi = False
        baslangic = time.perf_counter()
        try:
            try:
                for parca in self.saglayici.yanit_akisi(list(gecmis), SISTEM_TALIMATI):
                    if parca.metin:
                        cevap.append(parca.metin)
                        yield parca.metin
                    if parca.kullanim:
                        giris = parca.kullanim.giris_token
                        cikis = parca.kullanim.cikis_token
                if "".join(cevap).strip():      # yalnız boşluktan oluşan cevap da boş sayılır
                    tamamlandi = True
                else:
                    hata = "Boş cevap"
                    yield "[Morpik bu soruya cevap üretemedi. Başka türlü sormayı dene.]"
            except SaglayiciHatasi as e:
                hata = str(e)
                yield f"\n[{e}]"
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
        if not self.depo:
            return
        try:
            yeni_id = self.depo.cift_kaydet(
                alan_id, sohbet_id, veritabani.baslik_uret(soru.metin), soru.metin, tam_cevap)
        except sqlite3.Error:
            yield "\n[Bu cevap geçmişe kaydedilemedi.]"
            return
        if self.gecmis is gecmis:   # hâlâ aynı sohbetteyiz
            self.sohbet_id = yeni_id
