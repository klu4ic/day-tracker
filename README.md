# Day Tracker — Пульт дня

Щоденний трекер робочих задач з неоновим 3D-реактором. FastAPI + SQLite, вхід через Supabase (той самий акаунт, що в ERP).

Документація:
- `ARCHITECTURE.md` — структура, потік запитів, авторизація, міграції;
- `BUSINESS_RULES.md` — як рахуються задачі, прогрес дня і серія;
- `AGENTS.md` — правила розробки.

## Встановлення

```bash
python3 -m venv env
env/bin/python -m pip install -r requirements.txt
cp config.json.example config.json      # Supabase url/anon_key як в erp/config.json + свій email
env/bin/alembic upgrade head            # створює day_tracker.db
```

## Запуск

```bash
env/bin/python app.py                   # http://127.0.0.1:8094
```

Порт за замовчуванням 8094 (8092 зайнятий erp, 8093 — sd_agent); інший можна задати через `DAY_TRACKER_PORT`.

Локально по http cookie ставляться без `Secure`, тож вхід працює і на localhost.

## Тести

```bash
env/bin/python -m unittest discover -s tests -p 'test_*.py'
env/bin/python startup_smoke.py
```

## Перший деплой

```bash
cd /home/klu4ic/128k-codebase
git clone https://github.com/klu4ic/day-tracker.git
cd day-tracker
python3 -m venv env
env/bin/python -m pip install -r requirements.txt
cp config.json.example config.json && nano config.json
env/bin/alembic upgrade head
env/bin/python -m unittest discover -s tests -p 'test_*.py'
env/bin/python startup_smoke.py

sudo cp extra/day-tracker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now day-tracker.service
curl -s http://127.0.0.1:8094/healthz          # {"status":"ok"}
```

nginx: окремий server-блок для `day.ecomtools.com.ua` з location із `extra/nginx/day-tracker.conf.example`, потім

```bash
sudo certbot --nginx -d day.ecomtools.com.ua
sudo nginx -t && sudo systemctl reload nginx
```

DNS: A-запис `day` на IP сервера.

## Оновлення

```bash
git pull
env/bin/python -m pip install -r requirements.txt
cp day_tracker.db "day_tracker.db.before_deploy_$(date +%Y%m%d_%H%M%S).bak"
env/bin/alembic upgrade head
env/bin/python -m unittest discover -s tests -p 'test_*.py'
env/bin/python startup_smoke.py
sudo systemctl restart day-tracker.service
sudo journalctl -u day-tracker.service --since "1 minute ago" --no-pager
```

У журналі має бути `Application startup complete`.

## iPhone

Safari → «Поділитися» → «На екран Початок».
