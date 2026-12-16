"""BM25: kelime araması, sıfırdan yazıldı. Ekranı bilmez.

Fikir: bir sorgu kelimesi bir parçada ne kadar işe yarar?
  1) Parçada çok geçiyorsa daha ilgili        (ama sonsuza kadar artmaz: 10. tekrar 2. kadar değerli değil)
  2) Çok az parçada geçen kelime daha değerli  ("deadlock" nadir, "sistem" her yerde: nadir olan ayırt eder)
  3) Kısa parçada geçmesi, uzun parçada geçmesinden daha değerli (uzun metinde rastlantıyla geçebilir)

Formül (Okapi BM25), her sorgu kelimesi t için toplanır:
  skor(parça) = Σ  IDF(t) * ( tf * (k1 + 1) ) / ( tf + k1 * (1 - b + b * uzunluk / ortalama_uzunluk) )
  IDF(t) = ln( 1 + (N - n + 0.5) / (n + 0.5) )      N = toplam parça sayısı, n = t'yi içeren parça sayısı
  tf = t'nin o parçada kaç kez geçtiği
"""
import math
from collections import Counter, defaultdict

import ayarlar


class BM25:
    def __init__(self, belgeler, k1=None, b=None):
        """belgeler: her biri kelime listesi olan bir liste (metin_isleme.kelimelere_ayir çıktısı)."""
        self.k1 = ayarlar.BM25_K1 if k1 is None else k1
        self.b = ayarlar.BM25_B if b is None else b
        self.n = len(belgeler)
        self._uzunluk = [len(b) for b in belgeler]
        self._ortalama = sum(self._uzunluk) / self.n if self.n else 0.0
        # Ters indeks: kelime -> [(belge_no, kaç_kez), ...]. Aramada yalnızca sorgu kelimelerinin
        # geçtiği parçalara bakılır; bütün parçaları tek tek taramaya gerek kalmaz.
        self._indeks = defaultdict(list)
        for no, kelimeler in enumerate(belgeler):
            for kelime, adet in Counter(kelimeler).items():
                self._indeks[kelime].append((no, adet))

    def _idf(self, kelime):
        n_t = len(self._indeks.get(kelime, ()))
        return math.log(1 + (self.n - n_t + 0.5) / (n_t + 0.5))

    def skorla(self, sorgu_kelimeleri):
        """Sorguyla eşleşen parçaların {belge_no: skor} sözlüğü. Eşleşmeyenler yer almaz."""
        skorlar = defaultdict(float)
        for kelime in set(sorgu_kelimeleri):        # sorguda tekrar eden kelime iki kez sayılmasın
            idf = self._idf(kelime)
            for no, tf in self._indeks.get(kelime, ()):
                uzunluk_orani = self._uzunluk[no] / self._ortalama if self._ortalama else 0
                payda = tf + self.k1 * (1 - self.b + self.b * uzunluk_orani)
                skorlar[no] += idf * tf * (self.k1 + 1) / payda
        return dict(skorlar)

    def en_iyi(self, sorgu_kelimeleri, adet):
        """En yüksek skorlu `adet` parça: [(belge_no, skor), ...] büyükten küçüğe."""
        sirali = sorted(self.skorla(sorgu_kelimeleri).items(), key=lambda x: (-x[1], x[0]))
        return sirali[:max(0, adet)]
