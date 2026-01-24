"""Check ExportedCertificate table"""
from models import ExportedCertificate
from extensions import db
from app.config import Config
from flask import Flask

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

with app.app_context():
    count = ExportedCertificate.query.count()
    print(f'ExportedCertificate records: {count}')
    
    if count > 0:
        recent = ExportedCertificate.query.order_by(ExportedCertificate.created_at.desc()).limit(5).all()
        print('\nRecent records:')
        for c in recent:
            print(f'  - ID: {c.id}, File: {c.filename}, Client: {c.client_customer_code}, Date: {c.created_at}')
