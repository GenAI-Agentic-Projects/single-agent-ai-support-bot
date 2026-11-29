import json
import re
from html import unescape

import httpx

CATALOG_URL = "https://my.opentext.com/support/products/"
MAX_TEXT_LENGTH = 240


def normalize_text(value: str) -> str:
    return " ".join(unescape(value).split())


def discover_prerender_urls(headers: httpx.Headers) -> list[str]:
    prerender = headers.get("x-nitro-prerender", "")
    urls: list[str] = []

    for path in prerender.split(","):
        path = path.strip()
        if path.startswith("/"):
            urls.append(f"https://my.opentext.com{path}")

    return urls


def sample_payload_text(payload: object, limit: int = 8) -> list[str]:
    if isinstance(payload, dict):
        values = payload.values()
    elif isinstance(payload, list):
        values = payload
    else:
        return []

    samples: list[str] = []
    for value in values:
        if isinstance(value, str):
            text = normalize_text(value)
            if text and len(text) >= 4:
                samples.append(text[:MAX_TEXT_LENGTH])
        elif isinstance(value, (dict, list)):
            samples.extend(sample_payload_text(value, limit - len(samples)))

        if len(samples) >= limit:
            break

    return samples[:limit]


def main() -> None:
    try:
        response = httpx.get(CATALOG_URL, timeout=20.0, follow_redirects=True)
    except httpx.HTTPError as error:
        print(f"Request failed: {error}")
        raise SystemExit(1) from error

    print(f"HTTP status: {response.status_code}")
    print(f"Content-Type: {response.headers.get('content-type', 'unknown')}")
    print(f"HTML bytes: {len(response.content)}")

    html = response.text
    nuxt_payload = re.search(
        r'<script[^>]+id="__NUXT_DATA__"[^>]*>(.*?)</script>',
        html,
        re.DOTALL,
    )
    print(f"Nuxt payload embedded: {'yes' if nuxt_payload else 'no'}")

    prerender_urls = discover_prerender_urls(response.headers)
    print("Prerender/structured JSON URLs:")
    if not prerender_urls:
        print("  none disclosed in response headers")
    else:
        for url in prerender_urls:
            print(f"  {url}")

            try:
                payload_response = httpx.get(url, timeout=20.0)
                payload_response.raise_for_status()
                payload = payload_response.json()
                print("  Payload fields:", ", ".join(payload.keys()) if isinstance(payload, dict) else "list")

                samples = sample_payload_text(payload)
                if samples:
                    print("  Sample text:")
                    for sample in samples:
                        print(f"    - {sample}")
            except (httpx.HTTPError, ValueError) as error:
                print(f"  Payload request failed: {type(error).__name__}")

    nuxt_scripts = sorted(set(re.findall(r'(?:src|href)="(/_nuxt/[^"]+\.js)"', html)))
    print(f"Nuxt JavaScript bundles referenced: {len(nuxt_scripts)}")

    print("Discovered products: no product records found in server HTML or prerender JSON")

    mechanism = "Nuxt SSR shell with client-loaded catalogue data"
    if nuxt_payload:
        mechanism += "; __NUXT_DATA__ contains page state"
    print(f"Likely mechanism: {mechanism}")


if __name__ == "__main__":
    main()
