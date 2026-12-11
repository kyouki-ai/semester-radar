# Semester Radar: как проверить

| Что посмотреть | Конфигурация | Проверенный запуск и результат |
| --- | --- | --- |
| Quality CI | [Workflow](.github/workflows/01-quality.yml) · [все запуски](https://github.com/kyouki-ai/semester-radar/actions/workflows/01-quality.yml) | [Успешный запуск №4](https://github.com/kyouki-ai/semester-radar/actions/runs/48731288137): Ruff и 9 тестов, включая перебор 120 малых примеров. |
| Project CI | [Workflow](.github/workflows/02-project.yml) · [все запуски](https://github.com/kyouki-ai/semester-radar/actions/workflows/02-project.yml) | [Успешный запуск №2](https://github.com/kyouki-ai/semester-radar/actions/runs/48731288154) · [ZIP-артефакт semester-radar](https://github.com/kyouki-ai/semester-radar/actions/runs/48731288154/artifacts/16494303618). |

**Открыть результат:** скачайте ZIP из раздела Artifacts и откройте `report.html`. В сводке запуска: **720 минут работы, 555 в плане, 165 вне плана**. В HTML есть разбивка по дням, причины остатков и фильтр предметов. GitHub требует вход для скачивания артефактов. Хранение — 30 дней; более свежий артефакт ищите в последнем успешном Project CI по ссылке «все запуски».

**Что доказывают тесты:** дедлайн и бюджет не превышаются, минуты не пропадают, некорректный CSV даёт ясную диагностику, а два запуска с одинаковыми данными дают одинаковые выходы. Ошибки Ruff, тестов или генерации отражаются в статусах CI.

**Что исправлено при настройке:** GitHub сначала не зарегистрировал второй workflow из-за ошибочной вложенности. Файл перенесён в верхний уровень .github/workflows, лишняя копия удалена. Пара успешных запусков выше относится к коммиту [db19724](https://github.com/kyouki-ai/semester-radar/commit/db197241a90ef7bab7da26ccad49ede4ceab4a5d); обновление ссылок в этом документе не меняет программу и автоматически запускает оба workflow снова.

**Воспроизводимость:** отчёт собирается из двух CSV во время job и не хранится в репозитории. В manifest.json записаны SHA коммита, дата старта и SHA-256 входных и выходных файлов. Сценарий повторяется локально командой:

~~~bash
python radar.py --start 2026-12-13
~~~

[Описание проекта](README.md) · [Декларация ИИ](AI_MODELS.md)
