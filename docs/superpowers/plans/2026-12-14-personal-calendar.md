# План реализации личного календаря (Implementation Plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Создать локально запускаемый персональный кабинет с несколькими аккаунтами, календарём, привычками, развлекательными ежедневными функциями и адаптивной лентой реальных RSS-новостей.

**Architecture:** Синхронное серверное приложение FastAPI использует Jinja для полных страниц и фрагментов, SQLAlchemy ORM и SQLite. Функции разделены по модулям, а изменяемые данные фильтруются по текущему пользователю; лёгкий JavaScript улучшает отправку форм и обновление отдельных областей страницы.

**Tech Stack:** Python, FastAPI, Jinja2, HTML, CSS, JavaScript, SQLite, SQLAlchemy ORM, Alembic, pwdlib Argon2, Starlette SessionMiddleware, feedparser и httpx.

**Spec:** docs/superpowers/specs/2026-12-14-personal-calendar-design.md. Исходное задание: задача.txt.

## Область и структура файлов

Это один интегрированный проект: все модули используют общую учётную запись, сессию, базу, выбранную локальную дату и шаблон кабинета. Работа разбита на вертикальные этапы, каждый из которых можно вручную проверить до перехода к следующему.

- app/main.py создаёт FastAPI-приложение, подключает middleware, роутеры, шаблоны и статические файлы.
- app/core/config.py, security.py, csrf.py и time.py содержат настройки, пароли и сессии, защиту форм и преобразование дат.
- app/db/base.py, session.py и types.py задают декларативную базу, сессии SQLAlchemy и хранение временных меток в UTC.
- app/models/ и app/models/__init__.py содержат ORM-сущности и делают их видимыми для миграций.
- app/features/{auth,profile,calendar,habits,news,entertainment}/ разделяет роутеры и сервисы с правилами предметной области.
- app/templates/ содержит общий каркас страниц, страницы входа и кабинета, а также Jinja-фрагменты для обновляемых областей.
- app/static/css/app.css и app/static/js/interactions.js отвечают за отзывчивый интерфейс и небольшие браузерные улучшения.
- alembic/ содержит версии схемы; README.md, docs/ai-work-log.md и docs/screenshots/ — сдаваемые материалы.

Проверка по заданию остаётся ручной: отдельный автоматизированный набор тестов в исходном задании не запрошен. Для каждого этапа ниже указан конкретный сценарий в браузере или командная проверка запуска.

## Global Constraints

- Сервер: FastAPI; страницы: Jinja; браузерная логика: HTML, CSS и небольшие скрипты JavaScript.
- Данные хранятся в SQLite и доступны через SQLAlchemy ORM. Схема развивается миграциями Alembic.
- По умолчанию профиль использует часовой пояс Europe/Moscow; пользователь может изменить его.
- Внешние новости не генерируются.
- При обновлении записываются только полученные метаданные: издатель, заголовок, краткое описание, категория, ссылка, время публикации и время получения. Полный текст публикации не копируется.
- Начальные RSS-источники задаются в конфигурации приложения; первая реализация использует доступные RSS-ленты ТАСС и «Ведомостей».
- Интервал свежести задаётся конфигурацией (начально 15 минут).
- Пароли хешируются Argon2 через pwdlib; исходный пароль не сохраняется.
- Аутентифицированная сессия содержит только идентификатор пользователя в подписанном cookie Starlette; до входа сессия содержит случайный nonce для привязки CSRF-токенов входа/регистрации к браузеру. Секрет берётся из окружения и не включается в репозиторий. Cookie использует HttpOnly и SameSite=Lax; флаг Secure включается при HTTPS.
- Изменяющие формы используют POST, проверяют CSRF-токен и возвращают обновлённый HTML-фрагмент либо JSON для локального интерфейса.
- Пользовательские записи должны быть изолированы по аккаунту во всех запросах.
- Все три функции имеют заметную маркировку «развлекательное» и не выдаются за предсказания или советы.
- Вымышленные новости не подставляются; при сбое источник сообщает ошибку, а доступный последний кэш сохраняется.
- .env и база пользователя не коммитятся; секреты и пароли не попадают в логи.
- Публикация приложения, домен, внешняя регистрация/почта и производственный мониторинг не входят в эту работу.
- SQLite — согласованная начальная БД для проекта; миграция на PostgreSQL сейчас не выполняется.

