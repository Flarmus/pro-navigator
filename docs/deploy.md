# Деплой

Сервис целиком собирается в Docker и поднимается одной командой на любом VPS
(достаточно 2 ГБ памяти: модель эмбеддингов занимает около 500 МБ).

## Что нужно

- сервер с Docker и Docker Compose v2.24+;
- домен, A-запись которого указывает на сервер (для HTTPS);
- по желанию — ключ OpenRouter для объяснений и ответов LLM (бесплатные модели).

## Шаги

```bash
git clone https://github.com/Flarmus/pro-navigator.git && cd pro-navigator
cat > .env <<ENV
DOMAIN=navigator.example.ru
POSTGRES_PASSWORD=$(openssl rand -hex 16)
JWT_SECRET=$(openssl rand -hex 32)
OPENROUTER_API_KEY=
# true — только для показа: открывает демо-аккаунты с паролем из репозитория
DEMO_LOGIN_ENABLED=false
ENV
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

При старте API применяет миграции, загружает граф возможностей и демо-данные
(повторный запуск ничего не дублирует). Caddy сам получает сертификат Let's Encrypt.

## Настройки

| Переменная | Зачем |
|---|---|
| `JWT_SECRET` | подпись токенов; при `ENVIRONMENT=production` сервис не стартует со значением из репозитория |
| `DEMO_LOGIN_ENABLED` | подсказка с демо-аккаунтом на экране входа и быстрый вход `/api/auth/demo/{role}`; для показа на защите `true`; в боевой системе `false` (по умолчанию в `docker-compose.prod.yml`), тогда демо-аккаунты не пускают и по паролю |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | почта оператора для писем восстановления пароля; без `SMTP_HOST` письма в продакшене не уходят (ошибка в логе API) |
| `PUBLIC_URL` | адрес сайта в ссылках из писем; в `docker-compose.prod.yml` берётся из `DOMAIN` |
| `OPENROUTER_API_KEY` | без ключа объяснения и ответы ассистента собираются по шаблону из тех же источников |
| `SHOW_DEMO_DATA` | учебные события с придуманными датами; в `docker-compose.prod.yml` по умолчанию `false` |
| `EMBEDDINGS_BACKEND` | `auto` (модель fastembed, при недоступности — хеширующий эмбеддер), `fastembed` или `hashing` |

Модель эмбеддингов скачивается при первом запуске и хранится в томе `models`.

## Автосбор мероприятий

Сервис `collector` раз в сутки собирает мероприятия из источников `backend/data/sources.yaml`
и проверяет ссылки. Сразу после деплоя проверьте, что разметка сайтов распознаётся:

```bash
docker compose exec api python -m app.collect probe kvant-ekb
docker compose exec api python -m app.collect probe navigator-r66
```

Сервер лучше брать в России: часть региональных сайтов недоступна из-за рубежа.
Подробнее — [collect.md](collect.md).

## Проверка после деплоя

```bash
curl https://$DOMAIN/api/health   # {"status":"ok","database":"ok","llm":"online|offline"}
```

## Обновление

```bash
git pull && docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

## Резервная копия базы

```bash
docker compose exec db pg_dump -U navigator navigator | gzip > backup-$(date +%F).sql.gz
```
