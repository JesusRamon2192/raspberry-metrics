import json
import boto3

from decimal import Decimal

dynamodb = boto3.resource(
    'dynamodb',
    endpoint_url='http://floci:4566',
    region_name='us-east-1',
    aws_access_key_id='test',
    aws_secret_access_key='test'
)

table = dynamodb.Table('Metrics')

def lambda_handler(event, context):

    for record in event['Records']:

        body = json.loads(
            record['body'],
            parse_float=Decimal
        )

        table.put_item(Item=body)

        print("Saved:", body)

    return {
        'statusCode': 200
    }
