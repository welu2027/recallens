"""Interface languages.

English, Spanish and Simplified Chinese are written out here. Other languages come from
data/i18n/<code>.json (made by scripts/translate_ui.py and reviewed by native speakers when
possible). Any language without a file, including one the user types in, is translated by the AI
on first use and cached. Recall details (titles, hazards, what to do) are translated on demand.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import llm

# The most-spoken languages in U.S. homes, plus English.
LANGS = {
    "en": "English", "es": "Español", "zh": "中文（简体）", "zh-Hant": "中文（繁體）", "tl": "Tagalog",
    "vi": "Tiếng Việt", "ar": "العربية", "fr": "Français", "ko": "한국어", "ru": "Русский",
    "ht": "Kreyòl ayisyen", "pt": "Português", "hi": "हिन्दी",
}
ENGLISH_NAMES = {"en": "English", "es": "Spanish", "zh": "Simplified Chinese", "zh-Hant": "Traditional Chinese",
                 "tl": "Tagalog", "vi": "Vietnamese", "ar": "Arabic", "fr": "French", "ko": "Korean",
                 "ru": "Russian", "ht": "Haitian Creole", "pt": "Portuguese", "hi": "Hindi"}
I18N_DIR = Path("data/i18n")

EN = {
    "tagline": "Is this product recalled? Snap a photo, and Recallens checks it against U.S. CPSC recalls.",
    "why": "Why it matters: only 22% of children's products recalled in 2022 were returned, replaced or destroyed "
           "(Kids In Danger). The rest are still in homes and resold secondhand.",
    "tab_check": "Check a label",
    "tab_search": "Search recalls",
    "tab_saved": "My saved items ({n})",
    "mode_q": "What's in your photo?",
    "mode_label": "The label (model number, date code)",
    "mode_product": "The whole product, or a listing screenshot (no label)",
    "tips_title": "Where's the label? Tips for a good photo",
    "tips_body": "- **Look underneath, on the back, or inside the battery door.** Kids' clothing and sleep products "
                 "usually have a sewn-in tag; chargers and power banks have printing near the plug.\n"
                 "- **Get close, with good light and no glare.** The model number, date code and UPC should be sharp.\n"
                 "- **No label?** Choose \"The whole product\" and photograph all of it, or upload a screenshot of a listing.",
    "use_camera": "Use my camera instead of uploading",
    "camera_label": "Take a photo",
    "upload_label": "Photo (you can add a second photo of the whole product)",
    "check_btn": "Check for recalls",
    "visit_limit": "That's {n} checks this visit. Reload the page to keep going.",
    "daily_limit": "Recallens hit today's limit of free checks. Try again tomorrow, or use Search recalls, "
                   "which has no limit.",
    "reading": "Reading the photo...",
    "comparing": "Comparing with recall photos...",
    "read_error": "Couldn't read the photo: {err}",
    "nomatch_note": "No match found does not mean safe: some recalls can't be checked from a photo, and Recallens "
                    "only knows recalls in its rulebook.",
    "retake": "The label was hard to read. Retake the photo closer, with good light and no glare.",
    "read_expander": "What Recallens read in the photo",
    "save_btn": "Save this item and recheck it when new recalls come out",
    "saved_ok": "Saved to My saved items. Bookmark this page (or Add to Home Screen) to keep your list.",
    "was_right": "Was this right?",
    "thanks": "Thanks! This helps improve Recallens.",
    "check_another": "Check another product",
    "your_photo": "Your photo",
    "recall_photo": "Recalled product (CPSC photo)",
    "only_some": "Only some units are recalled:",
    "where_code": "Where to find the code:",
    "hazard": "Hazard:",
    "what_to_do": "What to do:",
    "notice_link": "Read the official CPSC notice",
    "match": "match",
    "search_label": "Brand, product or model number",
    "search_ph": "e.g. Fisher-Price sleeper, power bank, A1263",
    "kids_only": "Kids' products only",
    "n_found": "{n} recalls found",
    "newest": "Newest recalls",
    "new_30": "New in the last 30 days ({n})",
    "saved_empty": "Nothing saved yet. After you check a product, tap **Save this item**. Every time you open "
                   "Recallens, your saved items are rechecked against the newest recalls.",
    "saved_intro": "Rechecked just now against the newest recalls. **Bookmark this page** to keep your list: it "
                   "lives only in this page's link, never on our side.",
    "saved_on": "Saved {date}",
    "now": "now",
    "changed": "changed since you saved it",
    "closest": "Closest recall:",
    "remove": "Remove",
    "about": "About Recallens",
    "how": "**How it works:** an AI model reads the codes printed on your label, then Recallens compares them with "
           "rules extracted from every CPSC recall notice. With no label, it compares your photo with recall photos.",
    "privacy": "**Privacy:** photos are sent to the AI model only to read them, and Recallens never stores them. "
               "No account, no tracking cookies.",
    "data": "**Data:**",
    "language": "Language",
    "other_lang": "Other language",
    "other_lang_ph": "Type a language, e.g. Polish",
    "Recalled": "Recalled",
    "Possible match": "Possible match",
    "No match found": "No match found",
    "disclaimer": "Recallens is a screening aid, not an official determination. \"No match found\" never means a "
                  "product is safe. Always confirm with the official recall notice. Photos aren't saved.",
    "stats_title": "Recallens usage",
    "translated_note": "Translated automatically. The official notice is in English.",
}

ES = {
    "tagline": "¿Este producto está retirado del mercado? Toma una foto y Recallens la compara con los retiros de la CPSC de EE. UU.",
    "why": "Por qué importa: solo el 22% de los productos infantiles retirados en 2022 fueron devueltos, reemplazados "
           "o destruidos (Kids In Danger). El resto sigue en los hogares y se revende de segunda mano.",
    "tab_check": "Revisar una etiqueta",
    "tab_search": "Buscar retiros",
    "tab_saved": "Mis artículos guardados ({n})",
    "mode_q": "¿Qué muestra tu foto?",
    "mode_label": "La etiqueta (número de modelo, código de fecha)",
    "mode_product": "El producto completo o una captura de un anuncio (sin etiqueta)",
    "tips_title": "¿Dónde está la etiqueta? Consejos para una buena foto",
    "tips_body": "- **Busca debajo, atrás o dentro de la tapa de las pilas.** La ropa infantil y los productos para "
                 "dormir suelen tener una etiqueta cosida; los cargadores y baterías portátiles tienen texto cerca del enchufe.\n"
                 "- **Acércate, con buena luz y sin reflejos.** El número de modelo, el código de fecha y el UPC deben verse nítidos.\n"
                 "- **¿Sin etiqueta?** Elige \"El producto completo\" y fotografíalo entero, o sube una captura de un anuncio.",
    "use_camera": "Usar mi cámara en lugar de subir una foto",
    "camera_label": "Tomar una foto",
    "upload_label": "Foto (puedes añadir una segunda foto del producto completo)",
    "check_btn": "Buscar retiros",
    "visit_limit": "Ya son {n} revisiones en esta visita. Recarga la página para continuar.",
    "daily_limit": "Recallens alcanzó el límite de revisiones gratuitas de hoy. Inténtalo mañana o usa Buscar retiros, "
                   "que no tiene límite.",
    "reading": "Leyendo la foto...",
    "comparing": "Comparando con fotos de retiros...",
    "read_error": "No se pudo leer la foto: {err}",
    "nomatch_note": "Sin coincidencias no significa seguro: algunos retiros no se pueden comprobar con una foto, y "
                    "Recallens solo conoce los retiros de su base de reglas.",
    "retake": "La etiqueta era difícil de leer. Toma la foto más de cerca, con buena luz y sin reflejos.",
    "read_expander": "Lo que Recallens leyó en la foto",
    "save_btn": "Guardar este artículo y revisarlo cuando salgan nuevos retiros",
    "saved_ok": "Guardado en Mis artículos guardados. Agrega esta página a favoritos (o a la pantalla de inicio) para conservar tu lista.",
    "was_right": "¿Fue correcto?",
    "thanks": "¡Gracias! Esto ayuda a mejorar Recallens.",
    "check_another": "Revisar otro producto",
    "your_photo": "Tu foto",
    "recall_photo": "Producto retirado (foto de la CPSC)",
    "only_some": "Solo algunas unidades están retiradas:",
    "where_code": "Dónde encontrar el código:",
    "hazard": "Peligro:",
    "what_to_do": "Qué hacer:",
    "notice_link": "Leer el aviso oficial de la CPSC",
    "match": "coincidencia",
    "search_label": "Marca, producto o número de modelo",
    "search_ph": "p. ej. Fisher-Price sleeper, batería portátil, A1263",
    "kids_only": "Solo productos infantiles",
    "n_found": "{n} retiros encontrados",
    "newest": "Retiros más recientes",
    "new_30": "Nuevos en los últimos 30 días ({n})",
    "saved_empty": "Aún no hay nada guardado. Después de revisar un producto, toca **Guardar este artículo**. Cada vez "
                   "que abras Recallens, tus artículos se vuelven a revisar con los retiros más recientes.",
    "saved_intro": "Revisados ahora mismo con los retiros más recientes. **Agrega esta página a favoritos** para conservar "
                   "tu lista: solo existe en el enlace de esta página, nunca en nuestros servidores.",
    "saved_on": "Guardado el {date}",
    "now": "ahora",
    "changed": "cambió desde que lo guardaste",
    "closest": "Retiro más parecido:",
    "remove": "Quitar",
    "about": "Acerca de Recallens",
    "how": "**Cómo funciona:** un modelo de IA lee los códigos impresos en tu etiqueta y Recallens los compara con reglas "
           "extraídas de cada aviso de retiro de la CPSC. Sin etiqueta, compara tu foto con las fotos de los retiros.",
    "privacy": "**Privacidad:** las fotos se envían al modelo de IA solo para leerlas y Recallens nunca las guarda. "
               "Sin cuenta, sin cookies de rastreo.",
    "data": "**Datos:**",
    "language": "Idioma",
    "other_lang": "Otro idioma",
    "other_lang_ph": "Escribe un idioma, p. ej. polaco",
    "Recalled": "Retirado del mercado",
    "Possible match": "Posible coincidencia",
    "No match found": "Sin coincidencias",
    "disclaimer": "Recallens es una ayuda de detección, no una determinación oficial. \"Sin coincidencias\" nunca significa "
                  "que un producto sea seguro. Confirma siempre con el aviso oficial de retiro. Las fotos no se guardan.",
    "stats_title": "Uso de Recallens",
    "translated_note": "Traducido automáticamente. El aviso oficial está en inglés.",
}

ZH = {
    "tagline": "这个产品被召回了吗？拍一张照片，Recallens 会将其与美国消费品安全委员会（CPSC）的召回信息进行比对。",
    "why": "为什么重要：2022 年被召回的儿童产品中，只有 22% 被退回、更换或销毁（Kids In Danger）。其余的仍在家庭中使用，或被二手转卖。",
    "tab_check": "检查标签",
    "tab_search": "搜索召回",
    "tab_saved": "我保存的物品（{n}）",
    "mode_q": "你的照片拍的是什么？",
    "mode_label": "标签（型号、日期代码）",
    "mode_product": "整个产品，或二手商品页面截图（没有标签）",
    "tips_title": "标签在哪里？拍好照片的小技巧",
    "tips_body": "- **看看底部、背面或电池盖里面。** 儿童服装和睡眠用品通常有缝上的布标；充电器和充电宝的文字通常在插头附近。\n"
                 "- **靠近拍摄，光线充足、没有反光。** 型号、日期代码和条形码数字要清晰。\n"
                 "- **没有标签？** 选择“整个产品”，拍下产品全貌，或上传商品页面截图。",
    "use_camera": "使用相机拍照，而不是上传",
    "camera_label": "拍照",
    "upload_label": "照片（可以再加一张产品全貌照片）",
    "check_btn": "检查是否被召回",
    "visit_limit": "本次访问已检查 {n} 次。刷新页面即可继续。",
    "daily_limit": "Recallens 今天的免费检查次数已用完。请明天再试，或使用“搜索召回”（不限次数）。",
    "reading": "正在读取照片……",
    "comparing": "正在与召回照片比对……",
    "read_error": "无法读取照片：{err}",
    "nomatch_note": "“未找到匹配”不代表安全：有些召回无法通过照片确认，而且 Recallens 只了解其规则库中的召回。",
    "retake": "标签很难看清。请靠近一点重拍，光线充足、避免反光。",
    "read_expander": "Recallens 从照片中读到的内容",
    "save_btn": "保存此物品，有新召回时自动重新检查",
    "saved_ok": "已保存到“我保存的物品”。把本页加入书签（或添加到主屏幕）即可保留你的清单。",
    "was_right": "结果正确吗？",
    "thanks": "谢谢！这能帮助改进 Recallens。",
    "check_another": "检查另一个产品",
    "your_photo": "你的照片",
    "recall_photo": "被召回的产品（CPSC 照片）",
    "only_some": "只有部分产品被召回：",
    "where_code": "代码位置：",
    "hazard": "危险：",
    "what_to_do": "该怎么做：",
    "notice_link": "阅读 CPSC 官方召回通知",
    "match": "匹配",
    "search_label": "品牌、产品或型号",
    "search_ph": "例如：Fisher-Price sleeper、充电宝、A1263",
    "kids_only": "仅限儿童产品",
    "n_found": "找到 {n} 条召回",
    "newest": "最新召回",
    "new_30": "最近 30 天的新召回（{n}）",
    "saved_empty": "还没有保存任何物品。检查产品后，点击 **保存此物品**。每次打开 Recallens，保存的物品都会与最新召回重新比对。",
    "saved_intro": "刚刚已与最新召回重新比对。**把本页加入书签** 以保留清单：清单只保存在本页链接中，不在我们的服务器上。",
    "saved_on": "保存于 {date}",
    "now": "现在",
    "changed": "与保存时相比有变化",
    "closest": "最接近的召回：",
    "remove": "删除",
    "about": "关于 Recallens",
    "how": "**工作原理：** AI 模型读取标签上印的代码，然后 Recallens 将其与从每条 CPSC 召回通知中提取的规则进行比对。没有标签时，会将你的照片与召回照片进行比对。",
    "privacy": "**隐私：** 照片只发送给 AI 模型用于读取，Recallens 从不保存照片。无需账户，没有跟踪 Cookie。",
    "data": "**数据：**",
    "language": "语言",
    "other_lang": "其他语言",
    "other_lang_ph": "输入语言名称，例如：波兰语",
    "Recalled": "已被召回",
    "Possible match": "可能匹配",
    "No match found": "未找到匹配",
    "disclaimer": "Recallens 是筛查工具，不是官方认定。“未找到匹配”绝不代表产品安全。请务必以官方召回通知为准。照片不会被保存。",
    "stats_title": "Recallens 使用情况",
    "translated_note": "自动翻译。官方通知为英文。",
}

BUILT_IN = {"en": EN, "es": ES, "zh": ZH}

def _complete(table: dict) -> dict:
    return {**EN, **{k: v for k, v in table.items() if isinstance(v, str) and v}}


@lru_cache(maxsize=64)
def strings(lang: str) -> dict:
    """UI strings for a language code from LANGS, or for any language name the user typed."""
    if lang in BUILT_IN:
        return _complete(BUILT_IN[lang])
    f = I18N_DIR / f"{lang}.json"
    if f.exists():
        return _complete(json.loads(f.read_text(encoding="utf-8")))
    try:
        return _complete(ai_translate_table(ENGLISH_NAMES.get(lang, lang)))
    except Exception:
        return dict(EN)


def ai_translate_table(language: str) -> dict:
    prompt = (f"Translate the values of this JSON object from English into {language}, for a product-safety web app "
              "used by parents. Keep the keys, Markdown (** and -), {placeholders}, brand names, 'Recallens', 'CPSC', "
              "'UPC' and 'Kids In Danger' unchanged. Be clear and natural, not literal. Return ONLY the JSON object.\n\n"
              + json.dumps(EN, ensure_ascii=False, indent=1))
    return llm.ask_json(prompt, max_tokens=8000, model=llm.TRANSLATE_MODEL)


def translate(text: str, lang: str) -> str:
    """Translate one piece of recall text. Falls back to English."""
    return translate_many([text], lang)[0]


_CACHE: dict[tuple[str, str], str] = {}


def translate_many(texts: list[str], lang: str) -> list[str]:
    """Translate several pieces of recall text in one AI call (cached per text). Falls back to English."""
    if lang == "en":
        return list(texts)
    todo = sorted({t for t in texts if t and (t, lang) not in _CACHE})
    if todo:
        language = ENGLISH_NAMES.get(lang, lang)
        try:
            out = llm.ask_json(
                f"Translate each string in this JSON list into {language} for a parent reading product-recall "
                "information. Keep brand names, model numbers, dates, phone numbers, web addresses and email "
                'addresses exactly as written. Return ONLY a JSON object {"items": [...]} with the translations '
                "in the same order.\n\n" + json.dumps(todo, ensure_ascii=False),
                max_tokens=8000, model=llm.TRANSLATE_MODEL)
            items = out.get("items") or []
            if len(items) == len(todo):
                for src, dst in zip(todo, items):
                    if isinstance(dst, str) and dst.strip():
                        _CACHE[(src, lang)] = dst
        except Exception:
            pass
    return [_CACHE.get((t, lang), t) if t else t for t in texts]
