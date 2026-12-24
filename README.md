<div dir="rtl">

بسم الله الرحمن الرحيم

# أداة واحدة للأوتوكاد والسيفيل ثري دي (AutoCAD & Civil 3D MCP)

السلام عليكم ورحمة الله وبركاته،

الحمد لله، والصلاة والسلام على رسول الله. هذه أداة مفتوحة المصدر تربط مساعد الذكاء الاصطناعي ببرنامج AutoCAD وبرنامج Civil 3D، فتطلب منه العمل بالعربية أو بالإنجليزية وينفذه داخل الرسم المفتوح أمامك.

نقدمها لكل مهندس ورسام ومخطط، عملًا بقول الله تعالى: ﴿وَتَعَاوَنُوا عَلَى الْبِرِّ وَالتَّقْوَىٰ﴾ [المائدة: 2]، ورجاء ما ورد في الحديث: «من دلَّ على خيرٍ فله مثلُ أجرِ فاعلِه» رواه مسلم.

تم الدمج والتطوير من خلال **نصرالله**، بتوفيق الله وفضله وكرمه.

> **توضيح للأمانة:** لم تُبنَ هذه الأداة من الصفر. تم بناؤها وفقًا لأدوات وخوادم MCP موجودة أصلًا ومفتوحة المصدر، وهي [AutoCAD MCP Pro](https://github.com/U-C4N/Autocad-MCP) و[Civil 3D MCP](https://github.com/ctrlxbruce/Autocad-Civil3D-MCP) و[Nodal.AcadMcp](https://github.com/ed-fos/autocad-mcp). وعملنا فيها هو المقارنة بينها ودمجها في أداة واحدة، والبحث بالعربية، وتوحيد الحماية والتركيب.

**الإصدار: ألفا 0.0، وهو أول نشر لنا.** الرجاء تجربته على نسخة من الرسم وليس على الملف الأصلي، حتى يكتمل اختباره.

[English version below](#english)

## ماذا تقدم الأداة

كان العمل موزعًا على ثلاثة مشاريع مفتوحة المصدر، فدمجناها بفضل الله في خادم واحد وإضافة واحدة داخل البرنامج، بمجموع 698 أداة:

| المجموعة | العدد | العمل |
|---|---|---|
| أدوات الأوتوكاد الأساسية | 260 | الرسم والتعديل والطبقات والأبعاد والبلوكات واللوحات والمراجعة، وتعمل أيضًا على ملفات DXF دون فتح الأوتوكاد |
| أدوات `c3d_` | 256 | الأسطح والمحاور والقطاعات والشبكات والتسويات والمناسيب والتوقيع وتقسيم الأراضي والكميات |
| أدوات `acad_` و`aca_` | 182 | المجسمات والبلوكات ومعالجة النوافذ المنبثقة، وعناصر AutoCAD Architecture من جدران وأبواب وشبابيك وأسقف |

لا يحتاج المساعد إلى قراءة الأدوات كلها، فهو يبحث عن الأداة المناسبة بالعربية أو بالإنجليزية ثم يستخدمها.

## المتطلبات

- نظام Windows، وبرنامج Civil 3D إصدار 2026 أو 2027 لأدوات `c3d_` و`acad_` و`aca_`.
- الأدوات الأساسية تعمل مع الأوتوكاد وحده، أو على ملفات DXF دون أي برنامج.
- برنامج [uv](https://docs.astral.sh/uv/) وبرنامج [Git](https://git-scm.com/).

## طريقة التركيب

**أولًا: الإضافة داخل Civil 3D**

1. حمّل الملف `civil3d-plugin-0.0.0.zip` من [صفحة الإصدارات](https://github.com/nasr95/autocad-civil3d-mcp/releases) وفك ضغطه.
2. أغلق Civil 3D، ثم شغّل الأمر التالي من داخل المجلد:

</div>

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

<div dir="rtl">

3. افتح Civil 3D واكتب الأمر `MCPSTATUS` للتأكد من عمل الإضافة.

إذا كانت لديك نسخة سابقة فإن الأمر ينقلها إلى مجلد احتياطي ولا يحذفها. وللإزالة أضف `-Uninstall` إلى الأمر نفسه.

**ثانيًا: ربط المساعد**

في Claude Code:

</div>

```powershell
claude plugin marketplace add nasr95/autocad-civil3d-mcp
```

```powershell
claude plugin install autocad-civil3d-mcp@autocad-civil3d
```

<div dir="rtl">

في Claude Desktop أو أي برنامج آخر يدعم MCP، أضف ما يلي إلى ملف الإعدادات:

</div>

```json
{
  "mcpServers": {
    "autocad-civil3d": {
      "command": "uvx",
      "args": [
        "--from",
        "autocad-civil3d-mcp[com,pdf,office] @ git+https://github.com/nasr95/autocad-civil3d-mcp@v0.0.0",
        "autocad-mcp"
      ],
      "env": { "DISCOVERY_MODE": "search" }
    }
  }
}
```

<div dir="rtl">

## أمثلة على الطلبات

- «اعرض ملخص الرسم المفتوح وعدد العناصر في كل طبقة».
- «أنشئ سطحًا من نقاط الرفع وارسم خطوط الكنتور كل نصف متر».
- «قسّم هذه الأرض إلى قطع بمساحة 600 متر مربع واعرض جدول المساحات».
- «راجع هذا البلوك واذكر ما يحتاج إلى تصحيح».

## الأمان

إتقان العمل أمانة، وحفظ ملفات الناس كذلك، ولهذا:

- يسألك Civil 3D مرة واحدة قبل أول تعديل على كل رسم، ويمكن سحب الإذن بالأمر `MCPREVOKE`.
- إذا انتقلت إلى رسم آخر أثناء العمل توقفت أدوات الإضافة عن التعديل حتى تؤكد الرسم المقصود.
- الاتصال داخل جهازك فقط، وبرمز سري خاص بحسابك.
- الأدوات التي تشغل أي كود أو أمر دون قيد في مشروع Nodal لم نضفها.
- للقراءة فقط دون أي تعديل: أضف `CIVIL3D_MCP_READ_ONLY` بقيمة `1` في خانة `env`.

## ما تم اختباره وما لم يكتمل

| ما تم | النتيجة |
|---|---|
| اختبارات الخادم الآلية | نجح 7983 اختبارًا من 7985، والاثنان الباقيان يفشلان أيضًا في المشروع الأصلي على جهاز الاختبار بسبب إصدارات المكتبات |
| بناء الإضافة لإصداري 2026 و2027 | تم |
| اختبارات أكواد الإضافة | نجحت كلها، وعددها 62 |
| التشغيل داخل Civil 3D 2027 | نجح تشغيل 47 أداة على رسم فارغ: أسطح ومحور وقطاع وتقسيم أرض ومجسم وفراغ وبلاطة وتراجع |
| التشغيل داخل Civil 3D 2026 | **لم يتم بعد** |
| التحميل التلقائي بعد التركيب بملف `install.ps1` | **لم يتم بعد**، وتم تحميل الإضافة في التجربة بالأمر `NETLOAD` |
| باقي أدوات الإضافة | لم تُجرب واحدة واحدة داخل البرنامج |

لهذا السبب سميناها ألفا، ونرجو ممن يجربها أن يخبرنا بالنتيجة.

وفي حال ظهور أي خطأ نرجو كتابته في [صفحة الملاحظات](https://github.com/nasr95/autocad-civil3d-mcp/issues) مع إصدار البرنامج ونص الرسالة.

## المقارنة مع المشاريع الأصلية

| | AutoCAD MCP Pro 1.9 | Civil 3D MCP 1.5 | Nodal 0.3.3 | هذه الأداة |
|---|---|---|---|---|
| عدد الأدوات | 260 | 255 | 185 | 698 |
| العمل على DXF دون أوتوكاد | نعم | لا | لا | نعم |
| أدوات Civil 3D | لا | نعم | جزئيًا | نعم |
| أدوات AutoCAD Architecture | لا | لا | نعم | نعم |
| البحث عن الأدوات بالعربية | لا | لا | لا | نعم |
| خادم واحد وإضافة واحدة | خادم فقط | نعم | نعم | نعم |

## شكر وتقدير

قال رسول الله صلى الله عليه وسلم: «لا يشكرُ اللهَ من لا يشكرُ الناسَ» رواه أبو داود والترمذي. والفضل بعد الله لأصحاب المشاريع التي بنينا عليها:

- [AutoCAD MCP Pro](https://github.com/U-C4N/Autocad-MCP)، برخصة MIT.
- [Civil 3D MCP](https://github.com/ctrlxbruce/Autocad-Civil3D-MCP)، برخصة MIT.
- [Nodal.AcadMcp](https://github.com/ed-fos/autocad-mcp)، برخصة Apache 2.0.

## التواصل

- الاسم: نصرالله
- الحساب على GitHub: [nasr95](https://github.com/nasr95)

الأداة مجانية ومتاحة للجميع، وتفاصيل الرخص في ملف [NOTICE](NOTICE). ولا علاقة لها بشركة Autodesk.

نسأل الله أن ينفع بها وأن يجعلها خالصة لوجهه الكريم، والله ولي التوفيق.

</div>

---

<a id="english"></a>

# AutoCAD and Civil 3D MCP server: one tool for both

Assalamu alaikum, and welcome.

This is an open source MCP server that connects an AI assistant to AutoCAD and Civil 3D. You ask in Arabic or English, and the work is done in the drawing you have open.

We share it with every engineer, drafter and planner, following the words of Allah: "Cooperate in righteousness and piety" (Quran 5:2).

Merged and developed by **Nasrallah** ([nasr95](https://github.com/nasr95)), by the grace and generosity of Allah.

> **Please note:** this tool was not built from zero. It is built on existing open source MCP servers: [AutoCAD MCP Pro](https://github.com/U-C4N/Autocad-MCP), [Civil 3D MCP](https://github.com/ctrlxbruce/Autocad-Civil3D-MCP) and [Nodal.AcadMcp](https://github.com/ed-fos/autocad-mcp). Our work is comparing them, merging them into one tool, adding the Arabic search, and unifying the safety rules and the installation.

**Version: Alpha 0.0, our first release.** Please try it on a copy of your drawing, not on the original file, until its testing is complete.

## What it does

The work was spread over three open source projects. They are merged here into one server and one plugin, with 698 tools:

| Group | Tools | Work |
|---|---|---|
| AutoCAD core tools | 260 | Drawing, editing, layers, dimensions, blocks, layouts and review. They also work on DXF files without AutoCAD |
| `c3d_` tools | 256 | Surfaces, alignments, profiles, pipe networks, grading, levels, setting out, land subdivision and quantities |
| `acad_` and `aca_` tools | 182 | Solids, blocks, dialog handling, and AutoCAD Architecture walls, doors, windows and roofs |

The assistant does not read every tool. It searches for the right one in Arabic or English, then uses it.

## Requirements

- Windows, with Civil 3D 2026 or 2027 for the `c3d_`, `acad_` and `aca_` tools.
- The core tools work with AutoCAD alone, or on DXF files with no CAD program.
- [uv](https://docs.astral.sh/uv/) and [Git](https://git-scm.com/).

## Installation

**1. The plugin inside Civil 3D**

Download `civil3d-plugin-0.0.0.zip` from the [releases page](https://github.com/nasr95/autocad-civil3d-mcp/releases) and unzip it. Close Civil 3D, then run this in the unzipped folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Open Civil 3D and type `MCPSTATUS` to check that the plugin is running. An earlier version is moved to a backup folder and is not deleted. To remove the plugin, add `-Uninstall` to the same command.

**2. The assistant**

In Claude Code, run the two `claude plugin` commands shown in the Arabic section above. In Claude Desktop, or any other MCP client, add the JSON block shown above to its settings file.

To build the plugin yourself, run `scripts/plugin-build/bundle.ps1`. It uses the compiler that comes with AutoCAD, so Visual Studio is not needed.

## Safety

- Civil 3D asks you once before the first change to each drawing. `MCPREVOKE` takes the permission back.
- If you switch to another drawing during the work, the plugin tools stop editing until you confirm the drawing.
- The connection stays on your computer and uses a private token.
- The unrestricted code and command tools of the Nodal project are left out.
- For reading only, set `CIVIL3D_MCP_READ_ONLY` to `1` under `env`.

## What was tested and what is not complete

| Item | Result |
|---|---|
| Automated server tests | 7983 of 7985 passed. The other two also fail in the original project on the test computer, because of library versions |
| Plugin build for 2026 and 2027 | Done |
| Plugin code tests | All 62 passed |
| Running inside Civil 3D 2027 | 47 tools worked on an empty drawing: surface, alignment, profile, land subdivision, solid, space, slab and undo |
| Running inside Civil 3D 2026 | **Not done yet** |
| Automatic loading after `install.ps1` | **Not done yet**. The plugin was loaded with `NETLOAD` in the test |
| The other plugin tools | Not tried one by one inside the program |

This is why we call it an alpha. If you try it, please tell us the result.

If you meet an error, please report it on the [issues page](https://github.com/nasr95/autocad-civil3d-mcp/issues) with your program version and the text of the message.

## More documentation

- [Core AutoCAD tools and all settings](docs/autocad-core.md)
- [Civil 3D tools, from the original project](docs/civil3d/README-1.5.0.md)
- [Block and drafting lessons, from the Nodal project](docs/nodal/block-authoring-lessons.md)
- [Changes](CHANGELOG.md)

## Credits and licence

This project is built on [AutoCAD MCP Pro](https://github.com/U-C4N/Autocad-MCP) (MIT), [Civil 3D MCP](https://github.com/ctrlxbruce/Autocad-Civil3D-MCP) (MIT) and [Nodal.AcadMcp](https://github.com/ed-fos/autocad-mcp) (Apache 2.0). We thank their authors. The details are in [NOTICE](NOTICE).

## Contact

- Name: Nasrallah
- GitHub: [nasr95](https://github.com/nasr95)

The tool is free for everyone. It is not affiliated with Autodesk.
