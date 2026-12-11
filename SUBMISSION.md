# Semester Radar: как проверить

1. **Quality CI**: [файл конфигурации](.github/workflows/01-quality.yml) · [запуски](../../actions/workflows/01-quality.yml). Для проверки последней версии откройте запуск для головы main. В **Python static checks** находится вывод Ruff, в **Deadlines, capacity, and artifact contract** — имена и результаты тестов, включая перебор 120 малых примеров.
2. **Project CI**: [файл конфигурации](.github/workflows/02-project.yml) · [запуски](../../actions/workflows/02-project.yml). В сводке последнего успешного запуска для той же ревизии сравните **720 / 555 / 165 мин**. В секции **Artifacts** скачайте **semester-radar** и откройте `report.html`.
3. **Воспроизводимость**: артефакт строится из двух CSV во время job, не хранится в репозитории. В `manifest.json` записаны SHA коммита, дата старта и SHA-256 входных и выходных файлов. Сценарий повторяется локально командой `python radar.py --start 2026-12-13`.
4. [Описание проекта](README.md) · [Декларация ИИ](AI_MODELS.md).
