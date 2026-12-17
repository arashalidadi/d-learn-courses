<div dir="rtl">

# d-learn-courses

فایل‌های جلسه‌ها و درسنامه‌های دورهٔ «تحلیل داده با پایتون».

## گرفتن فایل‌های جلسه‌ها (روی کامپیوتر خودتان)

اسکریپت `tools/fetch_dlearn.py` وارد حساب شما می‌شود، فهرست جلسه‌ها را از صفحهٔ دوره می‌خواند و فایل‌های هر جلسه را (به‌جز ویدیو) در پوشهٔ همان جلسه ذخیره می‌کند. ایمیل و رمز را هنگام اجرا می‌پرسد و جایی ذخیره نمی‌کند.

</div>

```bash
git clone https://github.com/arashalidadi/d-learn-courses
cd d-learn-courses
pip install requests beautifulsoup4

# فقط سرفصل آمار و تحلیل کسب و کار
python tools/fetch_dlearn.py --only "آمار"

# کل دوره
python tools/fetch_dlearn.py

git add course-files
git commit -m "course files"
git push
```

<div dir="rtl">

خروجی در پوشهٔ `course-files` قرار می‌گیرد: یک پوشه برای هر سرفصل، یک زیرپوشه برای هر جلسه، و یک `manifest.json` با فهرست کامل. صفحه‌های خام در `_debug/` می‌مانند و آپلود نمی‌شوند.

اگر ورود خودکار کار نکرد، با مرورگر وارد شوید و مقدار هدر `Cookie` را به اسکریپت بدهید:

</div>

```bash
python tools/fetch_dlearn.py --cookie "wordpress_logged_in_...=...; ..."
```
