"""«مساعد المتجر»: fixed questions, numbers from known reports, local Ollama only for wording.

The model never sees SQL, never runs commands and cannot change data. If it is down, the same facts are
written by a deterministic template, so the answer is always available.
"""
import json
import re

from ai_engine.pipeline import MODEL, local_call, model_health
from backend.brief import SOURCE_LABELS, ar, cover_text, egp, item_row

QUESTIONS = [
    {'id': 'restock', 'label': 'إيه اللي محتاج توريد؟', 'words': ('توريد', 'اطلب', 'ينقص', 'ناقص', 'يخلص', 'مخزون', 'رصيد', 'نفد')},
    {'id': 'top_products', 'label': 'إيه أكتر منتجات باعت في الفترة؟', 'words': ('اكتر', 'أكثر', 'أكتر', 'باع', 'مبيع', 'الاعلى', 'الأعلى', 'منتجات')},
    {'id': 'review_items', 'label': 'ليه فيه أصناف قيد المراجعة؟', 'words': ('مراجع', 'ليه', 'ليش', 'لماذا', 'قيد', 'مطابق', 'رابط')},
    {'id': 'today', 'label': 'إيه اللي حصل النهارده؟', 'words': ('النهارده', 'النهاردة', 'اليوم', 'حصل')},
]


def pick_question(text):
    text = (text or '').strip()
    scores = [(sum(w in text for w in q['words']), -i, q['id']) for i, q in enumerate(QUESTIONS)]
    best = max(scores)
    return best[2] if best[0] else None


def facts_restock(pos_data):
    if not pos_data:
        return {'title': 'التوريد', 'figures': [], 'rows': [], 'sources': [], 'links': [], 'limits': [
            'مفيش كتالوج تشغيل في نقطة البيع، فمقدرش أحسب احتياج التوريد. حمّلي الكتالوج والجرد الافتتاحي الأول.']}
    cycle, needs = pos_data['cycle'], pos_data['needs']
    return {'title': 'احتياج التوريد',
            'period': 'آخر ٣٠ يوم مكتمل بتوقيت القاهرة',
            'figures': [{'label': 'أصناف محتاجة توريد', 'value': ar(len(needs))},
                        {'label': 'طلبات توريد مفتوحة', 'value': ar(len(pos_data['open_orders']))},
                        {'label': 'مدة توريد المورد المفترضة', 'value': ar(cycle['lead_days']) + ' أيام'}],
            'rows': [{**item_row(i), 'text': f"{i['name']}: الرصيد {ar(i['stock'] / 1000, 1)}، {cover_text(i['cover'])}، المقترح {ar(i['suggested'])} وحدة، الوارد المفتوح {ar(i['incoming'])}"}
                     for i in needs[:6]],
            'sources': [{'id': 'pos', 'label': SOURCE_LABELS['pos']}],
            'links': [{'label': 'افتحي الأصناف المحتاجة توريد', 'href': '#cycle?focus=low'}],
            'limits': ['الحساب افتراضي: متوسط الحركة الصافية ÷ ٣٠ يوم، ومخزون الأمان صفر لحد ما تعدّليه من شاشة التوريد.'],
            'actions': [{'label': 'جهّزي طلب توريد لأول صنف', 'href': f"#cycle?focus=low&item={needs[0]['id']}"}] if needs else []}


def facts_top(pos_data, metrics, period):
    figures, rows, sources, limits, links = [], [], [], [], []
    if metrics:
        excluded = metrics['ranking_excluded']['products']
        rows += [{'text': f"{r['label']}: {egp(r['value'])}", 'label': r['label'], 'value': r['value']} for r in metrics['products'][:5]]
        figures += [{'label': 'إجمالي فواتير الفترة', 'value': egp(metrics['revenue'])},
                    {'label': 'قيمة بنود خارج الترتيب', 'value': egp(excluded['value'])}]
        sources.append({'id': metrics['source'], 'label': SOURCE_LABELS[metrics['source']]})
        links.append({'label': 'افتحي تحليلات المنتجات', 'href': '#insights'})
        if excluded['count']:
            limits.append(f"الترتيب يضم الأصناف المعروفة فقط. {ar(excluded['count'])} بند ({egp(excluded['value'])}) يدوي أو بدون رابط، محسوب في الإجمالي وخارج الترتيب.")
    else:
        limits.append('مصدر الفواتير التاريخية مش متاح دلوقتي.')
    if pos_data:
        sold = sorted(pos_data['cycle']['items'], key=lambda i: -(i['sold'] - i['returned']))[:3]
        sold = [i for i in sold if i['sold'] - i['returned'] > 0]
        figures.append({'label': 'أعلى مبيعًا في POS (٣٠ يوم، بالكمية)',
                        'value': '، '.join(f"{i['name']} ({ar(i['sold'] - i['returned'])})" for i in sold) or '—'})
        sources.append({'id': 'pos', 'label': SOURCE_LABELS['pos']})
    return {'title': 'أعلى المنتجات مبيعًا', 'period': period, 'figures': figures, 'rows': rows, 'sources': sources,
            'links': links, 'limits': limits, 'actions': []}


