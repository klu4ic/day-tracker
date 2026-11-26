# Day Tracker — пульт дня

Щоденний трекер робочих задач з неоновим 3D-реактором (Three.js).

Задачі на день:
1. Нові товари — 2
2. Аналіз товарів — 2
3. Замовити товари — 2
4. Додати товари — 2
5. Розробка — 1 година (опціонально, таймер)
6. Обдзвін незаборів
7. Обдзвін заявок, яким не відписали

Гарячі клавіші: `1`–`7` (з `Shift` — мінус для лічильників).

## Як це влаштовано

- Один файл `index.html`, без збірки та залежностей.
- Three.js підтягується з cdnjs, шрифти — з Google Fonts.
- Прогрес зберігається в `localStorage` браузера (ключ `pult-v1`). На іншому пристрої / в іншому браузері дані свої.
- Блок синхронізації через `claude.use("db")` працює лише всередині Claude-артефакту; на звичайному хостингу він тихо вимикається.

## Локальний запуск

```bash
python3 -m http.server 8080
# відкрити http://localhost:8080
```

## Деплой

### Варіант 1. GitHub Pages (найпростіше, безкоштовно)

1. GitHub → репозиторій `day-tracker` → **Settings → Pages**.
2. **Source:** Deploy from a branch → **Branch:** `main`, папка `/ (root)` → Save.
3. Через 1–2 хвилини сайт буде на `https://klu4ic.github.io/day-tracker/`.
4. Свій домен (напр. `day.ecomtools.com.ua`): там же в полі **Custom domain** вписати домен,
   а в DNS додати запис `CNAME day → klu4ic.github.io`. Увімкнути **Enforce HTTPS**.

Кожен `git push` у `main` автоматично оновлює сайт.

### Варіант 2. Свій сервер з nginx (як для tracker.ecomtools.com.ua)

```bash
# на сервері
sudo mkdir -p /var/www/day-tracker
sudo git clone https://github.com/klu4ic/day-tracker.git /var/www/day-tracker
```

`/etc/nginx/sites-available/day-tracker`:

```nginx
server {
    listen 80;
    server_name day.ecomtools.com.ua;
    root /var/www/day-tracker;
    index index.html;
    location / { try_files $uri $uri/ /index.html; }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/day-tracker /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d day.ecomtools.com.ua   # HTTPS
```

Оновлення: `cd /var/www/day-tracker && sudo git pull`.

### На iPhone як додаток

Відкрити сайт у Safari → «Поділитися» → «На екран Початок».