## Review Focus

Пять случаев, которые требуют отдельной проверки при реализации:

- Чужой идентификатор события, привычки, реакции или развлекательной записи не открывает и не изменяет запись другого аккаунта. Ручной сценарий: создать два аккаунта и проверить чужие URL/формы после входа каждым пользователем на этапах 2–7.
- Ввод времени события в часовом поясе профиля не сдвигает его на другую локальную дату при сохранении в UTC и обратном отображении. Ручной сценарий: создать событие с началом и концом, обновить страницу, сменить месяц и повторно открыть дату на этапе 3.
- Недоступная или повреждённая RSS-лента не скрывает статьи её последнего кэша, не создаёт придуманные записи и не выдаёт небезопасные ссылки. Ручной сценарий: открыть ленту при доступном источнике, затем повторить обновление при недоступном или некорректном источнике и проверить частичный статус на этапе 6.
- Персональное ранжирование не учитывает реакцию на саму статью второй раз как реакцию на похожую статью; отображаются лишь факторы, участвующие в оценке. Ручной сценарий: поставить реакцию и раскрыть объяснение оценки на этапе 7.
- Повторная загрузка даты не создаёт вторую карту Таро; каждый отдельный клик по кубику добавляет ровно один новый результат. Ручной сценарий: выполнить оба действия, обновить страницу и открыть ту же дату на этапе 5.

---

## Implementation Tasks

### Task 1: Каркас приложения, конфигурация и база

**Files:**
- Создать: requirements.txt, .gitignore, .env.example, app/__init__.py, app/main.py
- Создать: app/core/config.py, app/db/base.py, app/db/session.py
- Создать: app/templates/base.html, app/templates/dashboard.html, app/static/css/app.css
- Создать: alembic.ini, alembic/env.py
- Manual check: запуск FastAPI и открытие начальной страницы в браузере

**Interfaces:**
- app.core.config.get_settings() -> Settings читает database_url, secret_key, debug, rss_refresh_seconds и список rss_sources без встраивания секретов.
- app.db.session.get_db() -> Iterator[Session] создаёт одну SQLAlchemy-сессию на запрос и закрывает её после ответа.
- app.db.base.Base — общий DeclarativeBase для всех ORM-моделей.

- [x] **Step 1: Создать requirements.txt с FastAPI, uvicorn, Jinja2, python-multipart, SQLAlchemy, Alembic, pydantic-settings, python-dotenv, pwdlib с Argon2, feedparser и httpx.**
- [x] **Step 2: Создать .gitignore для .env, виртуального окружения, кэшей Python и локальной SQLite-базы; добавить .env.example с DATABASE_URL, SECRET_KEY, DEBUG, RSS_REFRESH_SECONDS и URL двух лент.**
- [x] **Step 3: Реализовать Settings, SQLite engine с check_same_thread=False, фабрику Session и get_db; не создавать отдельное подключение внутри маршрута.**
- [x] **Step 4: Настроить Alembic на Base.metadata и импорт всех моделей через app.models после их появления; включить SQLite batch mode для будущих изменяемых миграций.**
- [x] **Step 5: Создать приложение с Jinja2Templates, StaticFiles и SessionMiddleware; пока auth-модуль не готов, корень показывает стартовую страницу, а Task 2 заменяет её защищённым кабинетом.**
- [x] **Step 6: Создать начальные CSS-токены для бумажного фона, тёмной типографики, терракотового действия и приглушённого зелёного состояния привычки.**
- [x] **Step 7: Запустить команду python -m uvicorn app.main:app --reload и открыть http://127.0.0.1:8000; убедиться, что страница отрисована и файл CSS загружается.**
- [ ] **Step 8: Зафиксировать завершённый этап отдельным коммитом.**

### Task 2: Регистрация, сессии и профиль

