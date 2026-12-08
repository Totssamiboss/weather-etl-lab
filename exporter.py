class MarkdownExporter:
    def __init__(self, output_filepath="weather_report.md"):
        self.output_filepath = output_filepath

    def export(self, city, forecasts, filepath=None):
        target_path = filepath or self.output_filepath
        if not forecasts:
            raise ValueError(f"Нет данных для выгрузки по городу '{city}'")

        items = sorted(forecasts, key=lambda x: x.forecast_date)
        start_date = items[0].forecast_date.strftime("%Y-%m-%d")
        end_date = items[-1].forecast_date.strftime("%Y-%m-%d")

        headers = ["Дата", "Мин. темп. (°C)", "Макс. темп. (°C)", "Описание", "Влажность (%)", "Ветер (м/с)"]
        rows = [
            [
                it.forecast_date.strftime("%Y-%m-%d"),
                str(int(round(it.temp_min))),
                str(int(round(it.temp_max))),
                it.description,
                str(it.humidity),
                str(int(round(it.wind_speed))),
            ]
            for it in items
        ]

        # Минимальная ширина столбцов, чтобы разделители в таблице не сдвигались
        min_widths = [10, 15, 16, 21, 13, 11]
        col_widths = [
            max(min_widths[i], len(headers[i]), max(len(r[i]) for r in rows))
            for i in range(len(headers))
        ]

        header_str = "| " + " | ".join(f"{headers[i]:<{col_widths[i]}}" for i in range(len(headers))) + " |"
        sep_str = "|-" + "-|-".join("-" * col_widths[i] for i in range(len(headers))) + "-|"

        lines = [
            "# Прогноз погоды",
            f"Автоматически определённая локация: {city}  ",
            f"Период: {start_date} – {end_date}  ",
            header_str,
            sep_str,
        ]

        for r in rows:
            lines.append("| " + " | ".join(f"{r[i]:<{col_widths[i]}}" for i in range(len(headers))) + " |")

        lines.append("")
        content = "\n".join(lines)

        with open(target_path, "w", encoding="utf-8") as f:
            f.write(content)

        return target_path, content
