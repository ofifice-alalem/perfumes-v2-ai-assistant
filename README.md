# perfumes-v2-ai-assistant

مستودع مستقل لتشغيل وإدارة النماذج المحلية الخاصة بمساعد المبيعات لمنظومة **`Perfumes_v2`**.

جميع ملفات النماذج ومخزن `Ollama` تُحفظ **داخل المشروع** (`./models/`) بدلاً من المسارات العامة على الجهاز، مع منفذ معزول افتراضياً (`127.0.0.1:11435`) لتسهيل النقل والتجربة والتبديل بين أكثر من نموذج.

## الهيكل

```text
perfumes-v2-ai-assistant/
├── .env.example            # قالب الإعدادات (منفذ Ollama، مسار النماذج المحلي، النموذج النشط)
├── models/
│   ├── gguf/               # ملفات الأوزان الخام .gguf (مستبعدة من Git)
│   ├── ollama/             # مخزن OLLAMA_MODELS المحلي للمشروع (مستبعد من Git)
│   ├── modelfiles/         # ملفات Modelfile بمسارات نسبية
│   └── registry.json       # فهرس النماذج المعتمدة
└── scripts/
    ├── env.sh              # تحميل الإعدادات وحل المسارات نسبةً لجذر المشروع
    ├── start-ollama.sh     # تشغيل خادم Ollama المحلي المعزول
    ├── stop-ollama.sh      # إيقاف خادم Ollama المحلي
    ├── register-model.sh   # تسجيل نموذج من registry.json داخل مخزن المشروع
    ├── switch-model.sh     # التبديل بين النماذج وتحديث ACTIVE_MODEL في .env
    ├── list-models.sh      # عرض ملفات GGUF والنماذج المسجّلة محلياً
    └── test-model.sh       # اختبار سريع للنموذج النشط
```

## تنزيل النموذج ووضعه في المشروع

ملفات الأوزان الكبيرة (`*.gguf` ومخزن `models/ollama/*`) **مستبعدة من Git** ولا تُرفع إلى المستودع.

بعد استنساخ المستودع على أي جهاز جديد:

1. أنشئ مجلد الأوزان إن لم يكن موجوداً (هو موجود عبر `.gitkeep`):
   ```bash
   mkdir -p models/gguf
   ```
2. نزّل ملف النموذج `Qwen3-4B-Q4_K_M.gguf` (مثلاً من Hugging Face عبر `huggingface-cli` أو `curl` أو المتصفح) وضعه داخل المسار:
   ```text
   models/gguf/Qwen3-4B-Q4_K_M.gguf
   ```
   مثال عبر `curl`:
   ```bash
   curl -L -o models/gguf/Qwen3-4B-Q4_K_M.gguf \
     "https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf"
   ```
3. شغّل الخادم وسجّل النموذج داخل مخزن المشروع المحلي (`models/ollama/`):
   ```bash
   cp .env.example .env
   ./scripts/start-ollama.sh
   ./scripts/register-model.sh
   ```

> يمكنك لاحقاً وضع أي نموذج `.gguf` آخر في `models/gguf/` بنفس الطريقة.

## التشغيل السريع

```bash
cp .env.example .env            # إذا لم يكن .env موجوداً
./scripts/start-ollama.sh       # تشغيل Ollama المعزول على ./models/ollama
./scripts/register-model.sh     # تسجيل النموذج الافتراضي (qwen3-4b:latest)
./scripts/chat.sh               # محادثة تفاعلية (بدون تفكير + مع عرض tok/s)
./scripts/test-model.sh         # اختبار سريع للنموذج النشط
./scripts/list-models.sh        # عرض النماذج المتاحة والمسجّلة
```

## إضافة نموذج جديد والتبديل إليه

1. ضع ملف `.gguf` الجديد داخل `models/gguf/`.
2. أضف ملف `.Modelfile` بمسار نسبي داخل `models/modelfiles/`.
3. سجّل النموذج داخل `models/registry.json`.
4. نفّذ:

```bash
./scripts/switch-model.sh <model-name>
```
