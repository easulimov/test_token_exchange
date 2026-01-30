import os
import json
import datetime
from flask import Flask, request, jsonify
import jwt
import requests
from functools import wraps

app = Flask(__name__)

# Конфигурация
CLIENT_ID = os.getenv('CLIENT_ID', 'testclient01')
KEYCLOAK_URL = os.getenv('KEYCLOAK_URL', 'http://localhost:8080')
REALM = os.getenv('REALM', 'master')
KEYCLOAK_CERTS_URL = f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/certs"

# Кэш для публичных ключей
public_keys = None

def get_public_keys():
    """Получение публичных ключей от Keycloak"""
    global public_keys
    if public_keys is None:
        try:
            response = requests.get(KEYCLOAK_CERTS_URL, timeout=5)
            response.raise_for_status()
            jwks = response.json()
            public_keys = {}
            for key in jwks['keys']:
                kid = key['kid']
                public_keys[kid] = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key))
        except Exception as e:
            app.logger.error(f"Failed to fetch public keys: {e}")
            public_keys = {}
    return public_keys

def verify_token(token):
    """Верификация JWT токена"""
    try:
        # Получаем заголовок токена без проверки подписи
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get('kid')
        
        # Получаем соответствующий публичный ключ
        public_keys = get_public_keys()
        if kid not in public_keys:
            # Обновляем ключи, если не нашли
            global public_keys
            public_keys = None
            get_public_keys()
            if kid not in public_keys:
                return None, "Invalid key ID"
        
        # Верифицируем токен
        public_key = public_keys[kid]
        decoded = jwt.decode(
            token,
            public_key,
            algorithms=['RS256'],
            audience=CLIENT_ID,
            options={"verify_exp": True}
        )
        return decoded, None
    except jwt.ExpiredSignatureError:
        return None, "Token expired"
    except jwt.InvalidTokenError as e:
        return None, f"Invalid token: {str(e)}"
    except Exception as e:
        return None, f"Token verification failed: {str(e)}"

def require_auth(f):
    """Декоратор для проверки аутентификации"""
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({
                'error': 'Missing or invalid Authorization header',
                'required_format': 'Bearer <token>'
            }), 401
        
        token = auth_header.split(' ')[1]
        decoded, error = verify_token(token)
        
        if error:
            return jsonify({'error': error}), 401
        
        # Добавляем decoded токен в запрос для использования в обработчике
        request.decoded_token = decoded
        return f(*args, **kwargs)
    return decorated

@app.route('/api/status', methods=['GET'])
@require_auth
def status():
    """Endpoint для получения статуса"""
    decoded_token = getattr(request, 'decoded_token', {})
    
    response = {
        'date': datetime.datetime.now().isoformat(),
        'container_name': 'api-service-1',
        'client_id': CLIENT_ID,
        'token_content': decoded_token,
        'token_type': 'Access Token',
        'endpoint': 'Direct access with client01 token'
    }
    
    return jsonify(response)

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'api-service-1',
        'timestamp': datetime.datetime.now().isoformat()
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)