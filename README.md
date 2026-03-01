## Airport Gate Optimization

Bu proje, bir havalimanındaki **uçuş–gate atamasını** matematiksel programlama ile optimize eden interaktif bir web uygulamasıdır. Amaç, yolcuların terminal içinde yürüdüğü toplam mesafeyi en aza indirirken, gate kapasitesi ve zaman çakışması gibi operasyonel kısıtları sağlamaktır.

### Özellikler

- **Matematiksel model (MILP)**:  
  - Uçuş–gate ataması için `pulp` ile karma tamsayılı doğrusal programlama modeli kurulmuştur.  
  - Amaç fonksiyonu: yolcu sayısı × gate mesafesi çarpımlarının toplamını minimize eder.  
  - Kısıtlar:  
    - Her uçuş tam olarak bir gate’e atanır.  
    - Zamanları çakışan uçuşlar aynı anda aynı gate’i kullanamaz.  
    - Sadece belirli gate’ler **big** (geniş gövdeli) uçakları kabul edebilir.  
    - Halihazırda atanmış ve kalkış saati gelmemiş uçuşlar **kilitli (🔒)** kabul edilir, gate’i değişmez.

- **Web arayüzü (Flask + Bootstrap)**:  
  - Kullanıcı arayüzü `templates/index.html` ve `static/style.css` / `static/app.js` ile tasarlanmıştır.  
  - “Uçuş Ekle + Optimize” butonu ile yeni uçuş ekleme ve anlık optimizasyon yapılır.  
  - “Günü Optimize Et” ile mevcut tablo için manuel yeniden optimizasyon.  
  - “Sıfırla” ile sistemdeki tüm uçuşlar temizlenir.  
  - Gate panosu (Gate Board) üzerinden her gate’in altında atanmış uçuşlar ve mesafe bilgileri görselleştirilir.

- **Veri dosyaları**:  
  - `flights.csv`: uçuş listesi ve güncel atamalar.  
  - `gates.csv`: gate kimlikleri ve büyük uçak kabul durumu.  
  - `gate_distances.csv`: gate’ler arası (ve gate–terminal) mesafe matrisi.

---

## Mimari Genel Bakış

- **`optimizer.py`**  
  - `time_to_min(t: str)` ile `HH:MM` formatındaki saatleri dakikaya çevirir, format ve aralık kontrollerini yapar.  
  - `overlaps(ai, di, aj, dj)` ile iki uçuşun zaman aralıklarının çakışıp çakışmadığını belirler.  
  - `run_optimization(gates, distances, flights, buffer_minutes=0, now_hhmm=None)`  
    - Gate veri seti ve mesafe matrisini okur, iç mesafe sözlüğü oluşturur.  
    - Kilitli uçuşları (`assigned_gate` atanmış ve kalkış saati gelmemiş) tespit eder.  
    - Uçak tipine göre uygun gate kümelerini üretir, uygunsuz veri varsa detaylı hata mesajı döner.  
    - Amaç fonksiyonunu ve tüm kısıtları tanımlayıp modeli çözer, çözüm yoksa yine anlamlı hata üretir.  
    - Sonuç olarak her uçuş için atanmış gate, yürünecek mesafe ve maliyet gibi bilgileri döner.

- **`app.py`**  
  - Flask uygulamasını tanımlar, temel rotalar:  
    - `/` : Arayüz (`index.html`)  
    - `/api/flights` : Yeni uçuş ekleme + optimize etme (JSON POST)  
    - `/api/optimize` : Eldeki veriyi optimize etme  
    - `/api/reset` : Tüm uçuşları sıfırlama  
  - `validate_payload` fonksiyonu ile gelen uçuş verisini kontrol eder (saat formatı, passenger sayısı, preferred gate aralığı vb.).  
  - CSV dosyalarını okuma/yazma yardımcıları (`read_flights`, `write_flights`) ile durum kalıcı tutulur.

