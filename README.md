# Day Tracker — пульт дня

Щоденний трекер робочих задач з неоновим 3D-реактором.
Бекенд на FastAPI, дані в базі, вхід за паролем, синхронізація між пристроями.

## Структура

```
backend/
  app/
    main.py          FastAPI-застосунок, віддає і API, і фронтенд
    config.py        налаштування (env DT_* або backend/.env)
    db.py            SQLAlchemy engine/session
    models.py        users, sessions, tasks, entries
    schemas.py       Pydantic-схеми запитів/відповідей
    security.py      argon2-паролі, токени сесій, ліміт спроб входу
    deps.py          поточний користувач, CSRF-перевірка
    services.py      створення користувача + стандартні задачі
    cli.py           адмін-команди
    routers/         auth, tasks, days
  alembic/           міграції БД
  tests/             pytest
frontend/
  index.html
  css/style.css
  js/app.js          стан, рендер, синхронізація
  js/api.js          fetch-обгортка
  js/reactor.js      3D-сцена (Three.js)
deploy/              systemd-юніт і nginx-конфіг
```

## Модель даних

- **tasks**: задачі користувача (ключ, назва, тип `count | check | timer`, ціль, колір, іконка, порядок).
  Видалення = архівація, тому історія не губиться.
- **entries**: прогрес однієї задачі за один день (`task_id + day` унікальні).
- **sessions**: сесії входу. У базі зберігається тільки хеш токена.

## API

| Метод | Шлях | Що робить |
|---|---|---|
| POST | `/api/auth/login` | вхід, ставить httpOnly cookie |
| POST | `/api/auth/logout` | вихід |
| GET | `/api/auth/me` | поточний користувач |
| GET | `/api/tasks` | список задач |
| POST | `/api/tasks` | нова задача |
| PATCH | `/api/tasks/{id}` | змінити задачу |
| DELETE | `/api/tasks/{id}` | архівувати задачу |
| PUT | `/api/tasks/order` | змінити порядок |
| GET | `/api/days?start=&end=` | прогрес за період `{дата: {ключ: значення}}` |
| PUT | `/api/days/{date}/{task_key}` | записати значення `{ "value": 2 }` |
| DELETE | `/api/days/{date}` | скинути день |
| POST | `/api/days/import` | разовий перенос даних зі старої версії (нічого не перезаписує) |

Усі запити, що змінюють дані, мають містити заголовок `X-Requested-With: day-tracker`
(захист від CSRF, фронтенд додає його сам). З `DT_DEBUG=true` документація відкривається на `/api/docs`.

## Локальний запуск

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # DT_COOKIE_SECURE=false для http://localhost
alembic upgrade head              # створює базу backend/data/day_tracker.db
python -m app.cli create-user evkei
uvicorn app.main:app --reload --port 8010
```

Відкрити http://localhost:8010 і увійти.

Тести і лінтер:

```bash
cd backend
pytest
ruff check .
```

## Деплой на сервер (systemd + nginx)

Приклад для `day.ecomtools.com.ua`, проєкт у `/opt/day-tracker`.

```bash
# 1. код
sudo git clone https://github.com/klu4ic/day-tracker.git /opt/day-tracker
cd /opt/day-tracker/backend

# 2. оточення
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
sudo cp .env.example .env
sudo sed -i 's/DT_COOKIE_SECURE=false/DT_COOKIE_SECURE=true/' .env

# 3. база і користувач
sudo .venv/bin/alembic upgrade head
sudo .venv/bin/python -m app.cli create-user evkei
sudo chown -R www-data:www-data /opt/day-tracker/backend/data

# 4. сервіс
sudo cp ../deploy/day-tracker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now day-tracker
curl -s http://127.0.0.1:8010/api/health      # {"status":"ok"}

# 5. nginx + HTTPS
sudo cp ../deploy/nginx.conf /etc/nginx/sites-available/day-tracker
sudo ln -s /etc/nginx/sites-available/day-tracker /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d day.ecomtools.com.ua
```

DNS: A-запис `day` на IP сервера (той самий, що і для `tracker`).

### Оновлення

```bash
cd /opt/day-tracker && sudo git pull
cd backend
sudo .venv/bin/pip install -r requirements.txt
sudo .venv/bin/alembic upgrade head
sudo systemctl restart day-tracker
```

### Бекап

Уся база в одному файлі `backend/data/day_tracker.db`. Безпечна копія на ходу:

```bash
sqlite3 /opt/day-tracker/backend/data/day_tracker.db ".backup '/root/backups/day-$(date +%F).db'"
```

## Якщо проєкт розростеться

- **Postgres**: `pip install "psycopg[binary]"` і `DT_DATABASE_URL=postgresql+psycopg://...`, міграції ті самі.
- **Нові поля/таблиці**: змінити `models.py`, потім `alembic revision --autogenerate -m "..."` і `alembic upgrade head`.
- **Кілька воркерів uvicorn**: ліміт спроб входу зараз у памʼяті процесу, тоді його варто перенести в Redis або БД.

## iPhone

Відкрити сайт у Safari → «Поділитися» → «На екран Початок».
