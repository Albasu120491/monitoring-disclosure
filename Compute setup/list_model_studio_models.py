"""Read model catalogs without sending any inference requests."""
from datetime import datetime, timezone
import json
from urllib.parse import urlsplit

import httpx2 as httpx
from model_studio import load_config, validate_url, save_private, PRIVATE


def main():
    config = load_config()
    base = validate_url(config['base_url'])
    origin = 'https://' + urlsplit(base).netloc
    endpoints = [base + '/models', origin + '/api/v1/models']
    results = []
    with httpx.Client(timeout=30, follow_redirects=False) as client:
        for endpoint in endpoints:
            item = {'endpoint': endpoint, 'models': []}
            for page in range(1, 101):
                params = {'page_no': page, 'page_size': 100} if '/api/v1/' in endpoint else {}
                try:
                    response = client.get(endpoint, params=params,
                                          headers={'Authorization': 'Bearer ' + config['api_key']})
                    item['http_status'] = response.status_code
                    body = response.json()
                except Exception as error:
                    item['error_type'] = type(error).__name__
                    break
                if response.status_code != 200:
                    error = body.get('error', body) if isinstance(body, dict) else {}
                    if isinstance(error, dict):
                        item['error_code'] = error.get('code')
                        item['error_message'] = str(error.get('message', '')).replace(config['api_key'], '[REDACTED]')[:500]
                    break
                output = body.get('output', {})
                rows = output.get('models', body.get('data', []))
                item['declared_total'] = output.get('total')
                item['models'].extend(rows)
                item['pages_read'] = page
                if '/api/v1/' not in endpoint or not rows or (isinstance(item['declared_total'], int) and len(item['models']) >= item['declared_total']):
                    break
            ids = sorted({r.get('model', r.get('id')) for r in item['models'] if isinstance(r, dict) and (r.get('model') or r.get('id'))})
            item['unique_model_ids'] = ids
            item['unique_count'] = len(ids)
            results.append(item)
            print(json.dumps({k: v for k, v in item.items() if k != 'models'}, ensure_ascii=False, indent=2), flush=True)
    report = {'queried_at': datetime.now(timezone.utc).isoformat(), 'results': results}
    save_private(PRIVATE / 'model-inventory.json', report)


if __name__ == '__main__':
    main()