**Files:**
- Создать: app/core/security.py, app/core/csrf.py
- Создать: app/models/user.py, app/models/profile.py
- Создать: app/features/auth/router.py, app/features/auth/service.py
- Создать: app/features/profile/router.py, app/features/profile/service.py
- Создать: app/templates/auth/login.html, app/templates/auth/register.html, app/templates/profile/edit.html
- Создать: первая Alembic-миграция для User, Profile и UserInterest
- Manual check: регистрация, повторный вход, редактирование профиля, изоляция двух аккаунтов

**Interfaces:**
- app.core.security.hash_password(password: str) -> str и verify_password(password: str, encoded_hash: str) -> bool используют Argon2.
- app.features.auth.service.create_user(db: Session, username: str, password: str) -> User создаёт нормализованный уникальный логин.
- app.features.auth.service.authenticate_user(db: Session, username: str, password: str) -> User | None проверяет пароль без утечки его значения.
- app.core.security.get_current_user(request: Request, db: Session) -> User | None и require_user(request: Request, db: Session) -> User извлекают владельца сессии; require_user перенаправляет незалогиненного пользователя на /login.
- app.features.profile.service.calculate_age(birth_date: date, today: date) -> int и zodiac_for_date(birth_date: date) -> str вычисляют профильные поля.
- app.core.csrf.make_token(action: str, user_id: int | None) -> str и verify_token(token: str, action: str, user_id: int | None) -> bool валидируют подписанный ограниченный по времени токен без хранения его в session.

- [x] **Step 1: Описать ORM-модели User (нормализованный username, password_hash, created_at), Profile (user_id, display_name, birth_date, timezone_name) и UserInterest (user_id, name) с уникальными логином и парой user_id/name.**
- [x] **Step 2: Сгенерировать и применить миграцию Alembic для аккаунта, профиля и интересов; проверить, что таблицы создаются командой alembic upgrade head.**
- [x] **Step 3: Добавить Argon2-хеширование, проверку пароля и подписанный CSRF-токен; после входа сессия содержит только user_id, а до входа — nonce для привязки CSRF к браузеру.**
- [x] **Step 4: Реализовать POST-маршруты регистрации, входа и выхода; все формы включают CSRF-токен, успешный вход устанавливает сессию, выход очищает её.**
- [x] **Step 5: Реализовать обновление отображаемого имени, даты рождения, часового пояса, категорий и дополнительных текстовых интересов; будущая дата отклоняется понятной ошибкой.**
- [x] **Step 6: Добавить вычисление возраста на основе локальной даты профиля и знак зодиака по дате рождения; эти значения не сохранять в БД.**
- [x] **Step 7: Вручную зарегистрировать два аккаунта, повторно войти после перезапуска, проверить сохранённые значения и удостовериться, что профильные данные не пересекаются.**
- [ ] **Step 8: Отправить изменяющую форму без CSRF-токена; убедиться, что сервер отклоняет её понятной ошибкой и не сохраняет данные.**
- [ ] **Step 9: Зафиксировать завершённый этап отдельным коммитом.**

### Task 3: Месячный календарь, события и заметки

**Files:**
- Создать: app/db/types.py, app/core/time.py
- Создать: app/models/calendar.py
- Создать: app/features/calendar/router.py, app/features/calendar/service.py, app/features/calendar/schemas.py
- Создать: app/templates/calendar/month.html и app/templates/calendar/partials/
- Создать: Alembic-миграцию для CalendarEvent и DailyNote
- Manual check: выбрать дату, сохранить заметку и событие, перезагрузить страницу и сверить отображаемое время

