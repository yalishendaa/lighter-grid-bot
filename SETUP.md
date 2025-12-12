# Пошаговая установка

## 1. Клонирование и подготовка

```bash
git clone <your-repo-url>
cd lighter-grid-bot
```

## 2. Создание виртуального окружения

**Linux/Mac:**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

## 3. Установка зависимостей

```bash
pip install -r requirements.txt
```

## 4. Настройка конфигурации

```bash
cp .env.example .env
nano .env  # или любой редактор
```

**Минимальные настройки для запуска:**

```env
LIGHTER_PRIVATE_KEY=ваш_приватный_ключ
LIGHTER_ACCOUNT_INDEX=ваш_номер_аккаунта
```

Остальные параметры можно оставить по умолчанию.

## 5. Запуск

```bash
./start.sh
```

## 6. Проверка работы

```bash
# Статус
./status.sh

# Логи
./logs.sh
```

## Готово! 🎉

Бот запущен и работает. Для остановки используйте `./stop.sh`
