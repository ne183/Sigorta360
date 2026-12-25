# SİGORTA360 — Çalıştırılabilir MVP

## Gereksinimler
- Python 3.10+
- İnternet bağlantısı (ilk kurulumda paketleri indirmek için)

## Windows
1. ZIP dosyasını bir klasöre çıkarın.
2. Klasörde Komut İstemi / PowerShell açın.
3. `py -m venv .venv`
4. `.venv\\Scripts\\activate`
5. `pip install -r requirements.txt`
6. `uvicorn server:app --host 127.0.0.1 --port 8000`
7. Tarayıcıda http://127.0.0.1:8000 adresini açın.

## macOS / Linux
1. ZIP dosyasını çıkarın ve terminali klasörde açın.
2. `python3 -m venv .venv`
3. `source .venv/bin/activate`
4. `pip install -r requirements.txt`
5. `uvicorn server:app --host 127.0.0.1 --port 8000`
6. Tarayıcıda http://127.0.0.1:8000 adresini açın.

## MVP özellikleri
- Müşteri ve acente hesap kaydı / giriş / çıkış
- Rol bazlı ekranlar
- Teklif talebi oluşturma ve acente panelinde listeleme
- Acente müşteri listesi
- Acente tarafından müşteri hesabına poliçe kaydı
- SQLite veritabanı; veriler uygulama klasöründeki `sigorta360.db` dosyasında saklanır
- Telefon ve bilgisayara uyumlu web arayüzü

## Önemli sınırlar
Bu bir yerel geliştirme MVP'sidir; herkese açık internete doğrudan yayınlamayın.
Gerçek sigorta şirketi API bağlantısı, fiyat/teminat karşılaştırması, ödeme, poliçe düzenleme,
hasar entegrasyonu, e-posta/SMS doğrulama, KVKK metinleri ve güvenlik denetimi henüz yoktur.
Canlı kullanımdan önce uzman yazılım ekibi ve sigortacılık mevzuatı danışmanıyla üretim
altyapısı, yedekleme, izleme, erişim kontrolleri, rate limiting, HTTPS, gizli anahtar yönetimi
ve veri saklama/silme süreçleri tamamlanmalıdır.

Geliştirme için API dokümantasyonu: http://127.0.0.1:8000/docs
