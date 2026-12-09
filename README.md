<h1 align="center">AnimLoid</h1>

<p align="center">
  <img src="docs/assets/animloid-avatar.jpeg" alt="AnimLoid görseli" width="180">
</p>

<p align="center">
  <strong>Anime severler için modern masaüstü arayüzlü (GUI) ve platformlar arası komut satırı (CLI) aracı</strong>
</p>

<p align="center">
  <a href="https://github.com/RetakJunior/AnimLoid/releases"><img src="https://img.shields.io/github/v/release/RetakJunior/AnimLoid?style=flat-square" alt="Release"></a>
  <a href="https://github.com/RetakJunior/AnimLoid/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue?style=flat-square" alt="License"></a>
  <a href="https://github.com/RetakJunior/AnimLoid/stargazers"><img src="https://img.shields.io/github/stars/RetakJunior/AnimLoid?style=flat-square" alt="Stars"></a>
  <a href="https://github.com/RetakJunior/AnimLoid/actions"><img src="https://img.shields.io/github/actions/workflow/status/RetakJunior/AnimLoid/tests.yml?style=flat-square" alt="Tests"></a>
</p>

<p align="center">
  <a href="#kurulum">Kurulum</a> •
  <a href="#özellikler">Özellikler</a> •
  <a href="#masaüstü-arayüzü-gui">Masaüstü (GUI)</a> •
  <a href="#kullanım">Kullanım</a> •
  <a href="#kaynaklar">Kaynaklar</a> •
  <a href="README-EN.md">English</a>
</p>

---

## Özellikler

### Masaüstü Arayüzü (GUI)

- **5 Farklı Tema Seçeneği** (Varsayılan: **Turuncu - Siyah**): Ayarlar üzerinden anlık geçiş yapılabilen *Turuncu - Siyah*, *Sarı - Siyah*, *Açık Ton*, *Koyu Ton* ve *Mavi - Siyah* temaları
- **AnimeciX Hesap Aktarımı & Google OAuth:** Tarayıcınızdaki (Firefox, Brave, Chrome vb.) açık oturumu otomatik algılama, Google OAuth ile giriş veya E-posta/Şifre & Cookie/Token aktarımı (oturum kalıcı olarak hatırlanır)
- **Profil, Son İzlemeler & Listelerim:** AnimeciX profil istatistikleri, son izlenen bölümler ve AnimeciX'te oluşturduğunuz özel listeler (**Listelerim** sekmesi)
- **Ücretsiz ve Kalıcı Bulut Yedekleme:** PC sıfırlansa bile izleme geçmişinizi, listelerinizi ve ayarlarınızı koruyan *GitHub Gizli Gist*, *AniList Bulut* ve *Taşınabilir JSON* yedekleme/kurtarma
- **Yüksek Hız & Performans:** Thread-local SQLite WAL bağlantısı, disk afiş önbelleği, 15 dakikalık bölüm önbelleği ve uzun seriler (1000+ bölüm) için parçalı liste çizimi

### Çoklu Kaynak Desteği

- **Türkçe**: Animecix, Turkanime, Anizle
- **İngilizce**: HiAnime, AllAnime

### Akıllı İzleme

- MPV entegrasyonu ile yüksek kaliteli HLS/MP4 yayınları
- Kaldığınız yerden devam etme (dakika bazında)
- İzleme geçmişi ve istatistikler
- Tamamlanan (✓) ve devam eden (●) bölüm işaretleri

### Güçlü İndirme Sistemi

- **Aria2** ile çoklu bağlantılı hızlı indirme
- **yt-dlp** ile karmaşık yayın desteği
- Kuyruk sistemi ve eşzamanlı indirme
- Yarım kalan indirmeleri devam ettirme
- Akıllı dosya isimlendirme (`Anime Adı - S1B1.mp4`)

### Yerel Kütüphane

- İndirilen animeleri otomatik tarama
- Harici disk desteği (USB, HDD)
- Çevrimdışı anime indexleme
- Tüm kaynaklarda arama

### Ek Özellikler

- SQLite veritabanı (hızlı ve güvenilir)
- İndirme tamamlandığında sistem bildirimi
- Discord RPC entegrasyonu (izlediğiniz anime Discord'da görünsün)
- Arama geçmişi
- Debug modu ve loglama
- Otomatik güncelleme kontrolü

---

## Kurulum

### Kolay Kurulum (Linux — PyQt5 / Paket Kurmadan)

Depoyu klonladıktan sonra tek komutla kurabilirsiniz (`install.sh`, varsa bağımsız çalıştırılabilir dosyayı kurar veya izole sanal ortam oluşturarak masaüstü kısayolu ekler):

```bash
git clone https://github.com/RetakJunior/AnimLoid.git
cd AnimLoid
./install.sh
```

Tek-dosya bağımsız Linux çalıştırılabilir paketi (`dist/AnimLoid`) derlemek için:

```bash
./packaging/linux/build-standalone.sh
```

### PyPI (Evrensel)

```bash
pip install animloid
```

### Portable

[Releases](https://github.com/RetakJunior/AnimLoid/releases) sayfasından platformunuza uygun dosyayı indirin.

### Geliştirici Kurulumu

```bash
git clone https://github.com/RetakJunior/AnimLoid.git
cd AnimLoid
pip install -e .
```

---

## Kullanım

### Masaüstü Arayüzü (GUI)

```bash
animloid
# veya kaynak koddan:
python3 gui_main.py
```

### Komut Satırı (CLI) & Klavye Kontrolleri

```bash
python3 weeb_app_entry.py
```

| Tuş      | İşlev                     |
| -------- | ------------------------- |
| `↑` `↓`  | Menüde gezinme            |
| `Enter`  | Seçim yapma               |
| `s`      | Anime Ara (Ana menüde)    |
| `d`      | İndirmeler (Ana menüde)   |
| `w`      | İzlediklerim (Ana menüde) |
| `c`      | Ayarlar (Ana menüde)      |
| `q`      | Çıkış (Ana menüde)        |
| `Ctrl+C` | Geri dön / Çıkış          |

**Not:** Tüm kısayollar Ayarlar > Klavye Kısayolları menüsünden özelleştirilebilir.

---

## Kaynaklar

| Kaynak    | Dil       |
| --------- | --------- |
| Animecix  | Türkçe    |
| Turkanime | Türkçe    |
| Anizle    | Türkçe    |
| HiAnime   | İngilizce |
| AllAnime  | İngilizce |

---

## Ayarlar

Yapılandırma: `~/.weeb-cli/weeb.db` (SQLite)

| Ayar                       | Açıklama          | Varsayılan             |
| -------------------------- | ----------------- | ---------------------- |
| `theme`                    | Uygulama teması   | `orange_black`         |
| `aria2_enabled`            | Aria2 kullanımı   | `true`                 |
| `max_concurrent_downloads` | Eşzamanlı indirme | `3`                    |
| `download_dir`             | İndirme klasörü   | `./weeb-downloads`     |
| `discord_rpc_enabled`      | Discord RPC       | `false`                |
| `debug_mode`               | Debug loglama     | `false`                |

---

## Lisans

Bu proje [GNU GPL v3.0](LICENSE) lisansı ile lisanslanmıştır.

---

<p align="center">
  <a href="https://github.com/RetakJunior/AnimLoid/issues">Sorun Bildir</a>
</p>
