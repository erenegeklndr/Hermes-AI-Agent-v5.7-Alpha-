<img width="1024" height="1024" alt="assets-hermes2" src="https://github.com/user-attachments/assets/9a423fae-36fb-47a2-8b8c-58d551cda207" />




# Hermes AI Agent v5.7



Built with Llama | Qwen model is used | Developed by Ghost Research



---



## Türkçe



### Hakkında

Hermes AI Agent v5.7, Windows 10/11 için geliştirilmiş, yerel yapay zeka (Local-First) odaklı masaüstü yapay zeka asistanıdır. Python, Flask ve PyWebView mimarisi üzerine inşa edilen Hermes; dahili Ollama motoru sayesinde internete ihtiyaç duymadan tamamen cihazınız üzerinde çalışabilir, ayrıca isteğe bağlı olarak Google Gemini API Key desteğiyle bulut tabanlı gelişmiş akıl yürütme sunar.



#### Öne Çıkan Özellikler

* **Yerel Modeller (Ollama):**

&#x20; * `Hermes Nexus 7.0` (`llama3.2`) — Günlük sohbet ve hızlı görevler için hafif yerel model (~2.0 GB)

&#x20; * `Hermes Pro v7.0` (`llama3.1`) — Karmaşık analizler ve gelişmiş görevler için yüksek kapasiteli yerel model (~4.9 GB)

&#x20; * `Hermes Coder v5.7` (`qwen2.5-coder:7b`) — Yazılım geliştirme ve kodlama odaklı uzman model (~4.7 GB, Hermes Coder aboneliği gerektirir)

* **Google Gemini API Desteği:** Sol panel veya Ayarlar > AI Motoru üzerinden kendi API anahtarınızla bulut motoruna geçiş imkânı.

* **Sistem ve Otomasyon Araçları:** PowerShell komut yürütme (kısıtlı erişim onay mekanizmalı), dosya okuma/yazma, uzun süreli vektör hafıza (`ChromaDB`), masaüstü düzenleme, sesli komut/yanıt ve kamera/ekran görüntüsü analizi.

* **Güvenlik Mimarisi:** CSRF token koruması (`X-Hermes-Token`), yalnızca `localhost` (`127.0.0.1`) erişim kilidi, Werkzeug parola özetleme, DPAPI API anahtarı şifreleme, HMAC imzalı abonelik bütünlüğü ve tehlikeli komut engelleme.



### Kurulum ve Dağıtım

1. GitHub **Releases** bölümünden ilgili sürümün `setup` dosyasını ve tüm `.bin` kurulum parçalarını aynı klasöre indirin.

2. Tüm dosyalar aynı dizinde yer alırken `setup` dosyasını çalıştırarak kurulumu tamamlayın.



### Performans Bilgileri ve Sistem Gereksinimleri



| Bileşen | Minimum Gereksinim | Ortalama / Önerilen Sistem |

| :--- | :--- | :--- |

| İşletim Sistemi | Windows 10 (64-bit) | Windows 11 (64-bit) |

| İşlemci (CPU) | 4 Çekirdekli Modern x64 İşlemci (AVX2 destekli) | 8+ Çekirdekli (Intel Core i5/i7 12. Nesil+ veya AMD Ryzen 5/7 5000+) |

| Bellek (RAM) | 8 GB RAM (yalnızca Hermes Nexus 7.0 için) | 16 GB – 32 GB RAM (Hermes Pro v7.0 ve Coder v5.7 için) |

| Ekran Kartı (GPU) | Dahili GPU (CPU üzerinden çalışır) | NVIDIA RTX / AMD / Vulkan destekli 6 GB – 8 GB+ VRAM |

| Depolama (Disk) | 15 GB boş SSD alanı | 20 GB+ hızlı NVMe SSD alanı (kurulum ve modeller ~10.7 GB – 11.6 GB) |



