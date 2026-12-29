# BeatAnalyzer

**Sürüm 0.7.1** · [Değişiklikler](CHANGELOG.md) · [Lisans](LICENSE) · [English](README.md) · [Deutsch](README.de.md) · **Türkçe**

BeatAnalyzer bir şarkıdaki **beat'leri, downbeat'leri, tempoyu ve ölçüyü** bulur ve **DaVinci Resolve**'a aktarır: **ses
klibinizde renkli marker'lar** ve şarkının altında bir **Subtitle Track** olarak. Analiz bilgisayarınızda çalışır. Onu
Resolve içindeki bir pencereden başlatır ya da tarayıcıdaki web uygulamasını kullanırsınız.

![DaVinci Resolve'da BeatAnalyzer: klipte marker'lar, ölçü ve beat bilgili subtitle'lar](docs/images/resolve-result.png)

## BeatAnalyzer neler yapar

- **Yalnızca beat değil, ölçü:** her beat'in hangi ölçüde ve ölçünün neresinde olduğu bellidir. Ölçünün ilk beat'ine,
  yani “1”e, downbeat denir.
- **Resolve'da marker'lar ve subtitle'lar:** ölçünün her beat'i için bir renk; yanında ölçü, beat, zaman, tempo ve
  confidence – kırpılmış kliplerde de.
- **Resolve penceresinden analiz:** klibi seçin, *Analiz et*'e basın, hepsi bu.
- **Düzeltme:** girişlerde ve break'lerde de düzenli bir ölçü ızgarası. Ne kadar sıkı olacağını siz belirlersiniz.
- **Kesmeden önce kontrol:** beat ızgaralı dalga biçimi, algılanan beat'lerde metronom, döngü, tempo eğrisi.
- **Izgarayı tek tıkla ayarlama:** BeatAnalyzer düzeltmeyi önerir ve önizlemesini gösterir; tüm şarkı ya da yalnızca bir
  bölüm için.
- **Şarkı yapısı ve cue işaretleri:** bölüm değişimleri ve kendi işaretleriniz Resolve'a kendi renklerinde marker olarak
  gider.
- **Biçimler:** MP3, WAV, FLAC, AAC/M4A, OGG ve Opus. Resolve ve Audacity için, ayrıca MIDI, CSV ve JSON olarak dışa
  aktarma.
- **İki model:** beat_this (MIT, ticari işler için de) veya md_beat_this (yalnızca ticari olmayan kullanım).
- **Yerel ve üç dilde:** dosya yükleme yok, hesap yok. İngilizce, Almanca ve Türkçe.

## İçindekiler

[Gereksinimler](#gereksinimler) · [Kurulum](#kurulum) · [DaVinci Resolve](#davinci-resolve) · [Web uygulaması](#web-uygulaması) · [Dışa aktarma](#dışa-aktarma) ·
[Güncelleme](#güncelleme) · [Komut satırı](#komut-satırı) · [Sorun giderme](#sorun-giderme) · [Diller](#diller) · [Modeller ve lisanslar](#modeller-ve-lisanslar) · [Katkıda bulunanlar](#katkıda-bulunanlar)

## Gereksinimler

| Ne | Sürüm | Not |
|---|---|---|
| Windows | 10 veya 11 | Linux ve macOS da olur |
| Python | 3.10 – 3.13 | [python.org](https://www.python.org/downloads/) adresinden en yeni sürümü değil, 3.13'ü alın. Python kurulumunda alttaki *Add python.exe to PATH* kutusunu işaretleyin. BeatAnalyzer kurulumu sürümü denetler |
| DaVinci Resolve **Studio** | 21 | Yalnızca Resolve'daki pencere için. Ücretsiz sürüm pencereli betiklere izin vermez; web uygulaması Resolve olmadan da çalışır |
| NVIDIA ekran kartı | isteğe bağlı | İşlemciden çok daha hızlıdır. Sürücü CUDA 12.6 veya daha yenisini desteklemeli, RTX 50 kartları için 12.8 |
| Disk alanı | NVIDIA kartıyla yaklaşık 8 GB, kartsız 4 GB | Çoğu, `venv\` klasöründeki PyTorch. Kurulum sırasında C: sürücüsünde 7 GB'a kadar ek alan gerekir; bunun yarısı orada pip'in önbelleğinde kalır |

Windows, Python 3.13, GeForce RTX 5080 ve DaVinci Resolve Studio 21 ile denendi. Tüm paket sürümleri
[docs/tested-environment.md](docs/tested-environment.md) dosyasındadır.

## Kurulum

### Windows

1. [BeatAnalyzer.zip](https://github.com/fardem/beatanalyzer/releases/latest/download/BeatAnalyzer.zip) dosyasını
   indirin.
2. ZIP dosyasına sağ tıklayın → *Tümünü ayıkla*. En iyisi, adında boşluk olmayan bir klasör, örn. `C:\BeatAnalyzer`.
3. `install_and_run.bat` dosyasına çift tıklayın. Dosya internetten geldiği için Windows uyarırsa: *Daha fazla bilgi* →
   *Yine de çalıştır*.
4. Tarayıcı <http://localhost:8000> adresini açana kadar bekleyin. İlk çalıştırma birkaç dakika sürer: PyTorch,
   NVIDIA kartıyla 3,5 GB'a kadar, kartsız 0,6 GB'lık bir indirmedir.
5. DaVinci Resolve'u yeniden başlatın. Betik artık **Workspace → Scripts → BeatAnalyzer_Markers** altındadır.

**Bundan sonra** BeatAnalyzer'ı `start.bat` ile başlatın. Zaten çalışıyorsa ikinci başlatma yalnızca web uygulamasını
açar. Siyah pencere web uygulamasının sunucusudur; onu kapatırsanız web uygulaması da kapanır.

PyTorch, beat_this ve diğer Python paketleri `venv\` klasörüne kurulur; bilgisayarınızdaki Python olduğu gibi kalır.
Kurulumun kaydı `install_log.txt` dosyasındadır.

**Kaldırma:** BeatAnalyzer klasörünü ve şu Resolve betiğini silin:
`%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility\BeatAnalyzer_Markers.lua`. Bunların dışında
model (81 MB, bkz. [Modeller ve lisanslar](#modeller-ve-lisanslar)) ve pip'in `%LOCALAPPDATA%\pip\cache` içinde
sakladığı indirmeler kalır.

### Linux / macOS

```bash
./install_and_run.sh
```

Aynı ZIP dosyasını ayıklayın ve betiği o klasörde terminalden çalıştırın; sonraki başlatmalar için de onu kullanın.
Modeli ilk analiz indirir, bu yüzden o analiz internet ister. Linux'ta pip her zaman NVIDIA kartları için olan PyTorch
sürümünü alır: böyle bir kart olmasa da diskte yaklaşık 7 GB.

## DaVinci Resolve

### Betiği kurma

Bilgisayarda Resolve varsa kurulum betiği de kurar; güncelleme onu güncel tutar. Resolve'u sonradan kurduysanız
`install_and_run.bat`'ı yeniden çalıştırın. Ya da bir şarkıyı analiz edip *Dışa aktar → DaVinci Resolve → Resolve'a
kur*'a tıklayın. Ardından Resolve'u bir kez yeniden başlatın.

### Pencere

**Workspace → Scripts → BeatAnalyzer_Markers** ile açılır. Bunun için web uygulamasının çalışması gerekmez.

<img src="docs/images/resolve-window.png" alt="Resolve'da BeatAnalyzer penceresi" width="560">

1. Media Pool'da bir ses klibi seçin. Pencerenin üstünde şarkı ve açık Timeline görünür.
2. Modeli seçin: *beat_this* standarttır, ticari işler için de uygundur.
3. **Analiz et**'e basın. Marker'lar ve subtitle'lar kendiliğinden gelir.
4. *Sonraki klip* seçime döner, *Tamam* pencereyi kapatır; pencere ayarlarını hatırlar.

Marker'lar eklenmeye başlayana kadar iptal edebilirsiniz; o ana kadar projenizde hiçbir şey değişmez.

*Seçili klibi analiz et* yerine **JSON yükle**, web uygulamasından gelen bir marker JSON dosyasını alır;
düzeltmeleriniz, cue işaretleriniz ve bölümler içindedir. *Marker'ları ekle* bunları klibe aktarır.

**md_beat_this** yalnızca ticari olmayan kullanım içindir. Bunu her seferinde bir kutuyu işaretleyerek onaylarsınız;
işaret eksikse yanında “← kutuyu işaretleyin” yazar.

<img src="docs/images/resolve-window-md.png" alt="Lisans notuyla md_beat_this" width="560">

**Düzeltme** (%0 = kapalı, varsayılan %90): beat_this her “1”e tek tek karar verir; bu yüzden girişlerde ve break'lerde
2 veya 3 beat'lik ölçüler oluşur. Düzeltme tam ölçüleri saymaya devam eder ve yalnızca modelin açıkça yeni bir “1”
duyduğu yerde yeniden başlar. Beat'lerin kendisi hiç değişmez. md_beat_this için düzeltme yoktur.

> **Güçlü rubato, free jazz, sabit ölçüsü olmayan müzik: Düzeltme'yi %0 yapın.** Yoksa müzikte olmayan yerlerde ölçü
> çizgileri olur. Bu tür müzikte beat'ler de daha belirsizdir; sonucu kulakla kontrol edin.

**Resolve'daki çıktı:**

- *Timeline'da Subtitle Track oluştur:* şarkı açık Timeline'daysa, şarkının bulunduğu her ses izi kendi Subtitle
  Track'ini alır.
- *Marker renklerini ayarla:* ölçünün her beat'i için bir renk ya da *marker yok*; ayrıca cue işaretleri ve bölüm
  değişimleri için renkler. Küçük kareler geçerli seçimi gösterir; adı ipucunda yazar.

**Sonuç** renkli bir kutuda yazar: yeşil = her şey tamam, sarı = bir şey eksik ya da bir soru var, kırmızı = hata.

**BeatAnalyzer marker'larını kaldır** önce sorar, sonra marker'ları, Subtitle Track'leri ve subtitle kliplerini
kaldırır. Elle eklediğiniz marker'lar kalır. Pencere ilerlemeyi gösterir; daha erken kapatırsanız işin bitmesini bekler.

### Ne elde edersiniz

![Klipte marker'lar, şarkının altında Subtitle Track](docs/images/resolve-timeline.png)

- **Marker'lar**, Media Pool'daki klipte ve açık Timeline'daki şarkı kliplerinde: kırmızı = downbeat, camgöbeği = diğer
  beat'ler, sarı = cue işareti, mor = bölüm değişimi. Notu örneğin şöyledir:
  `Ölçü 2 – Beat 1 | 1,880 s | 130,9 BPM | Confidence %100`.
- **Aynı “1” üzerindeki cue işareti ve bölüm değişimi** tek marker olur: rengi cue işaretinin rengidir, adında ikisi de
  yazar, örn. `Cue 1 · Bölüm B ▲ +6 dB – Ölçü 33`.
- **Subtitle'lar**, her beat için bir tane; Subtitle Track'te ve Media Pool'daki **BeatAnalyzer** klasöründe
  `<şarkı>.srt` olarak:

  ```
  Downbeat (1)
  Ölçü 2 – Beat 1
  00:01.880 – 130,9 BPM
  Confidence %100
  ```

Confidence, modelin ne kadar emin olduğunu söyler; md_beat_this bu değeri vermez. Yeni bir çalıştırma, öncekinin
marker'larının ve track'lerinin yerini alır.

### MP3

Resolve bazı MP3 dosyalarını, analiz edildiklerinden biraz daha geç çalar. BeatAnalyzer gecikmeyi dosyadan okur,
marker'ları ve subtitle'ları bu kadar kaydırır ve değeri gösterir.

## Web uygulaması

`start.bat`, web uygulamasını <http://localhost:8000> adresinde açar.

### Adımlar

![Web uygulamasının başlangıç sayfası](docs/images/web-start.png)

1. **Modeli seçin** ve altında *Düzeltme*'yi ayarlayın. md_beat_this lisansı her oturumda bir kez sorar.
2. **Şarkıyı pencereye sürükleyin**; neresi olduğu fark etmez, sonuç sayfasında da olur. Ya da *göz atın*'a tıklayın.
   *İptal* her zaman mümkündür.
3. **Kontrol edin** ve gerekirse [düzeltin](#izgarayı-ve-beatleri-düzeltme).
4. Sağ üstten **Dışa aktar**.

Üst satır analizin neyle yapıldığını gösterir, örn. `beat_this · CUDA (RTX 5080)`.

### Sonuç sayfası

![Web uygulamasında sonuç](docs/images/web-result.png)

| Panel | Ne işe yarar |
|---|---|
| Kutucuklar | Yaklaşık 0,1 BPM doğrulukla tempo, ölçü, ölçü sayısı, tempo kararlılığı. “% ölçü” = modelin kendisi ölçülerin bu kadarında bu ölçüyü saydı. “Izgara düzenli” = beat aralıkları en çok ±15 ms oynuyor |
| Dalga biçimi ve beat ızgarası | Ölçüler ve beat'ler çizgi olarak, üzerlerinde modelin beat (BAF) ve downbeat (DAF) eğrileri, cue işaretleri sarı bayrak olarak. Sarı kesikli çizgiler: model burada emin değil. 5 – 60 sn yakınlaştırma, büyüteç ve genel bakış; oradaki mavi çerçeve gördüğünüz bölümdür |
| Oynatıcı ve metronom | Algılanan beat'lerde metronom, “1”de daha tiz bir klikle. Bölüm (sarı A-B) veya tüm şarkı (yeşil) için döngü, 0,5× – 1,5× hız. *Tap tempo* dokunuşunuzu algılanan tempoyla karşılaştırır |
| Şarkı yapısı ve canlı | Şarkının nerede yükseldiği (▲), sakinleştiği (▼) veya değiştiği (◆); aynı kısımlar aynı harfi alır. *Cue koy*, çalma konumundaki beat'i işaretler. Çalarken ölçü sayacı ve canlı spektrum nerede olduğunuzu ve sonraki bölümün ne zaman geldiğini gösterir |
| Beat Kanıtları ve Ölçü Ayarı | Kick, snare ve hi-hat şeritleri, 1× veya 2× yükseklikte. Katlanmış ölçü tüm ölçüleri üst üste koyar ve kick'in “1”de olup olmadığını gösterir. Düzeltmeler yanındadır |
| Tempo | Şarkı boyunca tempo ve her temponun ne sıklıkta geçtiği. Tempo düzenliyken kapalıdır |
| Beat tablosu | Her beat; zamanı, aralığı, temposu ve confidence değeriyle. Beat başına tempo yaklaşık 4 ölçünün ortalamasıdır. Çal düğmesi o beat'ten başlatır |

Başlığa tıklamak paneli daraltır, önündeki tutamak (⋮⋮) onu taşır. En alttaki *Görünümü sıfırla* varsayılan görünüme
döner.

![Şarkı yapısı ve canlı görünüm](docs/images/web-structure-live.png)

### Tuşlar

| Tuş | Etkisi |
|---|---|
| Boşluk | oynat ve duraklat |
| ← → | bir beat geri veya ileri, Shift ile “1”den “1”e |
| M | en yakın beat'e cue işareti, Shift ile en yakın “1”e |
| Ctrl + Z | son ızgara düzeltmesini geri al |
| Shift + tık, Alt + tık | dalga biçiminde beat ekle veya sil; en çok 30 sn görünürken |
| Escape | iletişim kutusunu kapat |

Tuşlar metin alanları dışında her yerde çalışır; açık bir iletişim kutusunda yalnızca Escape geçerlidir. Bir kaydırıcı
veya hız listesi seçiliyken ← → onu değiştirir.

### Izgarayı ve beat'leri düzeltme

- **“1” yanlış yerde:** *−1 beat* veya *+1 beat*. **Metronom vuruşların arasına düşüyor:** *−½ beat* veya *+½ beat*.
  **İki kat hızlı ya da yarı hızda sayılmış:** *Tempo ½×* veya *Tempo 2×*.
- **Başka ölçü:** *Ölçü başına beat* 2 – 7. BeatAnalyzer kendiliğinden yalnızca 2, 3, 4 ve 6 beat'lik ölçüleri algılar;
  5/4 ve 7/8'i burada ayarlayın.
- **Öneri:** ızgara müziğe uymuyorsa burada bir düzeltme önerilir; katlanmış ölçüde kesikli çizgiyle görünür. *Uygula*
  onu kabul eder.
- **Kapsam:** *Tüm şarkı* ya da yalnızca mavi çerçevedeki *Bölüm*.
- **Tek tek beat'ler** beat tablosunda: 10 ms kaydırın, “1” yapın (`1/X`), ekleyin (+) veya silin (çöp kutusu).

*Geri al* ve *Sıfırla* tüm düzeltmeler için geçerlidir. *Ölçü* kutucuğundaki *Düzeltme* ölçüleri yeniden yerleştirir;
kendi düzeltmeleriniz kalır. Hepsi her dışa aktarmaya girer.

### Neler kaydedilir

- **Düzeltmeler ve cue işaretleri** şarkı başına, son 50 çalışma. Aynı şarkıyı, başka bir adla bile, yeniden
  yüklediğinizde web uygulaması bunları sunar. *Uygula* yalnızca yapıldıkları modelle çalışır.
- **Ayarlar:** düzeltme, ses düzeyleri, metronom, hız ve panellerin sırası. Hepsi yalnızca bu tarayıcıda kalır.

### Sunucu olmadan

Sunucu yanıt vermezse web uygulaması bunu bildirir: `start.bat`'ı çalıştırın ve *Yeniden dene*'ye tıklayın. *Tarayıcıda
kaba analiz yap* sunucusuz da çalışır, ama tempo ve “1” o zaman çoğu kez yanlış olur; sonuç ve JSON dosyaları
bunu belirtir.

## Dışa aktarma

| Biçim | Dosya | Ne için |
|---|---|---|
| DaVinci Resolve | `<ad>_resolve_markers.json` | Resolve penceresinde *JSON yükle* |
| Audacity | `<ad>_audacity_labels.txt` | *Dosya → İçe aktar → Etiketler*, cue işaretleri ve bölümlerle |
| JSON | `<ad>_beat_this.json` | beat'ler, ölçüler, tempo ve confidence, örn. kendi betikleriniz için |
| MIDI | `<ad>_click_track.mid` | DAW için klik izi; tempo şarkıyı izler |
| CSV | `<ad>_beats.csv` | zaman, ölçü, beat, tempo ve confidence tablosu |

## Güncelleme

Yeni bir sürüm olduğunda web uygulamasının üst satırında **Güncelle x.y.z** düğmesi görünür. Ya da `update.bat`
dosyasına çift tıklayın. Ardından BeatAnalyzer'ı `start.bat` ile yeniden başlatın.

Değiştirilen dosyalar `update-backup\<eski sürüm>\` klasörüne gider. Kurulu bir Resolve betiği de güncellenir, Python
paketleri yalnızca gerekirse. Güncelleme, `git clone` ile oluşturulmuş bir klasöre dokunmaz; orada `git pull` kullanın.

## Komut satırı

Windows'ta bir ses dosyasını `run_cli.bat` üzerine bırakın. JSON dosyaları sonra şarkının yanındadır; analiz başarısız
olursa nedeni pencerede yazar. Ya da seçeneklerle:

```bash
venv\Scripts\python.exe backend\analyze_cli.py song.mp3
```

| Seçenek | Etkisi |
|---|---|
| `--export-json YOL` | beat'ler, ölçüler ve tempoyla JSON (varsayılan: `<ad>_beat_this.json`) |
| `--export-resolve YOL` | Resolve için marker JSON (varsayılan: `<ad>_resolve_markers.json`) |
| `--only-downbeats` | Resolve marker'ları yalnızca downbeat'lerde |
| `--export-audacity YOL` | Audacity etiket izi |
| `--export-csv YOL` | CSV tablosu |
| `--model beat_this\|md_beat_this` | analiz modeli (`md_beat_this` yalnızca ticari olmayan) |
| `--no-smooth-bars` | düzeltme olmadan |
| `--protect 0.5…1` | düzeltmenin gücü: 0.95 = %90 (varsayılan), 1 = %100 |
| `--ffmpeg-dir YOL` | `ffmpeg` klasörü; yalnızca PyAV adlı Python paketi eksikse kullanılır |

Linux ve macOS'ta Python yolu `venv/bin/python` olur. Komut satırı ve Resolve penceresi AIFF, ALAC ve WMA da okur.

## Sorun giderme

| Mesaj / davranış | Neden | Çözüm |
|---|---|---|
| “Python was not found on this PC” | Python yok ya da PATH'te değil | Python 3.13'ü *Add python.exe to PATH* işaretli olarak kurun, sonra `install_and_run.bat`'ı yeniden çalıştırın |
| “BeatAnalyzer needs Python 3.10 to 3.13” | Python çok eski | Python 3.13'ü yanına kurun, sonra `install_and_run.bat`'ı yeniden çalıştırın |
| Başlatırken “BeatAnalyzer … is still running” | eski bir sürüm hâlâ çalışıyor | diğer siyah pencereyi kapatın |
| Başlatırken “Another program uses port 8000” | portu başka bir program kullanıyor | onu kapatın; ya da komut isteminde önce `set PORT=8001`, sonra `start.bat` |
| “Yerel sunucu yanıt vermedi” | siyah pencere kapalı | `start.bat`'ı çalıştırın, *Yeniden dene* |
| Üst satırda “librosa (yedek) – beat_this kurulu değil” | kurulum sırasında internet yoktu ya da BeatAnalyzer hâlâ çalışıyordu | BeatAnalyzer'ı kapatın, `install_and_run.bat`'ı yeniden çalıştırın |
| Üst satırda “librosa (yedek) – model yüklenemedi” | model ilk kez yüklenirken (yaklaşık 80 MB) internet yoktu | interneti kontrol edin, şarkıyı yeniden analiz edin |
| NVIDIA kartı olduğu hâlde üst satırda “beat_this · CPU” | PyTorch'un CPU sürümü kurulu ya da sürücü çok eski | sürücüyü güncelleyin, `install_and_run.bat`'ı yeniden çalıştırın. Belirli bir sürüm için önce `set BEATANALYZER_TORCH=cu126` (veya `cu128`, `cpu`) |
| *Workspace → Scripts* altında `BeatAnalyzer_Markers` yok | Resolve yeniden başlatılmadı | Resolve'u yeniden başlatın; olmazsa `install_and_run.bat`'ı yeniden çalıştırın |
| Resolve'da “BeatAnalyzer'ın Python'u bulunamadı” | betik elle kopyalandı ya da BeatAnalyzer klasörü taşındı | `start.bat`'ı çalıştırın: klasörü ve Python'u betiğe yeniden yazar. Sonra pencereyi yeniden açın |
| Resolve'da hiçbir şey olmuyor | ücretsiz sürüm betik pencerelerine izin vermiyor | DaVinci Resolve Studio kullanın |
| “… FLAC dosyası bir ID3 etiketiyle başlıyor” | bir etiketleme programı verinin önüne MP3 etiketi yazmış; tarayıcılar ve Resolve bunu reddeder | etiketi kaldırın: `ffmpeg -i "song.flac" -map 0 -c copy yeni.flac` |
| Güncelleme “No release found” diyor | henüz sürüm yok ya da depo özel | özel depoda `BEATANALYZER_GITHUB_TOKEN` değişkenine okuma token'ı atayın |

`debug_system.bat`, `debug_report.txt` dosyasına Python, paketler ve ekran kartı hakkında bir rapor yazar.

## Diller

Web uygulaması ve Resolve penceresi İngilizce, Almanca ve Türkçe konuşur. Dili web uygulamasının üstünden
değiştirirsiniz; Resolve penceresi bir sonraki açılışta buna uyar. Resolve terimleri (Marker, Subtitle Track, Media Pool
…) ile beat, downbeat ve confidence İngilizce kalır; siyah pencerelerdeki ve komut satırındaki her şey de öyle.

## Modeller ve lisanslar

BeatAnalyzer'ın kendisi **hiçbir model içermez** ve indirme için model sunmaz:

- `install_and_run.bat`, **beat_this** Python paketini PyPI'dan kurar (`beat-this==1.1.0`).
- beat_this, `final0` modelini **doğrudan sağlayıcısından** (Johannes Kepler Üniversitesi Linz) PyTorch önbelleğine
  indirir: `%USERPROFILE%\.cache\torch\hub\checkpoints\beat_this-final0.ckpt`. `install_and_run.bat` bunu başlatır ve
  başarısız olursa nedenini söyler.
- BeatAnalyzer **modeli değiştirmez**. Ölçüleri modelin verdiği olasılıklardan yerleştirir (Düzeltme).

| Model | Lisans | Ticari kullanım |
|---|---|---|
| beat_this (`final0`), kod ve yayımlanan ağırlıklar | MIT | izinli |
| md_beat_this (isteğe bağlı, elle kurulur) | CC BY-NC 4.0 | **izinli değil** |
| librosa (beat_this yoksa yedek) | ISC | izinli |

beat_this yazarlarının notu: eğitim verilerinin bir kısmı telif hakkıyla korunmaktadır ya da kısıtlı Creative Commons
lisanslarına tabidir. Bunun kullanımınızı etkileyip etkilemediğini kendiniz kontrol etmelisiniz. Bu özet hukuki tavsiye
değildir.

Her subtitle dosyası modeli ve lisansını belirtir, örn. “Model: beat_this – MIT lisansı kapsamında kullanım”.

### md_beat_this (isteğe bağlı, yalnızca ticari olmayan kullanım)

BeatAnalyzer, md_beat_this'in **ne kodunu ne de ağırlıklarını** içerir ve onu indirmez. Ticari olmayan amaçlar için onu
BeatAnalyzer klasöründe kendiniz kurar ve ardından BeatAnalyzer'ı yeniden başlatırsınız:

```bash
# Windows
venv\Scripts\python -m pip install https://github.com/fosfrancesco/md_beat_this/archive/main.zip
# Linux / macOS
venv/bin/python -m pip install https://github.com/fosfrancesco/md_beat_this/archive/main.zip
```

Model kartındaki dişli bu adımları web uygulamasında açar. JSON dosyaları lisansı ve yazarları, subtitle'lar modeli ve
lisansını belirtir.

## Katkıda bulunanlar

**CPJKU beat_this** – beat ve downbeat algılama, Johannes Kepler Üniversitesi Linz,
<https://github.com/CPJKU/beat_this>. Kod ve model ağırlıkları MIT lisansı altındadır. beat_this'i bilimsel bir
çalışmada kullanırsanız lütfen şöyle atıf yapın:

```bibtex
@inproceedings{foscarin2024beatthis,
    author = {Francesco Foscarin and Jan Schl{\"u}ter and Gerhard Widmer},
    title = {Beat this! Accurate beat tracking without {DBN} postprocessing},
    year = 2024,
    month = nov,
    booktitle = {Proceedings of the 25th International Society for Music Information Retrieval Conference (ISMIR)},
    address = {San Francisco, CA, United States},
}
```

**Masked Diffusion (md_beat_this, isteğe bağlı)** – Francesco Foscarin, Filip Korzeniowski, Richard Vogl,
<https://github.com/fosfrancesco/md_beat_this>. Kod, ağırlıklar, tahminler ve aktivasyonlar **CC BY-NC 4.0** altındadır
(atıfla ticari olmayan kullanım).

pip ile kurulan diğer kütüphaneler: PyTorch (BSD-3-Clause), librosa (ISC), NumPy ve SciPy (BSD-3-Clause), soundfile
(BSD-3-Clause), PyAV (BSD-3-Clause; FFmpeg kütüphanelerini getirir, LGPL). `dist/` içindeki web uygulaması React, React
DOM, scheduler (MIT) ve lucide-react (ISC) içerir; lisans metinleri [`dist/.vite/license.md`](dist/.vite/license.md)
dosyasındadır.

BeatAnalyzer [MIT lisansı](LICENSE) altındadır.

Proje yapısı, testler ve sürüm yayımlama: [docs/development.md](docs/development.md) (İngilizce).