def facts_review(metrics, jobs):
    if not metrics:
        return {'title': 'قيد المراجعة', 'figures': [], 'rows': [], 'sources': [], 'links': [],
                'limits': ['مصدر الفواتير التاريخية مش متاح دلوقتي.']}
    q = metrics['quality']
    job = next((j for j in jobs if j['status'] == 'completed' and not j.get('dry_run')), None)
    flags = (job or {}).get('issue_counts', {})
    return {'title': 'البنود قيد المراجعة', 'period': 'نفس الفترة المختارة في اللوحة',
            'figures': [{'label': 'بنود قيد المراجعة', 'value': f"{ar(q['unlinked_pending']['count'])} بند · {egp(q['unlinked_pending']['value'])}"},
                        {'label': 'بنود بدون رابط ولا اقتراح', 'value': f"{ar(q['unlinked_other']['count'])} بند · {egp(q['unlinked_other']['value'])}"},
                        {'label': 'بنود يدوية', 'value': f"{ar(q['manual']['count'])} بند · {egp(q['manual']['value'])}"},
                        {'label': 'منتجات بدون فئة', 'value': f"{ar(q['category_missing']['count'])} بند · {egp(q['category_missing']['value'])}"}],
            'rows': [{'text': f'{k}: {ar(v)} حالة'} for k, v in sorted(flags.items(), key=lambda kv: -kv[1])[:5]],
            'sources': [{'id': metrics['source'], 'label': SOURCE_LABELS[metrics['source']]}],
            'links': [{'label': 'افتحي البنود قيد المراجعة', 'href': '#insights?drill=unlinked_pending'},
                      {'label': 'افتحي المنتجات بدون فئة', 'href': '#insights?drill=category_missing'}]
                     + ([{'label': 'افتحي البنود اليدوية', 'href': '#insights?drill=manual'}] if q['manual']['count'] else []),
            'limits': [(f"اللي نقدر نثبته: مفيش بنود قيد المراجعة. كل البنود غير اليدوية مربوطة بمنتج، والبنود اليدوية ({ar(q['manual']['count'])}) مش بتدخل المراجعة لأنها اتسجلت من غير منتج أصلًا."
                        if not q['unlinked_pending']['count'] and not q['unlinked_other']['count'] else
                        'اللي نقدر نثبته: البند ده مالوش رابط منتج في الفاتورة الأصلية، واسمه قريب من صنف في الكتالوج، ولسه محدش اعتمد الربط.'),
                       'اللي محتاج بيانات إضافية: ليه الكاشير سجّل البند يدوي أو من غير رابط وقت البيع. الفواتير مفيهاش السبب ده.'],
            'actions': []}


def facts_today(brief):
    return {'title': 'ملخص النهارده', 'period': 'النهارده بتوقيت القاهرة',
            'figures': [], 'rows': [{'text': h['text']} for h in brief['happened']],
            'sources': [{'id': h['source'], 'label': SOURCE_LABELS[h['source']]} for h in brief['happened']][:1],
            'links': [{'label': 'افتحي إيصالات النهارده', 'href': '#pos?drill=today'}] if brief['pos'] else [],
            'limits': [] if brief['happened'] else ['مفيش مصدر مبيعات مفعّل.'], 'actions': []}


