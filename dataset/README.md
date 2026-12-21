# تدريب `Qwen3-1.7B` بـ LoRA لمساعد مبيعات `Perfumes_v2`

## الملفات
- `generate_sales_dataset.py`: يولّد أمثلة تدريب نظيفة ومتوافقة 100% مع عقد المشروع (`m1`, `m2`, `y`, `seller`, `customer`, `payment`, `category`, `product`).
- `sales_lora.jsonl`: ملف التدريب الجاهز للرفع إلى Google Colab.
- `train_qwen3_1_7b_colab.ipynb`: دفتر تدريب جاهز باستخدام **Unsloth** لتصدير `Q4_K_M.gguf` (~1.1 GB).

## خطوات التشغيل
1. افتح `train_qwen3_1_7b_colab.ipynb` في **Google Colab** واختر **GPU (T4)**.
2. ارفع `sales_lora.jsonl` عندما يطلب منك الدفتر.
3. شغّل جميع الخلايا (~10–12 دقيقة)، ثم نزّل ملف `.gguf` الناتج وضعه داخل:
   ```text
   models/gguf/Qwen3-1.7B-Sales-Q4_K_M.gguf
   ```
4. أنشئ ملف `models/modelfiles/qwen3-1.7b-sales.Modelfile`:
   ```text
   FROM ../gguf/Qwen3-1.7B-Sales-Q4_K_M.gguf
   PARAMETER temperature 0
   PARAMETER num_ctx 768
   ```
5. أضفه في `models/registry.json` ثم سجّله وقارنه بـ `qwen3-4b:latest`:
   ```bash
   ./scripts/register-model.sh qwen3-1.7b-sales:latest
   .venv/bin/python tests/eval_models.py qwen3-1.7b-sales:latest
   ```
