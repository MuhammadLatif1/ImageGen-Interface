# Windows'da tekshirish

Quyidagilar haqiqiy ComfyUI va videokarta bilan hali sinalmagan.

| # | Qadam | Kutilgan natija |
|---|---|---|
| 1 | `install.bat`, keyin `run_mock.bat` | Brauzer ochiladi, soxta rasm yaratiladi |
| 2 | ComfyUI yopiq holda `run.bat` | Yuqorida "ComfyUI ishlamayapti" yozuvi |
| 3 | ComfyUI ni ishga tushiring | 5 soniyada holat "Tayyor" bo'ladi |
| 4 | "Modellar" oynasini oching | Barcha modellar topiladi, turi, hajmi va joyi to'g'ri |
| 4a | Qwen-Image-2.1 ning uchta faylini qo'ying, "Qayta qidirish" | Model tanlanadigan bo'ladi, qadamlar 40 (Turbo: 8) |
| 4b | "Papkada ko'rsatish" | Explorer faylni belgilab ochadi |
| 5 | Rasmsiz yarating (512 × 512) | Foiz oshadi, rasm chiqadi |
| 6 | 1 ta, keyin 2 ta rasm bilan yarating | Natija rasmlarga va promptga mos |
| 7 | Yaratish paytida "Bekor qilish" | ComfyUI ham to'xtaydi |
| 8 | Boshqa modelga o'tib yarating | Eski model xotiradan chiqadi (Task Manager, GPU xotirasi) |
| 9 | 1024 × 1024 va 3+ rasm | Rasm chiqadi yoki "Videoxotira yetmadi" xabari |

Xato bo'lsa: ekrandagi xabar, ComfyUI oynasidagi oxirgi 30 qator va workflow faylini yuboring.
