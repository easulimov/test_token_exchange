import os
import json
from flask import Flask, request, jsonify
import requests

app = Flask(__name__)

KEYCLOAK_URL = os.getenv('KEYCLOAK_URL', 'http://localhost:8080')
REALM = os.getenv('REALM', 'master')

@app.route('/api/token', methods=['POST'])
def get_token():
    """Endpoint для получения токена"""
    data = request.json or {}
    
    username = data.get('username', 'testuser')
    password = data.get('password', 'testpass')
    client_id = data.get('client_id', 'testclient01')
    
    token_url = f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/token"
    
    payload = {
        'client_id': client_id,
        'username': username,
        'password': password,
        'grant_type': 'password',
        'scope': 'openid profile email'
    }
    
    try:
        response = requests.post(token_url, data=payload, timeout=10)
        response.raise_for_status()
        token_data = response.json()
        
        return jsonify({
            'success': True,
            'client_id': client_id,
            'access_token': token_data.get('access_token'),
            'refresh_token': token_data.get('refresh_token'),
            'id_token': token_data.get('id_token'),
            'expires_in': token_data.get('expires_in'),
            'token_type': token_data.get('token_type'),
            'scope': token_data.get('scope')
        })
    except requests.exceptions.RequestException as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'response_text': e.response.text if hasattr(e, 'response') else None
        }), 400

@app.route('/api/introspect', methods=['POST'])
def introspect_token():
    """Endpoint для интроспекции токена"""
    data = request.json or {}
    token = data.get('token')
    client_id = data.get('client_id', 'testclient01')
    
    if not token:
        return jsonify({'error': 'Token is required'}), 400
    
    introspect_url = f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/token/introspect"
    
    payload = {
        'client_id': client_id,
        'token': token,
        'token_type_hint': 'access_token'
    }
    
    try:
        response = requests.post(introspect_url, data=payload, timeout=10)
        response.raise_for_status()
        return jsonify(response.json())
    except requests.exceptions.RequestException as e:
        return jsonify({
            'error': str(e),
            'response_text': e.response.text if hasattr(e, 'response') else None
        }), 400

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'service': 'token-generator'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)