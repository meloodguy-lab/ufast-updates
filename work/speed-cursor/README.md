# ufast 11.8 → أقل كتابة على الفلاشة، وصفحات أنعم

مبني على آخر نسخة منشورة: 11.8 (`updates/ufast-upd-9.9zp.squashfs`, main عند dc69f07).
مؤشر الماوس اللي كان هنا شِلته، لأن 11.8 فيه مؤشر ufast الجديد بنفس الاسم، وهو اللي يبقى.
الملف **غير موقّع** بعد. ufast لا يقبل تحديثًا إلا بتوقيع صانعه.

## ما الذي تغيّر

- `opt/ufast/pc.py`: ما تكتبه البرامج المفتوحة كان يُكتب في ملف على الفلاشة طوال تشغيلها. صار يمر في الذاكرة، ويُحفظ آخره فقط لسبب الخطأ.
- `opt/ufast/pc.py`: نسخ صفحات المتصفح المؤقتة تبقى في الذاكرة عند التشغيل من الفلاشة (64 م.ب، أو 128 إذا كانت الذاكرة أكبر من 6 ج.ب)، بدل 160 م.ب تُكتب على الفلاشة.
- `opt/ufast/pc.py`: ملاحظات صفحات الإنترنت الداخلية لا تُكتب في سجل النظام.
- `opt/ufast/pc.py`: الصفحات تُرسم بكرت الشاشة حين يكون موثوقًا (`--enable-gpu-rasterization`)، وهذا يساعد الزجاج والحركة الجديدة في 11.3 إلى 11.8.
- `usr/lib/ufast/session`: سجل الواجهة لا يكبر بلا حد (إذا تجاوز 2 م.ب يبقى آخره فقط).

---

## For the maker session

Overlay on top of the 11.8 image. First made on 10.9 (Dec 29), moved to 11.2 and then 11.8 on Jan 2; the pc.py hunks applied cleanly each time (offsets only). The cursor theme from this branch was dropped: 11.8 ships its own `usr/share/icons/ufast`, which stays.
Not booted here. `pc.py` compiles, the pipe logic was run on its own, and `build.sh` builds an image from 11.8.

1. Put the new version in `overlay/opt/ufast/version` and write the notes in `s/latest`.
2. `sudo ./build.sh updates/ufast-upd-9.9zp.squashfs ufast-upd-NEXT.squashfs`, or apply `changes.patch` to your own source if it moved on after 11.8.
3. Sign as usual, test in the VM (watch the 11.0 rollback check passes), publish.
