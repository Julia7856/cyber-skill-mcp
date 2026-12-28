"""
Смоук-тест Cyber Skill Router / Smoke test.
Проверяет: навыки, санацию вывода, MCP-рукопожатие, вежливые отказы, audit log.
Checks: skills, output sanitization, MCP handshake, graceful refusals, audit log.
Запуск / Run: python tests/test_smoke.py
"""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import server.main as m
from mcp.shared.memory import create_connected_server_and_client_session


def check_skills():
    assert len(m.SKILLS) >= 4, f"Навыков меньше 4 / fewer than 4 skills: {len(m.SKILLS)}"
    print(f"✅ Навыки загружены / skills loaded: {sorted(m.SKILLS)}")


def check_sanitize():
    s = m.sanitize_output("ok\x1b[31mRED\x00\x07" + "x" * 9000)
    assert "\x1b" not in s, "ANSI не удалён / ANSI not stripped"
    assert "\x00" not in s, "Управляющие символы не удалены / control chars not stripped"
    assert len(s) < 8200, "Вывод не обрезан / output not capped"
    print("✅ Санация вывода работает / sanitization works")


async def check_mcp():
    async with create_connected_server_and_client_session(m.app) as client:
        await client.initialize()
        tools = await client.list_tools()
        names = [t.name for t in tools.tools]
        assert len(names) >= 4, f"MCP инструментов меньше 4 / fewer than 4 tools: {names}"
        print(f"✅ MCP отвечает / MCP responds: {names}")

        fd, path = tempfile.mkstemp(suffix=".bin")
        os.write(fd, b"smoke")
        os.close(fd)
        try:
            skill = sorted(m.SKILLS)[0]
            res = await client.call_tool(skill, {"target_file": path})
            text = res.content[0].text
            assert text.startswith("⚠️"), f"Ожидался вежливый отказ / expected graceful refusal: {text[:80]}"
            print("✅ Файл вне разрешённых папок отклонён / file outside allowed roots refused")
        finally:
            os.unlink(path)


def check_audit():
    with tempfile.TemporaryDirectory() as tmp:
        log = os.path.join(tmp, "audit.log")
        from sandbox.audit import AuditLogger
        AuditLogger(log_file=log).log_analysis("smoke", "Smoke", "/nonexistent.bin", "success")
        entry = json.loads(Path(log).read_text(encoding="utf-8").strip().splitlines()[-1])
        assert entry["status"] == "success"
        print("✅ Audit log пишет корректный JSON / audit log writes valid JSON")


if __name__ == "__main__":
    check_skills()
    check_sanitize()
    asyncio.run(check_mcp())
    check_audit()
    print("✅ ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ / ALL CHECKS PASSED")
