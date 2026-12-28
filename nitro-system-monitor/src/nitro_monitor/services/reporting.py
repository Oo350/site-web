from __future__ import annotations

import html
import json
import math
from dataclasses import fields, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .. import __version__
from ..models import MonitorSnapshot
from ..system import format_bytes, format_datetime, format_percent


class ReportingService:
    """Production de rapports autonomes, sans ressource externe."""

    @classmethod
    def _json_value(cls, value: Any) -> Any:
        if is_dataclass(value) and not isinstance(value, type):
            return {
                item.name: cls._json_value(getattr(value, item.name))
                for item in fields(value)
            }
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, float) and not math.isfinite(value):
            return None
        if isinstance(value, dict):
            return {str(key): cls._json_value(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [cls._json_value(item) for item in value]
        return value

    def build_dict(self, snapshot: MonitorSnapshot, administrator: bool | None = None) -> dict[str, Any]:
        data = self._json_value(snapshot)
        data["context"] = {
            "application": "NITRO SYSTEM MONITOR",
            "version": __version__,
            "administrator": administrator,
        }
        return data

    def export_json(self, snapshot: MonitorSnapshot, path: str | Path, administrator: bool | None = None) -> Path:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            self.build_dict(snapshot, administrator),
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
        destination.write_text(payload + "\n", encoding="utf-8")
        return destination

    @staticmethod
    def _escape(value: Any) -> str:
        return html.escape(str(value), quote=True)

    @classmethod
    def _table(cls, headers: list[str], rows: list[list[Any]], empty: str = "Aucun élément") -> str:
        if not rows:
            return f'<p class="empty">{cls._escape(empty)}</p>'
        header_html = "".join(f"<th>{cls._escape(header)}</th>" for header in headers)
        body_rows = []
        for row in rows:
            cells = "".join(f"<td>{cls._escape(cell)}</td>" for cell in row)
            body_rows.append(f"<tr>{cells}</tr>")
        return (
            "<table><thead><tr>"
            + header_html
            + "</tr></thead><tbody>"
            + "".join(body_rows)
            + "</tbody></table>"
        )

    @classmethod
    def _section(cls, title: str, content: str) -> str:
        return f"<section><h2>{cls._escape(title)}</h2>{content}</section>"

    def render_html(self, snapshot: MonitorSnapshot, administrator: bool | None = None) -> str:
        hardware = snapshot.hardware
        diagnostics = snapshot.diagnostics
        performance = snapshot.performance
        cpu = hardware.cpu
        memory = hardware.memory
        context = "Non applicable"
        if administrator is not None:
            context = "Session administrateur" if administrator else "Session standard"

        parts = [
            "<!doctype html><html lang=\"fr\"><head><meta charset=\"utf-8\">",
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
            "<title>NITRO SYSTEM MONITOR — Rapport</title>",
            "<style>",
            "body{font-family:Arial,sans-serif;margin:2rem;color:#172033;background:#f5f7fb;line-height:1.45}",
            "main{max-width:1200px;margin:auto;background:white;padding:2rem;border-radius:12px}",
            "h1{color:#183b66;margin-bottom:.2rem}h2{color:#244f7d;border-bottom:2px solid #dce6f2;padding-bottom:.3rem}",
            "table{border-collapse:collapse;width:100%;margin:.7rem 0 1.4rem;font-size:.92rem}",
            "th,td{border:1px solid #d8e0ea;padding:.45rem;text-align:left;vertical-align:top}",
            "th{background:#eaf1f8}tr:nth-child(even){background:#f8fafc}.empty{color:#66758a;font-style:italic}",
            ".meta{color:#56677e}.note{background:#fff7df;border-left:4px solid #d99a16;padding:.7rem}",
            "</style></head><body><main>",
            "<h1>NITRO SYSTEM MONITOR</h1>",
            f"<p class=\"meta\">Rapport généré le {self._escape(format_datetime(snapshot.generated_at))} — version {self._escape(__version__)} — {self._escape(context)}</p>",
            '<p class="note">Les signaux de pilotes sont des indices à vérifier, pas une preuve de causalité. Aucune optimisation n\'est exécutée automatiquement.</p>',
        ]

        cpu_content = self._table(
            ["Propriété", "Valeur"],
            [
                ["Nom", cpu.name],
                ["Fabricant", cpu.manufacturer or "Non disponible"],
                ["Cœurs / threads", f"{cpu.cores} / {cpu.logical_cores}"],
                ["Utilisation", format_percent(cpu.usage_percent)],
                ["Fréquence", f"{cpu.frequency_mhz:.0f} MHz" if cpu.frequency_mhz is not None else "Non disponible"],
                ["Température", f"{cpu.temperature_celsius:.1f} °C" if cpu.temperature_celsius is not None else "Capteur non disponible"],
            ],
        )
        gpu_rows = [
            [
                gpu.name,
                format_percent(gpu.usage_percent),
                f"{gpu.memory_used_mb:.0f} / {gpu.memory_total_mb:.0f} Mo"
                if gpu.memory_used_mb is not None and gpu.memory_total_mb is not None
                else "Non disponible",
                f"{gpu.temperature_celsius:.1f} °C" if gpu.temperature_celsius is not None else "Non disponible",
                gpu.driver_version or "Non disponible",
            ]
            for gpu in hardware.gpus
        ]
        memory_content = self._table(
            ["Propriété", "Valeur"],
            [
                ["Total", format_bytes(memory.total_bytes)],
                ["Utilisée", format_bytes(memory.used_bytes)],
                ["Disponible", format_bytes(memory.available_bytes)],
                ["Utilisation", format_percent(memory.percent)],
            ],
        )
        disk_rows = [
            [disk.device, disk.mountpoint, disk.filesystem or "Non disponible", format_bytes(disk.total_bytes), format_bytes(disk.used_bytes), format_bytes(disk.free_bytes)]
            for disk in hardware.disks
        ]
        physical_rows = [
            [disk.model or "Non disponible", disk.interface_type or "Non disponible", format_bytes(disk.size_bytes), disk.serial_number or "Non disponible", disk.status or "Non disponible"]
            for disk in hardware.physical_disks
        ]
        motherboard_content = (
            self._table(
                ["Propriété", "Valeur"],
                [
                    ["Fabricant", hardware.motherboard.manufacturer or "Non disponible"],
                    ["Produit", hardware.motherboard.product or "Non disponible"],
                    ["Version", hardware.motherboard.version or "Non disponible"],
                    ["Numéro de série", hardware.motherboard.serial_number or "Non disponible"],
                ],
            )
            if hardware.motherboard
            else '<p class="empty">Carte mère non identifiée par WMI</p>'
        )
        temperature_rows = [
            [temperature.name, f"{temperature.value_celsius:.1f} °C", temperature.source]
            for temperature in hardware.temperatures
        ]
        driver_rows = [
            [driver.name, driver.provider or "Non disponible", driver.version or "Non disponible", driver.state or "Non disponible", driver.start_mode or "Non disponible", driver.path or "Non disponible"]
            for driver in hardware.drivers
        ]
        parts.append(
            self._section(
                "Analyse matérielle",
                "<h3>Processeur</h3>"
                + cpu_content
                + "<h3>Cartes graphiques</h3>"
                + self._table(["Nom", "Utilisation", "Mémoire", "Température", "Pilote"], gpu_rows)
                + "<h3>Mémoire vive</h3>"
                + memory_content
                + "<h3>Volumes logiques</h3>"
                + self._table(["Périphérique", "Point de montage", "Système de fichiers", "Total", "Utilisé", "Libre"], disk_rows)
                + "<h3>Disques physiques</h3>"
                + self._table(["Modèle", "Interface", "Taille", "Numéro de série", "État"], physical_rows)
                + "<h3>Carte mère</h3>"
                + motherboard_content
                + "<h3>Températures</h3>"
                + self._table(["Capteur", "Valeur", "Source"], temperature_rows)
                + "<h3>Pilotes installés/détectés</h3>"
                + self._table(["Nom", "Fournisseur", "Version", "État", "Démarrage", "Chemin"], driver_rows),
            )
        )

        event_rows = [
            [format_datetime(event.time_generated), event.log_name, event.source, event.event_id if event.event_id is not None else "—", event.level, event.message]
            for event in diagnostics.events
        ]
        risk_rows = [
            [risk.driver_name, risk.severity, risk.reason, ", ".join(str(event_id) for event_id in risk.event_ids) or "—"]
            for risk in diagnostics.driver_risks
        ]
        process_headers = ["PID", "Nom", "CPU", "Mémoire", "RAM", "État"]
        process_rows = [
            [process.pid, process.name, format_percent(process.cpu_percent), format_percent(process.memory_percent), format_bytes(process.memory_bytes), process.status]
            for process in diagnostics.processes
        ]
        memory_process_rows = [
            [process.pid, process.name, format_percent(process.cpu_percent), format_percent(process.memory_percent), format_bytes(process.memory_bytes), process.status]
            for process in diagnostics.memory_processes
        ]
        parts.append(
            self._section(
                "Diagnostic Windows",
                f"<p><strong>{diagnostics.error_count}</strong> erreur(s)/critique(s) et <strong>{diagnostics.warning_count}</strong> avertissement(s) dans les événements récupérés.</p>"
                + "<h3>Événements récents</h3>"
                + self._table(["Date", "Journal", "Source", "ID", "Niveau", "Message"], event_rows)
                + "<h3>Pilotes à vérifier</h3>"
                + self._table(["Pilote", "Gravité", "Indice", "IDs d'événements"], risk_rows)
                + "<h3>Processus les plus gourmands en CPU</h3>"
                + self._table(process_headers, process_rows)
                + "<h3>Processus les plus gourmands en mémoire</h3>"
                + self._table(process_headers, memory_process_rows),
            )
        )

        bottleneck_rows = [
            [item.component, item.severity, item.message, format_percent(item.value_percent)]
            for item in performance.bottlenecks
        ]
        recommendation_rows = [
            [item.title, item.description, item.action, "Oui" if item.reversible else "Non", "Oui" if item.requires_admin else "Non"]
            for item in performance.recommendations
        ]
        performance_content = self._table(
            ["Mesure", "Valeur"],
            [
                ["CPU", format_percent(performance.cpu_percent)],
                ["Mémoire", format_percent(performance.memory_percent)],
                ["GPU", format_percent(performance.gpu_percent)],
                ["Lecture disque", f"{format_bytes(performance.disk_read_bytes_per_sec)}/s" if performance.disk_read_bytes_per_sec is not None else "Non disponible"],
                ["Écriture disque", f"{format_bytes(performance.disk_write_bytes_per_sec)}/s" if performance.disk_write_bytes_per_sec is not None else "Non disponible"],
            ],
        )
        parts.append(
            self._section(
                "Performances et optimisations",
                performance_content
                + "<h3>Goulots d'étranglement détectés</h3>"
                + self._table(["Composant", "Gravité", "Message", "Valeur"], bottleneck_rows, "Aucune saturation détectée avec les seuils actuels")
                + "<h3>Recommandations réversibles</h3>"
                + self._table(["Titre", "Description", "Action proposée", "Réversible", "Admin requis"], recommendation_rows),
            )
        )

        all_issues = [*hardware.issues, *diagnostics.issues, *performance.issues]
        issue_rows = [[issue.source, issue.severity, issue.message] for issue in all_issues]
        parts.append(self._section("Avertissements et limites", self._table(["Source", "Gravité", "Message"], issue_rows, "Aucun avertissement")))
        parts.append("</main></body></html>")
        return "".join(parts)

    def export_html(self, snapshot: MonitorSnapshot, path: str | Path, administrator: bool | None = None) -> Path:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(self.render_html(snapshot, administrator), encoding="utf-8")
        return destination
