# READMEagent.md

# Raspberry Monitoring Collector

## ¿Qué es este proyecto?

Este script convierte una Raspberry Pi (o cualquier Linux) en un agente de monitoreo.

El agente:

1. Recolecta métricas del sistema operativo.
2. Construye un payload JSON.
3. Envía las métricas a una cola SQS.
4. Una Lambda consume esos mensajes.
5. Los datos se almacenan en DynamoDB.
6. Grafana consulta los datos para dashboards y alertas.

---

# Arquitectura General

```text
Raspberry Pi
   ↓
Python Collector
   ↓
SQS Queue
   ↓
Lambda Function
   ↓
DynamoDB
   ↓
Grafana
```

---

# Objetivo del Collector

El collector NO analiza métricas.

Su trabajo es únicamente:

- obtener información del sistema
- empaquetarla
- enviarla

Esto sigue un modelo desacoplado/event-driven.

---

# Librerías Utilizadas

## boto3

```python
import boto3
```

Se utiliza para conectarse a servicios AWS.

En este caso:
- SQS

---

## psutil

```python
import psutil
```

Se utiliza para obtener métricas del sistema operativo:

- CPU
- RAM
- Disco
- Red
- Uptime

---

## socket

```python
import socket
```

Se utiliza para:
- hostname
- DNS lookups
- networking básico

---

## subprocess

```python
import subprocess
```

Se utiliza para ejecutar comandos Linux desde Python.

Ejemplo:
- ping

---

# Configuración

## QUEUE_URL

```python
QUEUE_URL = os.getenv(
    "QUEUE_URL",
    "http://localhost:4566/000000000000/monitoring-queue"
)
```

Representa la cola específica donde se enviarán las métricas.

Ejemplo:

```text
monitoring-queue
```

---

## SQS_ENDPOINT

```python
SQS_ENDPOINT = os.getenv("SQS_ENDPOINT", "http://localhost:4566")
```

Representa el servidor SQS.

En este caso:
- LocalStack

---

# Diferencia entre QUEUE_URL y SQS_ENDPOINT

## SQS_ENDPOINT

Es la dirección del servicio.

Ejemplo:

```text
http://localhost:4566
```

Equivale a:
- "el edificio"

---

## QUEUE_URL

Es la cola exacta.

Ejemplo:

```text
monitoring-queue
```

Equivale a:
- "la oficina dentro del edificio"

---

# Cliente SQS

```python
sqs = boto3.client(...)
```

Crea una conexión con SQS.

Este objeto se utiliza posteriormente para enviar mensajes.

---

# Funciones del Script

---

# utc_now()

```python
def utc_now():
```

## ¿Qué hace?

Genera timestamp UTC.

Ejemplo:

```text
2026-05-16T17:30:22.123456+00:00
```

## ¿Por qué UTC?

Porque los sistemas distribuidos deben usar una hora estándar.

Grafana, Lambda y DynamoDB pueden estar en distintas zonas horarias.

UTC evita inconsistencias.

---

# get_cpu_temperature()

```python
def get_cpu_temperature():
```

## ¿Qué hace?

Obtiene la temperatura del CPU.

Especialmente útil en Raspberry Pi.

---

## ¿Por qué importa?

Las Raspberry pueden:

- sobrecalentarse
- reducir frecuencia automáticamente
- degradar rendimiento

Esto se conoce como:

```text
thermal throttling
```

---

## ¿Cómo funciona?

```python
psutil.sensors_temperatures()
```

Lee sensores del sistema Linux.

---

## ¿Qué es cpu_thermal?

En Raspberry Linux expone sensores térmicos.

Ejemplo:

```text
/sys/class/thermal/
```

---

# get_cpu_metrics()

```python
def get_cpu_metrics():
```

## Métricas obtenidas

### cpu_percent

Uso actual CPU.

---

### cpu_load_1m

Promedio de carga últimos 1 minuto.

MUCHO más útil que CPU instantáneo.

---

## ¿Qué es load average?

Representa cuántos procesos quieren usar CPU.

Ejemplo:

```text
0.50 → sistema relajado
4.00 → sistema saturado
```

---

### cpu_freq_mhz

Frecuencia actual CPU.

Sirve para detectar:
- throttling
- ahorro energético

---

### cpu_temp_c

Temperatura CPU.

---

# get_memory_metrics()

```python
def get_memory_metrics():
```

## Obtiene:

- RAM usada
- RAM disponible
- swap usada

---

## ¿Qué es swap?

Memoria virtual en disco.

Cuando Linux se queda sin RAM:
- usa disco como memoria temporal

Esto degrada rendimiento.

---

# get_disk_metrics()

```python
def get_disk_metrics():
```

## Obtiene:

- espacio usado
- espacio libre
- lectura disco
- escritura disco

---

## disk_read_mb y disk_write_mb

Representan actividad acumulada del disco desde el boot.

NO son métricas "por segundo".

Grafana normalmente calcula rates/deltas.

---

# get_network_metrics()

```python
def get_network_metrics():
```

