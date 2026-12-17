# Morpik AI

Masaüstünde duran piksel maskotlu, **internetsiz** çalışan dosya asistanı ve küçük kod tamiri ajanı (Windows).
Bir klasör seçersin; Morpik'e dosyanın yerini ya da içinde yazanları sorarsın, ya da Python hatasını buldurursun.
Dosyaların bilgisayarından çıkmaz: yapay zeka modelleri de bu bilgisayarda çalışır.

## Neler yapar

- **Dosya bulma:** "vize notu nerede?" → dosya, bulunduğu klasör, **Aç** ve **Klasörü göster**.
  Yanlış yazılan kelimede yakınını arar; birebir aynı dosyaları tek sonuçta toplar.
- **İçerikte arama:** PDF, Word, PowerPoint, metin ve kod dosyalarının içinde arar;
  geçtiği yeri sayfa/slayt numarasıyla gösterir.
- **Soruya cevap:** "deadlock nedir" → dosyalarındaki parçalardan kısa bir cevap ve kaynakları.
  Dosyalarında yoksa "bulamadım" der.
- Her sohbetin klasör ve dosyaları ayrıdır (ör. her ders için bir sohbet); geçmişten geri dönülür.
  Bir şey eklenmeyen sohbet, eklenen bütün klasörlerde arar.

## Kod tamiri (ajan)

Sohbet penceresindeki **Kod tamiri** düğmesi ayrı bir pencere açar: Python klasörünü seç, neyin yanlış olduğunu
yaz, **Başla**. Model tek cevap vermek yerine adım adım araç kullanır ve her sonuca bakıp sıradakine karar verir:

| Araç | Ne yapar | Onay ister mi |
|---|---|---|
| `klasor_ara` | dosyaları listeler, içlerinde kelime arar | hayır |
| `dosya_oku` | bir dosyayı okur | hayır |
| `kod_duzelt` | bir parçayı değiştirir (eski ve yeni hali gösterilir) | **evet** |
| `test_calistir` | `python -m unittest discover` | **evet**, her seferinde |

- **Düzelt** ya da **Yalnız göster** (hatalı satırı söyler, dosyaya dokunmaz).
- En fazla 10 adım; testler en fazla 60 saniye.
- Yalnız seçtiğin klasör; gizli dosyalar (`.env`, anahtar, şifre dosyaları) okunmaz; test dosyaları değiştirilmez.
- Yalnız `.py` dosyası değişir; eski hali `veri/yedek_kod` içine alınır, **Geri al** düğmesi var.
- "Düzeldi" yazısı modelin sözüne göre değil, test sonucuna göre çıkar.

Testler klasörde hazır olmalı (`test` ile başlayan `.py` dosyaları; alt klasördeyse `__init__.py` gerekir).

**Dikkat:** testi çalıştırmak, o klasördeki kodu senin yetkilerinle çalıştırmaktır; klasör sınırı bunu
durduramaz. Güvenmediğin bir projede onaylama.

## Gerekenler

- Windows 10 ya da 11.
- Yaklaşık 6 GB boş yer (yapay zeka modelleri yaklaşık 4 GB).
- Akıcı cevap için ekran kartı önerilir (denenen: RTX 5060 Laptop, 8 GB). Ekran kartı olmadan cevaplar
  çok yavaş olabilir; dosya bulma yine hızlıdır.

## Kurulum

1. **İndir:** bu sayfada yeşil **Code** düğmesi → **Download ZIP**.
2. **Engeli kaldır:** inen ZIP'e sağ tıkla → **Özellikler** → en alttaki **Engellemeyi kaldır** kutusunu
   işaretle → **Tamam**. (Atlarsan resimden yazı okuma çalışmaz.) Sonra ZIP'e sağ tıkla → **Tümünü ayıkla**.
