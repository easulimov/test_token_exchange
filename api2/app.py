import os
import json
import datetime
from flask import Flask, request, jsonify
import jwt
import requests
from functools import wraps

app = Flask(__name__)

# Конфигурация
CLIENT_ID = os.getenv('CLIENT_ID', 'testclient02')
KEYCLOAK_URL = os.getenv('KEYCLOAK_URL', 'http://localhost:8080')
REALM = os.getenv('REALM', 'master')
AUDIENCE = os.getenv('AUDIENCE', 'api-service-2')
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

def exchange_token(original_token, target_client_id, target_audience=None):
    """Выполнение Token Exchange через Keycloak"""
    token_url = f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/token"
    
    data = {
        'grant_type': 'urn:ietf:params:oauth:grant-type:token-exchange',
        'subject_token': original_token,
        'subject_token_type': 'urn:ietf:params:oauth:token-type:access_token',
        'requested_token_type': 'urn:ietf:params:oauth:token-type:access_token',
        'client_id': CLIENT_ID,
        'audience': target_audience or target_client_id,
    }
    
    try:
        # В реальном приложении нужно добавить client_secret для confidential clients
        response = requests.post(token_url, data=data, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        app.logger.error(f"Token exchange failed: {e}")
        if hasattr(e.response, 'text'):
            app.logger.error(f"Response: {e.response.text}")
        return None

def verify_token(token):
    """Верификация JWT токена"""
    try:
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get('kid')
        
        public_keys = get_public_keys()
        if kid not in public_keys:
            global public_keys
            public_keys = None
            get_public_keys()
            if kid not in public_keys:
                return None, "Invalid key ID"
        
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

def require_auth_with_exchange(f):
    """Декоратор для проверки аутентификации с token exchange"""
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({
                'error': 'Missing or invalid Authorization header',
                'required_format': 'Bearer <token>'
            }), 401
        
        original_token = auth_header.split(' ')[1]
        
        # Выполняем token exchange
        exchange_result = exchange_token(original_token, CLIENT_ID, AUDIENCE)
        
        if not exchange_result or 'access_token' not in exchange_result:
            return jsonify({
                'error': 'Token exchange failed',
                'details': exchange_result.get('error_description', 'Unknown error') if exchange_result else 'No response'
            }), 401
        
        exchanged_token = exchange_result['access_token']
        
        # Верифицируем обмененный токен
        decoded, error = verify_token(exchanged_token)
        
        if error:
            return jsonify({'error': error}), 401
        
        # Добавляем информацию в запрос
        request.decoded_token = decoded
        request.original_token_info = jwt.decode(
            original_token, 
            options={"verify_signature": False}
        ) if original_token else {}
        request.exchange_result = exchange_result
        
        return f(*args, **kwargs)
    return decorated

@app.route('/api/status', methods=['GET'])
@require_auth_with_exchange
def status():
    """Endpoint для получения статуса с token exchange"""
    decoded_token = getattr(request, 'decoded_token', {})
    original_token_info = getattr(request, 'original_token_info', {})
    exchange_result = getattr(request, 'exchange_result', {})
    
    response = {
        'date': datetime.datetime.now().isoformat(),
        'container_name': 'api-service-2',
        'client_id': CLIENT_ID,
        'audience': AUDIENCE,
        'token_exchange': {
            'performed': True,
            'original_token_client': original_token_info.get('azp', 'unknown'),
            'exchanged_token_client': decoded_token.get('azp', 'unknown'),
            'token_type': exchange_result.get('token_type', 'Bearer'),
            'expires_in': exchange_result.get('expires_in')
        },
        'exchanged_token_content': decoded_token,
        'original_token_summary': {
            'subject': original_token_info.get('sub'),
            'client': original_token_info.get('azp'),
            'scope': original_token_info.get('scope'),
            'exp': original_token_info.get('exp')
        }
    }
    
    return jsonify(response)

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'api-service-2',
        'timestamp': datetime.datetime.now().isoformat(),
        'supports_token_exchange': True
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)