"""Subprocesso de inferência opcional. Não registra erros nem credenciais."""
import json
import sys


def main():
    import httpx
    from hermes_cli.auth_codex import resolve_codex_runtime_credentials
    from agent.codex_headers import codex_cloudflare_headers
    from hermes_optional import request_inference

    data = json.load(sys.stdin)
    credentials = resolve_codex_runtime_credentials(read_only=True)
    # No proxy environment, redirects, retries, tools, or fallback providers.
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=20.0) as client:
        text = request_inference(data['question'], data['result'], credentials, client,
                                 codex_cloudflare_headers(credentials['api_key']))
    print(json.dumps(text, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except Exception:
        sys.exit(1)
