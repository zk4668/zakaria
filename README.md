# Zakaria — منصة Hakeem الطبية

## التشغيل
المطلوب: Python 3.10+ و PostgreSQL 13+.

```bash
python main.py
```

أول مرة بينزّل المكتبات وبطلب كلمة سر Postgres وبنشئ القاعدة، وبعدها بفتح http://127.0.0.1:8000

## التشغيل بكونتينر (Docker)
المطلوب: Docker Desktop فقط.

```bash
docker compose up -d --build
```

بينشئ كونتينر `zakaria` (التطبيق) و `zakaria-db` (قاعدة البيانات)، وبعدها افتح http://127.0.0.1:8000
للإيقاف: `docker compose down`

## وين أشتغل؟
| بدك تعدّل | الملف |
|---|---|
| شكل صفحة الدخول | `web/login.html` `web/login.css` `web/login.js` |
| لوحات المستخدمين | `web/app.html` `web/app.css` `web/app.js` |
| الشعار | `web/logo.png` |
| جداول قاعدة البيانات | `database/schema.sql` `database/extension.sql` و `app/models.py` |
| الدخول وكلمة السر | `app/routes/auth.py` `app/security.py` |
| المستخدمين والأطباء | `app/routes/users.py` |
| المرضى | `app/routes/patients.py` |
| المواعيد | `app/routes/appointments.py` |
| الوصفات والصيدلية | `app/routes/prescriptions.py` `app/routes/inventory.py` |
| الرسائل | `app/routes/messages.py` |
| التقارير | `app/routes/reports.py` |
| التسجيل والمختبر والتمريض والتحويلات | `app/routes/clinic_extra.py` |
| الصلاحيات | `app/deps.py` `app/constants.py` |
| الإعدادات | `app/config.py` |

بعد أي تعديل على ملفات Python أوقف البرنامج (`Ctrl+C`) وشغّله من جديد.

حسابات التجربة (غيّر كلمات سرها قبل أي استخدام حقيقي):
`admin/Admin@Hakeem26` · `doc1/Doctor@Hakeem26` · `nurse1/Nurse@Hakeem26` · `pharm1/Pharm@Hakeem26` · `lab1/Lab@Hakeem26` · `reg1/Reg@Hakeem26` · `pat1/Patient@Hakeem26`
