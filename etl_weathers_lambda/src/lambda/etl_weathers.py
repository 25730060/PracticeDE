# src/lambda/etl_weathers.py

from pipelines.weathers import etl
from dotenv import load_dotenv

load_dotenv()

def handler(event, context):
    try:
        etl.run()
        return {
            'statusCode': 200,
            'body': '✅ ETL Weather runs successfully!'
        }
    except Exception as e:
        print(f"ETL Weather Error: {e}")
        return {
            'statusCode': 500,
            'body': f'❌ Error: {str(e)}'
        }

if __name__ == "__main__":
    test_event = {"name": "LocalTest"}
    print(handler(test_event, None))
