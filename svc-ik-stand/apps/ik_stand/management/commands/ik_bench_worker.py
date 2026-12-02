"""Fill pending benchmark cells, one at a time, until stopped (or --once)."""

import time

from django.core.management.base import BaseCommand

from apps.ik_stand import bench


class Command(BaseCommand):
    help = "Run the speech benchmark worker: transcribe and score pending matrix cells."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Drain what is pending, then exit.")
        parser.add_argument(
            "--idle", type=float, default=2.0, help="Seconds to sleep when nothing is pending."
        )

    def handle(self, *args, once=False, idle=2.0, **kwargs):
        self.stdout.write(f"ik_bench_worker: engine {bench.engine_url()}")
        while True:
            if bench.process_one():
                continue
            if once:
                return
            time.sleep(idle)
