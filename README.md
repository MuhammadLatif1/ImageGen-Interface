# Local ImageGen

Kompyuteringizdagi AI modellar bilan rasm yaratish va tahrirlash uchun lokal dastur. Rasmni **ComfyUI** yaratadi, bu dastur esa unga qulay interfeys. Internet, akkaunt va bulut kerak emas.

> Haqiqiy ComfyUI va videokarta bilan hali sinalmagan. Tekshirish tartibi: [docs/WINDOWS_TEST_CHECKLIST.md](docs/WINDOWS_TEST_CHECKLIST.md).

## O'rnatish (Windows)

1. `LocalImageGen-Setup.exe` ni ishga tushiring. Administrator huquqi va Python kerak emas.
2. Rasm yaratish uchun ComfyUI alohida o'rnatilgan va ishlab turgan bo'lishi kerak.
3. Start menyusidan **Local ImageGen** ni oching.

O'rnatuvchi raqamli imzolanmagan, shuning uchun Windows SmartScreen ogohlantirishi yoki antivirus shubhalanishi mumkin.

| Nima | Qayerda |
|---|---|
| Yaratilgan rasmlar | `Pictures\LocalImageGen` |
| Sozlamalar, loglar, `workflows` | `%APPDATA%\LocalImageGen` |

Dastur o'chirilganda bu papkalar saqlanib qoladi. WebView2 bo'lmasa, dastur oddiy brauzerda ochiladi va sahifa yopilgach taxminan 5 daqiqada to'xtaydi.

### O'rnatuvchini olish

Har bir o'zgarishda GitHub Actions'dagi **Windows installer** ishi uni yig'adi (Artifacts bo'limi, 90 kun saqlanadi). `v0.1.0` kabi teg qo'yilsa, u Releases sahifasiga chiqadi.

### Manba kodidan ishga tushirish

1. Python 3.10-3.12 o'rnating va `install.bat` ni bir marta ishga tushiring.
2. Faqat interfeysni ko'rish uchun `run_mock.bat` ni oching (rasmlar soxta).
3. Haqiqiy ishlatish uchun ComfyUI ni yoqing, keyin `run.bat` ni oching.

## Modellar

Dastur birinchi ochilishda kompyuterdagi modellarni o'zi qidiradi: ComfyUI, Automatic1111/Forge, Ollama, LM Studio, Hugging Face keshi va siz qo'shgan papkalar. Faqat fayl sarlavhasi o'qiladi, hech narsa yuklab olinmaydi. **Modellar** oynasida nima topilgani va biror model nega ishlamasligi yozilgan. Ro'yxatdan bittasini tanlaysiz.

Workflow faylisiz ishlaydigan modellar:

| Model | Rasmlar | Qadamlar |
|---|---|---|
| Qwen-Image-2.1 | 0-10 | 40 |
| Qwen-Image-2.1-Turbo | 0-10 | 8 (o'zgarmas) |
| SDXL, SD 1.5 | faqat matndan | 30 |

### Qwen-Image-2.1 fayllari

[Comfy-Org/Qwen-Image-2.1](https://huggingface.co/Comfy-Org/Qwen-Image-2.1) dan uchta fayl kerak (jami taxminan 16 GB):

| Fayl | ComfyUI ichidagi papka | Hajmi |
|---|---|---|
| `qwen_image_2.1_int8_convrot.safetensors` yoki `qwen_image_2.1_turbo_int8_convrot.safetensors` | `models/diffusion_models` | 6,8 GB |
| `qwen3vl_8b_int8_convrot.safetensors` | `models/text_encoders` | 8,7 GB |
| `qwen_image_2.1_vae_bf16.safetensors` | `models/vae` | 0,6 GB |

ComfyUI yangi bo'lishi kerak (`TextEncodeQwenImage21` bloki bor versiya). GGUF fayllar uchun [leejet/ComfyUI-GGUF](https://github.com/leejet/ComfyUI-GGUF) kerak: city96 versiyasi 2.1 ni tanimaydi. GGUF matn kodlovchi yonida `mmproj` fayli ham bo'lsin.

Promptda rasmlarni `image 1`, `image 2` deb yozing. Dastur ularni model tushunadigan `<image1>` ko'rinishiga o'tkazadi. "Avto" o'lchamda natija 1-rasm nisbatini saqlaydi.

### Boshqa modellar

1. Workflow ComfyUI ning o'zida ishlashini tekshiring va **Export (API)** orqali saqlang.
2. Faylni `workflows/` papkasiga qo'ying. U ro'yxatda alohida model bo'lib chiqadi.

Prompt, rasm, seed, qadam va o'lcham bloklari avtomatik topiladi. Xato topilsa, blok sarlavhasini `PROMPT`, `IMG1` ... `IMG10` yoki `SIZE` qiling.

## Sozlamalar

`config.json` standart qiymatlarni saqlaydi. O'zingiznikini `%APPDATA%\LocalImageGen\config.json` ga yozing, u ustun turadi. ComfyUI topilmasa, `comfy_dir` ga uning papkasini yozish mumkin. Boshqa joy uchun `IMAGEGEN_CONFIG` o'zgaruvchisida fayl yo'lini bering.

| O'zgaruvchi | Vazifasi |
|---|---|
| `IMAGEGEN_MOCK=1` | GPU va ComfyUI siz soxta rasmlar (eski nomi `TRYON_MOCK` ham ishlaydi) |
| `IMAGEGEN_NO_BROWSER=1` | Brauzerni avtomatik ochmaslik (eski nomi `TRYON_NO_BROWSER`) |

Manba kodidan ishga tushirilganda natijalar `outputs/` papkasida, `workflows` esa loyiha papkasida turadi.

## Ishlab chiqish

```bash
pip install -r requirements.txt pytest
pytest -q
node --check frontend/app.js
```

`frontend/index.html` ni brauzerda to'g'ridan-to'g'ri ochsangiz, DEMO rejimi serversiz ishlaydi.

## Litsenziya eslatmasi

Qwen-Image-2.1 modeli Qwen Research License ostida, u notijorat foydalanish uchun. Har bir modelning o'z litsenziyasini tekshiring.
