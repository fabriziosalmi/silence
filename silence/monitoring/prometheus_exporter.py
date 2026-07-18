"""Prometheus metrics exporter.

Exports metrics in Prometheus format for scraping.
"""

import logging

logger = logging.getLogger(__name__)


class PrometheusExporter:
    """Export metrics in Prometheus format."""

    def __init__(self, metrics_collector):
        """Initialize exporter.

        Args:
            metrics_collector: MetricsCollector instance
        """
        self.collector = metrics_collector
        logger.info("Initialized PrometheusExporter")

    def export(self) -> str:
        """Export metrics in Prometheus text format.

        Returns:
            Prometheus-formatted metrics string
        """
        lines = []

        # Export counters
        for name, value in self.collector._counters.items():
            metric_name, labels = self._parse_key(name)
            lines.append(f"# TYPE {metric_name} counter")
            lines.append(f"{metric_name}{labels} {value}")

        # Export gauges
        for name, value in self.collector._gauges.items():
            metric_name, labels = self._parse_key(name)
            lines.append(f"# TYPE {metric_name} gauge")
            lines.append(f"{metric_name}{labels} {value}")

        # Export histograms
        for name, values in self.collector._histograms.items():
            if not values:
                continue

            metric_name, labels = self._parse_key(name)
            sorted_values = sorted(values)

            # Count and sum
            lines.append(f"# TYPE {metric_name} histogram")
            lines.append(f"{metric_name}_count{labels} {len(values)}")
            lines.append(f"{metric_name}_sum{labels} {sum(values)}")

            # Buckets
            for bucket in self.collector.histogram_buckets:
                count = sum(1 for v in sorted_values if v <= bucket)
                bucket_labels = labels.rstrip("}") + f',le="{bucket}"}}'
                if labels == "":
                    bucket_labels = f'{{le="{bucket}"}}'
                lines.append(f"{metric_name}_bucket{bucket_labels} {count}")

            # +Inf bucket
            inf_labels = labels.rstrip("}") + ',le="+Inf"}}'
            if labels == "":
                inf_labels = '{le="+Inf"}'
            lines.append(f"{metric_name}_bucket{inf_labels} {len(values)}")

        return "\n".join(lines) + "\n"

    def _parse_key(self, key: str) -> tuple[str, str]:
        """Parse metric key into name and labels.

        Args:
            key: Metric key like "name{label=value}"

        Returns:
            Tuple of (metric_name, labels_string)
        """
        if "{" not in key:
            return key, ""

        name, rest = key.split("{", 1)
        labels = "{" + rest
        return name, labels

    def serve_http(self, port: int = 9090) -> None:
        """Serve metrics via HTTP endpoint.

        Args:
            port: Port to listen on
        """
        try:
            from http.server import BaseHTTPRequestHandler, HTTPServer

            exporter = self

            class MetricsHandler(BaseHTTPRequestHandler):
                def do_GET(self):
                    if self.path == "/metrics":
                        metrics = exporter.export()
                        self.send_response(200)
                        self.send_header("Content-Type", "text/plain; version=0.0.4")
                        self.end_headers()
                        self.wfile.write(metrics.encode())
                    else:
                        self.send_response(404)
                        self.end_headers()

                # `format` param name matches the BaseHTTPRequestHandler API
                def log_message(self, format, *args):  # noqa: A002
                    # Suppress default logging
                    pass

            server = HTTPServer(("", port), MetricsHandler)
            logger.info(f"Prometheus metrics endpoint running on http://localhost:{port}/metrics")
            server.serve_forever()

        except Exception as e:
            logger.error(f"Failed to start HTTP server: {e}")
