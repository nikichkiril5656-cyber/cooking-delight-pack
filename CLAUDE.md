# Правила работы с паком

- Источник пака — файлы этого репозитория в `main`, а не архивы из чатов и старых релизов.
- Перед изменениями: `git pull`. Изменения только через ветку и pull request; релиз делает workflow после Merge.
- Перед push: `python3 tools/pack.py check`.
- `assets/bettermodel/` — результат BetterModel, заменяется только целиком из свежей сборки сервера.
- Чат плагина CookingDelight меняет `assets/cookingdelight/`, чат Winter — `assets/winter/`.
- Модель не должна смешивать текстуры `item/` и `block/` и ссылаться на `#missing`.