- **`templates/index.html` + `static/app.js` + `static/style.css`**  
  - Bootstrap tabanlı, modern ve responsive arayüz.  
  - JavaScript tarafında:  
    - API çağrıları (`/api/flights`, `/api/optimize`, `/api/reset`) için `fetch` kullanımı.  
    - Gate panosu ve uçuş tablosunun dinamik render edilmesi.  
    - Kullanıcıya hata/başarı mesajları gösterimi.

---

## Kurulum

### 1. Gereksinimler

- Python 3.10+ (önerilen)  
- Pip paketleri:  
  - `flask`  
  - `pandas`  
  - `pulp`

### 2. Sanal ortam (opsiyonel ama tavsiye edilir)

```bash
python -m venv venv
venv\Scripts\activate  # Windows
```

### 3. Gerekli kütüphanelerin kurulumu

```bash
pip install flask pandas pulp
```

---

## Uygulamayı Çalıştırma

Proje kök dizininde (`app.py` ile aynı klasör):

```bash
python app.py
```

Uygulama varsayılan olarak şu adreste çalışır:

- `http://127.0.0.1:5000`

Tarayıcıda bu adresi açarak arayüzü kullanabilirsiniz.

---

## Kullanım Akışı

1. Tarayıcıda arayüzü açın (`Airport Gate Optimizer`).  
2. Üst formdan yeni uçuş bilgilerini girin:  
   - **Flight ID** (ör. F11)  
   - **Arrival / Departure** saatleri (HH:MM formatında)  
   - **Preferred Gate** (1–10 arası)  
   - **Aircraft Type** (small / big)  
   - **Passengers** (pozitif tamsayı)  
3. **“Uçuş Ekle + Optimize”** butonuna basın:  
   - Uçuş sisteme eklenir.  
   - Model tekrar çözülür, tüm uçuşlar için gate atamaları güncellenir.  
4. Sol panelde uçuş listesi, sağ panelde gate panosunda güncel atamaları görebilirsiniz.  
5. **“Günü Optimize Et”** ile sadece mevcut uçuşları yeniden optimize edebilirsiniz.  
6. **“Sıfırla”** ile tüm uçuşları silip sistemi başlangıç durumuna döndürebilirsiniz.

Hata durumlarında (uygun gate bulunamaması, veri tutarsızlığı gibi) API kullanıcısına Türkçe açıklayıcı mesaj dönmektedir.

---

## Veri Dosyaları Hakkında

- **`flights.csv`**  
  Örnek kolonlar:  
  - `flight_id`  
  - `arrival`  
  - `departure`  
  - `preferred_gate`  
  - `aircraft_type` (small / big)  
  - `passengers`  
  - `assigned_gate` (model tarafından doldurulur)

- **`gates.csv`**  
  - `gate_id`  
  - `big_aircraft_allowed` (1: büyük uçak kabul eder, 0: sadece küçük uçak)

- **`gate_distances.csv`**  
  - `from_gate`  
  - `to_gate`  
  - `distance` (metre)

Bu dosyalar, havalimanı konfigürasyonuna göre kolayca güncellenebilir.

---

## Akademik / Rapor Amaçlı Kullanım

Bu proje, **havaalanı kapı atama problemi** (Airport Gate Assignment Problem) için örnek bir karar destek sistemi olarak kullanılabilir.  
Raporunuzda:

- Kullanılan **matematiksel model**,  
- Kısıtlar ve amaç fonksiyonu,  
- Farklı senaryolar için çözüm kalitesi (toplam yürüme mesafesi, gate doluluk oranları),  
- Kilitli uçuş mantığının gerçek operasyonlara yakınlığı  

gibi başlıklar altında bu kod tabanını referans gösterebilirsiniz.

---

## Lisans

Bu projeye özel bir lisans belirtilmediyse, varsayılan olarak sadece eğitim ve kişisel kullanım amaçlı değerlendirilmelidir.


