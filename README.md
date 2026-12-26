<div dir="rtl">

بسم الله الرحمن الرحيم

# Urban Cad_Civil3D MCP: أداة واحدة للأوتوكاد والسيفيل ثري دي وبلندر

السلام عليكم ورحمة الله وبركاته،

الحمد لله، والصلاة والسلام على رسول الله. هذه أداة مفتوحة المصدر تربط مساعد الذكاء الاصطناعي ببرامج AutoCAD و Civil 3D و Blender.

اطلب من الـ AI ما تريده على مشروعك، سواء مخطط أو تقسيم أراضي أو خلافه من لاندسكيب وGrading، وافهم طلبك، هتلاقي الأداة شغالة معاك زي الفل. ونصيحة لوجه الله: لا تكن إمعة تساق كالدابة بالـ AI، وكن محترم وسوقه إنت.

الـ MCP أداة مساعدة فقط لكل مهندس ومخطط وأي حد بيستخدم الكاد عمومًا، تسهل عليه الأوامر والتعديلات وتختصر الأعمال المتكررة، وذلك عملًا بقول الله تعالى: ﴿وَتَعَاوَنُوا عَلَى الْبِرِّ وَالتَّقْوَىٰ﴾، واتباعًا لسنة الحبيب المصطفى: «من دلَّ على خيرٍ فله مثلُ أجرِ فاعلِه».

تم الدمج والتطوير من خلال العبد لله **محمد محمود نصرالله**، بتوفيق الله وفضله وكرمه.