**Interfaces:**
- app.core.time.local_today(timezone_name: str, now_utc: datetime | None = None) -> date вычисляет текущую локальную дату.
- app.core.time.to_utc(local_value: datetime, timezone_name: str) -> datetime и from_utc(value: datetime, timezone_name: str) -> datetime переводят время между локальным поясом и UTC.
- app.features.calendar.service.get_calendar_month(db: Session, user_id: int, year: int, month: int, timezone_name: str) -> CalendarMonthView строит сетку месяца, события и выбранную дату.
- app.features.calendar.service.save_event(db: Session, user_id: int, payload: EventInput) -> CalendarEvent сохраняет только принадлежащее пользователю событие.
- app.features.calendar.service.save_daily_note(db: Session, user_id: int, local_date: date, text: str) -> DailyNote сохраняет одну заметку на пользователя и дату.
- EventInput содержит local_date: date, title: str, description: str, all_day: bool, start_local: datetime | None и end_local: datetime | None.
- CalendarMonthView содержит year, month, selected_date и weeks: list[list[CalendarDayCell]]; CalendarDayCell содержит local_date, is_current_month, events и is_selected.

- [x] **Step 1: Реализовать UTCDateTime TypeDecorator: записывать значения в UTC и восстанавливать UTC timezone при чтении SQLite.**
- [x] **Step 2: Реализовать функции локальной даты и преобразования времени; при окончании события без начала, окончании не позже начала, несуществующем или неоднозначном локальном времени вернуть сообщение формы.**
- [x] **Step 3: Добавить CalendarEvent (user_id, local_date, title, description, nullable UTC start_at/end_at, all_day) и DailyNote (user_id, local_date, text) с уникальностью заметки и индексом владельца с датой; создать и применить миграцию.**
- [x] **Step 4: Реализовать получение месячной сетки с неделей, начинающейся в понедельник, выбранной датой и событиями только из текущего user_id.**
- [x] **Step 5: Реализовать создание, редактирование и удаление события, а также сохранение заметки через POST и CSRF-защиту.**
- [x] **Step 6: Добавить формы события на весь день и с временем; на странице отображать время в часовом поясе профиля.**
- [ ] **Step 7: Вручную сохранить timed event, all-day event и заметку на дату; перезагрузить страницу, перейти на соседний месяц и вернуться; проверить восстановление и отсутствие сдвига локальной даты.**
- [ ] **Step 8: Зафиксировать завершённый этап отдельным коммитом.**

### Task 4: Привычки и история отметок

**Files:**
- Создать: app/models/habit.py
- Создать: app/features/habits/router.py, app/features/habits/service.py
- Создать: app/templates/habits/partials/list.html и app/templates/habits/partials/day-status.html
- Создать: Alembic-миграцию для Habit и HabitCompletion
- Manual check: создание привычки, отметка выбранного дня, перезагрузка и архивирование

**Interfaces:**
- app.features.habits.service.list_habits(db: Session, user_id: int, include_archived: bool = False) -> list[Habit].
- app.features.habits.service.set_completion(db: Session, user_id: int, habit_id: int, local_date: date, is_done: bool) -> HabitCompletion.
- app.features.habits.service.archive_habit(db: Session, user_id: int, habit_id: int) -> Habit.

- [x] **Step 1: Описать Habit (user_id, title, description, archived) и HabitCompletion (user_id, habit_id, local_date, is_done) с уникальностью habit_id/local_date и индексом владельца с датой.**
- [x] **Step 2: Создать и применить миграцию привычек и отметок.**
- [x] **Step 3: Реализовать создание, редактирование и архивирование привычек; архивирование сохраняет прошлые отметки и скрывает привычку из активного списка.**
- [x] **Step 4: Реализовать получение истории и отметку выбранной даты с проверкой принадлежности привычки текущему пользователю.**
- [x] **Step 5: Встроить список привычек и их статус в выбранный день; пустое состояние предлагает создать первую привычку.**
- [x] **Step 6: Вручную создать привычку, отметить её в двух датах, переключаться между ними, перезагрузить страницу и проверить сохранение обеих отметок и изоляцию второго аккаунта.**
- [ ] **Step 7: Зафиксировать завершённый этап отдельным коммитом.**

### Task 5: Гороскоп, установка, Таро и кубик

**Files:**
- Создать: app/models/entertainment.py
- Создать: app/features/entertainment/router.py, app/features/entertainment/service.py, app/features/entertainment/content.py
- Создать: app/templates/entertainment/partials/daily.html и history.html
- Создать: Alembic-миграцию для TarotDraw и DiceRoll
- Manual check: тексты стабильны на дату, карта сохраняется, каждый клик добавляет бросок

