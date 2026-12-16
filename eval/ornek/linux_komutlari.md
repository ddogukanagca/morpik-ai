# Linux Komutları

## Dosya izinleri
chmod komutu dosya ve klasör izinlerini değiştirir. Örnek: chmod 640 rapor.txt
Sahibine okuma ve yazma, gruba yalnız okuma izni verir; diğerlerine izin vermez.
chown komutu dosyanın sahibini değiştirir.

## Süreç yönetimi
ps komutu çalışan süreçleri listeler. kill komutu bir sürece sinyal gönderir; kill -9 süreci zorla bitirir.

## Zamanlanmış görevler
crontab -e ile belirli saatlerde kendiliğinden çalışacak görevler tanımlanır.

## Paket yönetimi
Debian tabanlı sistemlerde apt install komutu yazılım kurar, apt update paket listesini yeniler.
