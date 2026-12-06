from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from datetime import datetime

class PDFExporter:
    @staticmethod
    def export(devices, filename=None):
        """Экспортирует результаты сканирования в PDF"""
        if filename is None:
            filename = f"reports/scan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        
        # Создаём PDF
        doc = SimpleDocTemplate(filename, pagesize=landscape(A4))
        styles = getSampleStyleSheet()
        elements = []
        
        # Заголовок
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.darkblue,
            alignment=1  # Center
        )
        elements.append(Paragraph("🕵️ Security Scan Report", title_style))
        elements.append(Spacer(1, 0.25*inch))
        
        # Дата
        date_style = ParagraphStyle(
            'DateStyle',
            parent=styles['Normal'],
            fontSize=12,
            textColor=colors.grey,
            alignment=1
        )
        elements.append(Paragraph(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", date_style))
        elements.append(Spacer(1, 0.25*inch))
        
        # Сводка
        summary = f"Total devices found: {len(devices)}"
        elements.append(Paragraph(summary, styles['Heading2']))
        elements.append(Spacer(1, 0.2*inch))
        
        # Таблица с устройствами
        if devices:
            # Заголовки таблицы
            table_data = [
                ["IP", "MAC", "Vendor", "OS", "Ports", "Risk"]
            ]
            
            for device in devices:
                ports_str = ", ".join(map(str, device.get('ports', [])[:5]))
                if len(device.get('ports', [])) > 5:
                    ports_str += f" (+{len(device['ports'])-5} more)"
                
                risk_color = "🟢" if device.get('risk_score', 0) == 0 else "🟡" if device.get('risk_score', 0) <= 2 else "🔴"
                
                table_data.append([
                    device.get('ip', ''),
                    device.get('mac', '')[:17],
                    device.get('vendor', 'Unknown')[:15],
                    device.get('os', 'Unknown')[:10],
                    ports_str[:20],
                    f"{risk_color} {device.get('risk_score', 0)}"
                ])
            
            # Создаём таблицу
            table = Table(table_data, colWidths=[1.2*inch, 1.5*inch, 1.2*inch, 0.8*inch, 1.5*inch, 0.8*inch])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
            ]))
            elements.append(table)
        
        # Детали уязвимостей
        elements.append(PageBreak())
        elements.append(Paragraph("🔍 Vulnerability Details", styles['Heading1']))
        elements.append(Spacer(1, 0.2*inch))
        
        vuln_found = False
        for device in devices:
            vulns = device.get('vulnerabilities', [])
            if vulns:
                vuln_found = True
                elements.append(Paragraph(f"<b>IP: {device['ip']}</b>", styles['Normal']))
                for vuln in vulns:
                    vuln_text = f"  • {vuln['name']} (port {vuln['port']}) - {vuln['risk']}"
                    elements.append(Paragraph(vuln_text, styles['Normal']))
                    elements.append(Paragraph(f"    {vuln['recommendation'][:80]}...", styles['Normal']))
                    elements.append(Spacer(1, 0.1*inch))
        
        if not vuln_found:
            elements.append(Paragraph("✅ No vulnerabilities found!", styles['Normal']))
        
        # Рекомендации
        elements.append(PageBreak())
        elements.append(Paragraph("🛡️ Security Recommendations", styles['Heading1']))
        elements.append(Spacer(1, 0.2*inch))
        
        from core.recommendations import Recommendations
        all_vulns = []
        for device in devices:
            all_vulns.extend(device.get('vulnerabilities', []))
        recs = Recommendations.generate(all_vulns)
        
        for rec in recs:
            elements.append(Paragraph(f"• {rec}", styles['Normal']))
            elements.append(Spacer(1, 0.1*inch))
        
        # Создаём PDF
        doc.build(elements)
        return filename