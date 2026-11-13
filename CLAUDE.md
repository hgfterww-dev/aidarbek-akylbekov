# FixFlow (полное ТЗ: docs/SPEC.md, читать только нужный раздел по ID, не целиком)
Стек: FastAPI+SQLAlchemy2+Alembic+PostgreSQL (uv), Next.js16+TS strict (bun), Flutter (Riverpod+drift).
Правила: писать минимально, без лишних абстракций и комментариев. Не переписывать готовые файлы. Миграции только новыми файлами Alembic. Перед коммитом: ruff, ty, pytest. Отвечать кратко: список изменённых файлов + результат тестов.

## Инварианты (нарушать нельзя)
- Все tenant-таблицы имеют organization_id; единая FastAPI-зависимость проверяет membership+роль+организацию; любой запрос фильтруется по организации. Чужой ресурс -> 404.
- Деньги: int в тыйынах (KGS). Время: UTC timestamptz, организационная IANA-зона для отображения.
- Пересечение расписания: EXCLUDE USING gist (technician_id WITH =, tstzrange(start_at,end_at,'[)') WITH &&) WHERE (active). Нарушение -> 409.
- Склад: CHECK(quantity>=0), UPDATE ... WHERE quantity>=:n, usage-запись в той же транзакции, snapshot цены.
- Идемпотентность: таблица (organization_id, client_command_id UNIQUE, payload_hash, response). Тот же ключ+тот же payload -> прежний результат; другой payload -> 409. Только в БД.
- ТО: UNIQUE(plan_id, occurrence_date), INSERT ... ON CONFLICT DO NOTHING.
- Переходы статусов: UPDATE ... WHERE id=:id AND status=:expected + запись аудита в одной транзакции. Недопустимый -> 409.
- Ошибки: единый JSON {code, message, details}; 400/401/403/404/409/422.
- Файлы: проверка содержимого (Pillow), лимиты 10 MiB, выдача только через авторизованный эндпоинт.
- Не логировать пароли/токены.

## Приоритеты
P0 (должно быть идеально): auth+тенант, жизненный цикл, расписание, сметы, склад, идемпотентность, SLA, seed, офлайн-очередь Android.
P1: отчёты, ТО, SSE, файлы, уведомления, админка.
P2 (резать первым): полировка UI, графики сверх минимума, редкие фильтры.
Что не сделано, записывать в docs/KNOWN_LIMITATIONS.md, не помечать готовым.
