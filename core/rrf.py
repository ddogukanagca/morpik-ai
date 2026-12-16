"""RRF (Reciprocal Rank Fusion = karşılıklı sıra birleştirme). Ekranı bilmez.

Sorun: BM25 skoru "12,4" gibi, anlam benzerliği ise "0,83" gibi çıkar. İki farklı ölçeği
toplayamayız. Çözüm: skorlara hiç bakma, yalnızca SIRAYA bak.
  Her listede bir parçanın sırası r (1 = en iyi) ise ona  1 / (k + r)  puan ver, listelerden gelen
  puanları topla. İki listede de üst sıralarda olan parça kazanır.
k=60 yumuşatma sayısıdır: 1. ile 2. sıra arasındaki fark dev olmasın diye.
"""
import ayarlar


def birlestir(sirali_listeler, k=None):
    """sirali_listeler: her biri parça kimliklerinin EN İYİDEN başlayan listesi.
    Döndürür: [(kimlik, rrf_skoru), ...] büyükten küçüğe."""
    k = ayarlar.RRF_K if k is None else k
    skorlar = {}
    for liste in sirali_listeler:
        for sira, kimlik in enumerate(liste, start=1):
            skorlar[kimlik] = skorlar.get(kimlik, 0.0) + 1.0 / (k + sira)
    return sorted(skorlar.items(), key=lambda x: (-x[1], str(x[0])))
