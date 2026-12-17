"""Morpik ne kadar doğru buluyor? Soru listesini çalıştırıp puan verir.

Kullanım (proje klasöründe):
    py -m eval.olcum                      # örnek belgeler ve örnek sorular (depoda)
    py -m eval.olcum --model              # cevapları yerel modele de yazdır (yavaş)
    py -m eval.olcum --klasor "C:\\...\\Dersler" --sorular veri\\olcum_sorulari.json    # kendi dosyaların

Soru dosyası: [{"soru": "...", "dosya": "beklenen dosya adının bir parçası" ya da null}, ...]
"dosya": null = dosyalarda cevabı OLMAYAN soru; doğru davranış "bulamadım" demektir.
Geçici bir veritabanı kullanır; Morpik'in kendi hafızasına dokunmaz.
"""
import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

import ayarlar
from core import yerel_cevap
from core.arama import gommeleme
from core.arama.metin_isleme import turkce_kucuk
from core.arama.motor import AramaMotoru
from core.dosya import indeksleme
from core.model.akilli_mod import AkilliMod
from core.model.ollama import OllamaGomme, OllamaSaglayici, yuklu_mu
from core.model.sohbet import Sohbet
from core.veritabani import Depo

BURASI = Path(__file__).parent


def _yaz(metin=""):
    sys.stdout.buffer.write((metin + "\n").encode("utf-8", errors="replace"))
    sys.stdout.buffer.flush()


def _bulunan_adlar(cevap):
    """Cevapta gösterilen dosya adları (ad listesi + kart etiketleri)."""
    adlar = [b.ad for b in cevap.bulunanlar[:3]]
    return adlar + [k.etiket for k in cevap.kaynaklar]


def main():
    p = argparse.ArgumentParser(description="Morpik arama ve cevap ölçümü")
    p.add_argument("--klasor", default=str(BURASI / "ornek"))
    p.add_argument("--sorular", default=str(BURASI / "ornek_sorular.json"))
    p.add_argument("--model", action="store_true", help="cevapları yerel modele de yazdır")
    p.add_argument("--kelime", action="store_true", help="anlam araması olmadan ölç")
    p.add_argument("--ayrinti", action="store_true", help="her sorunun sonucunu göster")
    a = p.parse_args()
    sorular = json.loads(Path(a.sorular).read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        depo = Depo(Path(gecici) / "olcum.db")
        alan = depo.ilk_alan_id()
        depo.klasor_ekle(alan, str(Path(a.klasor).resolve()))
        bas = time.perf_counter()
        yerel_cevap.klasorleri_yenile(depo, alan)
        indeksleme.indeksle(depo, alan)
        _yaz(f"Okuma: {depo.icerik_sayilari(alan)[0]} dosya, {len(depo.kesitleri_getir(alan))} parça, "
             f"{time.perf_counter() - bas:.1f} sn")
        gomme = None
        if not a.kelime and yuklu_mu(ayarlar.GOMME_MODELI):
            gomme = OllamaGomme()
            bas = time.perf_counter()
            d = gommeleme.eksikleri_gom(depo, gomme, alan)
            _yaz(f"Anlam vektörü: {d.yeni_gomulen} parça, {time.perf_counter() - bas:.1f} sn {d.hata or ''}")
        _yaz(f"Anlam araması: {'açık' if gomme else 'kapalı'} (eşik {ayarlar.ANLAM_ESIGI})")
        motor = AramaMotoru(depo, gomme)
        akilli = AkilliMod(motor)

        var = yok = var_dogru = yok_dogru = 0
        en_yakin = {True: [], False: []}
        sureler = []
        for s in sorular:
            beklenen = s["dosya"]
            bas = time.perf_counter()
            c = yerel_cevap.cevapla(depo, alan, s["soru"], akilli=akilli)
            sureler.append(time.perf_counter() - bas)
            skorlar = [x.anlam_skoru for x in motor.ara(alan, s["soru"]) if x.anlam_skoru is not None]
            if skorlar:
                en_yakin[beklenen is not None].append(max(skorlar))
            adlar = _bulunan_adlar(c)
            if beklenen is None:
                yok += 1
                dogru = not adlar
                yok_dogru += dogru
            else:
                var += 1
                dogru = any(turkce_kucuk(beklenen) in turkce_kucuk(ad) for ad in adlar)
                var_dogru += dogru
            if a.ayrinti or not dogru:
                _yaz(f"  {'✓' if dogru else '✗'} {s['soru']}  ->  {[ad[:45] for ad in adlar[:3]] or 'bulamadım'}")

        _yaz(f"\nCevabı olan soruda doğru dosya ilk sonuçlarda: {var_dogru}/{var}")
        _yaz(f"Cevabı olmayan soruda 'bulamadım':              {yok_dogru}/{yok}")
        _yaz(f"Ortalama arama süresi: {sum(sureler) / max(1, len(sureler)) * 1000:.0f} ms")
        for olan, ad in ((True, "cevabı olan"), (False, "cevabı olmayan")):
            if en_yakin[olan]:
                x = sorted(en_yakin[olan])
                _yaz(f"En yakın anlam benzerliği ({ad}): en az {x[0]:.2f}, ortanca {x[len(x) // 2]:.2f}, "
                     f"en çok {x[-1]:.2f}")

        if a.model:
            _yaz("\n--- Yerel modelin cevapları ---")
            sohbet = Sohbet(OllamaSaglayici(), depo=depo, akilli=akilli, yalniz_dosyadan=True,
                            iz_dosyasi=Path(gecici) / "iz.jsonl")
            for s in sorular:
                sohbet.yeni_sohbet()
                bas = time.perf_counter()
                cevap = "".join(sohbet.gonder(s["soru"]))
                _yaz(f"\n> {s['soru']}   ({time.perf_counter() - bas:.1f} sn)\n{cevap.strip()[:600]}")
                for k in sohbet.son_kaynaklar:
                    _yaz(f"    kaynak: {k.etiket[:70]}")
        depo.kapat()


if __name__ == "__main__":
    main()