3. **Python** kur: [python.org/downloads](https://www.python.org/downloads/) (3.13 ya da 3.14).
4. **Ollama** kur: [ollama.com/download](https://ollama.com/download).
5. Ayıklanan klasörü aç (içinde `main.py` olan), boş bir yere sağ tıkla → **Terminalde aç**.
   Komutları sırayla yapıştır:

   ```powershell
   py -m pip install -r requirements.txt
   ```

   ```powershell
   ollama pull qwen3.5:4b
   ```

   ```powershell
   ollama pull embeddinggemma
   ```

6. Çalıştır: klasördeki **`Morpik.bat`** dosyasına çift tıkla.

Ollama kurulu değilse de Morpik açılır: dosyaları adından ve içindeki kelimelerden bulur,
yalnız cevap yazmaz ve anlamca arama yapmaz. Morpik'i kapatmak için maskota sağ tıkla → **Kapat**.

## Kullanım

1. Maskota tıkla.
2. Yazı kutusunun solundaki **+** ile klasör, dosya ya da fotoğraf ekle (pencerenin üzerine sürüklemek de olur).
3. Sorunu yaz.

Başka bir klasörle çalışmak için sol üstteki geçmiş düğmesine basıp **Yeni sohbet** aç.
Sağ alttaki **?** düğmesi Morpik'in neler yapabildiğini anlatır.

Morpik yalnız seçtiğin klasörleri okur ve dosya silmez. Dosya değiştirdiği tek yer **Kod tamiri**'dir,
o da sen onaylarsan.
Program dosyalarını (`.exe`, `.bat` gibi) açmaz, yalnız klasörünü gösterir.

## Sınırlar

- ZIP/RAR içleri ve eski `.doc` / `.ppt` dosyaları okunmaz.
- Küçük bir yerel model yanlış cevap verebilir: cevabın altındaki kaynağa bak.

## Resimden yazı okuma (OCR)

Fotoğraflar (`png`, `jpg`, `bmp`) ve taranmış PDF'ler de okunur; Windows'un kendi Türkçe okuyucusu kullanılır,
ayrıca bir şey kurulmaz. El yazısı ve bulanık resimlerde hata yapabilir.

## Ölçüm

`eval/ornek` klasöründeki belgeler ve 30 soruyla:

```powershell
py -m eval.olcum
```

| Ölçüm (örnek set) | Sonuç |
|---|---|
| Cevabı olan soruda doğru dosya | 16/22 (soru, dosyadakinden çok farklı kelimelerle sorulunca kaçabiliyor) |
| Cevabı olmayan soruda "bulamadım" | 8/8 |

Deneme bilgisayarında (RTX 5060 Laptop, 8 GB): 133 dosyanın okunması ve anlam vektörleri yaklaşık 1 dakika
(yalnız ilk sefer), cevap 1-3 saniye. Model ilk kez belleğe yüklenirken bir dakikaya kadar bekletebilir.

### Kod tamiri ölçümü

`eval/tamir_ornekleri` içindeki 10 küçük bozuk proje (çoğu 5-20 satır, biri 4 dosya), `qwen3.5:4b`:

```powershell
py -m eval.tamir_olcum --tekrar 3
```

| Ölçüm | Sonuç |
|---|---|
| Düzelt, düşünme açık (kullanılan ayar) | 26/30, ortalama 16 sn |
| Düzelt, düşünme kapalı | 23/30, ortalama 8 sn |
| Yalnız göster (her örnek bir kez) | 6/10 |

"Doğru" sayılması için modelin görmediği gizli kontrollerin de geçmesi gerekiyor. En sık kaçan durum: aynı hata
birkaç satırdaysa model yalnız testin yakaladığını düzeltiyor. Bu yüzden "testler geçti" her şeyin doğru olduğu
anlamına gelmez. Örnekler küçük ve ayar bu örneklere bakılarak seçildi; gerçek projede başarı daha düşük olabilir.

## Yapısı

| Klasör | İş |
|---|---|
| `core/dosya` | klasör tarama, dosya okuma, parçalama |
| `core/arama` | adla bulma, BM25 (kelime), vektör (anlam), RRF birleştirme |
| `core/model` | sohbet akışı, Ollama |
| `core/tools` | kod tamiri: klasör sınırı, araçlar, ajan döngüsü |
| `ui` | maskot, sohbet balonu |
| `testler` | `py -m unittest discover -s testler -t .` |
| `eval` | ölçüm |

Lexend yazı tipi: OFL. İkonlar: Google Material Symbols (Apache 2.0).
