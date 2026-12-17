# Telegram-бот «Ворота»

Standalone-процесс рядом с backend. Не импортирует backend-код — читает/пишет
ту же PostgreSQL и общается с Telegram Bot API.

## Что делает

1. **Привязка аккаунта.** Backend по контракту отдаёт `deep_link` из
   `POST /api/v1/me/telegram/link` (`t.me/<bot>?start=<token>`) и кладёт
   `token` в `users.telegram_link_token`. Пользователь открывает ссылку →
   `/start <token>` → бот проверяет TTL (15 мин), обновляет
   `users.telegram_chat_id` и `notify_telegram=TRUE`.
   `/stop` — отвязывает.
2. **`order_paid`.** Каждые 10 секунд ищет оплаченные заказы, по которым
   в `notification_log` ещё нет `channel='telegram' AND template='order_paid'
   AND status='sent'`. Отправляет сообщение с кодами билетов + отдельные
   `sendPhoto` с QR-картинками (генерируется через `qrcode[pil]`).
3. **`reminder_24h`.** Каждые 5 минут: события с `date_start` в окне
   `[NOW()+23h, NOW()+25h]`, оплаченные заказы привязанных пользователей
   без telegram-напоминания `reminder_24h`.
4. **`reminder_2h`.** Каждые 5 минут: то же, окно `[NOW()+1h, NOW()+3h]`.

Дедупликация — через `notification_log`. Если backend уже отправил
Telegram-уведомление (например, при включённом токене на backend), бот
увидит `status='sent'` и не продублирует.

## Установка

```bash
cd bot
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# отредактируйте .env: TELEGRAM_BOT_TOKEN, DATABASE_URL