def plain_answer(question_id, facts):
    """Deterministic Arabic summary written from the same facts the model would receive."""
    rows = facts['rows']
    if question_id == 'restock':
        if not rows:
            return facts['limits'][0] if facts['limits'] and not facts['figures'] else 'مفيش أصناف محتاجة توريد حسب حركة آخر ٣٠ يوم.'
        return f"عندك {facts['figures'][0]['value']} أصناف محتاجة توريد. أولهم: {rows[0]['text']}. افتحي شاشة التوريد وراجعي الكمية قبل ما تسجلي الطلب."
    if question_id == 'top_products':
        if not rows:
            return 'مفيش بيانات مبيعات في الفترة دي.'
        lead = '، '.join(r['text'] for r in rows[:3])
        return f'أعلى الأصناف مبيعًا في الفترة: {lead}. افتحي التحليلات لو عايزة تشوفي البنود اللي ورا كل رقم.'
    if question_id == 'review_items':
        pending = facts['figures'][0]['value'] if facts['figures'] else 'صفر'
        if pending.startswith('٠ ') or pending == 'صفر':
            manual = facts['figures'][2]['value'] if len(facts['figures']) > 2 else ''
            return f"مفيش بنود قيد المراجعة دلوقتي. البنود اليدوية ({manual}) مش بتدخل المراجعة لأنها اتسجلت من غير منتج. افتحي «بنود خارج ترتيب المنتجات» لو عايزة تشوفيها."
        return f"فيه {pending} قيد المراجعة. معناها إن البند مالوش رابط منتج في الفاتورة وفيه اقتراح لسه محدش اعتمده. قيمتها محسوبة في الإجمالي بس مش داخلة في ترتيب المنتجات لحد ما تتراجع."
    return ' '.join(r['text'] for r in rows) or 'مفيش نشاط مسجل النهارده.'


_NUMBER = re.compile(r'\d+(?:[.,٫٬]\d+)*')
_WESTERN = str.maketrans('٠١٢٣٤٥٦٧٨٩٫٬', '0123456789.,')


def numbers_in(text):
    return {n.translate(_WESTERN).replace(',', '').rstrip('.') for n in _NUMBER.findall(text or '')}


def phrase_with_model(question, facts):
    """Ask local Ollama to reword the facts. Returns text or None; every number must come from the facts."""
    payload = {k: facts.get(k) for k in ('title', 'period', 'figures', 'rows', 'limits')}
    payload['rows'] = [{'text': r.get('text')} for r in facts['rows']]
    body = json.dumps(payload, ensure_ascii=False)
    try:
        reply = local_call('/api/chat', {
            'model': MODEL, 'stream': False, 'options': {'temperature': 0.2, 'num_predict': 260},
            'messages': [
                {'role': 'system', 'content': 'أنت مساعد متجر أميرة السبوع. اكتب بالعربي المصري البسيط في ٣ إلى ٥ جمل. '
                                              'استخدم الأرقام والأسماء الموجودة في البيانات فقط ولا تخترع رقمًا أو سببًا. '
                                              'لو البيانات مفيهاش السبب قول إننا محتاجين بيانات إضافية. اقترح الخطوة التالية بدون ما تنفذ حاجة.'},
                {'role': 'user', 'content': f'السؤال: {question}\nالبيانات (JSON):\n{body}'}]}, timeout=45)
        text = (reply.get('message') or {}).get('content', '').strip()
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    allowed = numbers_in(body) | numbers_in(question)
    if not text or len(text) > 1200 or not numbers_in(text) <= allowed:
        return None
    return text


def answer(question_id, question_text, pos_data, metrics, jobs, brief, period, use_model=True):
    if question_id == 'restock':
        facts = facts_restock(pos_data)
    elif question_id == 'top_products':
        facts = facts_top(pos_data, metrics, period)
    elif question_id == 'review_items':
        facts = facts_review(metrics, jobs)
    else:
        facts = facts_today(brief)
    text = None
    label = next(q['label'] for q in QUESTIONS if q['id'] == question_id)
    if use_model and (facts['rows'] or facts['figures']) and model_health():
        text = phrase_with_model(question_text or label, facts)
    return {'question': question_id, 'label': label, 'answer': text or plain_answer(question_id, facts),
            'mode': 'ollama' if text else 'summary', 'model': MODEL if text else None, **facts}
