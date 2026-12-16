# İşletim Sistemleri Notları

## Süreç
Süreç (process), çalışmakta olan programdır. Her sürecin kendine ait bellek alanı vardır.
İşletim sistemi süreç bilgilerini süreç denetim bloğunda (PCB) tutar.

## Ölümcül kilitlenme (deadlock)
İki ya da daha çok süreç, birbirinin elindeki kaynağı beklerse hiçbiri ilerleyemez; buna deadlock denir.
Oluşması için dört koşul birlikte gerekir: karşılıklı dışlama, tut ve bekle, kesintiye uğratamama,
döngüsel bekleme.

## Zamanlama
Round Robin algoritmasında her süreç sırayla sabit bir zaman dilimi (quantum) kadar çalışır.
FCFS algoritmasında süreçler geliş sırasıyla çalışır; uzun bir iş arkadakileri bekletir (konvoy etkisi).

## Sanal bellek
Sanal bellek, diskteki alanı kullanarak programlara fiziksel bellekten daha büyük bir adres alanı sunar.
Gereken sayfa bellekte yoksa sayfa hatası (page fault) oluşur ve sayfa diskten getirilir.
