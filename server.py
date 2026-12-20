"""Servidor de demonstração limitado ao loopback; sem autenticação de usuários."""
import json
import secrets
from pathlib import Path
from wsgiref.simple_server import make_server
import datapilot
import hermes_optional

TOKEN = secrets.token_urlsafe(32)
ROOT = Path(__file__).resolve().parent
HOST = '127.0.0.1:8765'

def application(env, start_response):
    def respond(status, data, content_type='application/json; charset=utf-8'):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        headers = [('Content-Type', content_type), ('Content-Length', str(len(body))),
                   ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'),
                   ('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"),
                   ('X-Frame-Options', 'DENY')]
        start_response(status, headers)
        return [body]
    if env.get('HTTP_HOST') != HOST:
        return respond('403 Forbidden', {'error': 'host inválido'})
    path = env.get('PATH_INFO', '')
    if env.get('REQUEST_METHOD') == 'GET' and path in ('/', '/app.js', '/style.css'):
        name, mime = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'), '/style.css': ('style.css', 'text/css')}[path]
        body = (ROOT / name).read_bytes()
        if path == '/':
            body = body.replace(b'__TOKEN__', TOKEN.encode('ascii'))
        return respond('200 OK', body, mime + '; charset=utf-8')
    if env.get('REQUEST_METHOD') != 'POST' or path not in ('/api/plan', '/api/run', '/api/hypothesis'):
        return respond('404 Not Found', {'error': 'não encontrado'})
    if (env.get('HTTP_ORIGIN') != 'http://' + HOST or
        not secrets.compare_digest(env.get('HTTP_X_DATAPILOT_TOKEN', ''), TOKEN)):
        return respond('403 Forbidden', {'error': 'origem ou token inválido'})
    try:
        n = int(env.get('CONTENT_LENGTH', '0'))
        if n <= 0 or n > 4096 or env.get('CONTENT_TYPE', '').split(';')[0] != 'application/json':
            raise ValueError('requisição inválida')
        data = json.loads(env['wsgi.input'].read(n))
        if not isinstance(data, dict):
            raise ValueError('objeto esperado')
        if path == '/api/plan':
            question = data.get('question')
            if not isinstance(question, str):
                raise ValueError('pergunta inválida')
            segment = datapilot.classify(question)
            if segment is None:
                return respond('400 Bad Request', {'error': 'Não sei responder. Use uma das perguntas disponíveis.'})
            return respond('200 OK', datapilot.plan(segment))
        if path == '/api/hypothesis':
            if data.get('approved') is not True or data.get('consent') is not True:
                raise PermissionError('aprovação necessária')
            question = data.get('question')
            segment = datapilot.classify(question)
            if segment is None:
                raise ValueError('pergunta inválida')
            result = datapilot.execute(segment, True)
            safe_result = {key: result[key] for key in ('rows', 'comparison', 'quality')}
            try:
                hypothesis = hermes_optional.infer(question, safe_result)
            except Exception:
                return respond('503 Service Unavailable', {'error': 'IA indisponível ou incompatível; a análise offline continua disponível.'})
            return respond('200 OK', {'hypothesis': hypothesis})
        result = datapilot.execute(data.get('id'), data.get('approved'))
        return respond('200 OK', result if isinstance(result, dict) else {'rows': result})
    except PermissionError:
        return respond('403 Forbidden', {'error': 'aprovação necessária'})
    except (ValueError, TypeError, UnicodeError):
        return respond('400 Bad Request', {'error': 'requisição inválida'})

if __name__ == '__main__':
    print('DataPilot: http://' + HOST, flush=True)
    with make_server('127.0.0.1', 8765, application) as server:
        server.serve_forever()
