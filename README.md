# Mini-IPFS Storage

Упрощённое IPFS-хранилище с адресацией по содержимому (SHA-256), HTTP-репликацией между двумя нодами и сервисом-генератором файлов.

## Запуск проекта

```bash
docker compose up --build -d
```

После запуска доступны:
- **ipfs-node1**: http://localhost:8001 (Swagger: http://localhost:8001/docs)
- **ipfs-node2**: http://localhost:8002 (Swagger: http://localhost:8002/docs)
- **uploader**: http://localhost:8003 (Swagger: http://localhost:8003/docs)

## Проверка работы uploader

Сгенерировать случайную PNG-картинку и загрузить её в `node1`:
```bash
curl -X POST http://localhost:8003/generate-and-upload
```

## Запуск тестов

### 1. Юнит-тесты (pytest)
```bash
pip install -r ipfs_node/requirements.txt
pytest tests/test_core.py -v
```

### 2. Интеграционный тест репликации
Убедитесь, что контейнеры запущены (`docker compose up -d`), и выполните:
```bash
python tests/test_replication.py
```

Сценарий:
1. Загружает файл на `node1` и получает `cid`.
2. Останавливает `ipfs-node1` командой `docker stop`.
3. Скачивает файл с `node2` по `cid` и проверяет полное совпадение байтов.
4. Запускает `ipfs-node1` обратно.

## Остановка
```bash
docker compose down
```
*(Для полной очистки сохранённых данных используйте `docker compose down -v`.)*
