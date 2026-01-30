# test_token_exchange

```
/
├── docker-compose.yml
├── kong/
│   ├── plugins/
│   └── kong.yml
├── api1/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── api2/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
└── token-generator/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
```



# Инструкция по настройке Keycloak
```
# Вход в админ-консоль:
URL: http://localhost:8080
Login: admin
Password: admin

# Создание realm (если нужно):
По умолчанию уже есть master realm

# Создание клиентов:
Client 1: testclient01
Клиенты → Создать клиент

Client ID: testclient01

Client authentication: ВКЛ

Authorization: ВКЛ

# Настройки:

Access Type: confidential

Valid Redirect URIs: http://localhost:8000/*

Web Origins: *

Service Accounts Enabled: ВКЛ

Credentials → Regenerate Secret → testclient01-secret


# Создание клиентов:
Client 2: testclient02
Клиенты → Создать клиент

Client ID: testclient02

Client authentication: ВКЛ

Authorization: ВКЛ

Настройки:

Access Type: confidential

Valid Redirect URIs: http://localhost:8000/*

Web Origins: *

Service Accounts Enabled: ВКЛ

Protocol Mappers → Добавить:

Name: audience

Mapper Type: Audience

Included Client Audience: api-service-2

Credentials → Regenerate Secret → testclient02-secret


# Настройка Token Exchange:
Перейдите в testclient02 → Authorization → Policies

Создать политику:

Name: allow-token-exchange

Type: client

Logic: POSITIVE

Decision Strategy: UNANIMOUS

Clients: выбрать testclient01

Создать разрешение:

Name: token-exchange-permission

Type: scope

Scopes: выбрать token-exchange

Policies: выбрать allow-token-exchange


# Создание пользователя:
Пользователи → Добавить пользователя

Username: testuser

Credentials → Установить пароль: testpass

Temporary: ВЫКЛ

```

# Примеры curl запросов
## Получение токена:

```
# Через сервис token-generator

curl -X POST http://localhost:5003/api/token \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "testpass",
    "client_id": "testclient01"
  }'
```

```
# Прямой запрос к Keycloak

curl -X POST http://localhost:8080/realms/master/protocol/openid-connect/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "client_id=testclient01" \
  -d "client_secret=testclient01-secret" \
  -d "username=testuser" \
  -d "password=testpass" \
  -d "grant_type=password"
```

## Доступ к API Service 1 (без token exchange):
```
ACCESS_TOKEN="your_access_token_here"

curl -X GET http://localhost:8000/api1/api/status \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

## Доступ к API Service 2 (с token exchange):
```
ACCESS_TOKEN="your_access_token_here"

curl -X GET http://localhost:8000/api2/api/status \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```
## Прямой доступ к API (минуя Kong):
```
ACCESS_TOKEN="your_access_token_here"

# API Service 1
curl -X GET http://localhost:5001/api/status \
  -H "Authorization: Bearer $ACCESS_TOKEN"

# API Service 2 (должен вернуть ошибку без token exchange)
curl -X GET http://localhost:5002/api/status \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

## Token exchange через Keycloak напрямую:
```
ACCESS_TOKEN="your_access_token_here"

curl -X POST http://localhost:8080/realms/master/protocol/openid-connect/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=urn:ietf:params:oauth:grant-type:token-exchange" \
  -d "client_id=testclient02" \
  -d "client_secret=testclient02-secret" \
  -d "subject_token=$ACCESS_TOKEN" \
  -d "subject_token_type=urn:ietf:params:oauth:token-type:access_token" \
  -d "requested_token_type=urn:ietf:params:oauth:token-type:access_token" \
  -d "audience=api-service-2"
```

# Запуск стенда
```
# Создание директорий
mkdir -p kong/plugins api1 api2 token-generator

# Копирование файлов в соответствующие директории

# Запуск
docker-compose up -d

# Проверка состояния
docker-compose ps

# Просмотр логов
docker-compose logs -f keycloak
docker-compose logs -f kong
docker-compose logs -f api-service-1
```

# Проверка работоспособности
Keycloak: http://localhost:8080

Kong Manager: http://localhost:8002

API Service 1: http://localhost:5001/health

API Service 2: http://localhost:5002/health

Token Generator: http://localhost:5003/health