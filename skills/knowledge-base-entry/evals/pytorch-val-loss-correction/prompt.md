---
tags: [knowledge-base-entry]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Fungsi evaluate dari skill pytorch-patterns ngitung loss validasi salah. Val set gua 5 contoh, batch_size=4. Batch pertama (4 contoh) mean loss 1.0, batch kedua (1 contoh) loss 3.0. Fungsinya ngasih 2.0, padahal loss per contoh harusnya (4x1 + 1x3)/5 = 1.4. Bikinin entri knowledge base buat koreksi ini. SKILL.md asli jangan diubah. Skill-nya di folder pytorch-patterns, taruh hasilnya di situ juga.

Input files: pytorch-patterns/
