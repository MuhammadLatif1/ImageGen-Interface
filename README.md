# Local ImageGen

Kompyuteringizdagi AI modellar bilan rasm yaratish va tahrirlash uchun lokal dastur. Rasmni **ComfyUI** yaratadi, bu dastur esa unga qulay interfeys. Internet, akkaunt va bulut kerak emas.

> Haqiqiy ComfyUI va videokarta bilan hali sinalmagan. Tekshirish tartibi: [docs/WINDOWS_TEST_CHECKLIST.md](docs/WINDOWS_TEST_CHECKLIST.md).

## Ishga tushirish (Windows)

1. Python 3.10-3.12 o'rnating va `install.bat` ni bir marta ishga tushiring.
2. Faqat interfeysni ko'rish uchun `run_mock.bat` ni oching (rasmlar soxta).
3. Haqiqiy ishlatish uchun ComfyUI ni ishga tushiring, keyin `run.bat` ni oching.

## Model qo'shish

Bir nechta model o'rnatib, ular orasidan bittasini tanlab ishlatasiz. Har bir model uchun bitta workflow fayli kerak:

1. Model fayllarini ComfyUI papkasiga qo'ying va workflow ComfyUI ning o'zida ishlashini tekshiring.
2. ComfyUI da workflowni **Export (API)** orqali saqlang.
3. Faylni model nomi bilan `workflows/` papkasiga qo'ying, masalan `Qwen-Image.json`. U bir necha soniyada ro'yxatda chiqadi.

Prompt, rasmlar, seed, qadamlar va o'lcham bloklari avtomatik topiladi. Xato topilsa, ComfyUI da blok sarlavhasini o'zgartiring: `PROMPT`, `IMG1` ... `IMG10`, `SIZE`. Ishlatilmagan rasm bloklari workflowdan olib tashlanadi.

SDXL uchun misol: `workflows/examples/sdxl_text_to_image.json`. Ishlatish uchun uni `workflows/` ga ko'chiring.

## Sozlamalar

`config.json` standart qiymatlarni saqlaydi. O'zingiznikini `%APPDATA%\LocalImageGen\config.json` ga yozing, u ustun turadi. Boshqa joy uchun `IMAGEGEN_CONFIG` o'zgaruvchisida fayl yo'lini bering.

| O'zgaruvchi | Vazifasi |
|---|---|
| `IMAGEGEN_MOCK=1` | GPU va ComfyUI siz soxta rasmlar (eski nomi `TRYON_MOCK` ham ishlaydi) |
| `IMAGEGEN_NO_BROWSER=1` | Brauzerni avtomatik ochmaslik (eski nomi `TRYON_NO_BROWSER`) |

Natijalar `outputs/` papkasida saqlanadi.

## Ishlab chiqish

```bash
pip install -r requirements.txt pytest
pytest -q
node --check frontend/app.js
```

`frontend/index.html` ni brauzerda to'g'ridan-to'g'ri ochsangiz, DEMO rejimi serversiz ishlaydi.

## Litsenziya eslatmasi

Qwen-Image-2.1 modeli Qwen Research License ostida, u notijorat foydalanish uchun. Har bir modelning o'z litsenziyasini tekshiring.
