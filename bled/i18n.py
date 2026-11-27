# -*- coding: utf-8 -*-
"""i18n.py -- 命令の説明と、この package が出す文は、英語が主。環境変数 BLED_LANG=ja で日本語。"""
import os


def t(en, ja):
    return ja if os.environ.get("BLED_LANG", "").lower().startswith("ja") else en
