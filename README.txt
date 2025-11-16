Strucutre: 
1. Tạo file .env
2. tạo file requirements.txt: chưa các libs cần dùng
    - pip install -r requirements.txt

Run: (dùng virtualenv)
- rm -rf venv
- python3.9 -m venv venv
- source venv/bin/activate
- pip install -r requirements.txt

Build đưa lên lambda:
1.
python3.9 --version          # chắc chắn có Python 3.9
python3.9 -m venv venv       # tạo venv mới
source venv/bin/activate     # activate
python --version             # nên là Python 3.9.x

2.
pip install --upgrade pip
pip install -r requirements.txt

3.
rm -rf package lambda.zip
mkdir package
pip install --target ./package -r requirements.txt
cp lambda_function.py package/
cd package
zip -r ../lambda.zip .
cd ..