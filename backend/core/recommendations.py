class Recommendations:
    @staticmethod
    def generate(vulnerabilities):
        """Генерирует рекомендации на основе найденных уязвимостей"""
        if not vulnerabilities:
            return ["✅ Уязвимости не найдены. Система защищена!"]
        
        recommendations = []
        risk_counts = {"Низкий": 0, "Средний": 0, "Высокий": 0, "Критический": 0}
        
        for vuln in vulnerabilities:
            risk_counts[vuln.get("risk", "Средний")] += 1
            recommendations.append(f"⚠️ {vuln['name']} (порт {vuln['port']}) → {vuln['recommendation']}")
        
        # Общая оценка
        total_risk = sum(risk_counts.values())
        if risk_counts["Критический"] > 0:
            recommendations.insert(0, "🔴 ВНИМАНИЕ! Обнаружены КРИТИЧЕСКИЕ уязвимости!")
        elif risk_counts["Высокий"] > 0:
            recommendations.insert(0, "🟠 Обнаружены ВЫСОКИЕ риски. Немедленно примите меры!")
        elif risk_counts["Средний"] > 0:
            recommendations.insert(0, "🟡 Обнаружены СРЕДНИЕ риски. Рекомендуется исправить.")
        
        return recommendations