**Interfaces:**
- app.features.entertainment.service.daily_text(user_id: int, local_date: date, zodiac_sign: str) -> DailyText выбирает стабильные локальные тексты по SHA-256 от user_id и даты.
- app.features.entertainment.service.draw_tarot(db: Session, user_id: int, local_date: date) -> TarotDraw возвращает существующую карту или сохраняет первую.
- app.features.entertainment.service.roll_dice(db: Session, user_id: int, local_date: date) -> DiceRoll сохраняет один результат от 1 до 6 на вызов.
- DailyText содержит horoscope: str и affirmation: str.

- [x] **Step 1: Добавить закрытый локальный набор коротких русскоязычных текстов установки и гороскопа без советов, медицинских утверждений и фактических предсказаний.**
- [x] **Step 2: Реализовать стабильный выбор ежедневных текстов для одной пары пользователь/дата; не использовать встроенный salted hash Python.**
- [x] **Step 3: Создать локальный список 22 старших арканов и модели TarotDraw (user_id, local_date, card_key, drawn_at) с уникальностью user_id/local_date, а также DiceRoll (user_id, local_date, value, rolled_at) с ограничением value от 1 до 6; применить миграцию.**
- [x] **Step 4: Реализовать вытягивание карты через POST: повторный запрос возвращает сохранённую карту, а конфликт уникальности при одновременных запросах перечитывает победившую запись; реализовать бросок кубика так, чтобы каждый POST создавал новую запись.**
- [x] **Step 5: Добавить на карточки гороскопа, установки и Таро заметный текст «Развлекательное»; результат кубика и история не видны до соответствующего нажатия.**
- [x] **Step 6: Вручную открыть одну дату, вытянуть карту, бросить кубик дважды и обновить страницу; проверить ту же карту и два результата; сменить дату и убедиться, что записи отделены по дню.**
- [ ] **Step 7: Зафиксировать завершённый этап отдельным коммитом.**

### Task 6: RSS-загрузка и достоверный кэш

**Files:**
- Создать: app/models/news.py
- Создать: app/features/news/sources.py, app/features/news/ingest.py, app/features/news/router.py
- Создать: app/templates/news/partials/list.html и source-status.html
- Создать: Alembic-миграцию для NewsArticle и NewsSourceState
- Manual check: обновить ленты, показать реальный заголовок, издателя, дату и исходную ссылку; проверить сохранение кэша при ошибке

**Источники по умолчанию:**
- ТАСС: https://tass.ru/rss/v2.xml
- Ведомости, все новости: https://www.vedomosti.ru/rss/news
- В конфигурации оставить URL и имя источника изменяемыми; обе ссылки проверены по страницам источников 14 декабря 2026 года.

**Interfaces:**
- app.features.news.ingest.canonicalize_url(url: str) -> str удаляет fragment и известные tracking-параметры, сохраняя значимые query-параметры.
- app.features.news.ingest.refresh_source(db: Session, source: NewsSource, now_utc: datetime, force: bool = False) -> SourceRefreshResult обновляет один источник и сохраняет его собственный статус.
- app.features.news.ingest.refresh_all_sources(db: Session, now_utc: datetime, force: bool = False) -> RefreshSummary продолжает обновление остальных источников после ошибки одного.
- NewsSource содержит key: str, publisher: str и feed_url: str; SourceRefreshResult содержит key, fetched_count, used_cache, last_success_at и error: str | None; RefreshSummary содержит results: list[SourceRefreshResult].

