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
# почта оператора: коды входа администраторов, приглашения, восстановление пароля
SMTP_HOST=smtp.example.ru
SMTP_PORT=587
SMTP_USER=navigator@example.ru
SMTP_PASSWORD=...
SMTP_FROM=navigator@example.ru
ENV
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

При старте API применяет миграции, загружает граф возможностей и демо-данные
(повторный запуск ничего не дублирует). Caddy сам получает сертификат Let's Encrypt.

### Почта: пример для Яндекса

```dotenv
SMTP_HOST=smtp.yandex.ru
SMTP_PORT=465            # 465 — сразу SSL; можно 587 — тогда STARTTLS
SMTP_USER=navigator@yandex.ru
SMTP_FROM=navigator@yandex.ru   # обязательно тот же адрес, что SMTP_USER
SMTP_PASSWORD=abcdefghijklmnop  # пароль приложения, не пароль от аккаунта
```

- Пароль приложения: id.yandex.ru → «Безопасность» → «Пароли приложений» → «Почта».
- В настройках Яндекс Почты → «Почтовые программы» включите доступ по IMAP / паролям приложений.
- Режим выбирается по порту: 465 → SSL, остальные → STARTTLS. Переопределить можно
  `SMTP_SSL=true|false`.
- Проверить настройки, не входя на сайт:
  `docker compose exec api python -m app.core.mail ваш@адрес`. При ошибке в логе API
  будет подсказка: неверный пароль, отправитель не совпадает с логином, порт/режим и т. п.
- Вне продакшена недоставленное письмо (например, код входа) дублируется в лог API,
  чтобы можно было войти, пока почта не настроена.

## Первый администратор

Через сайт стать администратором нельзя. Первого создают один раз командой на сервере,
пароль вводится в терминале (не короче 12 символов) и нигде не сохраняется:

```bash
docker compose exec api python -m app.create_admin --email admin@minobraz.ru --name "Иванова Анна Сергеевна"
```

Дальше вся работа идёт через сайт:

- администратор входит через обычную форму «Войти»: почта, пароль, затем одноразовый
  код, который приходит на эту же почту (действует 10 минут, 5 попыток). Без настроенного
  SMTP код не придёт, поэтому почту нужно настроить до создания администратора;
- остальных администраторов он приглашает на экране «Люди» → «Администраторы»:
  новому придёт письмо со ссылкой (действует 72 часа), по которой он сам задаёт пароль;
- последнего администратора удалить нельзя, а приглашения, удаления, решения по заявкам
  и модерации, входы и коды записываются в журнал (экран «Журнал»).

Если администратор забыл пароль, он восстанавливает его через «Забыли пароль?»;
после этого снова нужен код из письма.

## Настройки

| Переменная | Зачем |
|---|---|
| `JWT_SECRET` | подпись токенов; при `ENVIRONMENT=production` сервис не стартует со значением из репозитория |
| `DEMO_LOGIN_ENABLED` | вход в демо-аккаунты по паролю и быстрый вход `/api/auth/demo/{role}`; для показа на защите `true`; в боевой системе `false` (по умолчанию в `docker-compose.prod.yml`), тогда демо-аккаунты не пускают и по паролю |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_SSL` | почта оператора: коды входа администраторов, приглашения и восстановление пароля; без `SMTP_HOST` письма в продакшене не уходят (ошибка в логе API), и администратор не сможет войти |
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
