import os
import json
import time
import uuid
import socket
import platform
import subprocess
from datetime import datetime, timezone

import boto3
import psutil

# =========================================================
# CONFIG
# =========================================================

QUEUE_URL = os.getenv(
    "QUEUE_URL",
    "http://localhost:4566/000000000000/monitoring-queue"
)

SQS_ENDPOINT = os.getenv("SQS_ENDPOINT", "http://localhost:4566")

HOSTNAME = socket.gethostname()
ENVIRONMENT = os.getenv("ENVIRONMENT", "lab")
SITE = os.getenv("SITE", "home")

INTERVAL = 10

# =========================================================
# AWS SQS CLIENT
# =========================================================

sqs = boto3.client(
    "sqs",
    endpoint_url=SQS_ENDPOINT,
    region_name="us-east-1",
    aws_access_key_id="test",
    aws_secret_access_key="test"
)

# =========================================================
# HELPERS
# =========================================================

def utc_now():
    return datetime.now(timezone.utc).isoformat()


def get_cpu_temperature():
    """
    Raspberry Pi CPU temperature
    """
    try:
        temp = psutil.sensors_temperatures()
        if "cpu_thermal" in temp:
            return round(temp["cpu_thermal"][0].current, 2)

        for name in temp:
            return round(temp[name][0].current, 2)

    except Exception:
        pass

    return None


def get_cpu_metrics():
    return {
        "cpu_percent": psutil.cpu_percent(interval=1),
        "cpu_load_1m": os.getloadavg()[0],
        "cpu_load_5m": os.getloadavg()[1],
        "cpu_load_15m": os.getloadavg()[2],
        "cpu_freq_mhz": psutil.cpu_freq().current if psutil.cpu_freq() else None,
        "cpu_temp_c": get_cpu_temperature()
    }


def get_memory_metrics():
    vm = psutil.virtual_memory()
    swap = psutil.swap_memory()

    return {
        "memory_percent": vm.percent,
        "memory_used_mb": round(vm.used / 1024 / 1024, 2),
        "memory_available_mb": round(vm.available / 1024 / 1024, 2),

        "swap_percent": swap.percent,
        "swap_used_mb": round(swap.used / 1024 / 1024, 2)
    }


def get_disk_metrics():
    disk = psutil.disk_usage("/")

    io = psutil.disk_io_counters()

    return {
        "disk_percent": disk.percent,
        "disk_used_gb": round(disk.used / 1024 / 1024 / 1024, 2),
        "disk_free_gb": round(disk.free / 1024 / 1024 / 1024, 2),

        "disk_read_mb": round(io.read_bytes / 1024 / 1024, 2),
        "disk_write_mb": round(io.write_bytes / 1024 / 1024, 2)
    }


def get_network_metrics():
    net = psutil.net_io_counters()

    return {
        "network_bytes_sent_mb": round(net.bytes_sent / 1024 / 1024, 2),
        "network_bytes_recv_mb": round(net.bytes_recv / 1024 / 1024, 2),

        "network_packets_sent": net.packets_sent,
        "network_packets_recv": net.packets_recv,

        "network_errin": net.errin,
        "network_errout": net.errout,

        "network_dropin": net.dropin,
        "network_dropout": net.dropout
    }


def get_uptime():
    boot_time = datetime.fromtimestamp(psutil.boot_time())
    uptime_seconds = int(time.time() - boot_time.timestamp())

    return {
        "uptime_seconds": uptime_seconds
    }


def get_ping_latency(host="8.8.8.8"):
    """
    Simple internet quality check
    """

    try:
        result = subprocess.check_output(
            ["ping", "-c", "1", "-W", "2", host],
            text=True
        )

        for line in result.splitlines():
            if "time=" in line:
                latency = line.split("time=")[1].split(" ")[0]
                return float(latency)

    except Exception:
        pass

    return None


def get_dns_latency():
    start = time.time()

    try:
        socket.gethostbyname("google.com")
        return round((time.time() - start) * 1000, 2)

    except Exception:
        return None


def get_system_metadata():
    return {
        "hostname": HOSTNAME,
        "environment": ENVIRONMENT,
        "site": SITE,

        "platform": platform.system(),
        "platform_release": platform.release(),
        "architecture": platform.machine()
    }


# =========================================================
# PAYLOAD BUILDER
# =========================================================

def build_payload():

    payload = {
        "id": str(uuid.uuid4()),
        "timestamp": utc_now(),

        **get_system_metadata(),

        **get_cpu_metrics(),
        **get_memory_metrics(),
        **get_disk_metrics(),
        **get_network_metrics(),
        **get_uptime(),

        "internet_ping_ms": get_ping_latency(),
        "dns_latency_ms": get_dns_latency()
    }

    return payload


# =========================================================
# SQS SENDER
# =========================================================

def send_metrics(payload):

    sqs.send_message(
        QueueUrl=QUEUE_URL,
        MessageBody=json.dumps(payload)
    )


# =========================================================
# MAIN LOOP
# =========================================================

def main():

    print("Starting monitoring collector...")

    while True:

        try:

            payload = build_payload()

            send_metrics(payload)

            print(json.dumps(payload, indent=2))

        except Exception as e:

            print(f"[ERROR] {e}")

        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()