- [x] **Step 1: Описать NewsArticle (source_key, external_id, canonical_url, publisher, title, summary, categories, published_at, fetched_at) и NewsSourceState (source_key, checked_at, last_success_at, last_error) для состояния каждого кэша.**
- [x] **Step 2: Создать и применить миграцию новостных метаданных и состояния источников; задать unique canonical_url и индекс published_at.**
- [x] **Step 3: Настроить RSS URL из конфигурации, интервал свежести 900 секунд, сетевой timeout httpx, ограничение распакованного размера ответа и числа элементов на ленту.**
- [x] **Step 4: Реализовать независимый запрос источника, разбор feedparser, нормализацию канонической ссылки и upsert статьи без копирования полного текста или изображения; пропускать свежий кэш до истечения 900 секунд, если force=false; принимать только ссылки http/https, описание очищать до ограниченного по длине текста, некорректную дату публикации считать неизвестной.**
- [x] **Step 5: При сетевой ошибке или неверном RSS сохранить существующие статьи и записать source error; без кэша вернуть пустое состояние с причиной и действием «Повторить».**
- [x] **Step 6: Отобразить настоящие заголовки, издателей, даты и исходные URL; внешние ссылки открыть в новой вкладке с rel=noopener noreferrer.**
- [ ] **Step 7: Вручную обновить обе ленты, перезагрузить кабинет и проверить, что статьи доступны из кэша; временно настроить один источник на недоступный адрес, убедиться в частичном статусе и сохранить доступ к кэшу второго; вернуть URL источника после проверки.**
- [ ] **Step 8: В отдельной локальной проверке передать canonicalize_url ссылку со схемой javascript и убедиться, что она отклонена; не сохранять этот пример как новость.**
- [ ] **Step 9: Зафиксировать завершённый этап отдельным коммитом.**

### Task 7: Ранжирование, обратная связь и сброс адаптации

**Files:**
- Создать: app/features/news/ranking.py, app/features/news/feedback.py
- Изменить: app/features/profile/service.py, app/features/news/router.py
- Изменить: app/templates/news/partials/list.html и app/templates/profile/edit.html
- Создать: Alembic-миграцию NewsFeedback
- Manual check: поменять интересы, проголосовать за публикации, увидеть объяснение и сбросить персональные реакции

**Interfaces:**
- app.features.news.ranking.rank_articles(db: Session, user_id: int, now_utc: datetime) -> list[RankedArticle] возвращает score, статью и только повлиявшие на score причины.
- app.features.news.feedback.save_feedback(db: Session, user_id: int, article_id: int, vote: Literal["interested", "not_interested"]) -> NewsFeedback.
- app.features.news.feedback.reset_adaptation(db: Session, user_id: int) -> int удаляет все реакции текущего пользователя и возвращает число удалённых записей.
- RankedArticle содержит article: NewsArticle, score: int и reasons: list[str]; причины отражают только фактический вклад в score.

- [x] **Step 1: Описать NewsFeedback (user_id, article_id, vote, updated_at) с уникальностью user_id/article_id и допустимыми голосами interested и not_interested; создать миграцию.**
- [x] **Step 2: Реализовать case-insensitive фразовый матчинг категорий и интересов по категории, заголовку и описанию; считать каждую выбранную фразу не более одного раза на материал.**
- [x] **Step 3: Реализовать шкалу из спецификации: +4 за совпавший интерес, +2/−3 за до трёх других статей с общей категорией, +5/−5 за прямую реакцию; разрешить перекрытие границ свежести в пользу более высокого бонуса: +3 до 6 часов включительно, +2 свыше 6 до 24 часов включительно, +1 свыше 24 до 72 часов включительно.**
- [x] **Step 4: Не учитывать саму статью в соседних реакциях; сортировать по убыванию итогового балла, затем по времени публикации и канонической ссылке.**
- [x] **Step 5: Реализовать POST-голоса и сброс только текущего пользователя; после изменения интересов или голоса вычислять порядок заново.**
- [x] **Step 6: Для каждой карточки показывать лишь реальные причины вклада в балл; не показывать причину для нулевого вклада.**
- [ ] **Step 7: Вручную изменить интересы, проголосовать за статью и проверить обновлённый балл/порядок/объяснение; сбросить реакции и убедиться, что порядок снова опирается на интересы и свежесть.**
- [ ] **Step 8: В отдельной локальной базе вручную сверить баллы для публикаций возрастом менее 6 часов, ровно 6 часов, ровно 24 часа и ровно 72 часа, а также для отсутствующей даты; при отсутствии даты давать нулевой бонус свежести и отправлять материал вниз сортировки по времени; не добавлять эти записи в пользовательскую ленту.**
- [ ] **Step 9: Зафиксировать завершённый этап отдельным коммитом.**

