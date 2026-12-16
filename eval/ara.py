"""Terminalden arama denemesi (arayüz olmadan).

Kullanım (proje klasöründe):
    py -m eval.ara "deadlock nedir"                 # ilk çalışma alanında ara
    py -m eval.ara "deadlock nedir" --alan 2        # 2 numaralı alanda ara
    py -m eval.ara "deadlock nedir" --sadece-kelime # internet kullanma, yalnız BM25
    py -m eval.ara --gom                            # vektörü eksik kesitleri çıkar (Gemini'ye istek atar)
    py -m eval.ara --alanlar                        # alanları ve içindeki dosyaları listele
"""
import argparse
import sys

import ayarlar
from core.arama import gommeleme
from core.arama.motor import AramaMotoru
from core.model.gemini_gomme import GeminiGomme
from core.arama.gomme import GommeHatasi
from core.dosya.parcalama import etiket
from core.veritabani import Depo


def _yaz(metin=""):
    sys.stdout.buffer.write((metin + "\n").encode("utf-8", errors="replace"))
    sys.stdout.buffer.flush()


def main():
    p = argparse.ArgumentParser(description="Morpik arama motorunu terminalden dene")
    p.add_argument("sorgu", nargs="?", help="aranacak soru")
    p.add_argument("--alan", type=int, help="çalışma alanı numarası (varsayılan: ilk alan)")
    p.add_argument("--adet", type=int, default=ayarlar.ARAMA_SONUC_SAYISI)
    p.add_argument("--sadece-kelime", action="store_true", help="anlam araması yapma (internet gerekmez)")
    p.add_argument("--gom", action="store_true", help="vektörü eksik kesitleri çıkar")
    p.add_argument("--alanlar", action="store_true", help="alanları ve dosyaları listele")
    p.add_argument("--veritabani", help="başka bir veritabanı dosyası (denemeler için)")
    p.add_argument("--ekle", nargs="+", metavar="DOSYA", help="dosyaları seçilen alana ekle")
    a = p.parse_args()

    depo = Depo(a.veritabani or ayarlar.VERITABANI)
    alan = depo.ilk_alan_id() if a.alan is None else a.alan
    if alan not in {al["id"] for al in depo.alanlari_listele()}:
        p.error(f"{alan} numaralı alan yok (--alanlar ile listele)")

    if a.alanlar:
        for al in depo.alanlari_listele():
            _yaz(f"[{al['id']}] {al['ad']}")
            for d in depo.dosyalari_listele(al["id"]):
                _yaz(f"      {d['ad']}  ({d['kesit_sayisi']} parça)")
        return

    if a.ekle:
        from core.dosya import dosya_ekleme
        from core.dosya.dosya_okuyucu import DosyaHatasi
        for yol in a.ekle:
            try:
                _yaz(dosya_ekleme.mesaj(dosya_ekleme.dosya_ekle(depo, alan, yol)))
            except DosyaHatasi as e:
                _yaz(str(e))
        return

    gomme = None
    if not a.sadece_kelime:
        try:
            gomme = GeminiGomme()
        except GommeHatasi as e:
            _yaz(f"(anlam araması kapalı: {e})")

    if a.gom:
        if gomme is None:
            _yaz("Gömme için sağlayıcı gerekli.")
            return
        d = gommeleme.eksikleri_gom(depo, gomme, alan)
        _yaz(f"{d.yeni_gomulen} kesit gömüldü, {d.kalan} kalan." + (f"  Hata: {d.hata}" if d.hata else ""))
        return

    if not a.sorgu:
        p.error("aranacak soruyu yaz (ya da --gom / --alanlar kullan)")

    motor = AramaMotoru(depo, gomme)
    sonuclar = motor.ara(alan, a.sorgu, a.adet)
    b = motor.bilgi
    _yaz(f"\nSoru: {a.sorgu}")
    _yaz(f"Alan {alan}: {b.kesit_sayisi} kesit, {b.gomulu_kesit_sayisi} tanesinin anlam vektörü var. "
         f"Anlam araması: {'AÇIK' if b.anlam_kullanildi else 'KAPALI'}")
    if b.neden:
        _yaz(f"  Not: {b.neden}")
    if not sonuclar:
        _yaz("\nSonuç yok.")
        return
    _yaz("\n  #  RRF     kelime(sıra/skor)   anlam(sıra/benzerlik)  kaynak")
    for n, s in enumerate(sonuclar, start=1):
        kel = f"{s.kelime_sirasi}/{s.kelime_skoru:.2f}" if s.kelime_sirasi else "-"
        anl = f"{s.anlam_sirasi}/{s.anlam_skoru:.3f}" if s.anlam_sirasi else "-"
        _yaz(f"  {n:<2} {s.rrf_skoru:.4f}  {kel:<18}  {anl:<20}  {etiket(s.kesit)}")
        onizleme = " ".join(s.kesit.metin.split())[:110]
        _yaz(f"       {onizleme}")
    depo.kapat()


if __name__ == "__main__":
    main()