### Kurumsal Bilgilendirme Metni (Yerel Model Kullanımı ve Sistem Yükü)

Hermes AI Agent v5.7, yerel yapay zeka modellerini doğrudan kullanıcının kendi donanımı (CPU, RAM ve varsa GPU/VRAM) üzerinde çalıştırır. Yerel büyük dil modellerinin (LLM) çıkarım (inference) süreçleri yüksek hesaplama ve bellek bant genişliği gerektirir:



* **Donanım Kullanımı:**

&#x20; * `Hermes Nexus 7.0` (`llama3.2`, ~2.0 GB): Düşük-orta düzey donanımlarda akıcı çalışır; yanıt üretimi sırasında CPU/GPU kullanımında kısa süreli artışlar görülebilir.

&#x20; * `Hermes Pro v7.0` (`llama3.1`, ~4.9 GB) ve `Hermes Coder v5.7` (`qwen2.5-coder:7b`, ~4.7 GB): Yüksek bellek ve işlem gücü talep eder. Harici GPU (VRAM) bulunmayan sistemlerde yük doğrudan sistem RAM'ine ve işlemci çekirdeklerine biner; bu durum fan devrinin artmasına, sıcaklık yükselmesine ve diğer açık uygulamalarda geçici yavaşlamaya neden olabilir.

* **Enerji ve Termal Yönetim:** Dizüstü bilgisayarlarda uzun süreli ve yoğun yerel model kullanımı pil tüketimini hızlandırabilir. Yüksek performans gerektiren işlemlerde cihazın güç adaptörüne bağlı kullanılması önerilir.

* **Bulut Alternatifi:** Donanım kaynaklarını yormak istemeyen kullanıcılar, sol menüden veya Ayarlar > AI Motoru sekmesinden Google Gemini (API Key) seçeneğine geçerek işlem yükünü kendi cihazları yerine bulut altyapısına aktarabilirler.



### Gizlilik Bilgilendirmesi (K.V.K.K. / Privacy Notice)

* **Tamamen Yerel İşleme:** Hermes AI Agent v5.7 varsayılan olarak yalnızca yerel ağ arayüzü (`127.0.0.1`) üzerinden çalışır. Yerel Ollama modelleri kullanılırken sohbet içerikleriniz, dosyalarınız veya komutlarınız hiçbir üçüncü taraf sunucuya gönderilmez.

* **Yerel Veri Saklama:** Sohbet geçmişi (`chats.json`), uygulama ayarları (`settings.json`), abonelik durumu (`subscription.json`) ve uzun süreli hafıza (`hermes_memory/`) yalnızca kullanıcının kendi bilgisayarında saklanır.

* **Opsiyonel Bulut Aktarımı:** Yalnızca kullanıcının açık tercihiyle Google Gemini API motoru seçilip API anahtarı girildiğinde, ilgili sohbet istemleri yanıt üretilmesi amacıyla Google Gemini API sunucularına iletilir.

* **Kullanıcı Kontrolü ve 6698 Sayılı KVKK:** Giriş parolaları tek yönlü kriptografik özet (hash) ile, Gemini API anahtarları Windows DPAPI ile korunur. Kullanıcılar diledikleri zaman geçmiş sohbetlerini uygulama içinden silebilir veya yerel veri dosyalarını kaldırabilir. Google ve Google Gemini Yapay Zekalarının gizlilik ve veri saklamasından Ghost Research sorumlu değildir.


---



## English



### About

Hermes AI Agent v5.7 is a local-first desktop AI assistant designed for Windows 10/11. Built on Python, Flask, and PyWebView, Hermes runs completely offline on your own machine via its embedded Ollama runtime, while also offering optional Google Gemini API Key integration for cloud-powered reasoning.



#### Key Features

* **Local Models (Ollama):**

&#x20; * `Hermes Nexus 7.0` (`llama3.2`) — Lightweight local model for everyday chat and fast tasks (~2.0 GB)

