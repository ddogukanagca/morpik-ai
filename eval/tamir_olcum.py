"""Kod tamiri ajanı 10 bozuk örneğin kaçını gerçekten düzeltiyor?

Kullanım (proje klasöründe, Ollama açıkken):
    py -m eval.tamir_olcum              # "düzelt" modu
    py -m eval.tamir_olcum --goster     # "yalnız göster": gösterilen satır doğru mu
    py -m eval.tamir_olcum --tekrar 3 --ayrinti

Her örnek geçici bir klasöre kopyalanır. Onaylar burada KENDİLİĞİNDEN verilir: modelin yazdığı kod
sorulmadan çalışır, ama yalnız bu küçük örneklerin geçici kopyasında.
Bir örnek "doğru" sayılmak için hem görünen testler hem de modelin hiç görmediği gizli kontroller geçmeli
(model testteki sayıyı koda gömerek hile yapamasın).
"""
import argparse
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

from core.model.ollama import OllamaSaglayici
from core.tools import ajan, duzeltme, test_araci
from core.tools.alan import CalismaAlani

BURASI = Path(__file__).parent


def _yaz(metin):
    sys.stdout.buffer.write((metin + "\n").encode("utf-8", errors="replace"))
    sys.stdout.buffer.flush()


def dene(saglayici, ad, sikayet, goster, ayrinti):
    """(doğru mu, adım sayısı, süre)"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        kok = Path(gecici) / "proje"
        shutil.copytree(BURASI / "tamir_ornekleri" / ad, kok, ignore=shutil.ignore_patterns("__pycache__"))
        alan = CalismaAlani(kok)
        a = ajan.Ajan(saglayici, alan, lambda _: True, bildir=_yaz if ayrinti else None, goster=goster,
                      yedek_klasoru=Path(gecici) / "yedek", iz_dosyasi=Path(gecici) / "iz.jsonl")
        bas = time.perf_counter()
        s = a.calis(sikayet)
        sure = time.perf_counter() - bas
        if goster:                       # gösterilen değişikliği biz uygulayıp sınıyoruz
            for o in s.oneriler:
                try:                     # her öneri, öncekilerden sonraki dosyaya göre yeniden hazırlanır
                    taze = duzeltme.hazirla(alan, o.dosya, o.eski, o.yeni)
                    duzeltme.uygula(alan, taze, Path(gecici) / "yedek")
                except Exception:        # iki öneri çakıştıysa biri yeter
                    pass
        shutil.copy(BURASI / "tamir_gizli" / f"{ad}.py", kok / "test_zz_gizli.py")
        dogru = test_araci.calistir(kok).durum == "gecti"
        if ayrinti:
            _yaz(ajan.ozet(s, goster))
        return dogru, s.adim, sure


def main():
    p = argparse.ArgumentParser(description="Kod tamiri ölçümü")
    p.add_argument("--goster", action="store_true", help='"yalnız göster" modunu ölç')
    p.add_argument("--tekrar", type=int, default=1)
    p.add_argument("--ayrinti", action="store_true")
    a = p.parse_args()
    saglayici = OllamaSaglayici()
    if not saglayici.hazir():
        _yaz(f"Ollama açık değil ya da '{saglayici.model}' yüklü değil.")
        return
    sorular = json.loads((BURASI / "tamir_sorular.json").read_text(encoding="utf-8"))
    dogru_sayisi, sureler = 0, []
    for ad, sikayet in sorular.items():
        sonuclar = [dene(saglayici, ad, sikayet, a.goster, a.ayrinti) for _ in range(a.tekrar)]
        dogru_sayisi += sum(d for d, _, _ in sonuclar)
        sureler += [t for _, _, t in sonuclar]
        _yaz(f"{ad:18} {sum(d for d, _, _ in sonuclar)}/{a.tekrar} doğru   "
             f"adım: {', '.join(str(n) for _, n, _ in sonuclar)}")
    toplam = len(sorular) * a.tekrar
    _yaz(f"\nToplam: {dogru_sayisi}/{toplam} doğru, ortalama {sum(sureler) / toplam:.1f} sn")


if __name__ == "__main__":
    main()
