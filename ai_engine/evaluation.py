"""Synthetic evaluation of production matching. No workspace or database input."""
import argparse
from collections import Counter
import json

from ai_engine.pipeline import assess, candidates_for, classify, eligible_for_matching, model_health

NAMES = ('عرض ست قطع', 'عرض سبع قطع', 'بطانية نجوم وردي', 'بطانية نجوم أزرق',
         'حقيبة هدايا صغيرة', 'حقيبة هدايا كبيرة', 'طقم استقبال أميرة', 'طقم استقبال أمير',
         'شمعة سبوع', 'علبة شوكولاتة', 'كيس هدايا', 'سلة ورد')
CATALOG = {i: dict(id=i, name=name, sale_price=50) for i, name in enumerate(NAMES, 1)}
# label, reference, manual, invoice, independently specified target
CASES = (
    ('عرض ال ٦ قطع', None, False, 1, 1),
    ('عرض ٧ قطع', 999, False, 1, 2),
    ('بطانية نجوم وردي', None, False, 1, 3),
    ('بطانية نجوم ازرق', 999, False, 1, 4),
    ('حقيبه هدايا صغيره', None, False, 1, 5),
    ('حقيبة هدايا كبيرة', 998, False, 1, 6),
    ('طقم استقبال اميره', None, False, 1, 7),
    ('طقم استقبال امير', None, False, 1, 8),
    ('شمعه سبوع', None, False, 1, 9),
    ('علبة حلوى كاكاو', None, False, 1, 10),
    ('بطانية نجوم', None, False, 1, None),
    ('حقيبة هدايا', None, False, 1, None),
    ('حقيبة هدايا صغيرة', None, True, 1, None),
    ('توصيل حسب الاتفاق', None, True, 1, None),
    ('بطانية نجوم أزرق', None, False, 999, None),
    ('كيس هدايا', 11, False, 1, None),
    ('صيانة مكيف', 999, False, 1, None),
    ('', None, False, 1, None),
)


def metrics(rows, field):
    counts = Counter()
    for row in rows:
        expected, predicted = row['expected'], row[field]
        if predicted is not None:
            counts['tp' if predicted == expected else 'fp'] += 1
        if expected is not None and predicted != expected:
            counts['fn'] += 1
    tp, fp, fn = (counts[key] for key in ('tp', 'fp', 'fn'))
    return dict(tp=tp, fp=fp, fn=fn, precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None)


def evaluate(use_ollama=False):
    rows = []
    available = use_ollama and model_health()
    for name, ref, manual, invoice, expected in CASES:
        item = dict(product_name=name, product_id=ref, manual_product=manual,
                    invoice_id=invoice, quantity=1, unit_sale_price=50)
        normalized, flags = classify(item, CATALOG, {1})
        candidates = candidates_for(normalized, CATALOG) if eligible_for_matching(flags) else []
        ids = [candidate['id'] for candidate in candidates]
        predicted = ids[0] if ids else None
        if expected is None and predicted is not None:
            category = 'unexpected_suggestion'
        elif expected is not None and expected not in ids:
            category = 'target_not_retrieved'
        elif predicted != expected:
            category = 'wrong_top_rank'
        else:
            category = 'correct'
        row = dict(label=name, flags=flags, expected=expected, predicted=predicted,
                   candidate_ids=ids, category=category)
        if available and candidates:
            result = assess(item, candidates)
            row.update(ollama=result.get('candidate_id'), ollama_status=result['status'])
        rows.append(row)
    evaluated = [row for row in rows if row.get('ollama_status') == 'validated']
    return dict(dataset='synthetic', sample_size=len(rows),
                top1=metrics(rows,'predicted'),
                top3_recall=sum(r['expected'] in r['candidate_ids'] for r in rows)/sum(r['expected'] is not None for r in rows),
                categories=dict(Counter(r['category'] for r in rows)),
                ollama=dict(requested=bool(use_ollama), available=bool(available),
                            attempted=sum('ollama_status' in r for r in rows), validated=len(evaluated),
                            validated_subset_metrics=metrics(evaluated,'ollama') if evaluated else None),
                examples=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ollama', action='store_true', help='Also assess synthetic candidates with the configured local model')
    print(json.dumps(evaluate(parser.parse_args().ollama), ensure_ascii=False, indent=2))