## Obtiene:

- tráfico enviado
- tráfico recibido
- paquetes
- errores
- drops

---

## ¿Qué es dropin/dropout?

Paquetes descartados.

Puede indicar:
- congestión
- problemas NIC
- problemas driver

---

## ¿Qué es errin/errout?

Errores de red.

Puede indicar:
- cable dañado
- interferencia
- NIC defectuosa

---

# get_uptime()

```python
def get_uptime():
```

## ¿Qué hace?

Calcula cuánto tiempo lleva encendido el sistema.

---

## ¿Por qué es útil?

Permite detectar:
- reinicios inesperados
- estabilidad
- disponibilidad

---

# get_ping_latency()

```python
def get_ping_latency(host="8.8.8.8"):
```

## ¿Qué hace?

Ejecuta un ping hacia:

```text
8.8.8.8
```

(Servidor DNS público de Google)

---

## ¿Qué mide?

Latencia de internet.

Ejemplo:

```text
20 ms → buena conexión
300 ms → conexión degradada
```

---

## ¿Por qué 8.8.8.8?

Porque:
- casi siempre está disponible
- responde rápido
- es mundialmente accesible

---

## ¿Qué NO mide?

NO mide velocidad de internet.

Solo:
- conectividad
- latencia

---

## ¿Qué significa -c 1?

```bash
ping -c 1
```

Enviar 1 paquete.

---

## ¿Qué significa -W 2?

```bash
-W 2
```

Timeout 2 segundos.

Evita que el collector se quede congelado.

---

# get_dns_latency()

```python
def get_dns_latency():
```

## ¿Qué hace?

Mide cuánto tarda el sistema en resolver un dominio DNS.

---

# ¿Qué significa resolver DNS?

Convertir:

```text
google.com
```

en:

```text
142.250.x.x
```

(IP real)

---

# ¿Qué hace esta línea?

```python
socket.gethostbyname("google.com")
```

Pregunta al DNS:

```text
"¿Qué IP tiene google.com?"
```

---

# ¿Por qué usar google.com?

Porque:
- siempre existe
- tiene DNS extremadamente estable
- baja probabilidad de falla

---

# ¿Qué se está midiendo realmente?

NO se mide Google.

Se mide:

- velocidad DNS
- salud resolución nombres
- conectividad internet parcial

---

# ¿Por qué esto es importante?

A veces:
- el internet funciona
- PERO el DNS está lento

Eso hace que:
- páginas no carguen
- APIs fallen
- servicios parezcan caídos

aunque realmente el problema sea DNS.

---

# build_payload()

```python
def build_payload():
```

## ¿Qué hace?

Construye el JSON final con todas las métricas.

---

## Resultado

```json
{
  "cpu_percent": 20,
  "memory_percent": 40,
  "disk_percent": 55
}
```

---

# send_metrics()

```python
def send_metrics(payload):
```

## ¿Qué hace?

Envía el payload a SQS.

---

## ¿Cómo?

```python
sqs.send_message(...)
```

---

# main()

```python
def main():
```

## ¿Qué hace?

Loop principal del collector.

---

# Flujo

## 1.

Obtiene métricas

---

## 2.

Construye payload

---

## 3.

Envía a SQS

---

## 4.

Espera 10 segundos

---

## 5.

Repite infinitamente

---

# ¿Por qué usar SQS?

Porque desacopla componentes.

La Raspberry:
- NO necesita conocer DynamoDB
- NO necesita conocer Grafana

Solo envía eventos.

---

# Ventajas de SQS

## Resistencia a fallas

Si Lambda falla:
- mensajes siguen en cola

---

## Escalabilidad

Puedes agregar:
- múltiples Lambdas
- múltiples Raspberry
- múltiples consumidores

---

## Buffer

Evita pérdida de métricas en picos.

---

# Consideraciones Importantes

---

# net_io_counters() es acumulativo

Las métricas de red:

```python
psutil.net_io_counters()
```

son totales históricos desde boot.

---

# Esto NO representa:

```text
MB/s actuales
```

---

# Para throughput real se necesitan:

- deltas
- rates

---

# DynamoDB NO es ideal para métricas temporales

Funciona para laboratorio.

Pero para producción:
- Timestream
- Prometheus
- InfluxDB

son mejores opciones.

---

# Métricas recomendadas futuras

## Raspberry específica

- throttling
- voltage warnings
- temperatura GPU

---

## Internet

- jitter
- packet loss
- traceroute
- velocidad download/upload

---

## Linux

- procesos top CPU
- top RAM
- file descriptors
- sockets abiertos

---

# Ejecución

## Instalar dependencias

```bash
pip install boto3 psutil
```

---

## Ejecutar

```bash
python collector.py
```

---

# Variables de entorno opcionales

```bash
export ENVIRONMENT=prod
export SITE=hotel-monterrey
export SQS_ENDPOINT=http://localhost:4566
```

---

# Resultado esperado

El collector imprimirá payloads JSON y los enviará continuamente a SQS.