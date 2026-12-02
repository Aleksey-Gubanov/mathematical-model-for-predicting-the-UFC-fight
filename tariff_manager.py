#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TARIFF MANAGER — Единая точка управления тарифами
=================================================
Откройте этот файл в GigaIDE, измените параметры вверху и нажмите Run.
Скрипт автоматически:
  1. Перезапишет tariffs.json
  2. Обновит README.md (маркированный список тарифов)
  3. Обновит desktop_app.py (HTML-блоки и тексты)
  4. Закоммитит и запушит на GitHub
  5. Задеплоит на сервер (git pull + docker compose)
  6. Проверит эндпоинт /api/pay/tariffs

EXE НЕ пересобирается — он читает тарифы с сервера динамически.
"""

import json
import os
import subprocess
import sys
import re
from pathlib import Path

# ============================================================================
# ====== ПАРАМЕТРЫ ТАРИФОВ (ИЗМЕНИ ЗДЕСЬ) ====================================
# ============================================================================

SBP_PHONE = "+7-914-790-52-77"

TARIFFS = [
    {"name": "Старт",    "price": 500,  "predictions": 100, "days": 60},
    {"name": "Профи",    "price": 1000, "predictions": 200, "days": 150},
    {"name": "Максимум", "price": 1500, "predictions": 350, "days": 365},
]

# Тексты для desktop_app.py (RU/EN)
SBP_TEXT_RU = "⚠ Оплата принимается переводом по СБП на указанный номер. Поддерживается любой банк с СБП по номеру телефона."
SBP_TEXT_EN = "⚠ Payment is accepted via SBP transfer to the specified number. Any bank with SBP is supported."

# ============================================================================
# ====== КОД (НЕ ТРОГАТЬ) ====================================================
# ============================================================================

ROOT_DIR = Path(__file__).parent.resolve()


def generate_tariffs_json():
    """Генерирует tariffs.json из параметров."""
    obj = {
        "tariffs": {
            str(t["price"]): {"predictions": t["predictions"], "days": t["days"]}
            for t in TARIFFS
        },
        "sbp_phone": SBP_PHONE
    }
    path = ROOT_DIR / "tariffs.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    print(f"✅ [1/6] tariffs.json перезаписан: {path}")


def update_readme():
    """Обновляет маркированный список тарифов в README.md."""
    path = ROOT_DIR / "README.md"
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # Формат: - **Старт:** 500 прогнозов, 60 дней — 500₽
    for t in TARIFFS:
        pattern = rf'(- \*\*{re.escape(t["name"])}:\*\*)\s*\d+\s*прогнозов?,\s*\d+\s*дней?\s*—\s*\d+₽'
        replacement = rf'\1 {t["predictions"]} прогнозов, {t["days"]} дней — {t["price"]}₽'
        new_content = re.sub(pattern, replacement, content)
        if new_content == content:
            print(f"⚠ Строка тарифа '{t['name']}' в README не найдена — пропуск")
        content = new_content

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"✅ [2/6] README.md обновлён")


def update_desktop_app():
    """Обновляет HTML-блоки тарифов и тексты sber_only в desktop_app.py."""
    path = ROOT_DIR / "clients" / "desktop_app.py"
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. Обновляем HTML-блок RU (Тариф 1, Тариф 2, Тариф 3)
    ru_lines = []
    for i, t in enumerate(TARIFFS, 1):
        ru_lines.append(f'<li><b>Тариф {i}</b> — {t["predictions"]} прогнозов, {t["days"]} дней — {t["price"]}₽</li>')

    pattern_ru = r'(<h3>💰 Оплата</h3>.*?<ul>)(.*?)(</ul>)'
    def replace_ru(match):
        return match.group(1) + '\n' + '\n'.join(ru_lines) + '\n' + match.group(3)
    content = re.sub(pattern_ru, replace_ru, content, flags=re.DOTALL)

    # 2. Обновляем HTML-блок EN (Rate 1, Rate 2, Rate 3)
    en_lines = []
    for i, t in enumerate(TARIFFS, 1):
        en_lines.append(f'<li><b>Rate {i}</b> — {t["predictions"]} predictions, {t["days"]} days — {t["price"]}₽</li>')

    pattern_en = r'(<h3>💰 Payment</h3>.*?<ul>)(.*?)(</ul>)'
    def replace_en(match):
        return match.group(1) + '\n' + '\n'.join(en_lines) + '\n' + match.group(3)
    content = re.sub(pattern_en, replace_en, content, flags=re.DOTALL)

    # 3. Обновляем тексты sber_only (RU и EN)
    content = re.sub(
        r'"sber_only":\s*"⚠ Оплата принимается.*?"',
        f'"sber_only": "{SBP_TEXT_RU}"',
        content
    )
    content = re.sub(
        r'"sber_only":\s*"⚠ Payment is accepted.*?"',
        f'"sber_only": "{SBP_TEXT_EN}"',
        content
    )

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"✅ [3/6] desktop_app.py обновлён")


def git_commit_push():
    """Коммитит и пушит изменения на GitHub."""
    try:
        subprocess.run(["git", "add", "tariffs.json", "README.md", "clients/desktop_app.py"],
                       check=True, cwd=ROOT_DIR, capture_output=True)

        prices = "/".join(str(t["price"]) for t in TARIFFS)
        preds = "/".join(str(t["predictions"]) for t in TARIFFS)
        commit_msg = f"tariffs: цены {prices}₽, прогнозы {preds}"

        subprocess.run(["git", "commit", "-m", commit_msg],
                       check=True, cwd=ROOT_DIR, capture_output=True)
        subprocess.run(["git", "push", "origin", "main"],
                       check=True, cwd=ROOT_DIR, capture_output=True)
        print(f"✅ [4/6] Отправлено на GitHub: {commit_msg}")
    except subprocess.CalledProcessError as e:
        print(f"❌ Ошибка git: {e.stderr.decode()}")
        sys.exit(1)


def deploy_to_server():
    """Деплоит на сервер: git pull + docker compose up -d --build api."""
    try:
        print("⏳ Деплой на сервер (может занять 3-5 минут)...")
        result = subprocess.run(
            ["ssh", "root@201.51.30.5",
             "cd /root/mma && git pull && docker compose up -d --build api"],
            check=True, capture_output=True, text=True, timeout=300
        )
        print("✅ [5/6] Сервер перезапущен")
        print(result.stdout)
    except subprocess.CalledProcessError as e:
        print(f"❌ Ошибка деплоя: {e.stderr}")
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print("❌ Таймаут деплоя (>300 сек)")
        sys.exit(1)


def verify_tariffs_endpoint():
    """Проверяет эндпоинт /api/pay/tariffs на сервере."""
    try:
        result = subprocess.run(
            ["ssh", "root@201.51.30.5",
             "curl -sk https://201-51-30-5.nip.io/api/pay/tariffs"],
            check=True, capture_output=True, text=True, timeout=30
        )
        print("✅ [6/6] Проверка эндпоинта:")
        print(result.stdout)
    except Exception as e:
        print(f"⚠ Не удалось проверить эндпоинт: {e}")


def main():
    print("=" * 60)
    print("TARIFF MANAGER — Обновление тарифов")
    print("=" * 60)

    generate_tariffs_json()
    update_readme()
    update_desktop_app()
    git_commit_push()
    deploy_to_server()
    verify_tariffs_endpoint()

    print("\n" + "=" * 60)
    print("✅ ГОТОВО! EXE не пересобирался.")
    print("=" * 60)


if __name__ == "__main__":
    main()