&#x20; * `Hermes Pro v7.0` (`llama3.1`) — High-capacity local model for complex analysis and advanced workflows (~4.9 GB)

&#x20; * `Hermes Coder v5.7` (`qwen2.5-coder:7b`) — Specialized coding and software engineering model (~4.7 GB, requires Hermes Coder plan)

* **Google Gemini API Support:** Switch seamlessly between local Ollama and Google Gemini via the sidebar or Settings > AI Engine.

* **System and Automation Tools:** PowerShell command execution (with restricted-access approval prompt), file read/write, long-term vector memory (`ChromaDB`), desktop organization, voice I/O, and webcam/screen analysis.

* **Security Architecture:** CSRF token enforcement (`X-Hermes-Token`), strict `localhost` (`127.0.0.1`) binding, Werkzeug password hashing, DPAPI API key encryption, HMAC-signed subscription integrity, and dangerous command filtering.



### Installation and Distribution

1. Download the `setup` file and all `.bin` installer parts for the target release from GitHub **Releases** into the same directory.

2. Run the `setup` file once all parts are in the same folder to complete installation.



### Performance and System Requirements



| Component | Minimum | Recommended / Average |

| :--- | :--- | :--- |

| OS | Windows 10 (64-bit) | Windows 11 (64-bit) |

| CPU | 4-Core Modern x64 Processor (AVX2) | 8+ Cores (Intel Core i5/i7 12th Gen+ or AMD Ryzen 5/7 5000+) |

| RAM | 8 GB RAM (Hermes Nexus 7.0 only) | 16 GB – 32 GB RAM (for Hermes Pro v7.0 and Coder v5.7) |

| GPU | Integrated GPU (CPU fallback) | Dedicated NVIDIA RTX / AMD / Vulkan GPU with 6 GB – 8 GB+ VRAM |

| Storage | 15 GB free SSD space | 20 GB+ NVMe SSD (package and models ~10.7 GB – 11.6 GB) |



### Official Notice on Local Model Resource Usage

Hermes AI Agent v5.7 executes local Large Language Models (LLMs) directly on your personal hardware (CPU, RAM, and GPU/VRAM if available). Local AI inference is computationally intensive:



* **Hardware Load:**

&#x20; * `Hermes Nexus 7.0` (`llama3.2`, ~2.0 GB): Runs smoothly on entry-to-mid-range systems with brief CPU/GPU spikes during generation.

&#x20; * `Hermes Pro v7.0` (`llama3.1`, ~4.9 GB) and `Hermes Coder v5.7` (`qwen2.5-coder:7b`, ~4.7 GB): Require substantial memory and compute throughput. On systems without sufficient dedicated VRAM, inference falls back to system RAM and CPU cores, which may increase fan speed, raise temperatures, and temporarily slow down background applications.

* **Power and Thermals:** On laptops, prolonged local model inference increases battery drain; connecting to AC power is recommended for heavy sessions.

* **Cloud Offloading:** Users who prefer zero local hardware strain can switch to Google Gemini (API Key) from the sidebar or Settings > AI Engine at any time.



### Privacy Notice

* **100% Local Execution:** By default, Hermes AI Agent v5.7 binds strictly to `127.0.0.1` (localhost). When using local Ollama models, no prompts, files, or conversation data leave your device.

* **Local Data Storage:** Chat history (`chats.json`), settings (`settings.json`), subscription state (`subscription.json`), and vector memory (`hermes_memory/`) are stored exclusively on your local drive.

* **Optional Cloud Transmission:** Data is transmitted externally only when you explicitly select Google Gemini and provide your own API key.

* **Data Protection:** Login passwords are stored as salted cryptographic hashes, Gemini API keys are encrypted via Windows DPAPI, and users retain full control to delete chats or local data files at any time. Ghost Research is not responsible for the privacy and data storage practices of Google and Google Gemini artificial intelligence systems.

