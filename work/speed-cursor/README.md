# ufast 12.5 → أقل كتابة على الفلاشة، وصفحات أنعم

مبني على آخر نسخة منشورة: 12.5 (`updates/ufast-upd-9.9zw.squashfs`, main عند d56326f). شغل السرعة في 12.3 ما غطّى هذي الأشياء، فهي لسه ناقصة.
مؤشر الماوس اللي كان هنا شِلته، لأن 11.8 وما بعده فيه مؤشر ufast الجديد بنفس الاسم، وهو اللي يبقى.
الملف **غير موقّع** بعد. ufast لا يقبل تحديثًا إلا بتوقيع صانعه.

## ما الذي تغيّر

- `opt/ufast/pc.py`: ما تكتبه البرامج المفتوحة كان يُكتب في ملف على الفلاشة طوال تشغيلها. صار يمر في الذاكرة، ويُحفظ آخره فقط لسبب الخطأ.
- `opt/ufast/pc.py`: نسخ صفحات المتصفح المؤقتة تبقى في الذاكرة عند التشغيل من الفلاشة (48 م.ب، أو 128 إذا كانت الذاكرة 6.5 ج.ب أو أكثر)، بدل 200 م.ب تُكتب على الفلاشة.
- `opt/ufast/pc.py`: ملاحظات صفحات الإنترنت الداخلية لا تُكتب في سجل النظام.
- `opt/ufast/pc.py`: الصفحات تُرسم بكرت الشاشة حين يكون موثوقًا (`--enable-gpu-rasterization`)، وهذا يساعد الزجاج والحركة الجديدة من 11.3.
- `usr/lib/ufast/session`: سجل الواجهة لا يكبر بلا حد (إذا تجاوز 2 م.ب يبقى آخره فقط).

---

## For the maker session

Overlay on top of the 12.5 image. First made on 10.9 (Dec 29), moved to 11.2, 11.8, and 12.5 (Jan 2). On 12.5 the cache line had changed (desk 12 MB, web 200 MB disk); the edit keeps desk at 12 and puts web in memory only on a stick. The cursor theme from this branch was dropped: 11.8 ships its own `usr/share/icons/ufast`, which stays.
Not booted here. `pc.py` compiles, the pipe logic was run on its own, and `build.sh` builds an image from 12.5.

1. Put the new version in `overlay/opt/ufast/version` and write the notes in `s/latest`.
2. `sudo ./build.sh updates/ufast-upd-9.9zw.squashfs ufast-upd-NEXT.squashfs`, or apply `changes.patch` to your own source if it moved on after 12.5.
3. Sign as usual, test in the VM (watch the 11.0 rollback check passes), publish.
