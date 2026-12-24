# Zakaria — منصة Hakeem الطبية

## التشغيل
المطلوب: Python 3.10+ و PostgreSQL 13+.

```bash
python main.py
```

أول مرة بينزّل المكتبات وبطلب كلمة سر Postgres وبنشئ القاعدة، وبعدها بفتح http://127.0.0.1:8000

## التطبيق (ويندوز وموبايل)
الكود بمجلد `client/`. المطلوب: [Node.js](https://nodejs.org) (نسخة LTS). السيرفر لازم يكون شغال.

**ويندوز** (سيرفر بنافذة، والتطبيق بنافذة تانية):
```bash
python main.py
```
```bash
cd client
npm install
npm run desktop
```

**موبايل** (أندرويد وآيفون): نزّل تطبيق **Expo Go** على التلفون، وخلي التلفون والكمبيوتر على نفس الواي فاي.
```bash
python main.py --lan
```
```bash
cd client
npm install
npx expo start
```
امسح رمز QR، وبشاشة الدخول اكتب بخانة Server address العنوان اللي طبعه السيرفر.

`--lan` بيفتح السيرفر لكل الشبكة، فاستعمله بس على شبكة بيتك، وغيّر كلمات سر حسابات التجربة.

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
| شاشات التطبيق | `client/src/pages.js` `client/src/login.js` |
| النماذج (حجز، وصفة...) | `client/src/forms.js` |
| ألوان وشكل التطبيق | `client/src/ui.js` |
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
