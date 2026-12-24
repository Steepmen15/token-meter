# -*- coding: utf-8 -*-
import unittest
from datetime import datetime

from tokemeter.model import (
    AccountInfo,
    AccountLine,
    DashboardData,
    ModelUsage,
    ProviderTokens,
    TokenTotals,
)
from tokemeter.ui.render import render_dashboard, render_message, strip_ansi, visible_len
from tokemeter.ui.theme import Theme

PLAIN = Theme(False)
COLOR = Theme(True)


def sample_data(model_count: int = 2) -> DashboardData:
    rusapi = ProviderTokens(
        provider_id="rusapi",
        name="rusAPI",
        source="OpenCode DB",
        totals=TokenTotals(
            requests=3, input=1500, output=300, reasoning=50, cache_read=4000, cache_write=100, cost=0.5
        ),
        models=[
            ModelUsage(f"provider/model-{i}", TokenTotals(requests=i + 1, input=100 * (i + 1), output=10, cost=0.1))
            for i in range(model_count)
        ],
    )
    zen = ProviderTokens(
        provider_id="opencode",
        name="OpenCode Zen",
        source="Zen API",
        totals=TokenTotals(requests=7, total_override=1_234_567),
        models=[],
        breakdown=False,
    )
    openrouter = ProviderTokens(
        provider_id="openrouter",
        name="OpenRouter",
        source="OpenCode DB",
        totals=TokenTotals(requests=1, input=10, output=2),
        models=[ModelUsage("or-model", TokenTotals(requests=1, input=10, output=2))],
        note="токены — только вызовы через OpenCode; активность OpenRouter доступна management-ключу",
    )
    accounts = [
        AccountInfo(
            provider_id="rusapi",
            name="rusAPI",
            lines=[
                AccountLine("Баланс", "2 617,52 ₽", "good"),
                AccountLine("Потрачено", "256,78 ₽"),
                AccountLine("Начислено", "2 874,30 ₽"),
                AccountLine("Статус", "active", "good"),
            ],
        ),
        AccountInfo(
            provider_id="opencode",
            name="OpenCode Zen",
            lines=[
                AccountLine("Баланс", "$0.00", "warn"),
                AccountLine("Лимит", "не задан"),
                AccountLine("Режим", "prepaid · pay-as-you-go"),
                AccountLine("За этот месяц", "$0.00 · 42,6 млн токенов"),
                AccountLine("Аккаунт", "user@example.com", "dim"),
            ],
        ),
        AccountInfo(
            provider_id="openrouter",
            name="OpenRouter",
            lines=[AccountLine("День / 7 дн. / 30 дн.", "$0.00 / $0.00 / $0.00")],
        ),
        AccountInfo(
            provider_id="google",
            name="Google Gemini",
            ok=False,
            error="очень длинное сообщение об ошибке, которое обязательно должно переноситься на следующую строку карточки",
        ),
    ]
    return DashboardData(
        period="7d",
        generated_at=datetime(2026, 12, 24, 23, 40, 0),
        tokens=[rusapi, zen, openrouter],
        accounts=accounts,
        warnings=["База OpenCode не найдена: C:/very/long/path/that/should/be/wrapped/nicely/opencode.db"],
        db_path="opencode.db",
    )


class RenderTests(unittest.TestCase):
    def test_frames_fit_width_and_height(self):
        data = sample_data()
        for width in (56, 64, 72, 80, 96, 108, 116, 130, 160):
            for height in (12, 20, 34, 50, 80):
                lines = render_dashboard(data, PLAIN, width=width, height=height)
                self.assertLessEqual(len(lines), height, (width, height))
                for line in lines:
                    self.assertLessEqual(visible_len(line), width - 1, (width, height, line))

    def test_content_survives_full_height(self):
        data = sample_data()
        text = "\n".join(render_dashboard(data, PLAIN, width=118, height=80))
        self.assertIn("TOKEN METER", text)
        self.assertIn("rusAPI", text)
        self.assertIn("OpenCode Zen", text)
        self.assertIn("2 617,52 ₽", text)
        self.assertIn("ТОКЕНЫ ЗА ПЕРИОД · 7 ДНЕЙ", text)
        self.assertIn("АККАУНТЫ И БАЛАНСЫ", text)
        self.assertIn("МОДЕЛИ", text)
        self.assertIn("management", text)
        self.assertIn("prepaid", text)
        self.assertIn("Q — выход", text)

    def test_tabs_mark_active_period(self):
        data = sample_data()
        data.period = "30d"
        text = "\n".join(render_dashboard(data, PLAIN, width=118, height=80))
        self.assertIn("ТОКЕНЫ ЗА ПЕРИОД · 30 ДНЕЙ", text)
        self.assertIn(" 3 30 дней ", text)

    def test_color_only_changes_escapes(self):
        data = sample_data()
        plain = render_dashboard(data, PLAIN, width=118, height=80)
        colored = render_dashboard(data, COLOR, width=118, height=80)
        self.assertEqual(len(plain), len(colored))
        for p_line, c_line in zip(plain, colored):
            if p_line:
                self.assertIn("\x1b[", c_line)
            self.assertEqual(strip_ansi(c_line), p_line)

    def test_models_are_truncated_with_note(self):
        data = sample_data(model_count=40)
        lines = render_dashboard(data, PLAIN, width=118, height=40)
        text = "\n".join(lines)
        self.assertIn("увеличьте окно", text)
        self.assertLessEqual(len(lines), 40)

    def test_narrow_terminal_keeps_essentials(self):
        data = sample_data()
        text = "\n".join(render_dashboard(data, PLAIN, width=56, height=80))
        self.assertIn("2 617,52 ₽", text)
        self.assertIn("OpenCode Zen", text)

    def test_footer_always_visible(self):
        data = sample_data()
        for width in (56, 80, 118):
            for height in range(12, 52, 2):
                lines = render_dashboard(data, PLAIN, width=width, height=height)
                self.assertLessEqual(len(lines), height, (width, height))
                text = "\n".join(lines)
                self.assertIn("выход", text, (width, height))
                self.assertIn("TOKEN METER", text, (width, height))

    def test_short_window_keeps_balances(self):
        data = sample_data()
        lines = render_dashboard(data, PLAIN, width=118, height=30)
        text = "\n".join(lines)
        self.assertLessEqual(len(lines), 30)
        self.assertIn("2 617,52 ₽", text)
        self.assertIn("АККАУНТЫ И БАЛАНСЫ", text)
        self.assertIn("выход", text)

    def test_empty_period(self):
        data = sample_data()
        data.tokens = []
        text = "\n".join(render_dashboard(data, PLAIN, width=100, height=60))
        self.assertIn("токенов пока нет", text)

    def test_render_message_wraps(self):
        lines = render_message("Ошибка", "очень длинный текст " * 30, PLAIN, width=60, height=30)
        self.assertLessEqual(len(lines), 30)
        for line in lines:
            self.assertLessEqual(visible_len(line), 59)
        self.assertIn("TOKEN METER", "\n".join(lines))


if __name__ == "__main__":
    unittest.main()
