"""Aggregate retained CLI usage once per attempt, including failed/unknown calls."""
import json
from pathlib import Path

FIELDS = ('input_tokens', 'cached_input_tokens', 'cache_write_input_tokens',
          'output_tokens', 'reasoning_output_tokens')


def summarize(rows):
    totals = {}
    for key in (*FIELDS, 'uncached_input_tokens'):
        values = [row['usage'].get(key) for row in rows]
        known = [value for value in values if type(value) is int and value >= 0]
        totals[key] = {'reported_sum': sum(known), 'known_attempts': len(known),
                       'unknown_attempts': len(rows) - len(known)}
    return {'attempts': len(rows), 'fields': totals}


def report(run):
    rows = []
    root = Path(run) / 'workflow' / 'attempts'
    initial = root.parent / 'initial.json'
    semantic = initial.exists() and json.loads(initial.read_text()).get('version') == 4
    for folder in sorted(root.glob('*')):
        stage = folder.name.rsplit('-', 1)[0]
        if semantic and stage == 'code':
            continue
        if stage not in ('storyboard', 'animation_plan', 'code', 'critique_storyboard', 'critique_code'):
            continue
        result, request = {}, {}
        # Prefer adapter evidence; wrapper copies must not double-count usage.
        result_path = folder / 'adapter' / 'result.json'
        if not result_path.exists():
            result_path = folder / 'adapter-result.json'
        try:
            result = json.loads(result_path.read_text())
        except (OSError, ValueError):
            pass
        try:
            request = json.loads((folder / 'adapter' / 'request.json').read_text())
        except (OSError, ValueError):
            pass
        metadata = result.get('metadata') or {}
        raw = metadata.get('usage') or {}
        usage = {key: raw.get(key) if type(raw.get(key)) is int and raw[key] >= 0 else None for key in FIELDS}
        total, cached = usage['input_tokens'], usage['cached_input_tokens']
        usage['uncached_input_tokens'] = total - cached if total is not None and cached is not None and cached <= total else None
        rows.append({'provider': metadata.get('provider', 'codex'), 'attempt': folder.name, 'stage': stage, 'node': 'generate_' + stage, 'purpose': request.get('stage'),
                     'requested_model': metadata.get('requested_model', request.get('model')),
                     'model': metadata.get('selected_model') or metadata.get('requested_model', request.get('model')),
                     'effort': metadata.get('reasoning_effort', request.get('reasoning_effort')),
                     'session_id': metadata.get('thread_id', request.get('session_id')),
                     'resumed_session_id': request.get('session_id'),
                     'selected_model': metadata.get('selected_model'), 'calls': metadata.get('calls', []),
                     'usage_basis': metadata.get('usage_basis', 'legacy_independent_invocation'),
                     'session_cumulative_usage': metadata.get('session_cumulative_usage'),
                     'status': result.get('status', 'incomplete'), 'failure': result.get('failure'),
                     'elapsed_seconds': metadata.get('elapsed_seconds'), 'usage': usage,
                     'source': str(result_path)})
    groups = sorted({(row['model'] or 'unknown') + '/' + (row['effort'] or 'unknown') for row in rows})
    return {'format': 'pakshi-usage-v1',
            'by_model_effort': {key: summarize([row for row in rows if
                (row['model'] or 'unknown') + '/' + (row['effort'] or 'unknown') == key]) for key in groups},
            'attempts': rows, 'totals': summarize(rows),
            'by_stage': {stage: summarize([row for row in rows if row['stage'] == stage])
                         for stage in ('storyboard', 'animation_plan', 'code', 'critique_storyboard', 'critique_code')},
            'notes': ['Cached input is a subset of input, not additional tokens.',
                      'Reasoning output is reported separately; do not add it to output without provider semantics.',
                      'Unknown fields/attempts remain unknown, not zero usage.',
                      'Resumed turns use cumulative-counter deltas; unavailable baselines remain unknown.',
                      'Failed fallback calls may have unreported usage; known token totals exclude it.',
                      'This is provider-reported token usage, not subscription quota or a monetary bill.']}


def save_report(run):
    from pakshi.workflow_stages import dump
    value = report(run)
    dump(Path(run) / 'workflow' / 'usage.json', value)
    return value
