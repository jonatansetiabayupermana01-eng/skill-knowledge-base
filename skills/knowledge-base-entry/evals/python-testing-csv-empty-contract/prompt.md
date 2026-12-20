---
tags: [knowledge-base-entry]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Pas pakai skill python-testing buat exporter CSV, tes input kosong yang dibikin ngecek file outputnya kosong total. Padahal kontrak exporter kami: input kosong tetap nulis header kolom name aja, dan return value ngitung baris data tanpa header, jadi 0. Di CI gagal: AssertionError: assert ['name'] == []. Tambahin ini ke knowledge base python-testing. Skill-nya di folder python-testing, taruh hasilnya di situ.

Input files: python-testing/
