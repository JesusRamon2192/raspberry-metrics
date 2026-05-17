# Monitoring Lab - AWS Local Stack with Floci

![Dashboard](images/dashboard.jpeg)

**Dashboard Público:** [Ver Métricas de Raspberry Pi](https://grafana.jesusmalo.org/public-dashboards/dfdd014c115245dd97890f9207ffe175)

Mini plataforma de monitoreo inspirada en arquitecturas modernas de observabilidad utilizando:

- Floci (AWS local emulator)
- SQS
- Lambda
- DynamoDB
- Python
- Docker

El objetivo es simular un pipeline cloud/serverless real corriendo completamente local en una Raspberry Pi.

---

# Arquitectura

```text
+----------------------+
|   agent.py           |
|----------------------|
| Lee CPU/RAM          |
| Cada 10s genera JSON |
+----------+-----------+
           |
           | send_message()
           v

+----------------------+
|      SQS Queue       |
| monitoring-queue     |
|----------------------|
| Guarda mensajes      |
| temporalmente        |
+----------+-----------+
           |
           | Event Source Mapping
           v

+----------------------+
| AWS Lambda           |
| metrics-processor    |
|----------------------|
| Consume mensajes     |
| Procesa JSON         |
| Guarda métricas      |
+----------+-----------+
           |
           | put_item()
           v

+----------------------+
| DynamoDB             |
| Metrics table        |
|----------------------|
| Guarda métricas      |
| persistentemente     |
+----------------------+

---

## Cambios Recientes

El agente `agent.py` fue actualizado para recolectar un set exhaustivo de métricas reales usando `psutil`:
- Porcentajes de uso de CPU, load averages (1m, 5m, 15m), frecuencia y temperatura.
- Uso de Memoria RAM y Swap (total, disponible, usado).
- Almacenamiento y estadísticas IO de disco.
- Estadísticas detalladas de Red (bytes, paquetes, caídas, errores).
- Tiempo de Uptime del sistema.
- Pruebas de conectividad: Latencia DNS y Ping (ICMP).

---

## Comandos AWS CLI (LocalStack / Floci)

A continuación, los comandos para crear y verificar la infraestructura local:

### 1. SQS Queue

**Crear la cola:**
```bash
aws sqs create-queue \
  --queue-name monitoring-queue \
  --endpoint-url http://localhost:4566 \
  --region us-east-1
```

### 2. DynamoDB

**Crear la tabla de métricas:**
```bash
aws dynamodb create-table \
  --table-name Metrics \
  --attribute-definitions AttributeName=id,AttributeType=S \
  --key-schema AttributeName=id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --endpoint-url http://localhost:4566 \
  --region us-east-1
```

**Escanear todas las métricas:**
```bash
aws dynamodb scan \
  --table-name Metrics \
  --endpoint-url http://localhost:4566 \
  --region us-east-1
```

**Escanear las métricas nuevas (ignorando datos viejos):**
```bash
aws dynamodb scan \
  --table-name Metrics \
  --endpoint-url http://localhost:4566 \
  --region us-east-1 \
  --filter-expression "attribute_exists(cpu_percent)"
```

### 3. AWS Lambda

**Empaquetar código:**
```bash
cd lambda/
zip function.zip lambda_function.py
```

**Crear la función:**
```bash
aws lambda create-function \
  --function-name metrics-processor \
  --runtime python3.9 \
  --handler lambda_function.lambda_handler \
  --role arn:aws:iam::000000000000:role/lambda-role \
  --zip-file fileb://function.zip \
  --endpoint-url http://localhost:4566 \
  --region us-east-1
```

**Actualizar código existente:**
```bash
aws lambda update-function-code \
  --function-name metrics-processor \
  --zip-file fileb://function.zip \
  --endpoint-url http://localhost:4566 \
  --region us-east-1
```

**Conectar la cola SQS con la Lambda (Event Source Mapping):**
```bash
aws lambda create-event-source-mapping \
  --function-name metrics-processor \
  --batch-size 10 \
  --event-source-arn arn:aws:sqs:us-east-1:000000000000:monitoring-queue \
  --endpoint-url http://localhost:4566 \
  --region us-east-1
```
