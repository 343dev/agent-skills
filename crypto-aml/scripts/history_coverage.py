"""Source-specific history scope. Endpoint exhaustion is not wallet completeness."""
from urllib.parse import urlsplit


def history_metadata(source, result):
    indexer = source.get('indexer')
    if indexer:
        name = {'txlist':'native','tokentx':'erc20','txlistinternal':'internal'}.get(indexer.get('action'))
        stream = result.get('streams', {}).get(name, {})
        # A resumed delta cannot establish possession of earlier pages.
        reached = stream.get('history_status') == 'exhausted_for_source' and not result.get('is_resume_delta')
        return {'reached_end': reached, 'stream':name, 'range':result.get('block_range'),
                'next_cursor':stream.get('next_page'),
                'reason':stream.get('error') or stream.get('limit_reason') or result.get('coverage',''),
                'scope':'available_endpoint_range', 'resume_delta':bool(result.get('is_resume_delta'))}
    path = urlsplit(source.get('url','')).path
    stream = None
    if result.get('command') == 'tron-address':
        name = 'trc20' if path.endswith('/trc20') else 'transactions'
        stream = result.get('streams', {}).get(name)
    if stream is not None:
        return {'reached_end':stream.get('history_status') == 'exhausted_for_source',
                'stream':name, 'next_cursor':stream.get('next_cursor'),
                'reason':result.get('coverage',''), 'scope':'available_endpoint_range'}
    # RPC enrichment, receipts and summary calls do not retrieve address history.
    history_endpoint = ((result.get('command') == 'btc-address' and '/txs/chain' in path) or
                        result.get('command') == 'xrpl-account')
    cursor = result.get('next_cursor', result.get('next_marker')) if history_endpoint else None
    return {'reached_end':result.get('history_status') == 'exhausted_for_source' if history_endpoint else None,
            'next_cursor':cursor, 'reason':result.get('coverage',''),
            'scope':'available_endpoint_range' if history_endpoint else 'observation_only'}