> **توضيح للأمانة:** لم تُبنَ هذه الأداة من الصفر. تم بناؤها وفقًا لأدوات وخوادم MCP موجودة أصلًا ومفتوحة المصدر، وهي [AutoCAD MCP Pro](https://github.com/U-C4N/Autocad-MCP) و[Civil 3D MCP](https://github.com/ctrlxbruce/Autocad-Civil3D-MCP) و[Nodal.AcadMcp](https://github.com/ed-fos/autocad-mcp) و[MCP for Blender](https://github.com/ahujasid/mcp-for-blender) في إصداره 2.3.4 المرخص MIT. وعملنا فيها هو المقارنة بينها ودمجها في أداة واحدة، والبحث بالعربية، وتوحيد الحماية والتركيب.

## من أول كروكي وإسكتش لحد آخر تفصيلة

[![حي سكني كامل: التخطيط والتسوية داخل Civil 3D 2027 ثم الإظهار في Blender](docs/assets/demo.webp)](https://github.com/nasr95/Urban-Cad_Civil3D-MCP/releases/download/v0.0.6/demo-urban-cad-civil3d.mp4)

حي سكني على 54.7 فدان (0.23 كم²) حول بحيرة. الفكرة لمحمد نصرالله، وساعده Claude في التنفيذ والإظهار من خلال الأداة داخل Civil 3D 2027 على أرض تدريبية، على ثلاث مراحل:

| المرحلة | استخدمناها في | الطريقة |
|---|---|---|
| 1. أدوات AutoCAD | الحدود والشوارع والبلوكات و102 قطعة متوسط مساحتها 708.9 م² والمباني والشجر | إحداثيات محسوبة تُرسم مباشرة: Polyline و Hatch و Block، وكل عنصر على طبقته |
| 2. أدوات Civil 3D | سطح الأرض والحفر والردم وميول الشوارع ومناسيب المداخل | سطح TIN و Volume Surface للكميات، ومحور Alignment وقطاع طولي Profile لكل شارع |
| 3. Blender، خارج الأداة | إظهار المشروع بعد التنفيذ | نموذج ثلاثي الأبعاد من إحداثيات الرسم ومناسيبه، من بانوراما الموقع بالدرون حتى مناسيب مدخل فيلا |

التصميم الأول كان حفره 80,477 م³ وردمه 159,289 م³. وبعد تنزيله 36 سم أصبح الحفر 114,861 م³ والردم 114,869 م³، والأرقام مقروءة من الرسم.

بعدها التسوية التفصيلية: قطاعات طولية لـ25 شارعًا بميل طولي من 0.31% إلى 2.18% مقروء من Civil 3D، ومدخل ومنسوب تشطيب الدور الأرضي (FFL) لكل فيلا، وقطاع عرضي من محور الطريق إلى المبنى فوق خط الأرض الطبيعية. وبمراجعة المناسيب من الرسم: أكبر فرق عند 43 تقاطع شوارع هو 0.1 مم.

للأمانة: إحداثيات التخطيط حُسبت بكود Python كتبه Claude، ثم رُسمت بالأداة في 223 نداء زمنها 195 ثانية. سرعة العرض معدلة للشرح، والمشهد ثلاثي الأبعاد إظهار في Blender من إحداثيات الرسم نفسها. [الفيديو كاملًا بجودة عالية، 2:31 دقيقة](https://github.com/nasr95/Urban-Cad_Civil3D-MCP/releases/download/v0.0.6/demo-urban-cad-civil3d.mp4).

**الإصدار: ألفا 0.0.6.** اسم جديد للأداة (كان اسمها autocad-civil3d-mcp)، و17 أداة تعمل داخل Blender المفتوح أمامك. الرجاء تجربته على نسخة من الرسم وليس على الملف الأصلي، حتى تكتمل اختبارات الأداة تمامًا.

</div>

**In English**

Assalamu alaikum wa rahmatullahi wa barakatuh,

All praise is due to Allah, and peace and blessings be upon the Messenger of Allah. This is an open source tool that connects an AI assistant to AutoCAD, Civil 3D and Blender.

Ask the AI for what you want on your project, whether it is a plan, a land subdivision, landscape or grading. Understand your own request, and you will find the tool works very well with you. One piece of advice, for the sake of Allah: do not be a blind follower who is led by AI. Respect yourself, and be the one who drives it.

An MCP is only a helping tool for every engineer, planner and CAD user. It makes commands and edits easier and shortens repeated work. We share it following the words of Allah: "Cooperate in righteousness and piety" (Quran 5:2), and the Sunnah of our beloved Prophet: "Whoever guides someone to good will have a reward like the one who does it" (Sahih Muslim).

Merged and developed by the servant of Allah **Mohamed Mahmoud Nasrallah** ([nasr95](https://github.com/nasr95)), by the grace and generosity of Allah.

> **Please note:** this tool was not built from zero. It is built on existing open source MCP servers: [AutoCAD MCP Pro](https://github.com/U-C4N/Autocad-MCP), [Civil 3D MCP](https://github.com/ctrlxbruce/Autocad-Civil3D-MCP), [Nodal.AcadMcp](https://github.com/ed-fos/autocad-mcp) and [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) in its MIT release 2.3.4. Our work is comparing them, merging them into one tool, adding the Arabic search, and unifying the safety rules and the installation.

**From the first sketch to the last detail.** The animation above is a neighbourhood of 54.7 feddan (0.23 km²) around a lake. The idea is Mohamed Nasrallah's, and Claude helped him carry it out and visualise it through this tool, in Civil 3D 2027 on a training site. AutoCAD tools drew the plan: streets, parks, 102 plots averaging 708.9 m², villas, apartment blocks, a mosque and a school. Civil 3D tools then made the existing and the design surface on the same drawing. The first design had 80,477 m³ of cut and 159,289 m³ of fill. Lowering it by 36 cm gave 114,861 m³ of cut and 114,869 m³ of fill. Then comes the fine grading: profiles for 25 streets with longitudinal slopes from 0.31% to 2.18%, the entrance and finished floor level (FFL) of every villa, and a cross section from the road centreline to the building above the existing ground. Read back from the drawing, the levels at 43 street junctions agree within 0.1 mm. The layout coordinates were computed with Python code written by Claude, then drawn through the tool in 223 calls that took 195 seconds. The playback speed is adjusted for the explanation, and the 3D scene is a Blender visualisation of the same coordinates, made outside the tool, from a drone view of the whole site down to the levels at the entrance of one villa. [Full video in high quality, 2:31](https://github.com/nasr95/Urban-Cad_Civil3D-MCP/releases/download/v0.0.6/demo-urban-cad-civil3d.mp4).

**Version: Alpha 0.0.6.** A new name (it was autocad-civil3d-mcp), and 17 tools that work in the Blender you have open. Please try it on a copy of your drawing, not on the original file, until its testing is complete.

[The full guide in English is below](#english)

---

<div dir="rtl">

## ماذا تقدم الأداة

كان العمل موزعًا على مشاريع مفتوحة المصدر، فجمعناها بفضل الله في خادم واحد، بمجموع 734 أداة:

| المجموعة | العدد | العمل |
|---|---|---|
| أدوات الأوتوكاد الأساسية | 261 | الرسم والتعديل والطبقات والأبعاد والبلوكات واللوحات والمراجعة، وتعمل أيضًا على ملفات DXF دون فتح الأوتوكاد |
| أدوات `civil_` | 18 | أساسيات Civil 3D دون تركيب الإضافة: الأسطح والحفر والردم والمحاور والقطاعات ونقاط الرفع |
| أدوات `c3d_` | 256 | الأسطح والمحاور والقطاعات والشبكات والتسويات والمناسيب والتوقيع وتقسيم الأراضي والكميات |
| أدوات `acad_` و`aca_` | 182 | المجسمات والبلوكات ومعالجة النوافذ المنبثقة، وعناصر AutoCAD Architecture من جدران وأبواب وشبابيك وأسقف |
| أدوات `blender_` | 17 | العمل داخل Blender المفتوح: نقل المخطط إليه، والخامات والشمس والكاميرا، والاستيراد والتصدير والرندر |

لا يحتاج المساعد إلى قراءة الأدوات كلها، فهو يبحث عن الأداة المناسبة بالعربية أو بالإنجليزية ثم يستخدمها.

### من الرسم إلى Blender

طريقتان، وكلتاهما بالمتر وبإحداثيات الرسم نفسها: أرض بمناسيبها، ومبانٍ بارتفاعاتها، وطرق ومسطحات خضراء ومياه وأشجار.

- **داخل Blender المفتوح أمامك:** أداة `blender_plan_import` تضع المخطط في المشهد الحالي. وإذا عدّلت الرسم فأعد الطلب، فتتجدد مجموعة المخطط وحدها وتبقى خامات مبانيها وباقي المشهد كما هو. وباقي أدوات `blender_` للخامات والإضاءة والكاميرا والرندر والتصدير.
- **ملف جاهز:** أداة `drawing_export_blender` تكتب ملف `.blend` دون فتح Blender، أو ملف `.json` ببيانات المشهد دون Blender أصلًا.

المناسيب من سطح مفتوح في Civil 3D، أو من نقاط منسوبية تعطيها للأداة، وبدونهما تكون الأرض مستوية. والنتيجة نموذج كتل بخامات بسيطة، والرسم نفسه لا يتغير. وتذكر الأداة ما خمنته من أسماء الطبقات، وما تركته ولماذا.

مثال على الطلب: «انقل المخطط إلى Blender على سطح التصميم، والفيلات بارتفاع 8 متر، ولون الواجهات حجري، والشمس وقت العصر، واعمل رندر».

## المتطلبات

| الأدوات | البرنامج المطلوب |
|---|---|
| الأدوات الأساسية (261) | أي إصدار من AutoCAD من 2013 إلى 2027 على Windows، ومنها Civil 3D |
| الأدوات الأساسية على ملفات DXF | لا يلزم أي برنامج |
| أدوات `civil_` (18) | أي إصدار من Civil 3D من 2013 إلى 2027 |
| أدوات `c3d_` و`acad_` و`aca_` (438) | Civil 3D إصدار 2026 أو 2027 |
| أدوات `blender_` (17) | Blender إصدار 4.2 أو أحدث ومعه إضافة الأداة. وهي اختيارية |

- إذا كان لديك إصدار أقدم من 2026 فاترك خطوة تركيب الإضافة، واكتفِ بخطوة ربط المساعد. تظهر لك الأدوات الأساسية وأدوات `civil_`.
- إذا كان على جهازك أكثر من إصدار، فأضف `CAD_VERSION` بقيمة السنة في خانة `env`، مثل `2013` أو `2024`.
- نظام Windows 10 أو أحدث.
- برنامج [uv](https://docs.astral.sh/uv/) وبرنامج [Git](https://git-scm.com/).

## التركيب السريع: اطلب من Claude أو Codex أو أي مساعد (Agent) بهذا الـ Prompt

للتسهيل وسرعة الإضافة، استخدم هذه الطريقة المباشرة. انسخ الرسالة التالية كما هي، والصقها في Claude Code أو Codex أو أي مساعد يستطيع تشغيل الأوامر على جهازك:

```text
ثبّت لي أداة Urban Cad_Civil3D MCP من https://github.com/nasr95/Urban-Cad_Civil3D-MCP على هذا الجهاز.
اسألني قبل تنزيل أي ملف أو تشغيل أي برنامج تركيب، ولا تغلق أي برنامج مفتوح بنفسك.

1. تأكد من وجود uv وGit. الناقص منهما ركبه بالأمر: winget install astral-sh.uv أو winget install Git.Git
2. اعرف إصدارات AutoCAD وCivil 3D الموجودة على الجهاز وأخبرني بها.
3. اربط الأداة بالمساعد. شغّل هذا الأمر أولًا وانتظر حتى ينتهي، فهو ينزل المكتبات مرة واحدة ويفحص الجهاز:
     uvx --from "urban-cad-civil3d-mcp[com,pdf,office] @ git+https://github.com/nasr95/Urban-Cad_Civil3D-MCP@v0.0.6" autocad-mcp doctor
   ثم:
   - في Claude Code شغّل:
     claude plugin marketplace add nasr95/Urban-Cad_Civil3D-MCP
     claude plugin install urban-cad-civil3d-mcp@urban-cad-civil3d
   - في Codex شغّل:
     codex mcp add urban-cad-civil3d --env DISCOVERY_MODE=search -- uvx --from "urban-cad-civil3d-mcp[com,pdf,office] @ git+https://github.com/nasr95/Urban-Cad_Civil3D-MCP@v0.0.6" autocad-mcp
   - في أي برنامج آخر: أضف مقطع JSON الموجود في ملف README إلى إعدادات MCP، واحتفظ بالإعدادات الموجودة كما هي.
4. إذا وجدت Civil 3D 2026 أو 2027 فقط: نزّل civil3d-plugin-0.0.6.zip من صفحة Releases في المشروع،
   وقارن بصمة SHA256 بالمكتوبة هناك، وفك الضغط، واطلب مني إغلاق Civil 3D، ثم شغّل install.ps1.
   إذا كان الإصدار أقدم فاترك هذه الخطوة، فالأدوات الأساسية وأدوات civil_ تعمل من إصدار 2013.
5. اسألني إن كنت أريد العمل مع Blender. إذا وافقت: نزّل blender-addon-0.0.6.zip من صفحة Releases، واشرح لي
   تركيبه بنفسي من Blender: Edit > Preferences > Add-ons > Install from Disk.
6. اطلب مني إعادة تشغيل المساعد وفتح رسم تجريبي، ثم اعرض ملخص الرسم للتأكد من نجاح التركيب.
```

## طريقة التركيب خطوة بخطوة

**أولًا: الإضافة داخل Civil 3D**

1. حمّل الملف `civil3d-plugin-0.0.6.zip` من [صفحة الإصدارات](https://github.com/nasr95/Urban-Cad_Civil3D-MCP/releases) وفك ضغطه.
2. أغلق Civil 3D، ثم شغّل الأمر التالي من داخل المجلد:

</div>

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

<div dir="rtl">

3. افتح Civil 3D واكتب الأمر `MCPSTATUS` للتأكد من عمل الإضافة.

إذا كانت لديك نسخة سابقة فإن الأمر ينقلها إلى مجلد احتياطي ولا يحذفها. وللإزالة أضف `-Uninstall` إلى الأمر نفسه.

**ثانيًا: ربط المساعد**

شغّل هذا الأمر مرة واحدة قبل الربط. ينزل المكتبات (أكثر من 50 ميجابايت) ويفحص الجهاز، وقد يستغرق عدة دقائق حسب سرعة الإنترنت. إذا تركت هذه الخطوة فقد يقطع المساعد الاتصال في أول تشغيل قبل أن يكتمل التنزيل:

</div>

```powershell
uvx --from "urban-cad-civil3d-mcp[com,pdf,office] @ git+https://github.com/nasr95/Urban-Cad_Civil3D-MCP@v0.0.6" autocad-mcp doctor
```

<div dir="rtl">

ثم في Claude Code:

</div>

```powershell
claude plugin marketplace add nasr95/Urban-Cad_Civil3D-MCP
```

```powershell
claude plugin install urban-cad-civil3d-mcp@urban-cad-civil3d
```

<div dir="rtl">

في Claude Desktop أو أي برنامج آخر يدعم MCP، أضف ما يلي إلى ملف الإعدادات:

</div>

```json
{
  "mcpServers": {
    "urban-cad-civil3d": {
      "command": "uvx",
      "args": [
        "--from",
        "urban-cad-civil3d-mcp[com,pdf,office] @ git+https://github.com/nasr95/Urban-Cad_Civil3D-MCP@v0.0.6",
        "autocad-mcp"
      ],
      "env": { "DISCOVERY_MODE": "search" }
    }
  }
}
```

<div dir="rtl">

**ثالثًا: الإضافة داخل Blender (اختيارية)**

1. حمّل الملف `blender-addon-0.0.6.zip` من [صفحة الإصدارات](https://github.com/nasr95/Urban-Cad_Civil3D-MCP/releases) ولا تفك ضغطه.
2. في Blender: Edit ثم Preferences ثم Add-ons، ومن السهم أعلى اليمين اختر Install from Disk وحدد الملف.
3. في نافذة 3D View اضغط حرف N، وستجد تبويب CAD link مكتوبًا فيه أن الاتصال يعمل.

الاتصال داخل جهازك فقط وبرمز سري. وتشغيل كود Python الذي يكتبه المساعد مغلق، ولا يُفتح إلا بزر من هذا التبويب، ويُغلق وحده عند إعادة تشغيل Blender.

## أمثلة على الطلبات

اكتب طلبك بالعربية وبالأرقام الواضحة، واذكر اسم الطبقة أو العنصر إن أمكن. الأمثلة التي تحتاج إلى Civil 3D 2026 أو 2027 مع الإضافة عليها علامة (س).

**المخططات العامة**

- «اعرض ملخص الرسم المفتوح وعدد العناصر في كل طبقة».
- «رتّب الطبقات: الطرق والقطع والأرصفة والمناطق الخضراء، كل واحدة بلون وسماكة خط».
- «ضع الأبعاد على حدود المخطط كلها بمقياس 1:500».
- «راجع الرسم واذكر الخطوط المكررة والمضلعات غير المغلقة قبل التسليم».
- «جهّز لوحة A1 بمقياس 1:1000 واطبعها PDF».
- «اعمل جدولًا بمساحات استعمالات الأراضي ونسبة كل استعمال من المساحة الكلية».

**تقسيم الأراضي**

- «قسّم هذا البلوك إلى 12 قطعة متساوية المساحة على الشارع الجنوبي» (س).
- «قسّم الأرض إلى صفين ظهرًا لظهر، وعرض الواجهة 20 مترًا» (س).
- «قسّم الأرض إلى قطع بمساحة 600 متر مربع، ورقّمها، واعرض جدول المساحات» (س).
- «ارسم الارتدادات: أمامي 4 أمتار، وجانبي 2 متر، وخلفي 3 أمتار» (س).
- «اكتب أبعاد كل قطعة ومساحتها داخلها، وأخرج تقريرًا بالقطع المخالفة للحد الأدنى» (س).
- «ارسم شطفات الزوايا عند تقاطع الشوارع، وأنصاف أقطار الأرصفة 8 أمتار» (س).

**تنسيق المواقع**

- «وزّع أشجارًا كل 6 أمتار على طول الممر، بإزاحة 1.5 متر عن حافة الرصيف».
- «ارسم ممر مشاة بعرض 3 أمتار على هذا المسار، مع بردورة على الجانبين».
- «احسب مساحة المسطحات الخضراء والأرصفة والمواقف، كل واحدة وحدها».
- «احصر الأشجار والشجيرات في جدول حسب النوع والعدد».
- «هشّر مناطق الزراعة والبلاط بأنماط مختلفة، واعمل مفتاحًا للرسم».
- «طبّق مواد الأرضيات على المساحات المحددة، وأخرج جدول الكميات» (س).
- «أخرج إحداثيات التوقيع للأشجار وأعمدة الإنارة في ملف CSV» (س).

**التسوية والمناسيب (Grading)**

- «أنشئ سطحًا من نقاط الرفع، وارسم خطوط الكنتور كل نصف متر» (س).
- «راجع ميول الساحة، واذكر الأماكن الأقل من 1% أو الأكبر من 5%» (س).
- «اضبط ميل هذا الممر على 2% ناحية غرفة التفتيش، واكتب المناسيب عند نقاط الكسر» (س).
- «صمّم منحدرًا لذوي الإعاقة بين المنسوبين 101.20 و101.80 بميل لا يزيد على 8%» (س).
- «احسب عدد درجات السلم وارتفاعها بين هذين المنسوبين» (س).
- «احسب كميات الحفر والردم بين السطح الطبيعي وسطح التصميم» (س).
- «اقترح منسوبًا مناسبًا لهذه القطعة يوازن بين الحفر والردم» (س).
- «أين تتجمع مياه الأمطار في هذا الموقع، وما مسارها؟» (س).

**Civil 3D من 2013 إلى 2027 دون الإضافة**

- «أنشئ سطحًا باسم EG من هذه النقاط، وأضف إليه خطوط الكسر وحدود الموقع».
- «احسب الحفر والردم بين السطح EG والسطح FG».
- «اذكر منسوب السطح EG عند هذه الإحداثيات».
- «حوّل هذا الخط إلى محور طريق باسم Road، واعمل له قطاع الأرض الطبيعية من السطح EG».
- «ارسم قطاع التصميم للمحور Road بهذه المحطات والمناسيب».
- «أعطني إحداثيات التوقيع على المحور Road كل 20 مترًا، بإزاحة 3 أمتار يمينًا».
- «أضف نقاط الرفع هذه بأوصافها، ثم اعرض قائمة النقاط».

**الإظهار في Blender (مع إضافة Blender)**

- «انقل المخطط المفتوح إلى Blender على سطح التصميم FG، والعمارات بارتفاع 15 مترًا».
- «عدّلت القطع في الرسم، جدّد المخطط في Blender».
- «اجعل واجهات طبقة VILLAS بلون حجري، والأسقف أفتح».
- «ضع الشمس من الجنوب الغربي بارتفاع 25 درجة، واضبط الكاميرا على الحي كله، واعمل رندر 1920 في 1080».

**الطرق والشبكات**

- «أنشئ محور الطريق من هذه النقاط بنصف قطر 30 مترًا، وارسم القطاع الطولي» (س).
- «راجع تعارض شبكة الصرف مع شبكة المياه» (س).
- «تأكد من دوران سيارة الإطفاء في هذا التقاطع» (س).

## مهارات جاهزة للمخططات والتسوية

المهارة دليل عمل يقرؤه المساعد قبل أن يبدأ، فيعرف ترتيب الخطوات وما يسأل عنه وما يراجعه. وقد كتبتها من خبرة العمل في التقسيم والتسوية:

| المهارة | ماذا تغطي |
|---|---|
| `land-subdivision` | تقسيم الأرض: المدخلات، الشوارع والبلوكات، القطع، الارتدادات، المراجعة والجداول |
| `site-grading` | التسوية: فكرة الصرف أولًا، مناسيب الشوارع والقطع، الساحات والسلالم والرامبات والحوائط، تصريف المطر، الحفر والردم |
| `site-plan-review` | مراجعة مخطط قائم دون تعديله، مع جدول حدود الميول ومصدر كل رقم |

مثال: «استخدم مهارة site-grading وابدأ معي تسوية هذا الموقع».

الأرقام في المهارات للاسترشاد، والمرجع هو كود المشروع واشتراطات الجهة المختصة. وخطوات المهارات **لم تُجرب كاملة** داخل Civil 3D بعد.

## الأمانة وأمان الاستخدام

- يسألك Civil 3D مرة واحدة قبل أول تعديل على كل رسم، ويمكن سحب الإذن بالأمر `MCPREVOKE`.
- إذا انتقلت إلى رسم آخر أثناء العمل توقفت أدوات الإضافة عن التعديل حتى تؤكد الرسم المقصود.
- الاتصال داخل جهازك فقط، وبرمز سري خاص بحسابك.
- الأدوات التي تشغل أي كود أو أمر دون قيد في مشروع Nodal لم نضفها.
- في Blender: الاتصال داخل الجهاز وبرمز سري جديد في كل تشغيل، وكود Python مغلق حتى تفتحه بنفسك. ولم نأخذ من المشروع الأصلي خدمات التنزيل والتوليد ولا جمع بيانات الاستخدام.
- للقراءة فقط دون أي تعديل: أضف `CIVIL3D_MCP_READ_ONLY` بقيمة `1` في خانة `env`.

## ما تم اختباره وما لم يكتمل

| ما تم | النتيجة |
|---|---|
| اختبارات الخادم الآلية | نجح 8138 اختبارًا من 8139 بإصدارات المكتبات المثبتة في `uv.lock`، والباقي عبارة بحث معروف أنها غير مدعومة بعد |
| بناء الإضافة لإصداري 2026 و2027 | تم |
| اختبارات أكواد الإضافة | نجحت كلها، وعددها 62 |
| التشغيل داخل Civil 3D 2027 | نجح تشغيل 47 أداة على رسم فارغ: أسطح ومحور وقطاع وتقسيم أرض ومجسم وفراغ وبلاطة وتراجع |
| أدوات `civil_` داخل Civil 3D 2027 | نجحت كلها، وعددها 18، وطابقت كميات الحفر والردم الحساب اليدوي. قائمة القطع جُربت على رسم ليس فيه قطع |
| أدوات `civil_` داخل Civil 3D 2026 | نجحت كلها، وعددها 18، داخل دفعات `cad_batch`. وعند فشل خطوة رجع الرسم كما كان. قائمة القطع جُربت على رسم ليس فيه قطع |
| نقل المخطط إلى Blender من Civil 3D 2026 | نجح بمناسيب سطح مفتوح، ومناسيب المباني طابقت المحسوبة. وجُرب على مخطط الحي كاملًا (126 مبنى) بأرض مستوية |
| أدوات `blender_` داخل Blender 5.3 | نجحت كلها، وعددها 17، بمخطط من ملف DXF. ولم تُجرب على إصدارات Blender الأقدم، ولا بنقل مباشر من Civil 3D مفتوح |
| أدوات `civil_` داخل Civil 3D من 2013 إلى 2025 | **لم تُجرب بعد**، وهي تستخدم واجهة COM التي توفرها Autodesk في هذه الإصدارات |
| الإضافة داخل Civil 3D 2026 | **لم تُجرب بعد** |
| التحميل التلقائي بعد التركيب بملف `install.ps1` | **لم يتم بعد**، وتم تحميل الإضافة في التجربة بالأمر `NETLOAD` |
| إصدارات AutoCAD الأقدم من 2013 إلى 2025 | الكود مجهز لها واختباراته الآلية ناجحة، **ولم تُجرب داخل البرنامج نفسه بعد** |
| باقي أدوات الإضافة | لم تُجرب واحدة واحدة داخل البرنامج |

لهذا السبب سميناها ألفا، ونرجو ممن يجربها أن يخبرنا بالنتيجة.

وفي حال ظهور أي خطأ نرجو كتابته في [صفحة الملاحظات](https://github.com/nasr95/Urban-Cad_Civil3D-MCP/issues) مع إصدار البرنامج ونص الرسالة.

## المقارنة مع المشاريع الأصلية

| | AutoCAD MCP Pro 1.9 | Civil 3D MCP 1.5 | Nodal 0.3.3 | هذه الأداة |
|---|---|---|---|---|
| عدد الأدوات | 260 | 255 | 185 | 734 |
| العمل على DXF دون أوتوكاد | نعم | لا | لا | نعم |
| أدوات Civil 3D | لا | نعم | جزئيًا | نعم |
| أدوات AutoCAD Architecture | لا | لا | نعم | نعم |
| نقل المخطط إلى Blender والعمل داخله | لا | لا | لا | نعم |
| البحث عن الأدوات بالعربية | لا | لا | لا | نعم |
| خادم واحد وإضافة واحدة | خادم فقط | نعم | نعم | نعم |

## التواصل

- الاسم: محمد محمود نصرالله
- البريد: nasrallah1995@outlook.com
- الحساب على GitHub: [nasr95](https://github.com/nasr95)
- LinkedIn: [nasr95](https://www.linkedin.com/in/nasr95/)
- موقعي ومعرض أعمالي: [nasrallahurban.pages.dev](https://nasrallahurban.pages.dev)
- صفحة الأداة على [Glama](https://glama.ai/mcp/servers/nasr95/Urban-Cad_Civil3D-MCP): لتصفح الأدوات قبل التثبيت

الأداة مجانية ومتاحة للجميع، وتفاصيل الرخص في ملف [NOTICE](NOTICE). ولا علاقة لها بشركة Autodesk ولا بمؤسسة Blender.

نسأل الله أن ينفع بها وأن يجعلها خالصة لوجهه الكريم، والله ولي التوفيق.

</div>

---

<a id="english"></a>

# Urban Cad_Civil3D MCP: the guide in English

## What it does

The work was spread over open source projects. They are brought together here in one server, with 734 tools:

| Group | Tools | Work |
|---|---|---|
| AutoCAD core tools | 261 | Drawing, editing, layers, dimensions, blocks, layouts and review. They also work on DXF files without AutoCAD |
| `civil_` tools | 18 | Civil 3D basics without the plugin: surfaces, cut and fill, alignments, profiles and survey points |
| `c3d_` tools | 256 | Surfaces, alignments, profiles, pipe networks, grading, levels, setting out, land subdivision and quantities |
| `acad_` and `aca_` tools | 182 | Solids, blocks, dialog handling, and AutoCAD Architecture walls, doors, windows and roofs |
| `blender_` tools | 17 | Work in the Blender you have open: the plan, materials, sun, camera, import, export and rendering |

The assistant does not read every tool. It searches for the right one in Arabic or English, then uses it.

### From the drawing to Blender

There are two ways. Both are in metres and on the drawing's own coordinates: the ground at its levels, buildings with their heights, roads, green areas, water and trees.

- **In the Blender you have open:** `blender_plan_import` puts the plan in the current scene. Ask again after you change the drawing: only the plan's collection is renewed, and its buildings keep the materials you gave them. The other `blender_` tools set materials, light and camera, render and export.
- **As a file:** `drawing_export_blender` writes a `.blend` file without opening Blender, or a `.json` file with the scene data and no Blender at all.

The levels come from a surface open in Civil 3D or from spot levels you give. Without them the ground is flat. The result is a massing model with plain materials, and the drawing is not changed. The tool says what it guessed from the layer names, and what it left out and why.

Ask for example: "Take the plan into Blender on the design surface, with the villas 8 m high and stone-coloured walls, set an afternoon sun and render it".

## Requirements

| Tools | Program needed |
|---|---|
| Core tools (261) | Any AutoCAD from 2013 to 2027 on Windows, Civil 3D included |
| Core tools on DXF files | No CAD program |
| `civil_` tools (18) | Any Civil 3D from 2013 to 2027 |
| `c3d_`, `acad_` and `aca_` tools (438) | Civil 3D 2026 or 2027 |
| `blender_` tools (17) | Blender 4.2 or later with this tool's add-on. Optional |

- With a release older than 2026, skip the plugin step and only connect the assistant. The core tools and the `civil_` tools are then listed.
- With several releases on one computer, set `CAD_VERSION` to the year under `env`, for example `2013` or `2024`.
- Windows 10 or later.
- [uv](https://docs.astral.sh/uv/) and [Git](https://git-scm.com/).

## Quick installation: give this prompt to Claude, Codex or any agent

This is the direct and fastest way. Copy this message as it is and paste it into Claude Code, Codex, or any assistant that can run commands on your computer:

```text
Install the Urban Cad_Civil3D MCP tool from https://github.com/nasr95/Urban-Cad_Civil3D-MCP on this computer.
Ask me before you download any file or run any installer, and do not close any open program yourself.

1. Check that uv and Git are installed. If one is missing: winget install astral-sh.uv or winget install Git.Git
2. Find which AutoCAD and Civil 3D releases are on this computer and tell me.
3. Connect the tool to the assistant. First run this and wait until it ends; it downloads the libraries once and checks the computer:
     uvx --from "urban-cad-civil3d-mcp[com,pdf,office] @ git+https://github.com/nasr95/Urban-Cad_Civil3D-MCP@v0.0.6" autocad-mcp doctor
   Then:
   - In Claude Code, run:
     claude plugin marketplace add nasr95/Urban-Cad_Civil3D-MCP
     claude plugin install urban-cad-civil3d-mcp@urban-cad-civil3d
   - In Codex, run:
     codex mcp add urban-cad-civil3d --env DISCOVERY_MODE=search -- uvx --from "urban-cad-civil3d-mcp[com,pdf,office] @ git+https://github.com/nasr95/Urban-Cad_Civil3D-MCP@v0.0.6" autocad-mcp
   - In any other client, add the JSON block from the README to its MCP settings and keep the existing settings.
4. Only if Civil 3D 2026 or 2027 is installed: download civil3d-plugin-0.0.6.zip from the project's Releases page,
   compare its SHA256 with the one written there, unzip it, ask me to close Civil 3D, then run install.ps1.
   With an older release skip this step: the core tools and the civil_ tools work from release 2013.
5. Ask me whether I want to work with Blender. If so, download blender-addon-0.0.6.zip from the Releases page and
   explain how I install it myself in Blender: Edit > Preferences > Add-ons > Install from Disk.
6. Ask me to restart the assistant and open a test drawing, then show a summary of the drawing to confirm it works.
```

## Installation step by step

**1. The plugin inside Civil 3D**

Download `civil3d-plugin-0.0.6.zip` from the [releases page](https://github.com/nasr95/Urban-Cad_Civil3D-MCP/releases) and unzip it. Close Civil 3D, then run this in the unzipped folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Open Civil 3D and type `MCPSTATUS` to check that the plugin is running. An earlier version is moved to a backup folder and is not deleted. To remove the plugin, add `-Uninstall` to the same command.

**2. The assistant**

Run this once before you connect the assistant. It downloads the libraries (more than 50 MB), checks the computer, and can take several minutes on a slow connection. Without it, the assistant may give up on the first start before the download ends:

```powershell
uvx --from "urban-cad-civil3d-mcp[com,pdf,office] @ git+https://github.com/nasr95/Urban-Cad_Civil3D-MCP@v0.0.6" autocad-mcp doctor
```

Then, in Claude Code, run the two `claude plugin` commands shown in the Arabic section above. In Claude Desktop, or any other MCP client, add the JSON block shown above to its settings file.

**3. The add-on inside Blender (optional)**

Download `blender-addon-0.0.6.zip` from the [releases page](https://github.com/nasr95/Urban-Cad_Civil3D-MCP/releases) and do not unzip it. In Blender open Edit, Preferences, Add-ons, choose Install from Disk in the arrow menu at the top right, and pick the file. In the 3D View press N: the CAD link tab shows that the link is on.

The link stays on your computer and uses a secret token. Running Python code that the assistant writes is off. Only a button in that tab allows it, and it is off again when Blender restarts.

To build the plugin yourself, run `scripts/plugin-build/bundle.ps1`. It uses the compiler that comes with AutoCAD, so Visual Studio is not needed.

## Example requests

Give clear numbers, and name the layer or object when you can. Requests marked (C) need Civil 3D 2026 or 2027 with the plugin.

**Plans**

- "Show a summary of the open drawing and the number of objects on each layer."
- "Put dimensions on all plot boundaries at 1:500."
- "Check the drawing for duplicate lines and open polylines before I submit it."
- "Make a table of land use areas with the percentage of each."

**Land subdivision**

- "Split this block into 12 plots of equal area along the south street." (C)
- "Split the land into plots of 600 square metres, number them and make an area table." (C)
- "Draw the setbacks: 4 m front, 2 m sides, 3 m back." (C)

**Landscape**

- "Place trees every 6 m along the path, 1.5 m from the kerb."
- "Calculate the areas of lawn, paving and parking separately."
- "Count the trees and shrubs in a table by type."
- "Apply the paving materials to these areas and make a quantity table." (C)

**Grading**

- "Create a surface from the survey points and draw contours every half metre." (C)
- "Check the plaza slopes and list the places under 1% or over 5%." (C)
- "Design a ramp between levels 101.20 and 101.80 with a slope of 8% or less." (C)
- "Calculate cut and fill between the existing and the design surfaces." (C)
- "Where does rainwater collect on this site?" (C)

**Civil 3D 2013 to 2027 without the plugin**

- "Create a surface named EG from these points, then add the breaklines and the site boundary."
- "Calculate cut and fill between surfaces EG and FG."
- "Turn this polyline into an alignment named Road and make its ground profile from EG."
- "Give me coordinates every 20 m along Road, 3 m to the right, for setting out."

**Visualisation in Blender (with the Blender add-on)**

- "Take the open plan into Blender on the design surface FG, with the apartment blocks 15 m high."
- "I changed the plots in the drawing. Renew the plan in Blender."
- "Put the sun in the south west at 25 degrees, frame the whole neighbourhood and render it at 1920 by 1080."

**Roads and networks**

- "Create the road alignment from these points with a 30 m radius and draw its profile." (C)
- "Check that a fire truck can turn at this junction." (C)

## Ready skills for site plans and grading

A skill is a working guide the assistant reads before it starts, so it knows the order of the steps, what to ask and what to check. They come from working experience in subdivision and grading:

| Skill | What it covers |
|---|---|
| `land-subdivision` | Inputs, streets and blocks, plots, setbacks, checks and tables |
| `site-grading` | Drainage concept first, street and plot levels, plazas, stairs, ramps and walls, storm water, cut and fill |
| `site-plan-review` | Reviewing an existing plan without changing it, with a table of slope limits and the source of each number |

Example: "Use the site-grading skill and start grading this site with me."

The numbers in the skills are guidance. The project's code and the authority's requirements come first. The full steps of the skills **have not been run** inside Civil 3D yet.

## Safety

- Civil 3D asks you once before the first change to each drawing. `MCPREVOKE` takes the permission back.
- If you switch to another drawing during the work, the plugin tools stop editing until you confirm the drawing.
- The connection stays on your computer and uses a private token.
- The unrestricted code and command tools of the Nodal project are left out.
- In Blender the link stays on your computer with a new token at every start, and Python code is off until you allow it. The original project's download and generation services and its usage data are left out.
- For reading only, set `CIVIL3D_MCP_READ_ONLY` to `1` under `env`.

## What was tested and what is not complete

| Item | Result |
|---|---|
| Automated server tests | 8138 of 8139 passed with the library versions in `uv.lock`. The other one is a search phrase known to be missing |
| Plugin build for 2026 and 2027 | Done |
| Plugin code tests | All 62 passed |
| Running inside Civil 3D 2027 | 47 tools worked on an empty drawing: surface, alignment, profile, land subdivision, solid, space, slab and undo |
| `civil_` tools inside Civil 3D 2027 | All 18 worked, and cut and fill matched the hand calculation. The parcel list was tried on a drawing without parcels |
| `civil_` tools inside Civil 3D 2026 | All 18 worked, inside `cad_batch` batches. When a step failed, the drawing went back to what it was. The parcel list was tried on a drawing without parcels |
| The plan to Blender, from Civil 3D 2026 | Worked with the levels of an open surface, and the building levels matched the computed ones. Also tried on the whole neighbourhood plan (126 buildings) with a flat ground |
| `blender_` tools inside Blender 5.3 | All 17 worked, with a plan from a DXF file. Not tried on older Blender releases, nor straight from an open Civil 3D |
| `civil_` tools inside Civil 3D 2013 to 2025 | **Not tried yet**. They use the COM interface Autodesk ships with those releases |
| The plugin inside Civil 3D 2026 | **Not tried yet** |
| Automatic loading after `install.ps1` | **Not done yet**. The plugin was loaded with `NETLOAD` in the test |
| AutoCAD 2013 to 2025 | The code supports them and its automated tests pass. **Not tried inside these releases yet** |
| The other plugin tools | Not tried one by one inside the program |

This is why we call it an alpha. If you try it, please tell us the result.

If you meet an error, please report it on the [issues page](https://github.com/nasr95/Urban-Cad_Civil3D-MCP/issues) with your program version and the text of the message.

## More documentation

- [Core AutoCAD tools and all settings](docs/autocad-core.md)
- [Civil 3D tools, from the original project](docs/upstream/civil3d-mcp/README-1.5.0.md)
- [Block and drafting lessons, from the Nodal project](docs/upstream/nodal-acadmcp/block-authoring-lessons.md)
- [Changes in this tool](CHANGELOG.md)
- [Archive: history of the original projects](docs/upstream/README.md)

## Credits and licence

This project is built on [AutoCAD MCP Pro](https://github.com/U-C4N/Autocad-MCP) (MIT), [Civil 3D MCP](https://github.com/ctrlxbruce/Autocad-Civil3D-MCP) (MIT), [Nodal.AcadMcp](https://github.com/ed-fos/autocad-mcp) (Apache 2.0) and [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) 2.3.4 (MIT). We thank their authors. The details are in [NOTICE](NOTICE).

## Contact

- Name: Mohamed Mahmoud Nasrallah
- Email: nasrallah1995@outlook.com
- GitHub: [nasr95](https://github.com/nasr95)
- LinkedIn: [nasr95](https://www.linkedin.com/in/nasr95/)
- Portfolio: [nasrallahurban.pages.dev](https://nasrallahurban.pages.dev)
- Tool page on [Glama](https://glama.ai/mcp/servers/nasr95/Urban-Cad_Civil3D-MCP): browse the tools before you install

The tool is free for everyone. It is not affiliated with Autodesk or the Blender Foundation.
