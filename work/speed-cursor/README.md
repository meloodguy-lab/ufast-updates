# ufast 10.9 → أسرع، ومؤشر ماوس خاص

مبني على آخر نسخة منشورة: 11.2 (`updates/ufast-upd-9.9zj.squashfs`, main عند ee0f406). (أول مرة كان على 10.9، ونقلته فوق 11.2 في 1 يناير، والتعديلات دخلت بلا تعارض.)
الملف **غير موقّع** بعد. ufast لا يقبل تحديثًا إلا بتوقيع صانعه، فيحتاج التوقيع قبل النشر.

## ما الذي تغيّر

**أقل كتابة على الفلاشة (هذا ما كان يعلّق الجهاز):**
- `opt/ufast/pc.py`: ما تكتبه البرامج المفتوحة (رسائلها الداخلية) كان يُكتب في ملف على الفلاشة طوال تشغيلها. صار يمر في الذاكرة، ويُحفظ آخره فقط لسبب الخطأ.
- `opt/ufast/pc.py`: نسخ صفحات المتصفح المؤقتة تبقى في الذاكرة عند التشغيل من الفلاشة (64 م.ب، أو 128 إذا كانت الذاكرة أكبر من 6 ج.ب)، بدل 160 م.ب تُكتب على الفلاشة.
- `opt/ufast/pc.py`: ملاحظات صفحات الإنترنت الداخلية لا تُكتب في سجل النظام.
- `usr/lib/ufast/session`: سجل الواجهة لا يكبر بلا حد (إذا تجاوز 2 م.ب يبقى آخره فقط).

**حركة أنعم:** الصفحات تُرسم بكرت الشاشة حين يكون موثوقًا (`--enable-gpu-rasterization`)، والكروت الضعيفة تبقى كما هي.

**مؤشر ماوس خاص:** `usr/share/icons/ufast` بألوان ufast ونجمة ثمانية صغيرة، وهو الافتراضي (`usr/share/icons/default/index.theme` و `XCURSOR_THEME=ufast`). فيه السهم، واليد، وكتابة النص، والانتظار (نجمة تدور)، وتغيير الحجم، والتحريك، والممنوع. انظر `preview.png`.

---

## For the maker session

Overlay on top of the 11.2 image (moved up from 10.9 on Jan 1; the patch applied cleanly, only line offsets; `session` is the same in 10.9 and 11.2). Nothing here was booted: there was no VM with a screen available. `pc.py` compiles, the pipe logic was run on its own, and the cursor theme loads through libXcursor (all names, sizes 24/32/48/64, 12 animated frames for wait/progress).

1. Put the new version in `overlay/opt/ufast/version` and write the notes in `s/latest`.
2. `sudo ./build.sh updates/ufast-upd-9.9zj.squashfs ufast-upd-NEXT.squashfs`
3. Sign as usual (UFASTSIG1 trailer), test in the VM, publish.

If your newer work also touched `pc.py` or `session`, re-apply these hunks on top of yours instead of copying the files (see `changes.patch`). The cursor theme is rebuilt with `python3 -I cursor-src/gen.py OUT` (needs rsvg-convert, xcursorgen).
