"""Explicit catalog links for reporting, stored separately from the source."""
import hashlib
import json

from ai_engine.pipeline import name_evidence


def pair_key(source, target):
    identity = [[p['id'], p['sku'], p['name']] for p in (source, target)]
    return hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()


def proposals(catalog):
    return [
        {'source': row['source_id'], 'target': row['reference_id'], 'score': row['score'],
         'key': pair_key(catalog[row['source_id']], catalog[row['reference_id']])}
        for row in name_evidence(catalog, [])
    ]


def approved_targets(catalog, state):
    result = {p['id']:p['reporting_target'] for p in catalog.values() if p.get('reporting_target') in catalog}
    for record in state.get('catalog_group_decisions', {}).values():
        if record['action'] != 'approve':
            continue
        source = catalog.get(record['source'])
        target = catalog.get(record['target'])
        if source and target and record['key'] == pair_key(source, target):
            result[source['id']] = target['id']
    return result
