# Teknik Genel Bakış

## Giriş

Bu proje, Unity'de eylemleri gerçekleştirmek için bir yapay zeka sistemi sağlar. LLM (Dil Modeli), kullanıcı talimatlarını yorumlayarak iş akışlarını oluşturur ve bu akışlar Executor tarafından çalıştırılır.

## Ana Bileşenler

### Brain
LLM'nin temel bileşeni, eylemleri ve iş akışlarını yönetir. Aşağıdaki dosyaları içerir:
- `brain.py`: Temel zihin yapısı
- `executor.py`: Komut çalıştırıcı
- `intent_parser.py`: Kullanıcı talimatlarını yorumlar
- `prompt_builder.py`: Prompt oluşturur

### LLM
Dil modeli ile etkileşim kurar ve örnekleri yükler:
- `example_loader.py`: Örnek dosyaları yükler
- `llm_client.py`: LLM ile iletişim kurar
- `prompt.py`: Prompt yönetimi

### Executor
Komutları çalıştırır ve Unity'de değişiklikler yapar:
- `executor.py`: Temel çalıştırıcı
- `commands.py`: Komut tanımları

### Planner
Eylemleri planlar ve iş akışlarını oluşturur:
- `planner.py`: Planlama motoru
- `workflow_model.py`: İş akışı modeli

### Knowledge
Bilgi tabanı, projelerle ilgili bilgileri depolar:
- `knowledge.py`: Temel bilgi tabanı
- `retriever.py`: Bilgi alır

## İş Akışları

### Attach Object
Bir prefab'i bir nesneye eklemek için kullanılır:
1. FindObject: Hedef nesneyi bulur
2. FindPrefab: Hedef prefab'i bulur
3. Instantiate: Prefab'i instantiate eder
4. SetParent: Yeni nesneyi hedef nesnenin altına ayarlar
5. ResetTransform: Transform değerlerini sıfırlar

### Rotate Object
Bir nesneyi döndürmek için kullanılır:
1. FindObject: Hedef nesneyi bulur
2. Rotate: Nesneyi döndürür

## Dosya Yapısı

```
Source/
├── Brain/                 # LLM ile ilgili bileşenler
│   ├── brain.py
│   ├── executor.py
│   ├── intent_parser.py
│   └── prompt_builder.py
├── LLM/                   # Dil modeli bileşenleri
│   ├── example_loader.py
│   ├── llm_client.py
│   └── prompt.py
├── Executor/              # Komut çalıştırıcı bileşenler
│   ├── executor.py
│   └── commands.py
├── Planner/               # Planlama bileşenleri
│   ├── planner.py
│   └── workflow_model.py
└── Knowledge/             # Bilgi tabanı bileşenleri
    ├── knowledge.py
    └── retriever.py
```

## Örnek Kullanım

1. Kullanıcı bir komut girer: "Rotate WolfMouth."
2. LLM, komutu yorumlar ve iş akışını oluşturur.
3. Planner, bu akışı planlar.
4. Executor, komutları çalıştırır ve Unity'de değişiklik yapar.

## Geliştirme

Proje, modüler bir yapıya sahiptir ve yeni eylemler kolayca eklenebilir. Her yeni eylem için:
1. Yeni bir örnek dosyası oluşturun
2. Komut tanımlarını ekleyin
3. Executor'da ilgili komutu uygulayın

## Dökümantasyon

- `WORKFLOWS.md`: İş akışı örnekleri
- `FEATURES.md`: Özellikler
- `ROADMAP.md`: Geliştirme planı