### Task 8: Интеграция кабинета и адаптивное поведение

**Files:**
- Изменить: app/templates/base.html и app/templates/dashboard.html
- Создать: app/templates/partials/navigation.html, loading.html, empty.html, error.html
- Изменить: app/static/css/app.css
- Создать: app/static/js/interactions.js
- Manual check: пройти все сценарии на широком экране и узком viewport без горизонтального переполнения

**Interfaces:**
- Общий шаблон кабинета принимает профиль, выбранную local_date, календарь, события, заметки, привычки, новости и daily entertainment.
- data-fragment-form и data-fragment-target дают JavaScript единую progressive-enhancement форму; сервер остаётся источником HTML-фрагментов.

- [x] **Step 1: Собрать dashboard из календаря, событий и привычек в основной колонке, новостей и ежедневных функций в соседней колонке.**
- [x] **Step 2: Добавить русскую навигацию, выбранный день, переходы по месяцам и компактное меню для узкого экрана.**
- [x] **Step 3: Добавить aria-live области для результата отметки/голоса/броска; сервер возвращает только нужный Jinja-фрагмент для fetch-запроса, обычная HTML-форма сохраняет работоспособность без JavaScript.**
- [x] **Step 4: Добавить состояния загрузки, отсутствия данных и ошибки с понятной причиной и следующим действием; отдельное пустое состояние не маскирует ошибку источника.**
- [ ] **Step 5: Довести hover, active, focus-visible и disabled состояния; проверить клавиатурную навигацию, контраст, размер основных touch-зон и отключение движения через prefers-reduced-motion.**
- [x] **Step 6: Проверить ширины 1440 px и 390 px: колонки перестраиваются в один поток, меню доступно, текст не обрезается, горизонтальной прокрутки нет.**
- [ ] **Step 7: Зафиксировать завершённый этап отдельным коммитом.**

### Task 9: README, история AI и итоговая ручная проверка

**Files:**
- Создать/изменить: README.md, docs/ai-work-log.md
- Создать: docs/screenshots/desktop-dashboard.png, docs/screenshots/mobile-dashboard.png
- Изменить только при необходимости: .env.example, .gitignore
- Manual check: повторить запуск строго по README и пройти критерии приёмки

- [x] **Step 1: Описать в README установку Python-зависимостей, создание .env из .env.example, генерацию локального секретного ключа, запуск миграций и команду старта.**
- [x] **Step 2: Добавить в README конфигурацию SQLite и RSS, правила источников и кэша, поведение при отключении RSS, вход/регистрацию и ручной порядок проверки.**
- [x] **Step 3: Вести docs/ai-work-log.md по фактически выполненным этапам и принятым решениям; не приписывать AI или проекту непроверенные действия.**
- [ ] **Step 4: Запустить приложение по инструкции README и пройти сценарии из задача.txt: регистрация и профиль; будущая дата; заметка/событие; привычки и история после перезагрузки; интересы и обратная связь; повторный вход; развлечения; ошибочное состояние RSS.**
- [ ] **Step 5: В браузере проверить широкую и узкую версии, затем сохранить реальные скриншоты работающего локального приложения в docs/screenshots/.**
- [x] **Step 6: Проверить git status: не добавлять .env, локальную БД, пароли или секреты; сохранить только исходники и сдаваемые материалы.**
- [x] **Step 7: Зафиксировать завершённый этап отдельным коммитом и сообщить, какие сценарии действительно прошли и какие внешние источники были недоступны.**

## Примечание по входным материалам

Задание ссылается на СНАЧАЛА_ПРОЧИТАЙТЕ.md, но на момент составления плана этот файл не обнаружен в папке проекта или её родительской папке. План основан на задача.txt, утверждённой спецификации и явных решениях пользователя. Если в отсутствующем файле есть дополнительные обязательные правила, его нужно приложить до реализации и сверить с планом.
